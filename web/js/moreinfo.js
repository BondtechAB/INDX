/* INDX Suite interface: the "More information" pattern [EL-UI-035].
 *
 * A long explanation that is not needed to act stays out of the interface and
 * opens in a dialog from a button next to its short first sentence. One
 * dialog (#info-dlg, at the end of <body>), one code path:
 *
 *   static HTML   <button type="button" class="more-btn" data-more="tpl-id"
 *                 data-more-title="Park cooling" data-more-id="more-park"
 *                 aria-haspopup="dialog" aria-label="More information about
 *                 park cooling">More information</button>
 *                 with <template id="tpl-id"> holding the paragraphs
 *   built by JS   INDX.moreButton({ title, text, id })  -> the button
 *   by hand       INDX.moreInfo({ title, text | template, opener })
 *
 * text is plain text: a blank line starts a paragraph, lines that start with
 * "- " make a list. It is set with textContent, so extension text is safe.
 *
 * Focus goes to the heading (tabindex -1) on open and returns to the button
 * that opened it on close. The button is found again by its data-more-id
 * (or id) when the view was rebuilt meanwhile. The page behind does not
 * scroll (html.more-open), Esc and the Close button close, a click on the
 * backdrop closes.
 *
 * The pure parts (blocks, isLonger, label, findOpener, inOrder) have no DOM
 * and run in Node (test/moreinfo.test.js).
 */
