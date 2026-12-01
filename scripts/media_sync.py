#!/usr/bin/env python3
"""Prata + Cera - keep the cloud bucket and the repo in line.

The rule:
  * the repo (media/) holds ALL our media;
  * the cloud bucket holds ONLY the media the site actually links to;
  * the repo always wins: a file the site links to is uploaded from the repo.

Run it through scripts/upload_media.sh (that script logs in first). One run:
  1. reads every page, stylesheet and script for links into the bucket;
  2. finds each linked file in media/ (stops if one is missing or its name is ambiguous);
  3. uploads those files to the exact address the pages use (unchanged files are skipped);
  4. any file in the bucket that NO page links to:
       - if the repo has no identical copy, downloads it into media/ first (nothing is lost),
       - then lists it and, after you type "yes", deletes it from the bucket.

Only the "PRATA E CERA - ARQUIVO DE WEB UI" bucket is ever read or changed.
Other buckets (pixote, babhel: the audio) are never touched.

How a bucket address maps to a file in the repo:
  FAVICONS/<set>/<file>  ->  media/favicons/<set>/<file>
  WEBP_FONTE/<file>      ->  the one file named <file> anywhere else in media/

Options:
  --plan      show what maps to what; no login needed, nothing changes
  --dry-run   log in and show everything a real run would do, without doing it
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / "media"
ACCOUNT = "https://s3.pub2.infomaniak.cloud/object/v1/AUTH_b5666b81a83f47b18640be9b02448960/"
BUCKET = "PRATA E CERA - ARQUIVO DE WEB UI"  # the ONLY bucket this script touches
REMOTE = f":swift,env_auth=true:{BUCKET}"
LINK = re.compile(re.escape(ACCOUNT) + r"""([^/"'\s<>)]+)/([^"'\s<>)?#]+)""")


def say(title, lines):
    if lines:
        print(f"== {title}")
        for line in lines:
            print("   " + line)


def site_files():
    files = [ROOT / "index.html"]
    for pattern in ("site/**/*.html", "css/*.css", "scripts/*.js"):
        files += sorted(ROOT.glob(pattern))
    return [f for f in files if f.is_file() and not f.name.startswith("._")]


def linked_objects():
    """{object path in BUCKET: {pages that link it}} - other buckets are ignored."""
    found = {}
    for f in site_files():
        for m in LINK.finditer(f.read_text(encoding="utf-8", errors="replace")):
            if unquote(m.group(1)) == BUCKET:
                found.setdefault(unquote(m.group(2)), set()).add(str(f.relative_to(ROOT)))
    return found


def media_files():
    return [p for p in MEDIA.rglob("*")
            if p.is_file() and not p.name.startswith("._") and p.name != ".DS_Store"]


def resolve(obj, by_name):
    """-> (local Path or None, problem or None)"""
    if obj.startswith("FAVICONS/"):
        p = MEDIA / "favicons" / obj[len("FAVICONS/"):]
        return (p, None) if p.is_file() else (None, f"missing {p.relative_to(ROOT)}")
    if obj.startswith("WEBP_FONTE/"):
        hits = by_name.get(obj[len("WEBP_FONTE/"):], [])
        if len(hits) == 1:
            return hits[0], None
        if not hits:
            return None, "no file with this name in media/"
        return None, "two files share this name: " + ", ".join(str(h.relative_to(ROOT)) for h in hits)
    return None, "unknown bucket folder (add a rule in resolve())"


def rescue_path(obj):
    """Where an unlinked bucket file is saved in the repo before it is removed from the bucket."""
    if obj.startswith("FAVICONS/"):
        dest = MEDIA / "favicons" / obj[len("FAVICONS/"):]
    else:
        dest = MEDIA / "images" / Path(obj).name
    n = 1
    while dest.exists():
        dest = dest.with_name(f"{Path(obj).stem}__from-cloud{'' if n == 1 else n}{Path(obj).suffix}")
        n += 1
    return dest


def md5(p):
    return hashlib.md5(p.read_bytes()).hexdigest()


def rclone(*args, capture=False):
    r = subprocess.run(["rclone", "-q", *args], capture_output=capture, text=True)
    if r.returncode != 0:
        sys.exit(f"rclone failed: rclone {' '.join(args)}\n{r.stderr if capture else ''}")
    return r.stdout if capture else None


def main(argv):
    plan, dry = "--plan" in argv, "--dry-run" in argv

    files = media_files()
    by_name = {}
    for p in files:
        if "favicons" not in p.relative_to(MEDIA).parts:
            by_name.setdefault(p.name, []).append(p)

    # 1-2. what the site links to, and where each one is in the repo
    links = linked_objects()
    todo, problems = [], []
    for obj, pages in sorted(links.items()):
        local, problem = resolve(obj, by_name)
        if local:
            todo.append((local, obj))
        else:
            problems.append(f"{obj}: {problem} (linked from {', '.join(sorted(pages))})")
    say(f"{len(todo)} file(s) the site links to (repo -> cloud)",
        [f"{l.relative_to(ROOT)}  ->  {o}" for l, o in todo])
    if problems:
        say("Stopped: fix these first", problems)
        return 1
    if plan:
        return 0

    print("== Reading the cloud...")
    listing = json.loads(rclone("lsjson", "-R", "--files-only", "--hash", REMOTE, capture=True))
    # skip folder markers (empty "WEBP_FONTE/"-style entries), they are not media
    listing = [o for o in listing
               if not o["Path"].endswith("/") and o.get("MimeType") != "application/directory"]
    cloud_md5 = {o["Path"]: (o.get("Hashes") or {}).get("md5") for o in listing}

    # 3. upload what the site uses (the repo version wins; unchanged files are skipped)
    changed = [(l, o) for l, o in todo if cloud_md5.get(o) != md5(l)]
    if changed:
        say(f"{len(changed)} file(s) to upload ({len(todo) - len(changed)} already up to date)"
            + (" - dry run, not uploaded" if dry else ""),
            [("new      " if o not in cloud_md5 else "changed  ") + o for _, o in changed])
        if not dry:
            for local, obj in changed:
                rclone("copyto", str(local), f"{REMOTE}/{obj}", "--checksum")
            print(f"   uploaded {len(changed)}.")
    else:
        print(f"== All {len(todo)} file(s) the site uses are already up to date in the cloud.")

    # 4. everything else in the bucket: keep a copy in the repo, then remove it from the bucket
    extra = [o for o in listing if o["Path"] not in links]
    repo_hashes = {md5(p) for p in files}
    rescued = []
    for o in extra:
        if (o.get("Hashes") or {}).get("md5") in repo_hashes:
            continue
        dest = rescue_path(o["Path"])
        rescued.append(f"{o['Path']}  ->  {dest.relative_to(ROOT)}")
        if not dry:
            dest.parent.mkdir(parents=True, exist_ok=True)
            rclone("copyto", f"{REMOTE}/{o['Path']}", str(dest))
    say("Saved into the repo first (only copy was in the cloud; commit these)", rescued)

    if not extra:
        print("== The cloud holds only what the site uses. Nothing to remove.")
        return 0
    say(f"{len(extra)} file(s) in the cloud that no page links to (a copy is in the repo)",
        [o["Path"] for o in extra])
    if dry:
        print("== Dry run: nothing was uploaded, downloaded or deleted.")
        return 0
    answer = input(f"Delete these {len(extra)} file(s) from the cloud? Type yes to delete: ")
    if answer.strip().lower() != "yes":
        print("Kept them. Nothing was deleted.")
        return 0
    for o in extra:
        rclone("deletefile", f"{REMOTE}/{o['Path']}")
    print(f"Deleted {len(extra)} file(s). The cloud now holds only what the site uses.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
