/* INDX page: enter a setup step's values by hand. Each step that has values
 * gets an "Enter values" fold, built once and moved into the Setup tab's
 * "Type values in by hand" fold (so typing and the open state survive status
 * updates). One Save per fold saves the rows that were changed. Each value
 * shows where it came from: Calibrated (a calibration measured it), Manual
 * (typed in, which replaces the calibrated status), or indx.cfg. A
 * calibration run marks it Calibrated again.
 */
(function () {
  'use strict';
  var INDX = window.INDX;

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function n(x, d) { return x == null || x === '' || isNaN(+x) ? '' : (+x).toFixed(d); }
  function src(key, fallback) {
    var s = INDX.sv().indx_src;
    var v = s && typeof s === 'object' ? s[key] : null;
    // hand: saved offsets the person marked done by hand (INDX_SETUP_MARK_DONE) [EL-SET-067]
    return v === 'manual' ? 'manual' : v === 'hand' ? 'hand' : v === 'cal' ? 'cal' : (fallback || 'none');
  }
  function flag(kind) {
    if (kind === 'hand') return el('span', 'src-flag src-manual', 'Marked by hand');
    return el('span', 'src-flag src-' + kind, kind === 'manual' ? 'Manual' : kind === 'cal' ? 'Calibrated' : kind === 'cfg' ? 'indx.cfg' : 'not set');
  }
  function numInput(label, step, w) {
    var i = el('input');
    i.type = 'number'; i.step = step || 'any'; i.inputMode = 'decimal';
    i.setAttribute('aria-label', label);
    if (w) i.style.width = w;
    return i;
  }
  function toolCount() { return +(INDX.macro('TOOL_POSITIONS').tool_count || 0); }

  // A row: its inputs, a flag box, and whether it was changed since the last
  // save. A changed row keeps what was typed until Save or a new page.
  function row(box, label, inputs, units) {
    var r = el('div', 'edit-row'), f = el('span');
    var o = { r: r, inputs: inputs, f: f, dirty: false };
    if (label) r.appendChild(el('span', 'edit-label', label));
    inputs.forEach(function (i, k) {
      if (units && units[k]) r.appendChild(el('span', 'unit', units[k]));
      r.appendChild(i);
      i.addEventListener('input', function () { o.dirty = true; });
      i.addEventListener('change', function () { o.dirty = true; });
    });
    if (units && units[inputs.length]) r.appendChild(el('span', 'unit', units[inputs.length]));
    r.appendChild(f);
    box.appendChild(r);
    return o;
  }
  function fill(o, vals) {
    if (o.dirty || o.inputs.indexOf(document.activeElement) >= 0) return;
    vals.forEach(function (v, k) { if (v != null) o.inputs[k].value = v; });
  }

  // What a print locks here [EL-SET-061] (js/printlock.js): the dock position, the
  // clearance line and a material set to empty on a tool that has one. A
  // control asks for it with data-plock (app.js greys it out), and a row typed
  // before the print is held back at Save (o.held): it is not sent, it stays
  // typed and marked as not saved, and the line says so. Offsets, the trigger
  // offset and the soak stay open.
  function plock(inputs, name) { inputs.forEach(function (i) { i.setAttribute('data-plock', name); }); return inputs; }

  var DEF = {
    docks: {
      lock: function (o, L) { return window.IndxPrintLock.fieldLocked(L, 'dock'); },
      legend: 'Machine coordinates in mm, where the head sits with the tool seated in its dock. X inside the travel; Y on the dock side of the clearance line, usually within 3 mm of the other docks. A typed-in dock asks for a new tool change test (the first pickup runs slow), like a re-measured one.',
      build: function (box, st) {
        st.rows = [];
        for (var t = 0; t < toolCount(); t++) {
          var o = row(box, 'T' + t, plock([numInput('Dock T' + t + ' X', 0.01, '6.5rem'), numInput('Dock T' + t + ' Y', 0.01, '6.5rem')], 'dock'), ['X', 'Y']);
          o.t = t; st.rows.push(o);
        }
      },
      sync: function (st) {
        var v = INDX.sv(), tools = INDX.macro('TOOL_POSITIONS').tools || [];
        st.rows.forEach(function (o) {
          var measured = v['t' + o.t + '_dock_x'] != null, tt = tools[o.t] || {};
          fill(o, [n(measured ? v['t' + o.t + '_dock_x'] : tt.x, 3), n(measured ? v['t' + o.t + '_dock_y'] : tt.dock_y, 3)]);
          o.f.replaceChildren(flag(measured ? src('dock_' + o.t, 'cal') : 'cfg'));
        });
      },
      cmds: function (st) {
        return st.rows.filter(function (o) { return o.dirty && !o.held; }).map(function (o) { return 'INDX_SET_DOCK TOOL=' + o.t + ' X=' + o.inputs[0].value + ' Y=' + o.inputs[1].value; });
      }
    },
    clearance: {
      lock: function (o, L) { return window.IndxPrintLock.fieldLocked(L, 'clearance'); },
      legend: 'The clearance line, as a Y coordinate: at least the tool clearance depth (Settings, Machine, Docks and tool change, an Expert setting; default 26 mm) from the dock sitting furthest in Y+. Follow the docks keeps it right whenever a dock changes; Save fixes it at the Y typed here.',
      build: function (box, st) {
        st.o = row(box, 'Y', plock([numInput('Clearance line Y', 0.1, '6.5rem')], 'clearance'));
        var a = el('button', null, 'Follow the docks'); a.type = 'button'; a.setAttribute('data-plock', 'clearance');
        a.addEventListener('click', function () { INDX.run('INDX_SET_CLEARANCE AUTO=1').then(function () { st.o.dirty = false; }); });
        st.o.r.insertBefore(a, st.o.f);
      },
      sync: function (st) {
        var tp = INDX.macro('TOOL_POSITIONS'), v = INDX.sv();
        fill(st.o, [n(tp.clearance_y, 2)]);
        st.o.f.replaceChildren(flag(v.indx_clearance === 'auto' ? 'cal' : v.indx_clearance != null ? 'manual' : 'cfg'));
      },
      cmds: function (st) { return st.o.dirty && !st.o.held ? ['INDX_SET_CLEARANCE Y=' + st.o.inputs[0].value] : []; }
    },
    trigger: {
      legend: 'How far past first contact the load cell trigger fires when Z homes, in mm. Usual −0.30 to +0.05. Measured with the reference tool cold and clean.',
      build: function (box, st) { st.o = row(box, 'Offset', [numInput('Trigger offset', 0.001, '6.5rem')], [null, 'mm']); },
      sync: function (st) {
        var v = INDX.sv(), lt = INDX.macro('_LOADCELL_TRUE'), has = v.lc_trigger_offset != null;
        fill(st.o, [n(has ? v.lc_trigger_offset : lt.trigger_offset, 3)]);
        st.o.f.replaceChildren(flag(has ? src('trigger', 'cal') : 'cfg'));
      },
      cmds: function (st) { return st.o.dirty ? ['INDX_SET_TRIGGER VALUE=' + st.o.inputs[0].value] : []; }
    },
    soak: {
      legend: 'How long the bed soaks at a temperature before homing, in minutes. INDX_PRINT_START waits this long when its soak is automatic. Usual 5 to 30 min; a thick bed or a cold room takes longer. The empty row adds a temperature.',
      build: function (box, st) { st.box = box; st.sig = ''; st.rows = []; },
      sync: function (st) {
        var soak = (INDX.sv().indx_cal || {}).soak || {};
        var keys = Object.keys(soak).sort(function (a, b) { return a - b; });
        var sig = JSON.stringify([soak, INDX.sv().indx_src]);
        if (sig === st.sig || st.rows.some(function (o) { return o.dirty; }) || st.box.contains(document.activeElement)) return;
        st.sig = sig;
        st.box.textContent = '';
        st.rows = keys.concat(['']).map(function (k) {
          var o = row(st.box, null, [numInput('Bed temperature', 5, '5rem'), numInput('Soak minutes', 1, '5rem')], [null, '°C', 'min']);
          o.inputs[0].value = k; o.inputs[1].value = k ? soak[k] : '';
          if (k) { o.inputs[0].readOnly = true; o.f.replaceChildren(flag(src('soak_' + k, 'cal'))); }
          return o;
        });
      },
      cmds: function (st) {
        return st.rows.filter(function (o) { return o.dirty && o.inputs[0].value !== '' && o.inputs[1].value !== ''; })
          .map(function (o) { return 'INDX_SET_SOAK BED=' + o.inputs[0].value + ' MIN=' + o.inputs[1].value; });
      },
      saved: function (st) { st.sig = ''; }
    },
    z: {
      legend: 'Each tool\'s nozzle height against the reference tool, in mm: + means the nozzle sits higher. Usually within ±0.2 mm. Measured with every tool at the same temperature.',
      build: function (box, st) {
        st.rows = [];
        for (var t = 0; t < toolCount(); t++) {
          if (t === INDX.ref()) continue;
          var o = row(box, 'T' + t, [numInput('T' + t + ' Z offset', 0.001, '6.5rem')], ['Z', 'mm']);
          o.t = t; st.rows.push(o);
        }
      },
      sync: function (st) {
        var v = INDX.sv();
        st.rows.forEach(function (o) {
          fill(o, [n(v['t' + o.t + '_offset_z'], 3)]);
          o.f.replaceChildren(flag(v['t' + o.t + '_offset_z'] != null ? src('z_' + o.t, 'cal') : 'none'));
        });
      },
      cmds: function (st) { return st.rows.filter(function (o) { return o.dirty; }).map(function (o) { return 'INDX_SET_Z_OFFSET TOOL=' + o.t + ' Z=' + o.inputs[0].value; }); }
    },
    xy: {
      legend: 'Where each tool\'s nozzle sits against the reference tool\'s, in mm. Usually within ±0.5 mm. After a print test: a tool that prints too far toward +X needs a smaller X.',
      build: function (box, st) {
        st.rows = [];
        for (var t = 0; t < toolCount(); t++) {
          if (t === INDX.ref()) continue;
          var o = row(box, 'T' + t, [numInput('T' + t + ' X offset', 0.001, '6rem'), numInput('T' + t + ' Y offset', 0.001, '6rem')], ['X', 'Y']);
          o.t = t; st.rows.push(o);
        }
      },
      sync: function (st) {
        var v = INDX.sv();
        st.rows.forEach(function (o) {
          fill(o, [n(v['t' + o.t + '_offset_x'], 3), n(v['t' + o.t + '_offset_y'], 3)]);
          o.f.replaceChildren(flag(v['t' + o.t + '_offset_x'] != null ? src('xy_' + o.t, 'cal') : 'none'));
        });
      },
      cmds: function (st) { return st.rows.filter(function (o) { return o.dirty; }).map(function (o) { return 'INDX_SET_XY_OFFSET TOOL=' + o.t + ' X=' + o.inputs[0].value + ' Y=' + o.inputs[1].value; }); }
    },
    filament: {
      lock: function (o, L) { return window.IndxPrintLock.fieldLocked(L, 'empty') && o.inputs[0].value === 'NONE' && !!INDX.sv()['t' + o.t + '_material']; },
      legend: 'What is in each tool: the material (from the presets), its temperature and color. Record only, nothing moves. The Tools tab\'s Filament card loads and unloads.',
      build: function (box, st) {
        st.rows = [];
        var pre = INDX.macro('LOAD_FILAMENT').filament_presets || {}, sv = INDX.sv();
        for (var t = 0; t < toolCount(); t++) {
          var m = el('select'), temp = numInput('T' + t + ' temperature', 5, '5rem'), c = el('input');
          m.setAttribute('aria-label', 'T' + t + ' material');
          // a material the tool carries that has no preset stays a choice [EL-CAL-024]
          var own = sv['t' + t + '_material'], keys = Object.keys(pre);
          if (own && own !== 'NONE' && keys.indexOf(own) < 0) keys.push(own);
          ['NONE'].concat(keys).forEach(function (k) { var op = el('option', null, k === 'NONE' ? 'empty' : k); op.value = k; m.appendChild(op); if (k === 'NONE') { op.setAttribute('data-plock', 'empty'); op.setAttribute('data-ptool', String(t)); } });
          c.type = 'color'; c.setAttribute('aria-label', 'T' + t + ' color');
          var o = row(box, 'T' + t, [m, temp, c], [null, null, '°C']);
          m.addEventListener('change', function (temp) { return function () { if (pre[this.value]) temp.value = pre[this.value].temp; }; }(temp));
          o.t = t; st.rows.push(o);
        }
      },
      sync: function (st) {
        var v = INDX.sv();
        st.rows.forEach(function (o) {
          var mat = v['t' + o.t + '_material'], col = v['t' + o.t + '_color'];
          fill(o, [mat ? mat : 'NONE', +v['t' + o.t + '_temp'] || '', /^[0-9a-f]{6}$/i.test(col || '') ? '#' + col : null]);
        });
      },
      cmds: function (st) {
        return st.rows.filter(function (o) { return o.dirty && !o.held; }).map(function (o) {
          var m = o.inputs[0].value, temp = o.inputs[1].value, c = o.inputs[2].value.replace('#', '');
          return m === 'NONE' ? 'INDX_SET_MATERIAL TOOL=' + o.t + ' TYPE=NONE' : 'INDX_SET_MATERIAL TOOL=' + o.t + ' TYPE=' + m + (temp ? ' TEMP=' + temp : '') + ' COLOR=' + c;
        });
      }
    },
    lc: {
      info: true,
      legend: 'The load cell calibration lives in printer.cfg ([load_cell_probe], written by SAVE_CONFIG). It is not typed in: run the step again with a known weight (the default 1480 g, the average latch spring force).',
      build: function (box, st) { st.p = el('p', 'mono'); box.appendChild(st.p); },
      sync: function (st) {
        var lc = INDX.state.load_cell_probe || {};
        var t = lc.counts_per_gram != null ? 'Now: ' + (+lc.counts_per_gram).toFixed(2) + ' counts per gram, ' + (lc.is_calibrated ? 'calibrated' : 'not calibrated') + '.' : 'No load cell reading.';
        if (st.p.textContent !== t) st.p.textContent = t;
      }
    },
    heater: {
      info: true,
      legend: 'The heater safety model lives in printer.cfg ([indx], written by SAVE_CONFIG). It is not typed in: run the step again after a nozzle or part cooling change.',
      build: function () {}, sync: function () {}
    }
  };

  var built = {};
  function get(key) {
    var d = DEF[key];
    if (!d || !toolCount()) return null;
    var sig = toolCount() + ':' + INDX.ref();
    if (built[key] && built[key].sig !== sig) delete built[key];
    if (!built[key]) {
      var det = el('details', 'step-edit');
      var sum = el('summary', null, d.info ? 'About these values' : 'Enter values');
      var box = el('div', 'edit-box');
      det.append(sum, el('p', 'hint', d.legend), box);
      var st = {};
      d.build(box, st);
      if (d.cmds) {
        var actions = el('div', 'row'), save = el('button', 'primary', 'Save'), msg = el('span', 'hint');
        save.type = 'button';
        save.addEventListener('click', function () {
          var all = st.rows || (st.o ? [st.o] : []), L = INDX.lock();
          all.forEach(function (o) { o.held = !!(o.dirty && d.lock && d.lock(o, L)); });
          var nHeld = all.filter(function (o) { return o.held; }).length, note = nHeld ? window.IndxPrintLock.heldNote(nHeld) : '';
          var cmds = d.cmds(st);
          if (!cmds.length) { msg.textContent = note || 'Nothing changed.'; return; }
          msg.textContent = '';
          INDX.run(cmds.join('\n')).then(function () {
            all.forEach(function (o) { if (!o.held) o.dirty = false; });
            if (d.saved) d.saved(st);
            d.sync(st);
            msg.textContent = note;
          });
        });
        actions.append(save, msg);
        det.appendChild(actions);
        INDX.unsaved.register(((INDX.macro('_INDX_STEPS').steps || []).filter(function (x) { return x.key === key; })[0] || {}).label || 'Setup values', save, function () { return (st.rows || (st.o ? [st.o] : [])).some(function (o) { return o && o.dirty; }); });
      }
      built[key] = { det: det, st: st, d: d, sig: sig };
    }
    var b = built[key];
    b.d.sync(b.st);
    return b.det;
  }
  // which steps carry a typed-in value (for the Manual mark on the row)
  function manual(key) {
    var s = INDX.sv().indx_src;
    if (!s || typeof s !== 'object') return false;
    var pre = { docks: 'dock_', clearance: 'clearance', trigger: 'trigger', soak: 'soak_', z: 'z_', xy: 'xy_' }[key];
    if (!pre) return false;
    return Object.keys(s).some(function (k) { return s[k] === 'manual' && (k === pre || k.indexOf(pre) === 0); });
  }
  // which offset steps hold values marked done by hand (INDX_SETUP_MARK_DONE) [EL-SET-067]
  function hand(key) {
    // [EL-SET-074] the hot clean marked done by hand: shown as marked, never as cleaned
    if (key === 'clean') {
      var c = INDX.sv().indx_cal, m = c && c.marks && c.marks.clean;
      return !!(c && Number(c.cleaned) && m && m.src === 'hand');
    }
    var s = INDX.sv().indx_src;
    if (!s || typeof s !== 'object' || (key !== 'z' && key !== 'xy')) return false;
    var pre = key + '_';
    return Object.keys(s).some(function (k) { return s[k] === 'hand' && k.indexOf(pre) === 0; });
  }
  // the editors in the order the page lists them (one fold, "Type values in
  // by hand", at the bottom of the Setup tab) [EL-UI-018]
  function keys() { return Object.keys(DEF); }
  window.INDXStepEdit = { get: get, manual: manual, hand: hand, keys: keys };

  // A jump to an element inside a closed fold (the Details fold, the values
  // fold, an editor) opens the folds around it first. INDX.reveal is set by a
  // later script, so it is wrapped once the page has loaded.
  window.addEventListener('load', function () {
    var prev = INDX.reveal;
    INDX.reveal = function (target) {
      for (var d = target && target.closest && target.closest('details'); d; d = d.parentElement && d.parentElement.closest('details')) d.open = true;
      if (prev) prev(target);
    };
  });
})();
