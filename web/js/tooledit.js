/* INDX Suite interface: what can be edited for one tool in a dock, in one place [EL-UI-032].
 * Two editors use it: the Tools tab (Tool properties, use.js) and Settings,
 * Machine, Tool library (toolmgr.js). Each keeps its own layout; the field
 * list, what each field accepts and the commands a change sends are here, so
 * the two cannot drift apart. A field added to FIELDS needs a widget in both
 * editors (each throws at load when one is missing; tooledit.test.js checks it).
 *
 * An editor holds its changes as `edits`: { tool number: { field: entry } },
 * where an entry is what the field holds as typed (a string, or a boolean for
 * a switch). cur() reads the saved value, entry() says whether a typed value
 * is a change or an error, plan() turns all the changes into the commands, in
 * one list, and refuses all of them when any one is bad (nothing is sent).
 *
 *   name       tN_name                              INDX_SET_TOOL_NAME
 *   note       indx_tools_db[name].note             INDX_TOOL_NOTE
 *   stopper    tN_ooze_stopper (the dock's)         INDX_DOCK_STOPPER
 *   dockx/y    tN_dock_x/y, else indx.cfg           INDX_SET_DOCK
 *   heated     TOOL_POSITIONS.no_heat_tools         INDX_SETTING (all tools in one)
 *   nozzle/cht tN_nozzle, tN_cht                    INDX_SET_NOZZLE
 *   spool      tN_spool                             INDX_SET_SPOOL
 *   purgex     tN_purge_extra_mm                    SAVE_VARIABLE
 *   refadj     tN_refill_adj_mm                     SAVE_VARIABLE
 *   parkret    tN_park_retract_mm (-1: Settings)    SAVE_VARIABLE
 *   mat/temp/color/abrasive  tN_material, tN_temp, tN_color, tN_abrasive
 *                                                   INDX_SET_MATERIAL
 *   offx/offy  tN_offset_x/y, not the reference     INDX_SET_XY_OFFSET
 *   offz       tN_offset_z, not the reference       INDX_SET_Z_OFFSET
 * Actions are not fields and stay where they are: swap the tool in a dock,
 * make a tool the reference, add or remove a dock, archive, recall, delete,
 * and measure the dock.
 */