(function (root) {
  'use strict';

  // plain text into blocks: [{ p: 'text' } | { ul: ['item', ...] }]
  function blocks(text) {
    var out = [];
    String(text == null ? '' : text).split(/\n\s*\n/).forEach(function (chunk) {
      chunk = chunk.trim();
      if (!chunk) return;
      var lines = chunk.split('\n').map(function (l) { return l.trim(); });
      if (lines.every(function (l) { return /^- /.test(l); })) out.push({ ul: lines.map(function (l) { return l.slice(2).trim(); }) });
      else out.push({ p: lines.join(' ') });
    });
    return out;
  }
  function norm(s) { return String(s == null ? '' : s).replace(/\s+/g, ' ').trim(); }
  // does the full text say more than the short one (so a button is needed)
  function isLonger(full, short) { return norm(full).length > norm(short).length; }
  // the accessible name of a button: the subject is in it
  function label(subject) {
    var s = norm(subject);
    // A sentence-case title reads as a phrase: "Park cooling" is "park cooling".
    // A Title Case name (the second word starts with a capital) and a command
    // such as "INDX_PRINT_START" keep their own casing: "Print Start", "Your Slicer".
    var second = (s.split(' ')[1] || '').replace(/^[^A-Za-z]+/, '');
    if (/^[A-Z][a-z]/.test(s) && !/^[A-Z]/.test(second)) s = s.charAt(0).toLowerCase() + s.slice(1);
    return 'More information about ' + s;
  }
  // the words of a short text, in order, are all in the full text: a short
  // text only cuts the full one, it never adds a word
  function words(s) { return norm(s).toLowerCase().replace(/[^a-z0-9\u00c0-\u024f\u2212\-+.\[\]_=%/ ]/g, ' ').replace(/[.:;,]+(?=\s|$)/g, ' ').split(/\s+/).filter(Boolean); }
  function inOrder(short, full) {
    var f = words(full), i = 0;
    return words(short).every(function (w) {
      while (i < f.length && f[i] !== w) i++;
      return i++ < f.length;
    });
  }
  // the opener again after a redraw: by its key in the document, else the
  // element itself when it is still there, else null. doc has querySelector.
  function findOpener(doc, key, el) {
    var found = null;
    if (key) {
      try { found = doc.querySelector('[data-more-id="' + String(key).replace(/["\\]/g, '') + '"]'); } catch (e) { found = null; }
    }
    if (found) return found;
    if (el && (el.isConnected === undefined || el.isConnected)) return el;
    return null;
  }

  // does a hint with this short text need the button: a short text is given
  // (it may be empty, then all of the text is behind the button) and the full
  // text says more
  function needsMore(short, full) { return short != null && !!full && isLonger(full, short); }

  var api = { needsMore: needsMore, blocks: blocks, isLonger: isLonger, label: label, inOrder: inOrder, findOpener: findOpener, norm: norm };
  if (typeof module !== 'undefined' && module.exports) { module.exports = api; return; }

  // ---- the DOM part ----
  var doc = root.document;
  var dlg = null, titleEl = null, bodyEl = null, openerKey = '', openerEl = null, seq = 0;

  function ensure() {
    if (dlg) return true;
    dlg = doc.getElementById('info-dlg');
    if (!dlg) return false;
    titleEl = doc.getElementById('info-title');
    bodyEl = doc.getElementById('info-body');
    doc.getElementById('info-close').addEventListener('click', function () { closeIt(); });
    // a click on the backdrop lands on the dialog itself, outside its box
    dlg.addEventListener('click', function (e) {
      if (e.target !== dlg) return;
      var r = dlg.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) closeIt();
    });
    // Esc closes the dialog only, not the notification panel behind it
    dlg.addEventListener('keydown', function (e) { if (e.key === 'Escape') e.stopPropagation(); });
    dlg.addEventListener('close', onClosed);
    return true;
  }
  function closeIt() { if (dlg.open) dlg.close(); else onClosed(); }
  function onClosed() {
    doc.documentElement.classList.remove('more-open');
    var back = findOpener(doc, openerKey, openerEl);
    openerKey = ''; openerEl = null;
    if (back && back.focus) back.focus();
  }
  function fill(o) {
    bodyEl.textContent = '';
    if (o.template) {
      var t = typeof o.template === 'string' ? doc.getElementById(o.template) : o.template;
      if (t) bodyEl.appendChild(t.content ? t.content.cloneNode(true) : t.cloneNode(true));
      return;
    }
    blocks(o.text).forEach(function (b) {
      if (b.ul) {
        var ul = doc.createElement('ul');
        b.ul.forEach(function (i) { var li = doc.createElement('li'); li.textContent = i; ul.appendChild(li); });
        bodyEl.appendChild(ul);
      } else {
        var p = doc.createElement('p'); p.textContent = b.p; bodyEl.appendChild(p);
      }
    });
  }
  // o: { title, text | template, opener }
  function moreInfo(o) {
    if (!ensure()) return;
    var op = o.opener || doc.activeElement;
    openerEl = op || null;
    openerKey = '';
    if (op && op.getAttribute) {
      openerKey = op.getAttribute('data-more-id') || op.id || '';
      if (!openerKey) { openerKey = 'more-' + (++seq); op.setAttribute('data-more-id', openerKey); }
    }
    titleEl.textContent = o.title || '';
    fill(o);
    bodyEl.scrollTop = 0;
    doc.documentElement.classList.add('more-open');
    if (dlg.open) dlg.close();
    if (dlg.showModal) dlg.showModal(); else dlg.setAttribute('open', '');
    titleEl.focus();
  }
  // a button built by script: the same one the static HTML carries
  function moreButton(o) {
    var b = doc.createElement('button');
    b.type = 'button'; b.className = 'more-btn';
    b.textContent = 'More information';
    b.setAttribute('aria-haspopup', 'dialog');
    b.setAttribute('aria-label', label(o.title));
    b.setAttribute('data-more-title', o.title);
    if (o.id) b.setAttribute('data-more-id', o.id);
    if (o.template) b.setAttribute('data-more', o.template);
    else b.setAttribute('data-more-text', o.text);
    return b;
  }
  // a hint paragraph: the short text and the button, or the full text as it is
  // when there is nothing to hide. The button's id is stable, so the focus
  // finds it again after the paragraph is built anew.
  function moreHint(p, short, full, title, id) {
    full = full == null ? '' : String(full);
    if (!needsMore(short, full)) { p.textContent = full; return false; }
    p.textContent = short;
    p.appendChild(moreButton({ title: title, text: full, id: id }));
    return true;
  }
  doc.addEventListener('click', function (e) {
    var b = e.target && e.target.closest ? e.target.closest('.more-btn') : null;
    if (!b) return;
    var tpl = b.getAttribute('data-more'), txt = b.getAttribute('data-more-text');
    if (tpl == null && txt == null) return;
    moreInfo({ title: b.getAttribute('data-more-title') || '', template: tpl || null, text: txt, opener: b });
  });
  // the static buttons carry their attributes; fill in what is missing
  function init() {
    doc.querySelectorAll('.more-btn').forEach(function (b) {
      if (!b.getAttribute('aria-haspopup')) b.setAttribute('aria-haspopup', 'dialog');
      if (!b.getAttribute('aria-label') && b.getAttribute('data-more-title')) b.setAttribute('aria-label', label(b.getAttribute('data-more-title')));
    });
  }
  init();
  if (root.INDX) { root.INDX.moreInfo = moreInfo; root.INDX.moreButton = moreButton; root.INDX.moreHint = moreHint; }
  root.INDXMore = { moreHint: moreHint, moreInfo: moreInfo, moreButton: moreButton, blocks: blocks, isLonger: isLonger, label: label };
})(typeof self !== 'undefined' ? self : this);
