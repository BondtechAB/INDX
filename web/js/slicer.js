/* INDX Suite interface, Print tab: renders js/slicer-content.js for the chosen slicer
 * and fills in this printer's values (tool count, bed, tools, materials)
 * from the objects the interface already subscribes to. Read only: it sends
 * nothing to the printer.
 */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var INDX = window.INDX, D = window.INDX_SLICER;
  if (!INDX || !D) return;
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  // per-viewer convenience: the slicer last picked (browser storage may be blocked)
  var KEY = 'indx.slicer';
  var pick = 'prusa';
  try { var s = localStorage.getItem(KEY); if (s && D.slicers[s]) pick = s; } catch (e) { /* ignore */ }

  // ---- the slicer picker: native radios, arrow keys for free ----
  D.order.forEach(function (k) {
    var lab = el('label');
    var r = document.createElement('input');
    r.type = 'radio'; r.name = 'slc-slicer'; r.value = k; r.checked = k === pick;
    r.addEventListener('change', function () {
      if (!r.checked) return;
      pick = k;
      try { localStorage.setItem(KEY, k); } catch (e) { /* ignore */ }
      lastSig = '';
      render();
    });
    lab.append(r, document.createTextNode(' ' + D.slicers[k].name));
    $('slc-pick').appendChild(lab);
  });

  // ---- this printer's values (m) ----
  function r1(x) { return Math.round(x * 10) / 10; }
  function model() {
    var st = INDX.state || {}, sv = INDX.sv(), tp = INDX.macro('TOOL_POSITIONS');
    var ready = INDX.mr.connected && st.webhooks && st.webhooks.state === 'ready';
    var n = +tp.tool_count || 0;
    var live = !!(ready && n > 0);
    var m = { live: live, n: live ? n : D.fallbackTools, bed: null, corner: 'front_right', primeOn: true, tools: [], presets: null, dia: null, full: !!st.indx_clog, macros: null, bucket: false };
    if (!live) return m;
    // the bed as the purge lane sees it (_PRIME_SLOTS): prime_bed_size or the axis limits, Y from 0
    var th = st.toolhead;
    if (th && th.axis_maximum && th.axis_minimum) {
      var bs = Array.isArray(tp.prime_bed_size) && tp.prime_bed_size.length === 2 ? tp.prime_bed_size : null;
      var x0 = Math.max(+th.axis_minimum[0], 0), y0 = Math.max(+th.axis_minimum[1], 0);
      var x1 = bs ? Math.min(+th.axis_maximum[0], +bs[0]) : +th.axis_maximum[0];
      var y1 = bs ? Math.min(+th.axis_maximum[1], +bs[1]) : +th.axis_maximum[1];
      m.bed = { w: r1(x1 - x0), h: r1(y1 - y0), ox: r1(-x0) || 0, oy: r1(-y0) || 0, z: r1(+th.axis_maximum[2]), fromCfg: !!bs };
    }
    m.corner = String(tp.prime_corner || 'front_right');
    m.primeOn = tp.prime_enabled !== false;
    var noHeat = tp.no_heat_tools || [];
    for (var i = 0; i < n; i++) {
      m.tools.push({
        i: i, name: sv['t' + i + '_name'] || '', mat: sv['t' + i + '_material'], temp: +sv['t' + i + '_temp'] || 0,
        nozzle: sv['t' + i + '_nozzle'] == null ? null : +sv['t' + i + '_nozzle'], noHeat: noHeat.indexOf(i) >= 0
      });
    }
    m.presets = INDX.macro('LOAD_FILAMENT').filament_presets || null;
    m.dia = INDX.cfg && INDX.cfg.filamentDiameter;
    // which of the macros the G-code calls exist (configfile, lower case)
    var cm = INDX.cfg && INDX.cfg.macros;
    if (cm) {
      m.bucket = !!cm['gcode_macro prime_bucket'];   // a priming station: no wipe tower
      m.macros = {};
      D.macros.forEach(function (x) { m.macros[x[0]] = !!cm['gcode_macro ' + x[0].toLowerCase()]; });
      for (var j = 0; j < n; j++) m.macros['T' + j] = !!cm['gcode_macro t' + j];
    }
    return m;
  }

  // ---- rendering ----
  function val(v, m) { return typeof v === 'function' ? v(m) : v; }
  // The why of a row opens from one More information button per list (the
  // path and the value stay in the interface); the "important" row keeps its why
  // [EL-UI-035]. The text of the dialog is a list, one item per row.
  function whyText(items, m) {
    return items.filter(function (it) { return !it.important && it.why; }).map(function (it) { return '- ' + it.where + ': ' + val(it.why, m); }).join('\n');
  }
  function settingList(ul, items, m, moreId) {
    ul.textContent = '';
    var mb = $(moreId);
    mb.setAttribute('data-more-text', whyText(items, m));
    mb.hidden = false;
    items.forEach(function (it) {
      var li = el('li', 'slc-item' + (it.important ? ' slc-important' : ''));
      if (it.important) li.appendChild(el('span', 'slc-imp-tag', '! Important'));
      li.appendChild(el('span', 'slc-path', it.where));
      if (it.set != null) li.appendChild(el('span', 'slc-set', val(it.set, m)));
      if (it.important) li.appendChild(el('span', 'hint slc-why', val(it.why, m)));
      ul.appendChild(li);
    });
  }
  function toolTable(m) {
    var box = $('slc-tools');
    box.textContent = '';
    if (!m.live) { box.appendChild(el('p', 'hint', 'Connect to the printer to list its tools here.')); return; }
    var wrap = el('div', 'table-wrap'), t = el('table', 'all-table');
    t.appendChild(el('caption', 'sr-only', 'What to set for each extruder in the slicer, from the tool records on the Tools tab'));
    var hr = el('tr');
    ['Extruder', 'Tool', 'Filament type', 'Temperature', 'Nozzle'].forEach(function (h) { var th = el('th', null, h); th.scope = 'col'; hr.appendChild(th); });
    var thead = el('thead'); thead.appendChild(hr); t.appendChild(thead);
    var tb = el('tbody');
    m.tools.forEach(function (x) {
      var tr = el('tr');
      var mat = x.noHeat ? 'tool without heating' : x.mat == null ? 'not recorded' : x.mat === '' || x.mat === 'NONE' ? 'empty' : x.mat;
      [String(x.i + 1), 'T' + x.i + (x.name ? ' ' + x.name : ''), mat, x.noHeat ? '-' : x.temp ? x.temp + ' °C' : 'not recorded', x.nozzle ? x.nozzle + ' mm' : 'not recorded'].forEach(function (c, j) {
        var td = el(j === 0 ? 'th' : 'td', null, c); if (j === 0) td.scope = 'row'; tr.appendChild(td);
      });
      tb.appendChild(tr);
    });
    t.appendChild(tb);
    wrap.appendChild(t);
    box.appendChild(wrap);
    if (m.dia) box.appendChild(el('p', 'hint', 'Klipper expects ' + m.dia + ' mm filament: use the same diameter in the slicer.'));
  }
  function macroList(m) {
    var ul = $('slc-macros');
    ul.textContent = '';
    function row(name, text, found, short) {
      var li = el('li', 'slc-item');
      var head = el('span', 'slc-path mono', name);
      li.appendChild(head);
      if (found != null) li.appendChild(el('span', 'state ' + (found ? 'ok' : 'stop'), found ? '✓ Found on this printer' : '! Not found on this printer'));
      var why = el('span', 'hint slc-why');
      INDX.moreHint(why, short, text, name, 'more-slc-macro-' + name);
      li.appendChild(why);
      ul.appendChild(li);
    }
    var have = m.macros;
    D.macros.forEach(function (x) { row(x[0], x[1], have ? have[x[0]] : null, x[2]); });
    // T0..Tn: the slicer sends them (the full install adds them by itself)
    var missing = [];
    if (have && !m.full) for (var i = 0; i < m.n; i++) if (!have['T' + i]) missing.push('T' + i);
    var tText = m.full ? 'Added for every dock by the full install.' : 'One per dock in indx.cfg (gcode: CHANGE_TOOL TOOL=n).' + (missing.length ? ' Missing: ' + missing.join(', ') + '. Add each missing one there the same way, then restart Klipper.' : '');
    row('T0 to T' + (m.n - 1), tText, have ? !missing.length : null);
  }

  var lastSig = '';
  function render() {
    if ($('panel-slicer').hidden) return;   // status arrives many times a second: draw only while shown
    var m = model(), sl = D.slicers[pick];
    var sig = JSON.stringify([pick, m]);
    if (sig === lastSig) return;
    lastSig = sig;
    $('slc-live').textContent = m.live
      ? 'Filled in for this printer: ' + m.n + ' tools.'
      : 'Not connected: shown for ' + m.n + ' tools. Connect to fill in this printer\'s values.';
    INDX.moreHint($('slc-note'), sl.noteShort, sl.note, 'Your Slicer', 'more-slc-note');
    $('slc-untested').hidden = !sl.untested;
    $('slc-untested-text').textContent = sl.untested ? D.untested : '';
    settingList($('slc-printer'), sl.printer, m, 'slc-more-printer');
    settingList($('slc-print'), sl.print, m, 'slc-more-print');
    settingList($('slc-filament'), sl.filament, m, 'slc-more-filament');
    $('slc-start-where').textContent = sl.where.start;
    $('slc-tc-where').textContent = sl.where.toolchange;
    $('slc-end-where').textContent = sl.where.end;
    $('slc-start').textContent = sl.start(m);
    $('slc-tc').textContent = sl.toolchange(m);
    $('slc-end').textContent = sl.end(m);
    INDX.moreHint($('slc-start-what'), D.blocksShort.start, D.blocks.start, 'Start G-code', 'more-slc-start');
    INDX.moreHint($('slc-tc-what'), D.blocksShort.toolchange, D.blocks.toolchange, 'Tool Change G-code', 'more-slc-tc');
    INDX.moreHint($('slc-end-what'), D.blocksShort.end, D.blocks.end, 'End G-code', 'more-slc-end');
    var dl = $('slc-extras');
    if (!dl.childNodes.length) D.extras.forEach(function (x) { var dd = el('dd', 'hint'); INDX.moreHint(dd, x[2], x[1], x[0], 'more-slc-extra-' + x[0].replace(/[^A-Za-z0-9]/g, '')); dl.append(el('dt', 'mono', x[0]), dd); });
    toolTable(m);
    var mats = m.presets ? Object.keys(m.presets) : D.fallbackMaterials;
    $('slc-materials').textContent = 'Material names INDX knows' + (m.presets ? ' on this printer' : '') + ': ' + mats.join(', ') + '. Use the same name as the slicer\'s filament type.';
    macroList(m);
  }

  // ---- copy, with a fallback for pages served over plain http ----
  // The interface is usually served over plain http, where navigator.clipboard
  // does not exist: copy through a hidden textarea first (synchronous, so it
  // runs inside the click), the clipboard API only when that fails.
  function copyText(text) {
    var ta = document.createElement('textarea'), ok = false, back = document.activeElement;
    ta.value = text; ta.setAttribute('readonly', ''); ta.className = 'sr-only';
    document.body.appendChild(ta);
    ta.select();
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    document.body.removeChild(ta);
    if (back && back.focus) back.focus();
    if (ok) return Promise.resolve();
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
    return Promise.reject(new Error('copy failed'));
  }
  document.querySelectorAll('.slc-copy').forEach(function (b) {
    var msg = b.parentNode.querySelector('.slc-copied'), timer = null;
    b.addEventListener('click', function () {
      var pre = $(b.getAttribute('data-copy'));
      clearTimeout(timer);
      copyText(pre.textContent).then(function () {
        msg.textContent = 'Copied';
      }, function () {
        // could not copy: select it so the device's own copy works
        var r = document.createRange(); r.selectNodeContents(pre); var s = getSelection(); s.removeAllRanges(); s.addRange(r);
        msg.textContent = 'Selected: copy it with your device.';
      });
      timer = setTimeout(function () { msg.textContent = ''; }, 5000);
    });
  });

  INDX.onStatus(render);
  document.addEventListener('indx-tab', render);
  render();
})();