(function () {
  'use strict';
  var INDX = window.INDX;

  // what the macros take (_INDX_TOOL_CHECK_NAME, INDX_TOOL_NOTE)
  var NAME_OK = /^[a-zA-Z0-9åäöÅÄÖéü \-_.,]{1,20}$/;
  var NOTE_OK = /^[a-zA-Z0-9åäöÅÄÖéüæøÆØ .,\-_()\/:+!?]{0,60}$/;
  // the ranges of the macros: INDX_SET_NOZZLE, INDX_SET_XY_OFFSET (INDX_SET_TOOL_OFFSET),
  // INDX_SET_Z_OFFSET, INDX_REFILL_TUNE (the three saved values)
  var RANGE = { nozzle: [0.1, 2], offx: [-3, 3], offy: [-3, 3], offz: [-2, 2], purgex: [0, 20], refadj: [-5, 5], parkret: [0, 15] };
  var HEATED = { nozzle: 1, cht: 1, spool: 1, purgex: 1, refadj: 1, parkret: 1, mat: 1, temp: 1, color: 1, abrasive: 1 };
  var OFFSET = { offx: 1, offy: 1, offz: 1 };

  function num(x) { return x == null || x === '' || isNaN(+x) ? null : +x; }
  function r2(x) { return +(+x).toFixed(2); }
  function kg(g) { return g >= 1000 ? (g / 1000).toFixed(2) + ' kg' : Math.round(g) + ' g'; }
  function mm(a, b) { return a + ' to ' + b + ' mm'; }

  // The fields, in the order the editors show them. hint: text or a function
  // of the context. type is how the value is typed: text, number, bool,
  // select (a list) or color.
  var FIELDS = [
    { key: 'name', label: 'Name', type: 'text' },
    { key: 'note', label: 'Note', type: 'text', hint: 'Up to 60 characters. It follows the tool into the library and back.' },
    { key: 'stopper', label: 'Ooze stopper', type: 'bool', hint: 'A silicone ooze stopper in the dock. It stays with the dock: no park cooling for it. Its park check uses the same limit as every other dock.' },
    { key: 'dockx', label: 'Dock X', type: 'number', unit: 'mm' },
    { key: 'docky', label: 'Dock Y', type: 'number', unit: 'mm' },
    { key: 'heated', label: 'Kind', type: 'select' },
    { key: 'nozzle', label: 'Nozzle size', type: 'number', unit: 'mm' },
    { key: 'cht', label: 'CHT nozzle', type: 'bool', hint: 'High flow, three channels. 0.4 mm and up.' },
    { key: 'spool', label: 'Spool ID', type: 'number', hint: function (c) { return 'The spool in ' + (c.tools.spool_sync === 'spoolman' ? 'Spoolman' : 'your spool tracker') + ' that feeds this tool.'; } },
    { key: 'purgex', label: 'Extra purge', type: 'number', unit: 'mm', hint: 'Added to this tool’s purge at every tool change, for a filament that needs more to start well. 0: none.' },
    { key: 'refadj', label: 'Refill adjustment', type: 'number', unit: 'mm', hint: 'Added to this tool’s refill after every purge station visit, on top of the refill loss in Settings. Default 0. Higher: a filament that starts starved; lower: one that starts with a blob. Tune a filament with the slicer’s deretract first.' },
    { key: 'parkret', label: 'Retraction when parked', type: 'number', unit: 'mm', hint: 'The total this tool is retracted by when a print parks it, its own instead of the one in Settings. More: less ooze in the dock; less: a smaller refill at its next pickup. Empty: the value in Settings.' },
    { key: 'mat', label: 'Material', type: 'select' },
    { key: 'temp', label: 'Temperature', type: 'number', unit: '°C' },
    { key: 'color', label: 'Color', type: 'color' },
    { key: 'abrasive', label: 'Abrasive filament', type: 'bool', hint: function (c) { return 'Carbon or glass fiber, glow in the dark, metal fill. Counted separately; the nozzle is due for a check after ' + kg(+c.tools.abrasive_limit || 1000) + '.'; } },
    { key: 'offx', label: 'X offset', type: 'number', unit: 'mm', hint: 'Where this tool’s nozzle sits against the reference tool’s. Usually within ±0.5 mm. A tool that prints too far toward +X needs a smaller X.' },
    { key: 'offy', label: 'Y offset', type: 'number', unit: 'mm' },
    { key: 'offz', label: 'Z offset', type: 'number', unit: 'mm', hint: 'This tool’s nozzle height against the reference tool: + means the nozzle sits higher. Usually within ±0.2 mm.' }
  ];
  var KEYS = FIELDS.map(function (f) { return f.key; });
  var BYKEY = {};
  FIELDS.forEach(function (f) { BYKEY[f.key] = f; });

  // The two offset notes (the Setup tab's wording, stepedit.js): a typed-in
  // offset replaces the measured one and is marked Manual
  var OFFSET_NOTE = 'A typed-in offset replaces the measured one and is marked Manual. Saving it takes the tool off the list to measure again: a quick check is still worth it.';
  var REF_NOTE = 'reference: every offset is measured against it';

  // the interface's state as the editors read it
  function ctx() {
    var I = window.INDX, th = (I.state || {}).toolhead || {};
    return {
      v: I.sv(), tp: I.macro('TOOL_POSITIONS'), ref: I.ref(),
      infill: I.macro('_TC_INFILL'), tools: I.macro('_INDX_TOOLS'),
      presets: I.macro('LOAD_FILAMENT').filament_presets || {},
      axmin: th.axis_minimum, axmax: th.axis_maximum,
      // what a print locks (printlock.js): a change to a locked field is not sent
      lock: I.lock ? I.lock() : null
    };
  }
  function toolCount(c) { return parseInt(c.tp.tool_count, 10) || 0; }
  function db(c) { var d = c.v.indx_tools_db; return d && typeof d === 'object' ? d : {}; }

  // A dock's position and where it came from: measured, typed in, indx.cfg
  // (TOOL_POSITIONS tN_x / tN_dock_y), or not set yet
  function dock(i, c) {
    var v = c.v, tp = c.tp, src = (v.indx_src || {})['dock_' + i];
    if (v['t' + i + '_dock_x'] != null && v['t' + i + '_dock_y'] != null) return { x: +v['t' + i + '_dock_x'], y: +v['t' + i + '_dock_y'], src: src === 'manual' ? 'typed in' : 'measured' };
    if (tp['t' + i + '_x'] != null && tp['t' + i + '_dock_y'] != null) return { x: +tp['t' + i + '_x'], y: +tp['t' + i + '_dock_y'], src: 'indx.cfg' };
    return { x: null, y: null, src: 'not set yet' };
  }

  // the saved values of tool i, typed
  function cur(i, c) {
    var v = c.v, nz = num(v['t' + i + '_nozzle']), name = v['t' + i + '_name'] || '', rec = db(c)[name] || {}, dk = dock(i, c);
    var dfRa = +c.infill.refill_adj_mm;
    if (isNaN(dfRa)) dfRa = 0;
    var svPr = v['t' + i + '_park_retract_mm'], mat = v['t' + i + '_material'], col = v['t' + i + '_color'] || '';
    return {
      name: name, note: rec.note || '', stopper: !!+v['t' + i + '_ooze_stopper'],
      dockx: dk.x == null ? null : r2(dk.x), docky: dk.y == null ? null : r2(dk.y),
      heated: (c.tp.no_heat_tools || []).indexOf(i) < 0,
      nozzle: nz, cht: !!+v['t' + i + '_cht'] && nz >= 0.4,
      spool: +v['t' + i + '_spool'] || 0,
      purgex: +v['t' + i + '_purge_extra_mm'] || 0,
      refadj: v['t' + i + '_refill_adj_mm'] != null ? +v['t' + i + '_refill_adj_mm'] : dfRa,
      parkret: typeof svPr === 'number' && svPr >= 0 ? svPr : -1,
      mat: mat ? mat : 'NONE', temp: +v['t' + i + '_temp'] || null,
      color: /^[0-9a-f]{6}$/i.test(col) ? col.toLowerCase() : null, abrasive: !!+v['t' + i + '_abrasive'],
      offx: num(v['t' + i + '_offset_x']), offy: num(v['t' + i + '_offset_y']), offz: num(v['t' + i + '_offset_z'])
    };
  }

  // a typed value as the field shows it
  function text(key, val) {
    if (val == null) return '';
    if (key === 'dockx' || key === 'docky') return val.toFixed(2);
    if (key === 'parkret') return val >= 0 ? String(val) : '';
    if (key === 'spool') return val ? String(val) : '';
    return String(val);
  }

  // What a typed entry means: { value } or { error }
  function parse(key, raw, c) {
    var s = typeof raw === 'string' ? raw.trim() : raw, n;
    switch (key) {
      case 'name': case 'note': return { value: String(s == null ? '' : s) };
      case 'stopper': case 'heated': case 'cht': case 'abrasive': return { value: !!raw };
      case 'mat': return { value: !s || String(s).toUpperCase() === 'NONE' ? 'NONE' : String(s) };
      case 'color':
        if (s === '' || s == null) return { value: null };
        s = String(s).replace(/^#/, '').toLowerCase();
        return /^[0-9a-f]{6}$/.test(s) ? { value: s } : { error: 'a color is 6 hex digits' };
      case 'spool':
        if (s === '' || s == null) return { value: 0 };
        return /^\d+$/.test(String(s)) ? { value: parseInt(s, 10) } : { error: 'a spool ID is a whole number, 0 for none' };
      case 'temp':
        if (s === '' || s == null) return { value: null };
        n = Number(s);
        return isFinite(n) && n > 0 && n === Math.round(n) ? { value: n } : { error: 'a temperature is a whole number of degrees' };
      case 'parkret':
        if (s === '' || s == null) return { value: -1 };
        break;
      case 'purgex': if (s === '' || s == null) return { value: 0 }; break;
      case 'refadj': if (s === '' || s == null) { var d = +c.infill.refill_adj_mm; return { value: isNaN(d) ? 0 : d }; } break;
      default: if (s === '' || s == null) return { value: null };
    }
    n = Number(s);
    return isFinite(n) ? { value: n } : { error: (BYKEY[key].label.toLowerCase()) + ' is a number' };
  }
  function same(key, a, b) {
    if (typeof a === 'number' || typeof b === 'number' || a == null || b == null) {
      if (a == null || b == null) return a == null && b == null;
      var tol = key === 'dockx' || key === 'docky' ? 0.005 : OFFSET[key] ? 0.0005 : 1e-6;
      if (key === 'dockx' || key === 'docky') return r2(a) === r2(b);
      return Math.abs(a - b) <= tol;
    }
    return a === b;
  }
  function axis(a, k) { return a == null ? null : Array.isArray(a) ? num(a[k]) : num(a[k === 0 ? 'x' : 'y']); }

  // What a changed value must meet, from the macros
  function verify(i, key, val, c) {
    var r = RANGE[key], n;
    if (key === 'name') {
      var cu = c.v['t' + i + '_name'] || '', d = db(c), arc = (c.v.indx_archive && c.v.indx_archive.tools) || {};
      if (!NAME_OK.test(val)) return 'a name is 1 to 20 letters, digits, spaces and - _ . ,';
      if (val !== cu && d[val]) return 'another tool has the name ' + val;
      if (val !== cu && arc[val]) return 'a tool in the archive has the name ' + val + ': recall it, or pick another name';
    } else if (key === 'note') {
      if (!NOTE_OK.test(val)) return 'a note is up to 60 characters: letters, digits, spaces and . , - _ ( ) / : + ! ? (no quotes)';
      var nm = c.v['t' + i + '_name'] || '';
      if (!nm || !(nm in db(c))) return 'it has no tool record yet, so no note can be kept';
    } else if (key === 'dockx' || key === 'docky') {
      if (val == null) return null;   // both are asked for by plan()
      var k = key === 'dockx' ? 0 : 1, lo = axis(c.axmin, k), hi = axis(c.axmax, k);
      if (lo != null && hi != null && (val < lo || val > hi)) return 'the dock ' + (k ? 'Y' : 'X') + ' ' + val + ' is outside the travel (' + mm(lo, hi) + ')';
    } else if (key === 'nozzle') {
      if (val == null || val < r[0] || val > r[1]) return 'a nozzle size is 0.1 to 2.0 mm';
    } else if (key === 'mat') {
      if (val !== 'NONE' && c.presets && Object.keys(c.presets).length && !(val in c.presets)) return val + ' is not a filament preset: add it in Settings first';
    } else if ((key === 'parkret' && val === -1) || !r) {
      return null;
    } else if (val != null && (val < r[0] || val > r[1])) {
      n = BYKEY[key].label.toLowerCase();
      if (key === 'offz') return 'a Z offset is within 2 mm of the reference tool';
      if (OFFSET[key]) return 'an XY offset is within 3 mm of the reference tool. More is not a tool offset: check the tool sits right on the head';
      return n + ' is ' + r[0] + ' to ' + r[1] + ' mm' + (key === 'parkret' ? ', or empty for the value in Settings' : '');
    }
    return null;
  }

  // One typed entry: { same: true } when it is what is saved, { error } when
  // it is not acceptable, else { value } (a change)
  function entry(i, key, raw, c) {
    if (!BYKEY[key]) return { same: true };
    var p = parse(key, raw, c);
    if (p.error) return { error: p.error };
    if (same(key, p.value, cur(i, c)[key])) return { same: true, value: p.value };
    var e = verify(i, key, p.value, c);
    return e ? { error: e } : { value: p.value };
  }

  // Where a field is shown for tool i. heatedNow: the tool's kind with a
  // change not saved yet. A tool without heating has no nozzle or filament;
  // the reference tool has no offsets of its own.
  function editable(key, i, c, heatedNow) {
    if (HEATED[key]) {
      if (heatedNow === false) return false;
      if (key === 'spool') { var sy = c.tools.spool_sync; return !!sy && sy !== 'off'; }
      return true;
    }
    if (OFFSET[key]) return i !== c.ref;
    return true;
  }
  // the source of a tool's offset: Manual (typed in), Calibrated (measured), or not set
  function offsetSource(i, c, axisKey) {
    var cu = cur(i, c), val = axisKey === 'z' ? cu.offz : cu.offx, s = (c.v.indx_src || {})[(axisKey === 'z' ? 'z_' : 'xy_') + i];
    return val == null ? 'none' : s === 'manual' ? 'manual' : s === 'hand' ? 'hand' : 'cal';
  }

  // Which fields a print locks in a tool, and the words for them [EL-SET-061]. The
  // dock position and a material set to empty are locked whatever the settings
  // list says; the kind follows the key TOOL_POSITIONS.no_heat_tools.
  var LOCK_NAME = { dockx: 'dock', docky: 'dock', heated: 'heated' };
  var LOCK_WORDS = { dockx: 'dock X', docky: 'dock Y', heated: 'kind', mat: 'material set to empty' };
  // true when the change (key, parsed result, the saved values) is one a print locks
  function lockedChange(c, key, r, cu) {
    var PL = window.IndxPrintLock;
    if (!PL || !c.lock || !c.lock.printing) return false;
    if (LOCK_NAME[key]) return PL.fieldLocked(c.lock, LOCK_NAME[key]);
    if (key === 'mat') return !!r && r.value === 'NONE' && cu.mat !== 'NONE' && PL.fieldLocked(c.lock, 'empty');
    return false;
  }
  // the one line a save says when it left locked changes out: skipped is
  // plan()'s list of { tool, key }
  function heldNote(skipped) {
    if (!skipped || !skipped.length) return '';
    return 'Locked while a print runs, not saved: ' + skipped.map(function (x) { return 'T' + x.tool + ' ' + LOCK_WORDS[x.key]; }).join(', ') + '. Change it after the print.';
  }

  // The commands for all changes. edits: { tool: { key: raw } }. opts.swapped:
  // { tool: true } for a dock whose tool is swapped in this save: only what
  // belongs to the dock itself (its position and ooze stopper) is kept.
  // Returns { cmds, errors: [{ tool, key, msg }], skipped: [{ tool, key }] };
  // with an error, no commands. A change to a field a print locks (c.lock) is
  // left out of cmds and listed in skipped: the macros would refuse it, and a
  // script stops at its first refusal, so the changes after it would be lost.
  // A skipped change is not checked either.
  function plan(edits, c, opts) {
    var swapped = (opts && opts.swapped) || {}, cmds = [], errors = [], skipped = [], noHeat = (c.tp.no_heat_tools || []).slice(), heatChanged = false;
    Object.keys(edits).map(Number).sort(function (a, b) { return a - b; }).forEach(function (i) {
      var e = edits[i] || {}, cu = cur(i, c), val = {}, sw = !!swapped[i];
      function err(key, msg) { errors.push({ tool: i, key: key, msg: 'T' + i + ': ' + msg + '.' }); }
      function has(k) { return Object.prototype.hasOwnProperty.call(val, k); }
      KEYS.forEach(function (k) {
        if (!Object.prototype.hasOwnProperty.call(e, k)) return;
        var r = entry(i, k, e[k], c);
        if (r.same) return;
        // a typed value that is the saved one is no change; a locked one is held back
        if (lockedChange(c, k, r.error ? parse(k, e[k], c) : r, cu)) { skipped.push({ tool: i, key: k }); return; }
        if (r.error) err(k, r.error); else val[k] = r.value;
      });
      // the note first, so it is saved under the name the record has now
      if (!sw && has('note')) cmds.push('INDX_TOOL_NOTE TOOL=' + i + ' NOTE="' + val.note + '"');
      if (!sw && has('name')) cmds.push('INDX_SET_TOOL_NAME TOOL=' + i + ' NAME="' + val.name + '"');
      if (has('stopper')) cmds.push('INDX_DOCK_STOPPER TOOL=' + i + ' ON=' + (val.stopper ? 1 : 0));
      if (has('dockx') || has('docky')) {
        var dk = dock(i, c), rx = has('dockx') ? val.dockx : dk.x, ry = has('docky') ? val.docky : dk.y;
        if (rx == null || ry == null) err('dockx', 'both X and Y are needed for a dock position. Enter the missing coordinate before saving');
        else cmds.push('INDX_SET_DOCK TOOL=' + i + ' X=' + rx + ' Y=' + ry);
      }
      // a swapped dock gets another tool: its own properties show after the swap
      if (sw) return;
      if (has('heated')) {
        var was = noHeat.indexOf(i) >= 0;
        if (!val.heated && i === c.ref) err('heated', 'the reference tool cannot be a tool without heating: Z homes on the reference nozzle. Make another tool the reference first');
        else if (val.heated && was) { noHeat.splice(noHeat.indexOf(i), 1); heatChanged = true; }
        else if (!val.heated && !was) { noHeat.push(i); heatChanged = true; }
      }
      var heated = has('heated') ? val.heated : cu.heated;
      if (heated) {
        if (has('nozzle') || has('cht')) {
          var size = has('nozzle') ? val.nozzle : cu.nozzle, cht = has('cht') ? val.cht : cu.cht;
          if (size == null) err('nozzle', 'set the nozzle size first');
          else cmds.push('INDX_SET_NOZZLE TOOL=' + i + ' SIZE=' + size + ' TYPE=' + (cht && size >= 0.4 ? 'cht' : 'standard'));
        }
        if (has('spool') && editable('spool', i, c)) cmds.push('INDX_SET_SPOOL TOOL=' + i + ' ID=' + val.spool);
        if (has('purgex')) cmds.push('SAVE_VARIABLE VARIABLE=t' + i + '_purge_extra_mm VALUE=' + val.purgex);
        if (has('refadj')) cmds.push('SAVE_VARIABLE VARIABLE=t' + i + '_refill_adj_mm VALUE=' + val.refadj);
        if (has('parkret')) cmds.push('SAVE_VARIABLE VARIABLE=t' + i + '_park_retract_mm VALUE=' + val.parkret);
        if (has('mat') || has('temp') || has('color') || has('abrasive')) {
          var mat = has('mat') ? val.mat : cu.mat;
          if (mat === 'NONE') cmds.push('INDX_SET_MATERIAL TOOL=' + i + ' TYPE=NONE');
          else {
            var temp = has('temp') ? val.temp : cu.temp, col = has('color') ? val.color : cu.color, ab = has('abrasive') ? val.abrasive : cu.abrasive;
            cmds.push('INDX_SET_MATERIAL TOOL=' + i + ' TYPE=' + mat + (temp ? ' TEMP=' + temp : '') + (col ? ' COLOR=' + col : '') + ' ABRASIVE=' + (ab ? 1 : 0));
          }
        }
      }
      // offsets: calibration results. Typed in, they go through the commands
      // of the Setup tab's "Type values in by hand" (marked Manual, and the
      // to-measure mark of what was typed is cleared by those commands, never
      // here). The reference tool has none of its own.
      if (has('offx') || has('offy') || has('offz')) {
        if (i === c.ref) err('offx', 'the reference tool has no offsets of its own: every offset is measured against it');
        else {
          if (has('offx') || has('offy')) {
            var ox = has('offx') ? val.offx : cu.offx, oy = has('offy') ? val.offy : cu.offy;
            if (ox == null || oy == null) err('offx', 'both X and Y are needed for an XY offset. Enter the missing one before saving');
            else cmds.push('INDX_SET_XY_OFFSET TOOL=' + i + ' X=' + ox + ' Y=' + oy);
          }
          if (has('offz')) {
            if (val.offz == null) err('offz', 'a Z offset is within 2 mm of the reference tool: type the value');
            else cmds.push('INDX_SET_Z_OFFSET TOOL=' + i + ' Z=' + val.offz);
          }
        }
      }
    });
    if (heatChanged) cmds.unshift('INDX_SETTING MACRO=TOOL_POSITIONS VAR=no_heat_tools VALUE=' + (noHeat.length ? noHeat.sort(function (a, b) { return a - b; }).join(',') : '""'));
    return { cmds: errors.length ? [] : cmds, errors: errors, skipped: skipped };
  }

  // The heater model of tool i [EL-UI-048]: its own (INDX_CAL_HEATER on it,
  // tN_heater_model, measured with the nozzle kind it has now) and when, from
  // its library record's date (cald, YYYYMMDD; the full install keeps one),
  // else its nozzle kind's. loaded: filament recorded, which INDX_CAL_HEATER
  // refuses (it measures an empty tool, as the macro checks it)
  var KIND_KEYS = ['standard', 'cht'];
  function heaterModel(i, c) {
    var v = c.v, m = v['t' + i + '_heater_model'], rec = db(c)[v['t' + i + '_name'] || ''] || {};
    var kn = parseInt(v['t' + i + '_cht'], 10) || 0, kind = KIND_KEYS[kn] || null;
    var own = !!(m && typeof m === 'object' && +m.max_power > 0 && (!m.kind || m.kind === kind));
    var d = String((rec.cald || {}).heater_model || ''), day = own && d.length === 8 ? d.slice(0, 4) + '-' + d.slice(4, 6) + '-' + d.slice(6) : null;
    var kname = kn ? 'CHT' : 'Standard';
    var loaded = !!v['t' + i + '_material'] || +v['t' + i + '_fil_density'] > 0;
    return {
      own: own, day: day, loaded: loaded,
      text: own ? 'Heater model: its own, calibrated ' + (day || '(date not recorded)') : 'Heater model: the ' + kname + ' nozzles\' model, none of its own yet'
    };
  }

  // a library tool's note (a tool out of a dock has no dock number)
  function libNoteCommand(name, note) { return 'INDX_TOOL_NOTE NAME="' + name + '" NOTE="' + note + '"'; }
  function libNoteError(note) { return NOTE_OK.test(String(note).trim()) ? null : 'a note is up to 60 characters: letters, digits, spaces and . , - _ ( ) / : + ! ? (no quotes)'; }

  // One string of everything the editors show about every tool: a redraw
  // follows when it changes, so a value saved in one editor shows in the other
  function signature(c) {
    var out = [toolCount(c), c.ref, c.tp.no_heat_tools, c.presets, c.tools.spool_sync, c.tools.abrasive_limit, c.infill.refill_adj_mm, c.infill.park_retract_mm, c.v.indx_tools_db, c.v.indx_archive, c.v.indx_src, c.axmin, c.axmax];
    for (var i = 0; i < toolCount(c); i++) { out.push(cur(i, c)); out.push(dock(i, c).src); }
    return JSON.stringify(out);
  }

  // an editor says which fields it has a widget for; one missing is an error
  // at once, not a field only one editor has
  function covers(who, have) {
    var miss = KEYS.filter(function (k) { return have.indexOf(k) < 0; });
    if (miss.length) throw new Error(who + ' has no widget for: ' + miss.join(', '));
  }

  // the values the macros of the editors read are watched, so a saved change shows
  if (INDX && INDX.watch) {
    INDX.watch('_TC_INFILL', 'refill_adj_mm');
    INDX.watch('_TC_INFILL', 'park_retract_mm');
    INDX.watch('_INDX_TOOLS', 'spool_sync');
    INDX.watch('_INDX_TOOLS', 'abrasive_limit');
    INDX.watch('LOAD_FILAMENT', 'filament_presets');
  }

  window.INDXToolEdit = {
    FIELDS: FIELDS, KEYS: KEYS, NAME_OK: NAME_OK, NOTE_OK: NOTE_OK, RANGE: RANGE, OFFSET_NOTE: OFFSET_NOTE, REF_NOTE: REF_NOTE,
    ctx: ctx, cur: cur, dock: dock, text: text, entry: entry, plan: plan, editable: editable, offsetSource: offsetSource,
    hint: function (key, c) { var h = BYKEY[key].hint; return typeof h === 'function' ? h(c) : (h || ''); },
    heldNote: heldNote, heaterModel: heaterModel, libNoteCommand: libNoteCommand, libNoteError: libNoteError, signature: signature, covers: covers, kg: kg
  };
})();
