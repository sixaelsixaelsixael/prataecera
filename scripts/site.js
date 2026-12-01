/* Prata + Cera - theme + language buttons (placed in the path bar), and the
   loader for clickable-image links. Loaded right after the path bar on every page.

   Languages: both are written in the HTML (<span lang="en"> / <span lang="pt-BR">)
   and css/style.css shows only the chosen one. This script only switches the choice,
   plus the two things CSS cannot reach: the tab title (<title data-pt="...">) and
   image descriptions (<img data-alt-pt="...">). */
(function () {
  var d = document, h = d.documentElement, cs = d.currentScript;
  var base = cs && cs.src ? cs.src.replace(/site\.js.*$/, '') : 'scripts/';
  var store = {
    get: function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set: function (k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  };
  var lang = store.get('lang') === 'pt' ? 'pt' : 'en';

  /* FLAG BUTTONS (optional): when your flag images are ready, put the full address of each one
     between the quotes. Leave both empty to keep the text EN / PT. */
  var FLAGS = { en: '', pt: '' };
  var TXT = {
    en: { dark: 'Switch to dark mode', light: 'Switch to light mode', lang: 'Switch to Portuguese (Brazil)' },
    pt: { dark: 'Mudar para o modo escuro', light: 'Mudar para o modo claro', lang: 'Mudar para inglês' }
  };

  function onDom(fn) {
    if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', fn); else fn();
  }

  /* ---- build the buttons (inserted synchronously, so the page never jumps) ---- */
  var box = d.createElement('span');
  box.className = 'site-controls';
  var th = d.createElement('button'), lg = d.createElement('button');
  th.type = lg.type = 'button';
  th.className = lg.className = 'ctl';
  box.appendChild(th); box.appendChild(lg);
  var bar = d.querySelector('.path-bar');
  if (bar) bar.appendChild(box); else d.body.insertBefore(box, d.body.firstChild);

  function flag(code) {
    var f = FLAGS[code];
    return '<span' + (lang === code ? ' class="on"' : '') + '>' +
      (f ? '<img src="' + f + '" alt="" height="16">' : code.toUpperCase()) + '</span>';
  }

  function paint() {
    var dark = h.dataset.theme === 'dark', t = TXT[lang], flags = !!(FLAGS.en && FLAGS.pt);
    th.textContent = dark ? '☾' : '☀︎';        /* moon = dark mode, sun = light mode */
    th.title = dark ? t.light : t.dark;                          /* tooltip says what a click does */
    th.setAttribute('aria-label', th.title);
    lg.classList.toggle('flags', flags);
    lg.innerHTML = flag('en') + (flags ? '' : ' / ') + flag('pt');
    lg.title = t.lang;
    lg.setAttribute('aria-label', t.lang);
  }

  /* ---- language ---- */
  var titleEl = d.querySelector('title'), titleEn = d.title;

  function apply() {                         /* the bits CSS cannot switch */
    var pt = lang === 'pt';
    d.title = (pt && titleEl && titleEl.getAttribute('data-pt')) || titleEn;
    [].forEach.call(d.querySelectorAll('img[data-alt-pt]'), function (el) {
      if (el._alt === undefined) el._alt = el.getAttribute('alt');
      el.setAttribute('alt', pt ? el.getAttribute('data-alt-pt') : el._alt);
    });
  }

  function setLang(l) {
    lang = l;
    store.set('lang', l);
    h.dataset.lang = l;
    h.lang = l === 'pt' ? 'pt-BR' : 'en';
    paint();
    onDom(apply);
  }

  lg.addEventListener('click', function () { setLang(lang === 'en' ? 'pt' : 'en'); });

  /* any button with data-set-lang="pt" or "en" in a page switches to that language */
  d.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-set-lang]');
    if (b && b.getAttribute('data-set-lang') !== lang) setLang(b.getAttribute('data-set-lang'));
  });

  /* ---- theme ---- */
  if (!h.dataset.theme) h.dataset.theme = 'light';
  th.addEventListener('click', function () {
    var n = h.dataset.theme === 'dark' ? 'light' : 'dark';
    h.dataset.theme = n;
    store.set('theme', n);
    paint();
  });

  /* pixel-accurate link areas (only loads when a page uses data-mask links) */
  onDom(function () {
    if (d.querySelector('a[data-mask]')) {
      var hs = d.createElement('script');
      hs.src = base + 'hit.js';
      d.head.appendChild(hs);
    }
  });

  paint();
  if (lang === 'pt') onDom(apply);
})();
