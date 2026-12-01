#!/usr/bin/env bash
# Prata + Cera - keep the cloud bucket and the repo in line (see scripts/media_sync.py).
#
#   bash scripts/upload_media.sh --plan      what maps to what (no login, nothing changes)
#   bash scripts/upload_media.sh --dry-run   log in, show what a real run would do
#   bash scripts/upload_media.sh             do it (asks before deleting anything)
#
# Only touches the "PRATA E CERA - ARQUIVO DE WEB UI" bucket. Never the audio buckets.
# Login: the OpenStack RC file from the Infomaniak Manager (Public Cloud, region dc4-a).
# Keep it OUTSIDE this repo (the repo is public). Default location below; or run
#   PEC_OPENRC="/path/to/file.sh" bash scripts/upload_media.sh
set -euo pipefail

OPENRC="${PEC_OPENRC:-$HOME/.config/prataecera/openrc.sh}"
HERE="$(cd "$(dirname "$0")" && pwd)"

if [[ " $* " != *" --plan "* ]]; then
  command -v rclone >/dev/null || { echo "rclone is not installed: brew install rclone"; exit 1; }
  [ -f "$OPENRC" ] || { echo "OpenStack RC file not found at: $OPENRC"; exit 1; }
  # shellcheck disable=SC1090
  set +u   # the RC file checks $OS_PASSWORD before it is set
  source "$OPENRC"
  set -u
fi

exec python3 "$HERE/media_sync.py" "$@"
