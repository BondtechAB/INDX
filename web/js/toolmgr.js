/* INDX Suite interface: the Tool library on the Settings tab (Machine). One row per
 * dock with the tool in it, then the tools in the library (out of a dock).
 * It keeps no data of its own: everything comes from what the macros save.
 *   name        tN_name, and the key of the tool's record in indx_tools_db
 *               (INDX_SET_TOOL_NAME)
 *   nozzle      tN_nozzle and tN_cht (INDX_SET_NOZZLE); a stored tool keeps
 *               its size as nz in indx_tools_db
 *   note        note in the tool's indx_tools_db record (INDX_TOOL_NOTE), so
 *               it follows the tool into the library and back
 *   offsets     tN_offset_x/y/z, against the reference tool (ref_tool), and
 *               indx_cal redo_* / check_* (INDX_CAL_Z, INDX_CAL_XY)
 *   dock        tN_dock_x/y, else TOOL_POSITIONS tN_x / tN_dock_y in
 *               indx.cfg (INDX_CAL_DOCK)
 *   lock data   tN_lock_g, tN_pass_g, tN_confirm_g, tN_seat_g, tN_lock_clamp_g
 *               and tN_close_peak_g (INDX_CAL_LOCK, full install), the live
 *               copy of the tool's own lock data that the tool change macros
 *               read; the tool's record keeps the same values as cal, with
 *               each value's calibration date in cald (YYYYMMDD), written
 *               back by every measurement and brought into any dock the
 *               tool goes to
 *   stopper     tN_ooze_stopper (INDX_DOCK_STOPPER): an ooze stopper in the
 *               dock, which stays with the dock; tN_park_g is its park
 *               check's record (the tool in it, its recent good parks)
 *   use         from the tool's record: g (filament), tc (tool changes),
 *               pk (pickups, failed ones too), fs (failed seats), fz (locks
 *               that met frozen filament), s (print seconds on the head),
 *               insp (last nozzle inspection, INDX_TOOL_INSPECTED)
 * Every value of a tool in a dock that the Tools tab edits (Tool properties)
 * is edited here too, and the other way round: the field list, the checks and
 * the commands are shared (tooledit.js, INDXToolEdit) [EL-UI-032]. The name,
 * nozzle, note and ooze stopper sit in the row; the rest (kind, dock position,
 * offsets, spool, extra purge, refill adjustment, park retraction, material,
 * temperature, color, abrasive) is in the row's "More values" fold below it.
 * Changes wait for Save, like the filament presets. Adding and
 * removing docks are the setup guide's actions (one implementation): Add the
 * next dock is INDX_DOCK_ADD (you slide the head onto it and it is added when
 * its measurement is saved), Remove the last dock is INDX_TOOL_REMOVE: only
 * the last dock is removed; its tool goes to the library and the dock to
 * the archive (indx_archive). Archived tools and docks keep everything until
 * they are recalled (INDX_ARCHIVE_RECALL) or deleted after a dialog
 * (INDX_ARCHIVE_DELETE).
 */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var INDX = window.INDX;
  if (!$('set-tools')) return;

  var TE = window.INDXToolEdit;

  function num(x) { return x == null || x === '' || isNaN(+x) ? null : +x; }
  function sgn(x) { return (x < 0 ? '−' : '+') + Math.abs(x).toFixed(3); }
  function kg(g) { return g >= 1000 ? (g / 1000).toFixed(2) + ' kg' : Math.round(g) + ' g'; }
  // a date kept as YYYYMMDD
  function day(d) { d = String(parseInt(d, 10) || ''); return d.length === 8 ? d.slice(0, 4) + '-' + d.slice(4, 6) + '-' + d.slice(6) : null; }
  var LOCK = [['seat_g', 'seat'], ['lock_clamp_g', 'clamp'], ['lock_g', 'target'], ['pass_g', 'pass'], ['confirm_g', 'confirm'], ['close_peak_g', 'close peak']];
  function lockName(k) { return LOCK.filter(function (l) { return l[0] === k; })[0][1]; }
  function toolCount() { return parseInt(INDX.macro('TOOL_POSITIONS').tool_count, 10) || 0; }
  function active() { var a = parseInt(INDX.sv().active_tool, 10); return isNaN(a) ? -1 : a; }
  function db() { var d = INDX.sv().indx_tools_db; return d && typeof d === 'object' ? d : {}; }
  function archive() { var a = INDX.sv().indx_archive; a = a && typeof a === 'object' ? a : {}; return { tools: a.tools || {}, docks: a.docks || {} }; }
  // the nozzle types: E3D ObXidian and Diamondback are shown, not offered yet
  var TYPES = [['standard', 'Standard'], ['cht', 'CHT (high flow)'], ['obxidian', 'E3D ObXidian (coming later)', 1], ['diamondback', 'Diamondback (coming later)', 1]];
  function dockOf(i) { return TE.dock(i, TE.ctx()); }

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function td(tr, child, cls) { var c = el('td', cls); if (child != null) c.append(child); tr.appendChild(c); return c; }
  function input(val, w, label, attrs) {
    var i = document.createElement('input');
    i.type = 'text'; i.value = val == null ? '' : val; i.style.width = w; i.spellcheck = false; i.autocomplete = 'off';
    i.setAttribute('aria-label', label);
    Object.keys(attrs || {}).forEach(function (k) { i.setAttribute(k, attrs[k]); });
    return i;
  }

  var sig = '', rows = [];
  function dirty() { return rows.some(function (r) { return r.dirty; }); }
  INDX.unsaved.register('Tool library', $('tm-save'), dirty);
  function syncSave() {
    var k = rows.filter(function (r) { return r.dirty; }).length;
    $('tm-save').disabled = !k;
    // a change a print locks is left out of the save: the line says so [EL-SET-061]
    var held = k ? TE.heldNote(plan().skipped) : '';
    if (!$('tm-msg').dataset.err) { var t = k ? k + ' tool' + (k === 1 ? '' : 's') + ' changed, not saved yet.' + (held ? ' ' + held : '') : ''; if ($('tm-msg').textContent !== t) $('tm-msg').textContent = t; }
  }
  function say(t, err) { $('tm-msg').textContent = t; if (err) $('tm-msg').dataset.err = '1'; else delete $('tm-msg').dataset.err; }

  // The widgets of the shared field list (INDXToolEdit.FIELDS): one for every
  // field, each returns the element and registers how to read what is typed
  // (r.w) and the element itself (r.el). Placed in the row or in its fold by
  // dockRow. A field without a widget here stops the interface at load.
  var FW = {}, INLINE = { name: 1, nozzle: 1, cht: 1, note: 1, stopper: 1 };
  function reg(r, key, e, get) { r.el[key] = e; r.w[key] = get; return e; }
  function textField(r, key, i, cu, w, label, attrs) {
    var e = input(TE.text(key, cu[key]), w, label, attrs);
    return reg(r, key, e, function () { return e.value; });
  }
  function boolField(r, key, i, cu, id, label) {
    var e = document.createElement('input');
    e.type = 'checkbox'; e.id = id; e.checked = !!cu[key];
    e.setAttribute('aria-label', label);
    return reg(r, key, e, function () { return e.checked; });
  }
  FW.name = function (r, i, cu) { return textField(r, 'name', i, cu, '9rem', 'Name of T' + i, { maxlength: '20', placeholder: 'Name' }); };
  FW.note = function (r, i, cu, cx, who) {
    var e = textField(r, 'note', i, cu, '12rem', 'Note for ' + who, { maxlength: '60', placeholder: 'Note' });
    // no record yet: _INDX_TOOLS_NAME_ALL makes one
    if (!cu.name || !(cu.name in db())) { e.disabled = true; delete r.w.note; }
    return e;
  };
  FW.stopper = function (r, i, cu) {
    // an ooze stopper in the dock (INDX_DOCK_STOPPER, waits for Save): no
    // park cooling for it, and its park check learns the dock's own normal
    var e = boolField(r, 'stopper', i, cu, 'tm-stop-' + i, 'Ooze stopper in the dock of T' + i), sl = el('label', 'tm-stop');
    sl.htmlFor = e.id;
    sl.append(e, ' ooze stopper');
    return sl;
  };
  // data-plock: greyed out while a print runs (app.js, js/printlock.js)
  FW.dockx = function (r, i, cu) { var e = textField(r, 'dockx', i, cu, '5.5rem', 'Dock X of T' + i + ', mm', { inputmode: 'decimal', placeholder: 'mm' }); e.setAttribute('data-plock', 'dock'); return e; };
  FW.docky = function (r, i, cu) { var e = textField(r, 'docky', i, cu, '5.5rem', 'Dock Y of T' + i + ', mm', { inputmode: 'decimal', placeholder: 'mm' }); e.setAttribute('data-plock', 'dock'); return e; };
  FW.heated = function (r, i, cu) {
    var e = document.createElement('select');
    e.setAttribute('aria-label', 'Kind of T' + i);
    [['1', 'Nozzle tool (heated)'], ['0', 'Tool without heating (pen, cutter)']].forEach(function (o) { var op = el('option', null, o[1]); op.value = o[0]; e.appendChild(op); });
    e.value = cu.heated ? '1' : '0';
    e.setAttribute('data-plock', 'heated');
    return reg(r, 'heated', e, function () { return e.value === '1'; });
  };
  FW.nozzle = function (r, i, cu, cx, who) { return textField(r, 'nozzle', i, cu, '5rem', 'Nozzle size of ' + who + ', mm', { list: 'tm-nozzles', inputmode: 'decimal', placeholder: 'mm' }); };
  FW.cht = function (r, i, cu, cx, who) {
    var e = document.createElement('select');
    e.setAttribute('aria-label', 'Nozzle type of ' + who);
    TYPES.forEach(function (o) { var op = el('option', null, o[1]); op.value = o[0]; op.disabled = !!o[2]; e.appendChild(op); });
    e.value = cu.cht ? 'cht' : 'standard';
    e.disabled = !(cu.nozzle >= 0.4);
    return reg(r, 'cht', e, function () { return e.value === 'cht'; });
  };
  FW.spool = function (r, i, cu, cx) { return TE.editable('spool', i, cx) ? textField(r, 'spool', i, cu, '5rem', 'Spool ID of T' + i, { inputmode: 'numeric', placeholder: 'none' }) : null; };
  FW.purgex = function (r, i, cu) { return textField(r, 'purgex', i, cu, '5rem', 'Extra purge of T' + i + ', mm', { inputmode: 'decimal' }); };
  FW.refadj = function (r, i, cu) { return textField(r, 'refadj', i, cu, '5rem', 'Refill adjustment of T' + i + ', mm', { inputmode: 'decimal' }); };
  FW.parkret = function (r, i, cu, cx) {
    var gl = +cx.infill.park_retract_mm;
    return textField(r, 'parkret', i, cu, '5rem', 'Retraction when parked of T' + i + ', mm', { inputmode: 'decimal', placeholder: isNaN(gl) ? 'Settings' : String(gl) });
  };
  FW.mat = function (r, i, cu, cx) {
    var e = document.createElement('select');
    e.setAttribute('aria-label', 'Material of T' + i);
    var keys = Object.keys(cx.presets);
    if (cu.mat !== 'NONE' && keys.indexOf(cu.mat) < 0) keys.push(cu.mat);
    [['NONE', 'empty']].concat(keys.map(function (k) { return [k, k]; })).forEach(function (o) {
      var op = el('option', null, o[1]); op.value = o[0]; e.appendChild(op);
      // empty on a tool that has a material: locked while a print runs
      if (o[0] === 'NONE') { op.setAttribute('data-plock', 'empty'); op.setAttribute('data-ptool', String(i)); }
    });
    e.value = cu.mat;
    // a preset brings its temperature, as on the Tools tab
    e.addEventListener('change', function () { if (cx.presets[e.value] && r.el.temp) r.el.temp.value = cx.presets[e.value].temp; });
    return reg(r, 'mat', e, function () { return e.value; });
  };
  FW.temp = function (r, i, cu) { return textField(r, 'temp', i, cu, '5rem', 'Temperature of T' + i + ', °C', { inputmode: 'numeric', placeholder: '°C' }); };
  FW.color = function (r, i, cu) {
    var e = document.createElement('input'), touched = false;
    e.type = 'color'; e.value = '#' + (cu.color || 'd71920');
    e.setAttribute('aria-label', 'Color of T' + i);
    e.addEventListener('input', function () { touched = true; });
    // a color nobody picked stays what is saved (none, or the one saved)
    return reg(r, 'color', e, function () { return touched ? e.value : (cu.color || ''); });
  };
  FW.abrasive = function (r, i, cu) { return boolField(r, 'abrasive', i, cu, 'tm-ab-' + i, 'Abrasive filament in T' + i); };
  // the offsets: the reference tool has none of its own
  function offsetWidget(k, r, i, cu, cx) {
    if (i === cx.ref) return null;
    return textField(r, k, i, cu, '5.5rem', TE.FIELDS.filter(function (f) { return f.key === k; })[0].label + ' of T' + i + ', mm', { inputmode: 'decimal', placeholder: 'mm' });
  }
  FW.offx = function (r, i, cu, cx) { return offsetWidget('offx', r, i, cu, cx); };
  FW.offy = function (r, i, cu, cx) { return offsetWidget('offy', r, i, cu, cx); };
  FW.offz = function (r, i, cu, cx) { return offsetWidget('offz', r, i, cu, cx); };
  TE.covers('The Tool library', Object.keys(FW));

  // what is typed in a dock row: only the fields that apply to the tool's
  // kind now (a tool without heating has no nozzle or filament)
  function raws(r, cx) {
    var heated = r.w.heated(), o = {};
    TE.KEYS.forEach(function (k) { if (r.w[k] && TE.editable(k, r.i, cx, heated)) o[k] = r.w[k](); });
    return o;
  }
  // the kind decides what shows: nozzle and filament only for a heated tool
  function applyKind(r) {
    var heated = r.w.heated();
    r.hot.forEach(function (e) { e.hidden = !heated; });
    r.noHeatNote.hidden = heated;
  }
  var openVals = {};
  // a field of the fold: label, widget, unit, hint
  function pfield(grid, key, e, r) {
    var f = TE.FIELDS.filter(function (x) { return x.key === key; })[0], w = el('div', 'tm-f'), hint = TE.hint(key, r.cx);
    var l = el('label', null, f.label);
    var inp = e.tagName === 'LABEL' ? e.querySelector('input') : e;
    if (!inp.id) inp.id = 'tm-' + key + '-' + r.i;
    l.htmlFor = inp.id;
    w.append(l, e);
    // the unit stays beside its field, the explanation gets its own line [EL-UI-034]
    if (f.unit) w.appendChild(el('span', 'hint tm-unit', f.unit));
    if (hint) w.appendChild(el('span', 'hint tm-help', hint));
    grid.appendChild(w);
    return w;
  }

  // one dock row: T<n>, the tool in it, what is measured, and its buttons;
  // under it the fold with the other values of the tool
  function dockRow(tb, i) {
    var cx = TE.ctx(), v = cx.v, cal = v.indx_cal || {}, ref = cx.ref, cu = TE.cur(i, cx);
    var name = cu.name, rec = db()[name] || {};
    var tr = document.createElement('tr');
    if (i === active()) tr.className = 'on-head';
    var idc = td(tr, 'T' + i, 'tm-id');
    if (i === ref) idc.appendChild(el('span', 'ref-tag', 'Reference'));
    if (i === active()) idc.appendChild(el('span', 'hint', 'on the head'));
    var who = 'T' + i + (name ? ' ' + name : '');
    var r = { kind: 'dock', i: i, name: name, dirty: false, tr: tr, cx: cx, w: {}, el: {}, hot: [], ed: {} };
    var ws = {};
    TE.KEYS.forEach(function (k) { ws[k] = FW[k](r, i, cu, cx, who); });
    td(tr, ws.name);
    // nozzle size and type: a nozzle tool only
    var nzc = td(tr, ws.nozzle);
    td(tr, ws.cht);
    r.noHeatNote = el('span', 'hint', 'Tool without heating');
    nzc.appendChild(r.noHeatNote);
    r.hot.push(ws.nozzle, ws.cht);
    td(tr, ws.note);

    // offsets, against the reference
    var oc = td(tr, null, 'mono');
    if (i === ref) oc.append('reference');
    else {
      var ox = v['t' + i + '_offset_x'], oz = v['t' + i + '_offset_z'];
      if (ox == null && oz == null) oc.append('not measured');
      else {
        oc.append(ox == null ? 'XY –' : 'X ' + sgn(+ox) + ' Y ' + sgn(+v['t' + i + '_offset_y'] || 0));
        oc.appendChild(document.createElement('br'));
        oc.append(oz == null ? 'Z –' : 'Z ' + sgn(+oz));
      }
      var flags = [];
      if ((cal.redo_z || []).indexOf(i) >= 0 || v['t' + i + '_offset_z'] == null) flags.push('Z to measure');
      if ((cal.redo_xy || []).indexOf(i) >= 0 || v['t' + i + '_offset_x'] == null) flags.push('XY to measure');
      if (!flags.length && ((cal.check_z || []).indexOf(i) >= 0 || (cal.check_xy || []).indexOf(i) >= 0)) oc.appendChild(el('span', 'hint', 'a quick check is recommended'));
      if (flags.length) oc.appendChild(el('span', 'tm-flag', flags.join(', ')));
    }
    // dock position
    var dk = dockOf(i), dc = td(tr, null, 'mono');
    dc.append(dk.x == null ? 'not set' : 'X ' + dk.x.toFixed(2) + ' Y ' + dk.y.toFixed(2));
    dc.appendChild(el('span', 'hint', dk.src));
    dc.appendChild(ws.stopper);
    if (cu.stopper) dc.appendChild(el('span', 'hint', stopperState(v, i)));
    // lock data (full install: INDX_CAL_LOCK): the live copy the tool
    // change macros read, the dates from the tool's record
    var vals = {};
    LOCK.forEach(function (l) { vals[l[0]] = v['t' + i + '_' + l[0]]; });
    lockCell(tr, vals, rec.cald);
    useCell(tr, rec, +((INDX.macro('_INDX_FIL_USE').picks || {})[String(i)]) || 0);
    // per dock: measure its position (moves: asks first)
    var ac = td(tr, null);
    var md = el('button', null, 'Measure dock');
    md.type = 'button'; md.setAttribute('aria-label', 'Measure the dock of T' + i);
    md.dataset.confirmTitle = 'Measure the dock of T' + i + '?';
    md.dataset.confirmText = 'The head is emptied first (a tool on it is parked) and the latch opens. Then the motors go off: you slide the empty head by hand over T' + i + ' in its dock, and X and Y home from there. The new position waits for Save in the step.';
    md.dataset.confirmOk = 'Measure';
    INDX.confirmClick(md, function () { INDX.run('INDX_CAL_DOCK TOOL=' + i); });
    ac.appendChild(md);

    // the fold: every other field of the list
    var vr = document.createElement('tr'), vc = td(vr, null), det = el('details', 'tm-more'), grid = el('div', 'tm-grid');
    vr.className = 'tm-values';
    vc.colSpan = 10;
    det.open = !!openVals[i];
    det.addEventListener('toggle', function () { openVals[i] = det.open; });
    det.appendChild(el('summary', null, 'More values of ' + who + ': kind, dock position, offsets, filament, extra purge'));
    det.appendChild(grid);
    vc.appendChild(det);
    r.vr = vr;
    TE.FIELDS.forEach(function (f) {
      if (INLINE[f.key] || !ws[f.key]) return;
      var w = pfield(grid, f.key, ws[f.key], r);
      if (f.key === 'heated' || f.key === 'dockx' || f.key === 'docky' || f.key.slice(0, 3) === 'off') return;
      r.hot.push(w);
    });
    // the offsets: typed in, they are marked Manual; the reference has none
    var offs = el('div', 'tm-f tm-offs');
    if (i === ref) offs.appendChild(el('span', 'hint', 'Offsets: ' + TE.REF_NOTE + '.'));
    else {
      [['xy', 'XY offset'], ['z', 'Z offset']].forEach(function (p) {
        var s = TE.offsetSource(i, cx, p[0]);
        offs.appendChild(el('span', 'src-flag src-' + s, p[1] + ': ' + (s === 'manual' ? 'Manual' : s === 'hand' ? 'Marked by hand' : s === 'cal' ? 'Calibrated' : 'not set')));
      });
      offs.appendChild(el('span', 'hint', TE.OFFSET_NOTE));
    }
    grid.appendChild(offs);
    var dhint = el('div', 'tm-f');
    dhint.appendChild(el('span', 'hint', 'Dock position: measure it with the tool slid into the dock by hand (Measure dock), or type it in; a typed-in dock asks for a new tool change test.'));
    grid.appendChild(dhint);
    applyKind(r);

    rows.push(r);
    Object.keys(r.el).forEach(function (k) {
      var c = r.el[k];
      c.addEventListener('input', function () { if (k === 'heated') applyKind(r); mark(r); });
      c.addEventListener('change', function () { if (k === 'heated') applyKind(r); mark(r); });
    });
    tb.appendChild(tr);
    tb.appendChild(vr);
  }

  // an ooze stopper dock's park check: learning (its good parks so far) or
  // its own normal (the median of the recorded parks); the record belongs
  // to the tool in the dock (tN_park_g, _INDX_PARK_CHECK)
  function stopperState(v, i) {
    var rec = v['t' + i + '_park_g'], name = v['t' + i + '_name'] || '';
    var g = rec && typeof rec === 'object' && rec.n === name && Array.isArray(rec.g) ? rec.g.map(Number).filter(function (x) { return !isNaN(x); }) : [];
    if (g.length < 10) return 'no park cooling; park check: ' + g.length + ' of 10 good parks recorded, the usual limit until then';
    var s = g.slice().sort(function (a, b) { return a - b; }), m = s.length % 2 ? s[(s.length - 1) / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2;
    return 'no park cooling; park check: own normal, median ' + Math.round(m) + ' g of ' + g.length + ' parks';
  }

  // a tool out of a dock (library or archive): what its record keeps
  function storedCells(tr, rec) {
    td(tr, rec.nz ? String(+rec.nz) : '–', 'mono');
    td(tr, rec.nz ? (+rec.cht ? 'CHT' : 'Standard') : '–');
  }
  function storedMeasured(tr, rec) {
    var off = rec.off || [0, 0, 0], oc = td(tr, null, 'mono');
    if (!rec.mxy && !rec.mz) oc.append('not measured');
    else {
      oc.append(rec.mxy ? 'X ' + sgn(+off[0] || 0) + ' Y ' + sgn(+off[1] || 0) : 'XY –');
      oc.appendChild(document.createElement('br'));
      oc.append(rec.mz ? 'Z ' + sgn(+off[2] || 0) : 'Z –');
    }
    if (rec.ref) oc.appendChild(el('span', 'hint', 'against ' + rec.ref));
    td(tr, el('span', 'hint', 'out of a dock'));
    // its lock data goes with it into any dock
    lockCell(tr, rec.cal || {}, rec.cald);
    useCell(tr, rec, 0);
  }
  // the lock data cell: the target, then the other values and when they
  // were calibrated (vals: key to grams, dates: key to YYYYMMDD)
  function lockCell(tr, vals, dates) {
    var lc = td(tr, null, 'mono'), g = function (k) { return num(vals[k]); };
    lc.append(g('lock_g') == null ? 'not measured' : 'target ' + Math.round(g('lock_g')) + ' g');
    [['seat_g', 'lock_clamp_g'], ['pass_g', 'confirm_g'], ['close_peak_g']].forEach(function (p) {
      var t = p.filter(function (k) { return g(k) != null; }).map(function (k) { return lockName(k) + ' ' + Math.round(g(k)) + ' g'; });
      if (t.length) lc.appendChild(el('span', 'hint', t.join(', ')));
    });
    var have = LOCK.filter(function (l) { return g(l[0]) != null; });
    if (!have.length) return lc;
    var ds = have.map(function (l) { return day((dates || {})[l[0]]); });
    var known = ds.filter(function (d) { return d; });
    if (!known.length) lc.appendChild(el('span', 'hint', 'calibration date not recorded'));
    else if (known.length === ds.length && known.every(function (d) { return d === known[0]; })) lc.appendChild(el('span', 'hint', 'calibrated ' + known[0]));
    else lc.appendChild(el('span', 'hint', have.map(function (l, j) { return l[1] + ' ' + (ds[j] || 'date not recorded'); }).join(', ')));
    return lc;
  }
  // the use cell: filament, tool changes and pickups, failures, hours, the
  // last inspection (live: pickups of a dock not saved yet)
  function useCell(tr, rec, live) {
    var uc = td(tr, null), n = function (k) { return +rec[k] || 0; };
    var tc = n('tc') + (live || 0), pk = n('pk') + (live || 0);
    uc.append('used ' + kg(n('g')));
    uc.appendChild(el('span', 'hint', tc + ' tool change' + (tc === 1 ? '' : 's') + ', ' + pk + ' pickup' + (pk === 1 ? '' : 's')));
    uc.appendChild(el('span', n('fs') || n('fz') ? 'tm-flag' : 'hint', n('fs') + ' failed seat' + (n('fs') === 1 ? '' : 's') + ', ' + n('fz') + ' frozen lock' + (n('fz') === 1 ? '' : 's')));
    uc.appendChild(el('span', 'hint', (n('s') / 3600).toFixed(1) + ' h printing'));
    uc.appendChild(el('span', 'hint', day(rec.insp) ? 'nozzle inspected ' + day(rec.insp) : 'nozzle not inspected yet'));
    return uc;
  }
  function button(label, aria) { var b = el('button', null, label); b.type = 'button'; b.setAttribute('aria-label', aria); return b; }
  function after() { sig = ''; render(); }

  // a tool in the library: its note, and Archive (nothing is deleted)
  function libRow(tb, name) {
    var rec = db()[name] || {}, tr = document.createElement('tr');
    td(tr, el('span', 'hint', 'library'), 'tm-id');
    td(tr, name);
    storedCells(tr, rec);
    var r = { kind: 'lib', name: name, dirty: false, tr: tr, note0: rec.note || '' };
    r.t = input(r.note0, '12rem', 'Note for ' + name, { maxlength: '60', placeholder: 'Note' });
    td(tr, r.t);
    storedMeasured(tr, rec);
    var ac = td(tr, null);
    var ab = button('Archive', 'Archive ' + name);
    INDX.confirmClick(ab, function () { INDX.run('INDX_TOOL_ARCHIVE NAME="' + name + '"').then(after); });
    ac.appendChild(ab);
    rows.push(r);
    r.t.addEventListener('input', function () { mark(r); });
    tb.appendChild(tr);
  }

  // an archived tool: Recall (back to the library) or Delete for good
  function arcToolRow(tb, name, rec) {
    var tr = document.createElement('tr');
    td(tr, el('span', 'hint', 'archive'), 'tm-id');
    td(tr, name);
    storedCells(tr, rec);
    td(tr, rec.note || '');
    storedMeasured(tr, rec);
    var ac = td(tr, null);
    var rb = button('Recall', 'Recall ' + name + ' to the library');
    INDX.confirmClick(rb, function () { INDX.run('INDX_ARCHIVE_RECALL NAME="' + name + '"').then(after); });
    var db2 = button('Delete', 'Delete ' + name + ' for good');
    INDX.confirmClick(db2, function () { INDX.run('INDX_ARCHIVE_DELETE NAME="' + name + '" CONFIRM=1').then(after); }, { dialog: {
      title: 'Delete ' + name + ' for good?', ok: 'Delete for good',
      text: name + ' and everything kept with it are deleted: its filament totals, offsets, lock data, nozzle and note. This cannot be undone. Recall puts it back in the library instead.' } });
    ac.append(rb, db2);
    tb.appendChild(tr);
  }

  // a removed dock: Recall adds it again as the next dock at its old position
  // (INDX_TOOL_ADD and its checks), with a library tool or a new one
  function arcDockRow(tb, id, d) {
    var tr = document.createElement('tr'), n = toolCount(), had = d.t != null ? 'T' + d.t : 'a dock';
    td(tr, el('span', 'hint', 'archived dock, was ' + had), 'tm-id');
    var lib = Object.keys(db()).filter(function (k) { return +db()[k].slot < 0; }).sort();
    var sel = document.createElement('select');
    sel.setAttribute('aria-label', 'Tool to put in the recalled dock');
    [['', 'with a new tool']].concat(lib.map(function (k) { return [k, 'with ' + k]; })).forEach(function (o) { var op = el('option', null, o[1]); op.value = o[0]; sel.appendChild(op); });
    td(tr, sel);
    var info = td(tr, null);
    info.colSpan = 4;
    info.appendChild(el('span', 'hint', d.tool ? d.tool + ' was in it when it was removed. ' : ''));
    var hasPos = d.x != null && d.y != null;
    var dc = td(tr, null, 'mono');
    dc.append(hasPos ? 'X ' + (+d.x).toFixed(2) + ' Y ' + (+d.y).toFixed(2) : 'not set');
    if (d.src) dc.appendChild(el('span', 'hint', d.src === 'manual' ? 'typed in' : 'measured'));
    td(tr, null);
    td(tr, null);
    var ac = td(tr, null);
    var rb = button('Recall as T' + n, 'Recall the archived dock as T' + n);
    INDX.confirmClick(rb, function () { INDX.run('INDX_ARCHIVE_RECALL DOCK=' + id + (sel.value ? ' WITH="' + sel.value + '"' : '')).then(after); }, { dialog: function () {
      return { title: 'Add the dock back as T' + n + '?', ok: 'Add T' + n,
        text: (hasPos ? 'The dock count goes up to ' + (n + 1) + '. The dock comes back at X ' + (+d.x).toFixed(2) + ', Y ' + (+d.y).toFixed(2) + ', checked against the other docks; its first pickup and park run slowly.' : 'It has no position: you slide the head onto it, as for any new dock (INDX_DOCK_ADD), and it is added when its measurement is saved.') +
          ' ' + (sel.value ? sel.value + ' goes in it with its offsets and lock data.' : 'A new tool goes in it: its offsets need measuring.') + ' Then run the tool change test, and add T' + n + ' to your slicer profile.' };
    } });
    // its number's old saved position is still there while no dock has that number
    var v = INDX.sv(), dormant = d.t != null && +d.t >= n && (v['t' + d.t + '_dock_x'] != null || v['t' + d.t + '_dock_y'] != null);
    var clr = null;
    if (dormant) {
      clr = document.createElement('input');
      clr.type = 'checkbox'; clr.id = 'tm-clear-' + id;
      var cl = el('label', 'hint');
      cl.htmlFor = clr.id;
      cl.append(clr, ' also clear the old saved position of T' + d.t);
      info.appendChild(cl);
    }
    var db2 = button('Delete', 'Delete the archived dock for good');
    INDX.confirmClick(db2, function () { INDX.run('INDX_ARCHIVE_DELETE DOCK=' + id + ' CONFIRM=1' + (dormant ? ' CLEAR=' + (clr.checked ? 1 : 0) : '')).then(after); }, { dialog: function () {
      return { title: 'Delete the archived dock (was ' + had + ') for good?', ok: 'Delete for good',
        text: 'Its archive entry is deleted. This cannot be undone. ' + (!dormant ? '' : clr.checked
          ? 'The old saved position of T' + d.t + ' is cleared too: a later dock T' + d.t + ' starts fresh and is measured.'
          : 'T' + d.t + ' keeps its old saved position: a later dock T' + d.t + ' is asked whether to use it.') };
    } });
    ac.append(rb, db2);
    tb.appendChild(tr);
  }

  // A row's changes and what is wrong with them, from the shared checks. The
  // fields are read as typed; what is the saved value is not a change.
  function mark(r) {
    var bad = [];
    if (r.kind === 'dock') {
      var cx = TE.ctx(), o = raws(r, cx), ed = {};
      // CHT nozzles exist from 0.4 mm up (INDX_SET_NOZZLE)
      var d = parseFloat(String(o.nozzle == null ? r.el.nozzle.value : o.nozzle).trim());
      r.el.cht.disabled = !(d >= 0.4);
      if (r.el.cht.disabled) r.el.cht.value = 'standard';
      o = raws(r, cx);
      Object.keys(r.el).forEach(function (k) { if (r.el[k].setAttribute) r.el[k].setAttribute('aria-invalid', 'false'); });
      Object.keys(o).forEach(function (k) {
        var e = TE.entry(r.i, k, o[k], cx);
        if (e.error) r.el[k].setAttribute('aria-invalid', 'true');
        if (!e.same) ed[k] = o[k];
      });
      r.ed = ed;
      var one = {}; one[r.i] = ed;
      bad = TE.plan(one, cx).errors.map(function (e) { return e.msg; });
    } else {
      var msg = TE.libNoteError(r.t.value);
      r.t.setAttribute('aria-invalid', msg ? 'true' : 'false');
      if (msg) bad.push(r.name + ': ' + msg + '.');
      r.ed = r.t.value.trim() !== r.note0 ? { note: r.t.value.trim() } : {};
    }
    r.bad = bad;
    r.dirty = Object.keys(r.ed).length > 0 || bad.length > 0;
    r.tr.classList.toggle('changed', r.dirty);
    if (r.vr) r.vr.classList.toggle('changed', r.dirty);
    if (bad.length) say(bad.join(' '), true);
    else if (!rows.some(function (x) { return x.bad && x.bad.length; })) say('');
    syncSave();
  }

  // The commands of all changed rows in one plan (the shared one: the kind of
  // every tool goes in one setting, the note before the name), and the notes
  // of tools in the library
  function plan() {
    var ch = rows.filter(function (r) { return r.dirty; }), edits = {}, lib = [];
    ch.forEach(function (r) {
      if (r.kind === 'dock') edits[r.i] = r.ed;
      else if (r.ed.note != null) lib.push(TE.libNoteCommand(r.name, r.ed.note));
    });
    var p = TE.plan(edits, TE.ctx());
    return { skipped: p.skipped, cmds: p.cmds.concat(lib), errors: p.errors.map(function (e) { return e.msg; }).concat(ch.reduce(function (a, r) { return a.concat(r.kind === 'dock' ? [] : r.bad || []); }, [])), ch: ch };
  }

  $('tm-save').addEventListener('click', function () {
    var p = plan();
    // refused whole: nothing is sent when any row is wrong
    if (p.errors.length) { say('Not saved: ' + p.errors.join(' '), true); return; }
    // what a print locks stays typed and marked as not saved; the rest is saved
    var held = p.skipped.map(function (x) { var r = rows.filter(function (q) { return q.kind === 'dock' && q.i === x.tool; })[0]; return { i: x.tool, key: x.key, raw: r && r.ed[x.key] }; });
    if (!p.cmds.length) {
      if (held.length) { syncSave(); return; }
      p.ch.forEach(function (r) { r.dirty = false; r.tr.classList.remove('changed'); if (r.vr) r.vr.classList.remove('changed'); }); syncSave(); return;
    }
    say('');
    INDX.run(p.cmds.join('\n')).then(function () {
      rows.forEach(function (r) { r.dirty = false; }); sig = ''; render();
      held.forEach(function (x) {
        var r = rows.filter(function (q) { return q.kind === 'dock' && q.i === x.i; })[0], e = r && r.el[x.key];
        if (!e || x.raw == null) return;
        e.value = x.key === 'heated' ? (x.raw ? '1' : '0') : x.raw;
        if (x.key === 'heated') applyKind(r);
        mark(r);
      });
      syncSave();
    });
  });

  // Docks: the setup guide's actions. Add the next dock measures it by the
  // slide and adds it when the measurement is saved (INDX_DOCK_ADD); remove
  // the last dock with the same checks as there (INDX_TOOL_REMOVE)
  INDX.confirmClick($('tm-add'), function () {
    INDX.run('INDX_DOCK_ADD').then(function () { sig = ''; render(); });
  }, { dialog: function () {
    var n = toolCount();
    return { title: 'Add the next dock, T' + n + '?', ok: 'Add T' + n + ': slide onto it',
      text: 'The head is emptied first (a tool on it is parked) and the latch opens. When the printer is homed the empty head goes slowly in front of where INDX expects T' + n + ', at the clearance line. Then the motors go off: you slide the head onto the tool in its dock, and X and Y home from there. T' + n + ' is added when its measurement is saved; a discarded one adds nothing. A new tool goes in it: swap in a library tool on the Tools tab.' };
  } });
  INDX.confirmClick($('tm-remove'), function () {
    INDX.run('INDX_TOOL_REMOVE').then(function () { sig = ''; render(); });
  }, { dialog: function () {
    var n = toolCount(), last = n - 1, name = INDX.sv()['t' + last + '_name'];
    return { title: 'Remove dock T' + last + '?', ok: 'Remove dock T' + last,
      text: 'The tool count goes down to ' + last + '. ' + (name ? name + ' goes to the tool library with its filament totals, nozzle, note, offsets and lock data, ready to go back in any dock. ' : '') +
        'The dock goes to the archive below with its position: recall it from there. Nothing measured is deleted. Remove T' + last + ' from your slicer profile.' };
  } });
  function docks() {
    var n = toolCount(), last = n - 1, ref = INDX.ref(), act = active();
    var printing = /^(printing|paused)$/.test((INDX.state.print_stats || {}).state || '');
    // what Remove does to the numbers stays; how a dock is added opens from More information [EL-UI-035]
    INDX.moreHint($('tm-docks'), n + ' dock' + (n === 1 ? '' : 's') + ', counted by the setup. Only the last dock can be removed, so the other tools keep their numbers.',
      n + ' dock' + (n === 1 ? '' : 's') + ', counted by the setup. Add the next dock: you slide the head onto it, as in the setup, and it is added when its measurement is saved (up to 64). Only the last dock can be removed, so the other tools keep their numbers.', 'Docks', 'more-tm-docks');
    var ab = $('tm-add');
    ab.disabled = n >= 64 || printing;
    if (!ab.classList.contains('confirming')) ab.textContent = n >= 64 ? '64 docks, the most' : 'Add the next dock: slide onto it (T' + n + ')';
    var why = n <= 1 ? 'The last tool stays.' : printing ? 'Not during a print.' : last === ref ? 'T' + last + ' is the reference tool: make another tool the reference first (Tools tab, Tool properties).' : last === act ? 'T' + last + ' is on the head: park it first.' : '';
    var rb = $('tm-remove');
    if (!rb.classList.contains('confirming')) rb.textContent = n > 1 ? 'Remove dock T' + last : 'Remove the last dock';
    rb.disabled = !!why;
    $('tm-remove-why').textContent = why;
  }

  function render() {
    var box = $('set-tools'), n = toolCount();
    if (!n) return;
    docks();
    syncSave();   // the held-back note follows a print starting or ending
    var v = INDX.sv(), keys = [];
    for (var i = 0; i < n; i++) ['name', 'nozzle', 'cht', 'offset_x', 'offset_y', 'offset_z', 'dock_x', 'dock_y', 'lock_g', 'pass_g', 'confirm_g', 'seat_g', 'lock_clamp_g', 'close_peak_g', 'seat_weak', 'ooze_stopper', 'park_g'].forEach(function (k) { keys.push(v['t' + i + '_' + k]); });
    var tp = INDX.macro('TOOL_POSITIONS');
    var s = JSON.stringify([n, TE.signature(TE.ctx()), keys, v.indx_tools_db, v.indx_archive, v.indx_cal, v.indx_src, v.ref_tool, v.active_tool, tp.no_heat_tools, tp.tools, INDX.macro('_INDX_FIL_USE').picks]);
    if (s === sig) return;
    // keep what is being typed
    if (dirty()) return;
    var ae = document.activeElement;
    if (box.contains(ae) && /^(INPUT|SELECT)$/.test(ae.tagName)) return;
    sig = s;
    var tb = box.querySelector('tbody');
    tb.textContent = '';
    rows = [];
    for (var j = 0; j < n; j++) dockRow(tb, j);
    var d = db(), lib = Object.keys(d).filter(function (k) { return +d[k].slot < 0; }).sort();
    if (lib.length) {
      var hr = document.createElement('tr'), th = el('th', null, 'Tool library: ' + lib.length + ' tool' + (lib.length === 1 ? '' : 's') + ' out of a dock. Put one back in a dock on the Tools tab; its offsets come with it.');
      th.scope = 'rowgroup'; th.colSpan = 10;
      hr.appendChild(th); tb.appendChild(hr);
      lib.forEach(function (k) { libRow(tb, k); });
    }
    var arc = archive(), at = Object.keys(arc.tools).sort(), ad = Object.keys(arc.docks).sort(function (a, b) { return +a - +b; });
    if (at.length || ad.length) {
      var ar = document.createElement('tr'), ath = el('th', null, 'Archive: ' + at.length + ' tool' + (at.length === 1 ? '' : 's') + ', ' + ad.length + ' dock' + (ad.length === 1 ? '' : 's') + '. Kept with everything they had until you recall them or delete them for good.');
      ath.scope = 'rowgroup'; ath.colSpan = 10;
      ar.appendChild(ath); tb.appendChild(ar);
      at.forEach(function (k) { arcToolRow(tb, k, arc.tools[k] || {}); });
      ad.forEach(function (k) { arcDockRow(tb, k, arc.docks[k] || {}); });
    }
    labels(box);
    syncSave();
  }

  // On a phone the table stacks into one card per tool (indx.css): each cell
  // carries its column name, shown above it there
  function labels(box) {
    var heads = Array.prototype.map.call(box.querySelectorAll('thead th'), function (h) { return h.textContent.trim(); });
    Array.prototype.forEach.call(box.querySelectorAll('tbody tr'), function (tr) {
      var col = 0;
      Array.prototype.forEach.call(tr.children, function (c) {
        if (c.tagName === 'TD' && c.colSpan === 1 && heads[col]) c.dataset.label = heads[col];
        col += c.colSpan || 1;
      });
    });
  }

  INDX.onStatus(render);
})();
