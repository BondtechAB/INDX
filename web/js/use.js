/* INDX Suite interface: the Tools tab, everyday use and maintenance of the tools.
 * Every button is an INDX command; the macros ask before anything that
 * needs a question (cycling, seat/release by hand).
 */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var INDX = window.INDX;

  // Race mode: the speed mode with the slow safety checks off (MODE_RACE).
  // It warns every time it is turned on, here as in the macro's own dialog.
  var RACE = 'race';
  var raceBtn = $('u-mode-race');
  if (raceBtn) {
    INDX.confirmClick(raceBtn, function () { INDX.run('MODE_RACE CONFIRM=1'); }, { dialog: {
      title: 'Race mode: safety checks off',
      text: 'Race mode changes tools at full speed and turns off the checks that make a tool change slow. ' +
        'Off: the seat check after a pickup, so a tool that did not seat is not noticed. The park check, so a tool left on the head or in its dock is not noticed. ' +
        'The latch homing after a park and the sensed lock (a fixed lock instead). ' +
        'A missed pickup or park is not caught: the head or a tool can crash into a dock or into the print. ' +
        'For tuned machines whose tool changes have run many times without a fault only. ' +
        'Kept: the travel routes, the unlock dance, the heater off at the dock, latch homing when the latch position is unknown. G28, calibrations and tests always run every check. A stop switches back to normal.',
      ok: 'Turn race mode on'
    } });
  }

  function toolCount() { return +(INDX.macro('TOOL_POSITIONS').tool_count || 0); }
  function loadedTools() {
    var v = INDX.sv(), noHeat = INDX.macro('TOOL_POSITIONS').no_heat_tools || [], out = [];
    for (var i = 0; i < toolCount(); i++) {
      if (noHeat.indexOf(i) < 0 && (String(v['t' + i + '_material'] || '') !== '' || +v['t' + i + '_fil_density'] > 0)) out.push(i);
    }
    return out;
  }
  function active() { var v = INDX.sv().active_tool; return v == null ? -1 : +v; }

  // The tool INDX recorded as suspect after a failed pickup or park (saved
  // variable seat_suspect): the "put on by hand" picker starts on it, once
  // for each time it is recorded, so a choice made after that is kept.
  var lastSuspect = -1;
  function seatPreselect() {
    var v = INDX.sv().seat_suspect, s = v == null ? -1 : +v, sel = $('u-seat-tool');
    if (!sel || s < 0 || s === lastSuspect || s >= sel.options.length) { if (s < 0) lastSuspect = -1; return; }
    lastSuspect = s;
    sel.value = String(s);
  }

  // the default refill adjustment shown under Tool properties is a macro
  // variable the interface has to watch to show it [EL-UI-031]
  INDX.watch('_TC_INFILL', 'refill_adj_mm');

  var lastN = -1;
  function fillTools() {
    var n = toolCount();
    if (n === lastN) return;
    lastN = n;
    document.querySelectorAll('.u-tool-select').forEach(function (sel) {
      var keep = sel.value;
      sel.textContent = '';
      for (var j = 0; j < n; j++) { var o = document.createElement('option'); o.value = j; o.textContent = 'T' + j; sel.appendChild(o); }
      if (keep !== '' && +keep < n) sel.value = keep;
    });
  }

  function render(state) {
    fillTools();
    if (edits().length) propsSave();   // the held-back note follows a print starting or ending
    var act = active();
    seatPreselect();
    confirmRow();
    // closed at rest: the latch at rest closed it with the head empty (_INDX_IDLE_LATCH)
    var latch = INDX.macro('_TOOLCHANGE_VARS').toolhead_state === 0 ? (act < 0 && +INDX.sv().latch_rest ? 'latch closed at rest (the next pickup opens it at the dock first)' : 'latch locked') : 'latch open';
    var onMat = act >= 0 ? toolInfo(act).mat : '';
    setText('u-head', (act >= 0 ? 'T' + act + ' on the head (' + onMat + ')' : 'No tool on the head') + ', ' + latch + '. ' + INDX.lcText());
    var ex = state.extruder || {};
    setText('u-temp', ex.temperature != null ? 'Nozzle ' + Math.round(ex.temperature) + ' °C' + (ex.target > 0 ? ', heating to ' + Math.round(ex.target) + ' °C' : ', heater off') + '.' : '');
    var mode = String(INDX.macro('_TOOLCHANGE_VARS').mode || '').toLowerCase();
    $('u-mode').querySelectorAll('button').forEach(function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-mode') === mode ? 'true' : 'false');
    });
    var raceWarn = $('u-race-warn');
    if (raceWarn) raceWarn.hidden = mode !== RACE;
    // [EL-SET-079] Unload all: two or more tools loaded (the macros' rule: a
    // material or a filament density recorded)
    $('u-unload-all').hidden = loadedTools().length < 2;
    var c = INDX.macro('INDX_CYCLE_TOOLS');
    var running = +c.left !== 0 && c.left != null;
    setText('u-cycle-text', running ? 'Cycling: round ' + (+c.round || 0) + (+c.rounds > 0 ? ' of ' + c.rounds : ' (until stopped)') + '.'
      : (+c.round > 0 ? 'Last run: ' + c.round + ' round' + (+c.round === 1 ? '' : 's') + '.' : ''));
    $('u-cycle').disabled = running;
    cleanSession(state);
    setText('u-count', 'Tool changes so far: ' + (INDX.sv().toolchange_count || 0) + '.');
    telemetry(state);
    settingsSensors(state);
    fillMaterials();
    laRows();
  }

  // Hot cleaning of every tool (INDX_CLEAN_ALL): which tool, and what to do at the printer
  function cleanSession(state) {
    var s = INDX.macro('INDX_CLEAN_ALL');
    var on = +s.active === 1, st = String(s.state || '');
    var list = String(s.tools || '').split(',').filter(function (x) { return x !== ''; });
    var k = +s.idx || 0, last = k + 1 >= list.length;
    var taps = !!((state.indx_clog || {}).tap || {}).available;
    var t = '';
    if (on && st === 'cleaning') {
      t = 'Cleaning T' + s.tool + ' (' + (k + 1) + ' of ' + list.length + '), ' + (+s.temp || 0) + ' °C. '
        + (taps ? 'Tap the nozzle 3 times for ' + (last ? 'done' : 'the next tool (T' + list[k + 1] + ')') + ', 4 times to finish, 2 times for 20 °C more.'
          : (last ? 'Done: heater off when finished.' : 'Next tool when finished.'));
    } else if (on && st === 'moving') {
      t = 'Bringing T' + s.tool + ' to the cleaning spot (' + (k + 1) + ' of ' + list.length + ').';
    } else if (on && st === 'next') {
      t = 'T' + s.tool + ' cooling with the part fan before it is parked; T' + (list[k] || '?') + ' comes next.';
    } else if (st === 'cooling') {
      t = 'Cleaning done: the part fan cools T' + s.tool + ' to under 60 °C.';
    }
    setText('u-clean-text', t);
    // the taps line carries the Experimental badge [EL-UI-042]
    var ex = $('u-clean-exp'), tapLine = on && st === 'cleaning' && taps;
    if (ex && ex.hidden === tapLine) ex.hidden = !tapLine;
    $('u-clean-all').disabled = on;
    $('u-clean-next').disabled = !on || st !== 'cleaning';
  }

  // ---- telemetry: five cards, each redrawn only when what it shows changes ----
  var V = window.IndxViz;
  function f(x, d, unit) { return x == null || isNaN(+x) ? '–' : (+x).toFixed(d) + (unit || ''); }
  function sgn(x, d) { return x == null || isNaN(+x) ? '–' : ((+x >= 0 ? '+' : '−') + Math.abs(+x).toFixed(d)); }
  var sigs = {};
  function changed(key, val) { var j = JSON.stringify(val); if (sigs[key] === j) return false; sigs[key] = j; return true; }

  // Machine map: bed, docks, clearance line, camera, XY sensor, Z home, head
  function machine(state) {
    var th = state.toolhead || {}, tp = INDX.macro('TOOL_POSITIONS'), v = INDX.sv();
    var lo = th.axis_minimum, hi = th.axis_maximum;
    if (!lo || !hi) return;
    var act = active(), homed = /x/.test(th.homed_axes || '') && /y/.test(th.homed_axes || '');
    // Where the head is right now (motion_report), not where the last queued
    // move ends (toolhead.position), which is ahead of the head [EL-UI-021]
    // The newest report the map draws from is taken first: the live position
    // can be blank for a moment as a move starts, and the commanded position
    // is already the move's end then.
    var lv = state.motion_report || {}, nw = lv.live_position ? INDX.live.newest() : null;
    var p = nw ? nw.p : window.IndxLive.pick(lv.live_position, th.position) || [];
    var speed = lv.live_position && lv.live_velocity != null ? Math.abs(+lv.live_velocity) : 0;
    // each tool's ring on the map is in the color of the filament recorded for it
    var docks = (tp.tools || []).map(function (t, i) { return { x: +t.x, y: +t.dock_y, docked: i !== act, label: 'T' + i, color: v['t' + i + '_color'] || '' }; });
    var px = +tp.probe_x, py = +tp.probe_y;
    var hs = INDX.homing.state();
    var m = {
      min: [lo[0], lo[1]], max: [hi[0], hi[1]], docks: docks,
      clearanceY: tp.clearance_y != null && !isNaN(+tp.clearance_y) ? +tp.clearance_y : null,
      camera: v.cam_pos_x != null ? { x: +v.cam_pos_x, y: +v.cam_pos_y } : null,
      sensor: (INDX.cfg || {}).xySensor || null,
      zHome: { x: px >= 0 ? px : (lo[0] + hi[0]) / 2, y: py >= 0 ? py : (lo[1] + hi[1]) / 2 },
      // while an axis is being homed the head's place is not known: the homing
      // drawing shows the search instead [EL-UI-024]
      head: homed && p.length && !hs.active ? { x: +p[0], y: +p[1], label: act >= 0 ? 'T' + act : '–', color: act >= 0 ? v['t' + act + '_color'] || '' : '' } : null,
      // the part cooling the setup recorded picks the head's drawing; any
      // other, or none recorded, shows the head alone [EL-UI-023]
      cooling: { indx_cpap: 'cpap', indx_radial: 'duct' }[INDX.macro('_INDX_MACHINE').part_cooling] || null,
      // which side the docks are on: the pieces are drawn facing them
      dockDir: +tp.dock_dir > 0 || (!(+tp.dock_dir) && docks.length && tp.clearance_y != null && docks[0].y > +tp.clearance_y) ? 1 : -1,
      label: 'Machine map, top view, front at the bottom. The tools, the camera, the XY sensor and Z home are buttons.',
      clickable: true
    };
    // The map is drawn again only when something other than the head's
    // place changes; the head is moved on it
    var sig = Object.assign({}, m, { head: m.head ? m.head.label + m.head.color : null });
    var redrawn = changed('map', sig);
    if (redrawn) mapSvg = V.map($('t-map'), m);
    if (hs.active) INDX.homeViz.kick();
    // the head comes back in after a homing: it fades in where the lines met
    if (redrawn && m.head && headBack && performance.now() - headBack < 1500) {
      var hgEl = mapSvg.querySelector('[data-hit="head"]');
      if (hgEl) hgEl.classList.add('v-head-in');
      headBack = 0;
    }
    headMove = m.head && mapSvg && mapSvg.indxHead ? mapSvg.indxHead : null;
    if (!headMove) headAt = null;
    else if (lv.live_position && !reduceMotion && window.requestAnimationFrame) {
      // a map drawn again puts the head at the newest report: back to where
      // it was drawn, the frames take it on from there
      if (redrawn && headAt) headMove(headAt[0], headAt[1]);
      if (!headRaf) headRaf = requestAnimationFrame(headFrame);
    } else headMove(m.head.x, m.head.y);
    if (hs.active) { setText('t-pos', homingText(hs)); return; }
    setText('t-pos', homed && p.length ? 'Head at X ' + f(p[0], 2) + ', Y ' + f(p[1], 2) + ', Z ' + ((th.homed_axes || '').indexOf('z') >= 0 ? f(p[2], 2) : '(Z not homed)')
      + (speed >= 0.5 ? ', moving at ' + f(speed, 0) + ' mm/s.' : '.')
      : 'Not homed: the head position is unknown, so it is not drawn.');
  }

  // The head on the map follows the real head [EL-UI-021]: Klipper reports
  // the live position about four times a second, js/livepos.js keeps the
  // reports and says where the head was a moment ago, on a curve that speeds
  // up and brakes with the reported speeds. Frames run only while the head
  // moves and the Tools tab shows; with reduced motion set on the device the
  // head steps from report to report instead.
  var mapSvg = null, headMove = null, headRaf = 0, headAt = null;
  // The homing drawing on the map [EL-UI-024] (js/homing.js, js/homeviz.js)
  var headBack = 0;
  INDX.homeViz = window.IndxHomeViz.create({
    svg: function () { return mapSvg && mapSvg.isConnected ? mapSvg : null; },
    state: function () { return INDX.homing.state(); },
    finish: function () { INDX.homing.finish(); },
    visible: function () { return !$('panel-indx').hidden; },
    reduce: window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches,
    onHead: function () { headBack = performance.now(); if (!$('panel-indx').hidden) machine(INDX.state); }
  });
  // what the line under the map says while an axis is homed
  function homingText(hs) {
    var side = { x: { '1': 'right', '-1': 'left' }, y: { '1': 'back', '-1': 'front' } }, parts = [];
    ['y', 'x'].forEach(function (a) {
      var s = hs[a], A = a.toUpperCase();
      if (s.st === 'search') parts.push('Homing ' + A + ': looking for the ' + side[a][s.dir] + ' end' + (s.speed >= 1 ? ' at ' + f(s.speed, 0) + ' mm/s' : '') + '.');
      else if (s.st === 'found') parts.push(A + ' found.');
    });
    return parts.join(' ') || 'Homing.';
  }
  // where the activation button is: the drawing in the Head: by hand card
  if (V.magnet && $('hand-art')) V.magnet($('hand-art'));
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function headFrame(ts) {
    headRaf = 0;
    if (!headMove || $('panel-indx').hidden) return;
    var st = INDX.live.frame(ts / 1000);
    if (!st) return;
    headAt = [st.p[0], st.p[1]];
    headMove(st.p[0], st.p[1]);
    if (!st.idle) headRaf = requestAnimationFrame(headFrame);
  }

  // Machine map actions: a click on a tool, the camera, the XY sensor, Z
  // home or the head opens a panel under the map that says what will happen
  // (homing, tool changes, heat) and runs it from one button, with the next
  // step. Nothing moves from the click on the map itself.
  var mapHit = null;
  function mapAct(id) {
    mapHit = id;
    var box = $('t-map-act'), state = INDX.state, th = state.toolhead || {}, v = INDX.sv(), tp = INDX.macro('TOOL_POSITIONS');
    var act = active(), ref = INDX.ref(), homed = /x/.test(th.homed_axes || '') && /y/.test(th.homed_axes || '') && /z/.test(th.homed_axes || '');
    var printing = /printing|paused/.test(((state.print_stats || {}).state) || '');
    var noHeat = tp.no_heat_tools || [];
    // homing fetches the reference tool first (Z homes on its nozzle)
    var home = homed ? '' : act === ref ? 'Homes first (G28 with T' + act + '). ' : 'Homes first: G28 ' + (act >= 0 ? 'parks T' + act + ', ' : '') + 'fetches T' + ref + ' (the reference tool) from its dock and homes Z on it. ';
    var a = null;   // {title, text, cmd, label, next, alt: [label, cmd], tab}
    if (id.indexOf('tool:') === 0) {
      var t = +id.slice(5), name = v['t' + t + '_name'];
      var title = 'T' + t + (name ? ' ' + name : '');
      // a single tool, no dock: on and off by hand, never a park or a pickup [EL-SET-095]
      if (INDX.single()) a = t === act ? { title: title + ' is on the head', text: 'Single tool: there is no dock to park it in. It comes off by hand: the latch opens, so hold the tool.', cmd: 'INDX_RELEASE_TOOL_BY_HAND', label: 'Take it off by hand',
        next: 'With an empty head Z cannot home: put the tool back on by hand before the next homing.' }
        : { title: title, text: 'Single tool: T' + t + ' goes on the head by hand. Hold it on the head and run INDX_SEAT_TOOL_BY_HAND TOOL=' + t + ' in the console: the latch locks on it.', cmd: 'INDX_STATUS', label: 'State of the head' };
      else if (t === act) a = { title: title + ' is on the head', text: 'Park drives T' + t + ' into its dock and lets go: the head ends empty.', cmd: 'PARK_TOOL', label: 'Park T' + t,
        next: 'With an empty head Z cannot home: the next homing fetches T' + ref + ', the reference tool. Stuck or crooked: take it off by hand instead and hold it.', alt: ['Take it off by hand', 'INDX_RELEASE_TOOL_BY_HAND'] };
      else a = { title: title + ' in its dock', text: home + (act >= 0 ? 'Parks T' + act + ' in its dock, then picks up T' + t : 'Picks up T' + t) + ' and comes back to the clearance line. Cold: nothing heats.',
        cmd: '_INDX_CHANGE_TOOL TOOL=' + t, label: 'Pick up T' + t, next: noHeat.indexOf(t) >= 0 ? 'A tool without heating: ready to use.' : 'Next: Load, a prime test, or its Tool properties on the tile below.' };
    } else if (id === 'camera') {
      var ct = act >= 0 ? act : ref;
      a = v.cam_pos_x == null ? { title: 'Nozzle camera', text: 'No camera reference yet: on the Camera tab, jog T' + ref + ' (the reference tool) over the camera and save its center first.', tab: 'tab-camera' }
        : { title: 'Nozzle camera', text: home + (act < 0 ? 'Picks up T' + ref + ' (cold) and takes it ' : 'Takes T' + ct + ' ') + 'to the camera on the safe route: up, out to the front, along X, straight in, down to the camera height.',
          cmd: 'INDX_CAM_GOTO TOOL=' + ct + ' HOME=1', label: 'Go to the camera with T' + ct, next: 'Next: the Camera tab shows the nozzle; center it and save, or run the automatic offsets.', tab: 'tab-camera' };
    } else if (id === 'sensor') {
      a = { title: 'XY sensor', text: 'Measures every tool\'s XY offset over the inductive XY sensor: it picks up each tool in turn, T' + ref + ' first, and measures T' + ref + ' again after every round. It checks the docks first and asks before it moves. Without a saved sensor position it first asks you to move the head over the sensor by hand.', cmd: 'INDX_CAL_XY_SENSOR', label: 'XY offsets with the sensor',
        next: 'When T' + ref + ' held still between its first and last measurement (0.10 mm or less) the result is saved by itself; otherwise it waits for Save with the old values next to it. The bed must be clear and the sensor mounted rigidly.' };
    } else if (id === 'zhome') {
      if (!homed) a = { title: 'Z homing spot', text: (act === ref ? 'G28 with T' + act : 'G28 fetches T' + ref + ' (the reference tool) first') + ': X and Y home, then the nozzle taps here to find Z.', cmd: 'G28', label: 'Home all axes', next: 'Then the head is drawn on the map and every action here is available.' };
      else a = { title: 'Z homing spot', text: (act >= 0 ? 'T' + act + ' taps' : 'Picks up T' + ref + ', then it taps') + ' the spot and compares the contact with its saved Z offset. Nothing is saved.',
        cmd: (act >= 0 ? '' : 'T' + ref + '\n') + 'TOOL_Z_MEASURE', label: 'Check Z with T' + (act >= 0 ? act : ref), next: 'Far off: clean the tip and check again, or measure the Z offsets (Help, The first layer is too high or low on one tool).' };
    } else if (id === 'head') {
      a = act >= 0 && INDX.single() ? { title: 'The head, T' + act + ' on', text: 'Single tool: T' + act + ' comes off by hand. The latch opens, so hold the tool.', cmd: 'INDX_RELEASE_TOOL_BY_HAND', label: 'Take it off by hand', alt: ['State of the head', 'INDX_STATUS'] }
        : act >= 0 ? { title: 'The head, T' + act + ' on', text: 'Park drives T' + act + ' into its dock: the head ends empty.', cmd: 'PARK_TOOL', label: 'Park T' + act, next: 'Or click a dock to change straight to that tool.', alt: ['State of the head', 'INDX_STATUS'] }
        : INDX.single() ? { title: 'The head, empty', text: 'Single tool: the tool goes on the head by hand. Hold it on the head and run INDX_SEAT_TOOL_BY_HAND TOOL=' + ref + ' in the console: the latch locks on it.', cmd: 'INDX_STATUS', label: 'State of the head' }
        : { title: 'The head, empty', text: 'Click a dock on the map to pick up that tool.', cmd: 'INDX_STATUS', label: 'State of the head', next: 'A tool on the head that INDX does not know about: Help, The head does not match what INDX thinks.' };
    }
    if (!a) return;
    box.textContent = '';
    box.hidden = false;
    box.appendChild(Object.assign(document.createElement('h3'), { textContent: a.title }));
    box.appendChild(Object.assign(document.createElement('p'), { textContent: a.text }));
    var row = document.createElement('div');
    row.className = 'row';
    if (a.cmd) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'primary'; b.textContent = a.label; b.setAttribute('data-cmd', a.cmd);
      if (printing && !/^INDX_STATUS/.test(a.cmd)) b.disabled = true;
      (function (cmd) {
        b.addEventListener('click', function (ev) {
          var pr = /printing|paused/.test(((INDX.state.print_stats || {}).state) || '');
          if (pr && !/^INDX_STATUS/.test(cmd)) { ev.stopPropagation(); }
        });
      }(a.cmd));
      row.appendChild(b);
    }
    if (a.alt) {
      var ab = document.createElement('button');
      ab.type = 'button'; ab.textContent = a.alt[0]; ab.setAttribute('data-cmd', a.alt[1]);
      if (printing && !/^INDX_STATUS/.test(a.alt[1])) ab.disabled = true;
      (function (cmd) {
        ab.addEventListener('click', function (ev) {
          var pr = /printing|paused/.test(((INDX.state.print_stats || {}).state) || '');
          if (pr && !/^INDX_STATUS/.test(cmd)) { ev.stopPropagation(); }
        });
      }(a.alt[1]));
      row.appendChild(ab);
    }
    if (a.tab) {
      var tb = document.createElement('button');
      tb.type = 'button'; tb.textContent = 'Open the ' + $(a.tab).textContent + ' tab';
      tb.addEventListener('click', function () { $(a.tab).click(); window.scrollTo(0, 0); });
      row.appendChild(tb);
    }
    var cb = document.createElement('button');
    cb.type = 'button'; cb.textContent = 'Close';
    cb.addEventListener('click', function () { mapHit = null; box.hidden = true; });
    row.appendChild(cb);
    box.appendChild(row);
    if (a.next) box.appendChild(Object.assign(document.createElement('p'), { className: 'hint', textContent: a.next }));
    if (printing) box.appendChild(Object.assign(document.createElement('p'), { className: 'hint', textContent: 'A print is running: this waits until it has finished.' }));
  }
  function mapPick(e) {
    var g = e.target.closest && e.target.closest('[data-hit]');
    if (!g) return;
    if (e.type === 'keydown') { if (e.key !== 'Enter' && e.key !== ' ') return; e.preventDefault(); }
    mapAct(g.getAttribute('data-hit'));
    $('t-map-act').scrollIntoView({ block: 'nearest' });
  }
  $('t-map').addEventListener('click', mapPick);
  $('t-map').addEventListener('keydown', mapPick);
  var mapSig = '';
  function mapActRefresh(state) {
    if (!mapHit) return;
    var th = state.toolhead || {}, s = JSON.stringify([active(), th.homed_axes, (state.print_stats || {}).state]);
    if (s !== mapSig) { mapSig = s; mapAct(mapHit); }
  }

  // Temperatures: 10 minutes of nozzle and bed, then the sensors chosen in
  // Settings. Seeded from Moonraker's temperature store, then a sample every 2 s.
  var HIST = 300, STEP = 2, hist = { extruder: { t: [], g: [] }, heater_bed: { t: [], g: [] } };
  function seedHistory() {
    INDX.mr.call('server.temperature_store', { include_monitors: false }).then(function (r) {
      ['extruder', 'heater_bed'].forEach(function (k) {
        var d = r && r[k];
        if (!d || !d.temperatures) return;
        var t = [], g = [];
        for (var i = 0; i < d.temperatures.length; i += STEP) { t.push(d.temperatures[i]); g.push(d.targets ? d.targets[i] : null); }
        hist[k] = { t: t.slice(-HIST), g: g.slice(-HIST) };
      });
    }, function () {});
  }
  function drawChart() {
    V.chart($('t-chart'), [
      { name: 'Nozzle', cls: 'v-noz', values: hist.extruder.t, targets: hist.extruder.g },
      { name: 'Bed', cls: 'v-bed', values: hist.heater_bed.t, targets: hist.heater_bed.g }
    ], STEP, 'Nozzle and bed temperature, last ' + Math.max(1, Math.round(hist.extruder.t.length * STEP / 60)) + ' minutes');
  }
  setInterval(function () {
    var st = INDX.state;
    ['extruder', 'heater_bed'].forEach(function (k) {
      var o = st[k];
      if (!o || o.temperature == null) return;
      hist[k].t.push(o.temperature); hist[k].g.push(o.target || 0);
      if (hist[k].t.length > HIST) { hist[k].t.shift(); hist[k].g.shift(); }
    });
    if (!document.hidden && !$('panel-indx').hidden) drawChart();
  }, STEP * 1000);

  var prefs = { hidden: null };   // sensor names not shown (Moonraker DB, indx/telemetry)
  function defaultHidden(name) { return /model|pressure.?advance/i.test(name); }
  function shown(k) {
    var n = k.replace(/^temperature_(sensor|fan) /, '');
    return prefs.hidden ? prefs.hidden.indexOf(n) < 0 : !defaultHidden(n);
  }
  // A reading no thermistor gives: missing, or outside -40..400 °C (an
  // open or shorted sensor, or a conversion that does not apply)
  function validT(t) { return t != null && !isNaN(t) && t >= -40 && t <= 400; }
  // The INDX head's own sensors, MCU sensors and the heater model's figures:
  // kept for
  // support under Diagnostics, with a short label. Others (a chamber,
  // say) stay at the top with the nozzle and the bed.
  var INTERNAL = {
    board: 'INDX board', bracket: 'head bracket', nozzle_ref: 'INDX internal',
    sensor: 'INDX internal', szp: 'INDX internal', model: 'heater model', model_delta: 'heater model, difference'
  };
  function temps(state) {
    var rows = [], diag = [];
    function heat(label, o) {
      if (!o) return;
      var t = o.temperature == null ? null : +o.temperature;
      // never hidden: a nozzle or bed without a valid reading is a fault
      if (!validT(t)) { rows.push([label, (t == null ? 'no reading' : f(t, 1, ' °C')), 'not a valid reading: check the sensor and its wiring']); return; }
      rows.push([label, f(t, 1, ' °C') + (o.target > 0 ? ' → ' + f(o.target, 0, ' °C') : ' (off)') + (o.power != null ? ', heater ' + Math.round(o.power * 100) + ' %' : ''), '']);
    }
    heat('Nozzle', state.extruder);
    heat('Bed', state.heater_bed);
    var keys = Object.keys(state).filter(function (k) { return /^(temperature_sensor|temperature_fan) /.test(k); }).sort();
    var types = (INDX.cfg || {}).sensorTypes || {};
    var others = keys.filter(function (k) { return types[k] !== 'temperature_mcu' && !defaultHidden(k); })
      .map(function (k) { return +state[k].temperature; }).filter(validT);
    var hottest = others.length ? Math.max.apply(null, others) : null;
    keys.filter(shown).forEach(function (k) {
      var n = k.replace(/^temperature_(sensor|fan) /, ''), t = state[k].temperature == null ? null : +state[k].temperature, note = '';
      var internal = INTERNAL.hasOwnProperty(n) || types[k] === 'temperature_mcu';
      var label = n.replace(/_/g, ' ') + (INTERNAL[n] && INTERNAL[n] !== n ? ' (' + INTERNAL[n] + ')' : '');
      // An MCU's own sensor reading far above every other sensor on a cold
      // machine is a stuck reading, not heat [EL-UI-011]
      if (types[k] === 'temperature_mcu' && hottest != null && t > 80 && t - hottest > 40 && !((state.extruder || {}).target > 0)) {
        note = 'looks wrong: far above every other sensor. FIRMWARE_RESTART clears it';
      }
      var ok = validT(t);
      if (!ok) note = 'not a valid temperature';
      (internal || !ok ? diag : rows).push([label, t == null ? 'no reading' : f(t, 1, ' °C'), note]);
    });
    if (!changed('temps', [rows, diag])) return;
    function fill(dl, list) {
      dl.textContent = '';
      list.forEach(function (r) {
        var d = document.createElement('div'), dt = document.createElement('dt'), dd = document.createElement('dd');
        dt.textContent = r[0]; dd.textContent = r[1];
        if (r[2]) { d.className = 'warn'; dd.textContent = r[1] + ' (' + r[2] + ')'; }
        d.appendChild(dt); d.appendChild(dd); dl.appendChild(d);
      });
    }
    fill($('t-temps'), rows);
    fill($('t-temps-diag-list'), diag);
    $('t-temps-diag').hidden = !diag.length;
    var bad = diag.filter(function (r) { return r[2]; }).length;
    setText('t-temps-diag-n', diag.length + ' sensor' + (diag.length === 1 ? '' : 's') + (bad ? ', ' + bad + ' not reading right' : ''));
  }
  document.getElementById('sensors-default').addEventListener('click', function () {
    prefs.hidden = null;
    sigs.temps = null; sigs.setsens = null;
    INDX.mr.dbSet('telemetry', prefs).catch(function () {});
    render(INDX.state);
  });
  function settingsSensors(state) {
    var box = $('set-sensors');
    if (!box) return;
    var keys = Object.keys(state).filter(function (k) { return /^(temperature_sensor|temperature_fan) /.test(k); }).sort();
    if (!changed('setsens', [keys, prefs.hidden])) return;
    box.textContent = '';
    keys.forEach(function (k) {
      var n = k.replace(/^temperature_(sensor|fan) /, '');
      var l = document.createElement('label'), c = document.createElement('input');
      c.type = 'checkbox'; c.checked = shown(k);
      c.addEventListener('change', function () {
        var hid = prefs.hidden ? prefs.hidden.slice() : keys.map(function (x) { return x.replace(/^temperature_(sensor|fan) /, ''); }).filter(defaultHidden);
        hid = hid.filter(function (x) { return x !== n; });
        if (!c.checked) hid.push(n);
        prefs.hidden = hid;
        sigs.temps = null;
        INDX.mr.dbSet('telemetry', prefs).catch(function () {});
        render(INDX.state);
      });
      l.appendChild(c); l.appendChild(document.createTextNode(' ' + n.replace(/_/g, ' ')));
      box.appendChild(l);
    });
  }

  // Load cell: the seat reading on a gauge with the good / OK / check zones
  function loadCell(state) {
    var tp = INDX.macro('TOOL_POSITIONS'), act = active(), g = INDX.seatGrams();
    var min = +tp.home_min_force_g || 590, rmin = +tp.seat_ref_min_g || 1185, rmax = +tp.seat_ref_max_g || 1775;
    var max = +tp.seat_max_g || 3000, emax = +tp.empty_ref_max_g || 150, top = Math.max(3500, max + 500);
    var zones = act >= 0
      ? [{ from: 0, to: min, cls: 'v-z-bad' }, { from: min, to: rmin, cls: 'v-z-ok' }, { from: rmin, to: rmax, cls: 'v-z-good' }, { from: rmax, to: max, cls: 'v-z-ok' }, { from: max, to: top, cls: 'v-z-bad' }]
      : [{ from: 0, to: emax, cls: 'v-z-good' }, { from: emax, to: min, cls: 'v-z-ok' }, { from: min, to: top, cls: 'v-z-bad' }];
    // the same zero as the rating (app.js): the last pickup's empty head,
    // not the calibration's, which drifts [EL-UI-006]
    var store = INDX.macro('_INDX_LC_STORE'), e0 = +(store.empty_g || 0);
    var rel = (g == null || !e0) ? null : g - e0;
    var val = rel == null ? null : Math.round(Math.abs(rel) / 10) * 10;
    if (changed('lc', [zones, val])) V.gauge($('t-gauge'), zones, val, top, 'Load cell reading against the ' + (act >= 0 ? 'seated tool' : 'empty head') + ' ranges');
    setText('t-lc', 'Seat: ' + (act >= 0 ? 'T' + act + ' on the head' + (rel == null ? '' : ', ' + Math.round(Math.abs(rel)) + ' g') + '. ' : 'head empty. ') + INDX.lcShort());
    var lc = state.load_cell_probe || {};
    // live: the same zero as the seat (the last pickup's empty head), signed,
    // on a log scale around -1480 g, the neutral preload with a tool on
    var lv = rel != null ? rel : g, fv = lv == null ? null : Math.round(lv / 10) * 10;
    var LIVE = { lo: -8000, hi: 2500, center: -1480, k: 150, ticks: [-8000, -3000, -1480, 0, 2500] };
    if (changed('lclive', [fv])) V.live($('t-gauge-live'), fv, LIVE, 'Live load cell reading against the empty head');
    setText('t-lc-live', 'Live: ' + (fv == null ? 'no reading.' : (fv > 0 ? '+' : '') + fv + ' g ' + (rel != null ? 'against the empty head' : 'against the calibration (no empty-head reading yet, the zero may be off)') +
      (fv < LIVE.lo || fv > LIVE.hi ? ', off the scale' : '') + '.'));
    setText('t-lc-debug', (rel == null ? 'Load cell: not rated until the next tool change (it needs an empty-head reading from a pickup)' : 'Load cell: ' + Math.round(rel) + ' g against the last empty-head reading') +
      (g == null ? '.' : ' (raw: ' + Math.round(g) + ' g against the calibration' + (lc.force_g != null ? ', ' + Math.round(lc.force_g) + ' g since the last tare' : '') + ').'));
  }

  // Tools: one tile each. What is loaded, where it is, its offsets, and
  // what needs attention, with the everyday actions for that tool.
  function toolInfo(i) {
    var v = INDX.sv(), tp = INDX.macro('TOOL_POSITIONS'), cal = v.indx_cal || {}, act = active(), ref = INDX.ref();
    var noHeat = (tp.no_heat_tools || []).indexOf(i) >= 0;
    var mat = v['t' + i + '_material'], temp = +v['t' + i + '_temp'] || 0, col = v['t' + i + '_color'] || '';
    var warn = [], info = [];
    // heater model values stay with a tool after an unload: they say nothing
    // about whether filament is in it, only the material record does
    if (noHeat) info.push('Tool without heating');
    else if (mat == null) warn.push('Not recorded: Record only says what is in it (or Mark empty)');
    if (+v['t' + i + '_misload']) warn.push('Marked after a misload: pull the filament out before its next use (Load, or Record or Mark empty, clears it)');
    // the reference tool has no offsets to measure: an old saved mark for it is ignored
    if (i !== ref && (cal.redo_z || []).indexOf(i) >= 0) warn.push('Z offset to redo');
    if (i !== ref && (cal.redo_xy || []).indexOf(i) >= 0) warn.push('XY offset to redo');
    var chk = ((cal.check_z || []).indexOf(i) >= 0) || ((cal.check_xy || []).indexOf(i) >= 0);
    if (chk) info.push(i === ref ? 'New reference: the other tools moved by its offset. A quick check is recommended' : 'Offsets came back with this tool from storage. A quick check is recommended');
    if (i !== ref && v['t' + i + '_offset_x'] == null && v['t' + i + '_offset_y'] == null) warn.push('No XY offset yet');
    if (i !== ref && v['t' + i + '_offset_z'] == null) warn.push('No Z offset yet');
    if (+v['t' + i + '_dock_new']) info.push('New dock: the first pickup and park run at 20 % speed');
    // the clean flag (t<n>_clean): set by a checked clean, gone once heated above its filament's Tg
    if (!noHeat) info.push(+v['t' + i + '_clean'] === 1 ? 'Tip clean' + (v['t' + i + '_clean_note'] ? ' (' + v['t' + i + '_clean_note'] + ')' : '') : 'Tip needs cleaning');
    if (+v['t' + i + '_retracted'] > 0) info.push('Retracted ' + (+v['t' + i + '_retracted']).toFixed(1) + ' mm: the next prime refills it');
    var sc = INDX.macro('_INDX_SEAT_CHECK');
    if (i === act && sc.ok != null && !+sc.ok && sc.force_g != null) warn.push('Last seat check failed (' + Math.round(sc.force_g) + ' g)');
    var since = mat && v['t' + i + '_load_tc'] != null ? (+v.toolchange_count || 0) - (+v['t' + i + '_load_tc']) : null;
    var nz = v['t' + i + '_nozzle'];
    if (!noHeat && nz == null) info.push('Nozzle size not set');
    // filament use: the saved totals plus this print so far (saved when it ends)
    var name = v['t' + i + '_name'] || '', rec = (v.indx_tools_db || {})[name] || {};
    var live = (INDX.macro('_INDX_FIL_USE').use || {})[String(i)] || [0, 0];
    var lim = +INDX.macro('_INDX_TOOLS').abrasive_limit || 1000;
    var usedG = (+rec.g || 0) + (+live[0] || 0), abG = (+rec.ab || 0) + (+live[1] || 0);
    var picks = (+rec.tc || 0) + (+((INDX.macro('_INDX_FIL_USE').picks || {})[String(i)]) || 0);
    var abrasive = !noHeat && !!+v['t' + i + '_abrasive'] && !!mat;
    var due = !noHeat && abG >= lim;
    if (due) warn.push('Over ' + kg(lim) + ' of abrasive filament since the last nozzle inspection (' + kg(abG) + '): check the nozzle for wear');
    var spool = +v['t' + i + '_spool'] || 0;
    // its own heater model and when, else its nozzle kind's [EL-UI-048]
    var hm = noHeat ? null : window.INDXToolEdit.heaterModel(i, window.INDXToolEdit.ctx());
    if (hm) info.push(hm.text);
    return {
      hm: hm,
      used: usedG, ab: abG, picks: picks, abrasive: abrasive, due: due, spool: INDX.macro('_INDX_TOOLS').spool_sync !== 'off' ? spool : 0,
      i: i, on: i === act, noHeat: noHeat, nozzle: nz == null ? null : +nz, cht: !!+v['t' + i + '_cht'] && +nz >= 0.4, name: v['t' + i + '_name'] || '',
      mat: noHeat ? 'without heating' : mat == null ? 'not recorded' : mat === '' ? 'empty' : mat + (temp ? ' ' + temp + ' °C' : ''),
      empty: mat === '', color: /^[0-9a-f]{6}$/i.test(col) ? '#' + col : null,
      isRef: i === ref,
      offs: i === ref ? 'reference: every offset is measured against it' : 'X ' + sgn(+v['t' + i + '_offset_x'] || 0, 3) + '  Y ' + sgn(+v['t' + i + '_offset_y'] || 0, 3) + '  Z ' + sgn(+v['t' + i + '_offset_z'] || 0, 3),
      since: since, warn: warn, info: info
    };
  }
  function kg(g) { return g >= 1000 ? (g / 1000).toFixed(2) + ' kg' : Math.round(g) + ' g'; }
  // Tool properties, edited in each tile's fold: which tool is in the dock
  // (picked from the tool library, or a new one: INDX_TOOL_REACTIVATE /
  // INDX_TOOL_NEW, the same swap as before), kind (nozzle tool or tool
  // without heating), and for a nozzle tool the nozzle size, material,
  // temperature and color; the name, note, offsets and the rest of the
  // shared field list (tooledit.js) are edited here and in Settings, Tool library.
  // Changes wait in toolEdit until the card's Save; a swap asks first.
  var TE = window.INDXToolEdit;
  var NOZZLES = [0.25, 0.4, 0.5, 0.6, 0.8, 1.0], toolEdit = {}, propsOpen = {};
  function edits() { return Object.keys(toolEdit).filter(function (t) { return Object.keys(toolEdit[t]).length; }); }
  // a library tool picked for two docks: one tool cannot go in both
  function swapClash() {
    var seen = {}, clash = null;
    edits().forEach(function (t) {
      var sw = toolEdit[t].swap;
      if (!sw || sw.isNew) return;
      if (seen[sw.name] != null) clash = { name: sw.name, a: seen[sw.name], b: +t };
      else seen[sw.name] = +t;
    });
    return clash;
  }
  // the commands of every change, from the shared plan (tooledit.js): the
  // same checks and commands as the Tool library. A swapped dock keeps only
  // what belongs to the dock itself. Any error refuses the whole save.
  function planAll() {
    var ed = {}, sw = {};
    edits().forEach(function (t) {
      var o = {};
      Object.keys(toolEdit[t]).forEach(function (k) { if (k !== 'swap') o[k] = toolEdit[t][k]; });
      ed[t] = o;
      if (toolEdit[t].swap) sw[t] = true;
    });
    return TE.plan(ed, TE.ctx(), { swapped: sw });
  }
  function propsSave() {
    var k = edits().length, clash = swapClash(), pl = k ? planAll() : { errors: [], skipped: [] }, errs = pl.errors;
    // a change a print locks is left out of the save and says so [EL-SET-061]
    var held = TE.heldNote(pl.skipped);
    $('tt-save').disabled = !k || !!clash || errs.length > 0;
    $('tt-msg').textContent = (clash ? clash.name + ' is picked for both T' + clash.a + ' and T' + clash.b + ': one tool fits one dock. Pick another tool for one of them before saving.'
      : errs.length ? 'Not saved yet: ' + errs.map(function (x) { return x.msg; }).join(' ')
      : k ? 'Changes to ' + k + ' tool' + (k === 1 ? '' : 's') + ' not saved yet.' : '') + (held && !clash && !errs.length ? ' ' + held : '');
  }
  INDX.unsaved.register('Tools', $('tt-save'));
  function swapCmd(i, sw) {
    return sw.isNew ? 'INDX_TOOL_NEW TOOL=' + i + (sw.name ? ' NAME="' + sw.name + '"' : '') : 'INDX_TOOL_REACTIVATE TOOL=' + i + ' NAME="' + sw.name + '"';
  }
  function swapDialog() {
    if (swapClash() || planAll().errors.length) return null;
    var v = INDX.sv(), ref = INDX.ref(), lines = [];
    edits().forEach(function (t) {
      var sw = toolEdit[t].swap, i = +t;
      if (!sw) return;
      var cur = v['t' + i + '_name'] || 'the tool in T' + i;
      lines.push('T' + i + ': ' + (sw.isNew ? 'a new tool' + (sw.name ? ', ' + sw.name + ',' : '') + ' goes in, empty: its offsets are marked to measure' + (i === ref ? ' (the reference dock: every tool\'s)' : '') + ' and its lock force is not calibrated yet.'
        : sw.name + ' goes in with its own offsets and lock data (a quick check is recommended).') + ' ' + cur + ' goes to the tool library with its totals, offsets and lock data.');
    });
    if (!lines.length) return null;
    return { title: 'Put ' + (lines.length === 1 ? 'this tool in its dock' : 'these tools in their docks') + '?', text: lines.join(' '), ok: 'Swap' };
  }
  INDX.confirmClick($('tt-save'), function () {
    if (swapClash()) { propsSave(); return; }
    var cmds = [];
    // refused whole: nothing is sent when any change is wrong
    var p = planAll();
    if (p.errors.length) { propsSave(); return; }
    edits().forEach(function (t) { if (toolEdit[t].swap) cmds.push(swapCmd(+t, toolEdit[t].swap)); });
    cmds = cmds.concat(p.cmds);
    // what a print locks stays typed and marked as not saved; the rest is saved
    var keep = {};
    p.skipped.forEach(function (x) { (keep[x.tool] = keep[x.tool] || {})[x.key] = toolEdit[x.tool][x.key]; });
    if (!cmds.length) { toolEdit = keep; sigs.tiles = null; propsSave(); return; }
    INDX.run(cmds.join('\n')).then(function () { toolEdit = keep; sigs.tiles = null; propsSave(); render(INDX.state); });
  }, { dialog: swapDialog });
  // A dock's position and where it came from: the shared one (tooledit.js)
  function dockOf(i) { return TE.dock(i, TE.ctx()); }
  function field(label, ctl) {
    var w = document.createElement('div'), l = document.createElement('label');
    w.className = 'prop';
    l.textContent = label; l.htmlFor = ctl.id;
    w.append(l, ctl);
    return w;
  }
  function props(t) {
    var cx = TE.ctx(), v = cx.v, cu = TE.cur(t.i, cx), e = toolEdit[t.i] || (toolEdit[t.i] = {});
    var det = document.createElement('details');
    det.className = 'tool-props';
    det.open = !!propsOpen[t.i];
    det.addEventListener('toggle', function () { propsOpen[t.i] = det.open; });
    var sum = document.createElement('summary');
    sum.textContent = 'Tool properties';
    det.appendChild(sum);
    var errP = Object.assign(document.createElement('p'), { className: 'hint tool-err' });
    errP.setAttribute('role', 'status');
    function changed() {
      det.classList.toggle('changed', Object.keys(e).length > 0);
      var one = {}, o = {};
      Object.keys(e).forEach(function (k) { if (k !== 'swap') o[k] = e[k]; });
      one[t.i] = o;
      errP.textContent = TE.plan(one, TE.ctx(), e.swap ? { swapped: one } : {}).errors.map(function (x) { return x.msg; }).join(' ');
      propsSave();
    }
    // a typed value that is the saved one is no change
    function set(k, raw) { if (TE.entry(t.i, k, raw, TE.ctx()).same) delete e[k]; else e[k] = raw; changed(); }
    function has(k) { return Object.prototype.hasOwnProperty.call(e, k); }
    // what a field shows: what was typed and not saved yet, else the saved value
    function rv(k) { return has(k) ? e[k] : typeof cu[k] === 'boolean' ? cu[k] : TE.text(k, cu[k]); }
    function unit(w, k) { var f = TE.FIELDS.filter(function (x) { return x.key === k; })[0]; if (f.unit) w.appendChild(Object.assign(document.createElement('span'), { className: 'unit', textContent: f.unit })); }
    function hint(w, k) { var h = TE.hint(k, cx); if (h) w.appendChild(Object.assign(document.createElement('span'), { className: 'hint', textContent: h })); }
    function label(k) { return TE.FIELDS.filter(function (x) { return x.key === k; })[0].label; }
    // one number or text input of the list
    function typed(k, type, attrs) {
      var inp = document.createElement('input');
      inp.type = type; inp.id = 'tp-' + k + '-' + t.i; inp.value = rv(k);
      Object.keys(attrs || {}).forEach(function (a) { inp.setAttribute(a, attrs[a]); });
      inp.addEventListener('input', function () { set(k, inp.value); });
      return inp;
    }
    function checkbox(k) {
      var inp = document.createElement('input');
      inp.type = 'checkbox'; inp.id = 'tp-' + k + '-' + t.i; inp.checked = !!rv(k);
      inp.addEventListener('change', function () { set(k, inp.checked); });
      var w = field(label(k), inp);
      w.classList.add('prop-check');
      hint(w, k);
      return w;
    }

    // the tool in this dock: the one there now, one from the library, or a new one
    var db = v.indx_tools_db || {}, curName = cu.name;
    var stored = Object.keys(db).filter(function (k) { return +db[k].slot < 0; }).sort();
    var who = document.createElement('select');
    who.id = 'tp-who-' + t.i;
    [['', curName ? curName + ' (in this dock now)' : 'The tool in this dock now']].concat(stored.map(function (k) {
      var r = db[k];
      return ['lib:' + k, k + ' (library, used ' + kg(+r.g || 0) + (r.nz ? ', ' + r.nz + ' mm' : '') + ')'];
    })).concat([['new', 'New tool…']]).forEach(function (o) { var op = document.createElement('option'); op.value = o[0]; op.textContent = o[1]; who.appendChild(op); });
    var newName = document.createElement('input');
    newName.type = 'text'; newName.id = 'tp-newname-' + t.i; newName.maxLength = 20; newName.placeholder = 'Name (or random)';
    newName.setAttribute('aria-label', 'Name of the new tool in T' + t.i);
    who.value = e.swap ? (e.swap.isNew ? 'new' : 'lib:' + e.swap.name) : '';
    newName.value = e.swap && e.swap.isNew ? e.swap.name || '' : '';
    newName.hidden = who.value !== 'new';
    var wf = field('Tool in T' + t.i, who);
    wf.appendChild(newName);
    var whoHint = Object.assign(document.createElement('span'), { className: 'hint' });
    wf.appendChild(whoHint);
    det.appendChild(wf);
    det.appendChild(errP);
    // the containers of the fields: what is about the tool in the dock (name,
    // note, kind), what only a nozzle tool has, its offsets, and the dock
    var top = document.createElement('div'), hot = document.createElement('div'), offs = document.createElement('div'), ds = document.createElement('div');
    hot.className = 'props-hot';
    ds.className = 'props-swap';
    var kind = null;
    function layout() {
      var heatedNow = has('heated') ? e.heated : cu.heated, sw = !!who.value;
      top.hidden = sw; offs.hidden = sw; hot.hidden = sw || !heatedNow;
    }
    function pickSync() {
      var val = who.value;
      newName.hidden = val !== 'new';
      if (!val) delete e.swap;
      else if (val === 'new') e.swap = { isNew: true, name: newName.value.trim().replace(/"/g, '') };
      else e.swap = { name: val.slice(4) };
      whoHint.textContent = !val ? 'Rename it below. Pick another tool when you put a different one in this dock.'
        : (curName || 'The tool now in this dock') + ' goes to the tool library with its totals, offsets and lock data. ' +
          (val === 'new' ? 'A new tool starts empty (no filament recorded), and needs its offsets measured' + (t.isRef ? ' (in the reference dock: every tool does)' : '') + ' and its lock force calibrated.' : val.slice(4) + ' brings its own. Save puts it in, after asking.');
      layout();
      changed();
    }
    who.addEventListener('change', function () { pickSync(); if (who.value === 'new') newName.focus(); });
    newName.addEventListener('input', pickSync);

    // One widget for each field of the shared list (INDXToolEdit.FIELDS), each
    // put in its container; a field without one stops the interface at load
    var FW = {};
    FW.name = function () {
      var inp = typed('name', 'text', { maxlength: '20', placeholder: 'Name', spellcheck: 'false', autocomplete: 'off' });
      top.appendChild(field(label('name'), inp));
    };
    FW.note = function () {
      var inp = typed('note', 'text', { maxlength: '60', placeholder: 'Note', spellcheck: 'false', autocomplete: 'off' });
      // no record yet: _INDX_TOOLS_NAME_ALL makes one
      if (!cu.name || !(cu.name in db)) inp.disabled = true;
      var w = field(label('note'), inp);
      hint(w, 'note');
      top.appendChild(w);
    };
    FW.heated = function () {
      kind = document.createElement('select');
      kind.id = 'tp-kind-' + t.i;
      [['1', 'Nozzle tool (heated)'], ['0', 'Tool without heating (pen, cutter)']].forEach(function (o) { var op = document.createElement('option'); op.value = o[0]; op.textContent = o[1]; kind.appendChild(op); });
      kind.value = (has('heated') ? e.heated : cu.heated) ? '1' : '0';
      kind.setAttribute('data-plock', 'heated');   // locked in a print when the settings say so (app.js)
      kind.addEventListener('change', function () { set('heated', kind.value === '1'); layout(); });
      top.appendChild(field(label('heated'), kind));
    };
    // nozzle: sizes to pick, or a custom one
    var nz = document.createElement('select'), cust = document.createElement('input'), chw = null;
    function chtShown() {
      if (!chw) return;
      var sz = nz.value === 'custom' ? parseFloat(cust.value) : parseFloat(nz.value);
      chw.hidden = !(sz >= 0.4);
    }
    FW.nozzle = function () {
      nz.id = 'tp-nozzle-' + t.i;
      [['', 'not set']].concat(NOZZLES.map(function (d) { return [String(d), d + ' mm']; })).concat([['custom', 'Custom']]).forEach(function (o) {
        var op = document.createElement('option'); op.value = o[0]; op.textContent = o[1]; nz.appendChild(op);
      });
      cust.type = 'number'; cust.min = '0.1'; cust.max = '2'; cust.step = '0.05'; cust.inputMode = 'decimal'; cust.placeholder = 'mm';
      cust.setAttribute('aria-label', 'T' + t.i + ' custom nozzle size, mm');
      var nzs = String(rv('nozzle'));
      if (nzs === '') { nz.value = ''; cust.hidden = true; }
      else if (NOZZLES.indexOf(+nzs) >= 0) { nz.value = String(+nzs); cust.hidden = true; }
      else { nz.value = 'custom'; cust.value = nzs; cust.hidden = false; }
      nz.addEventListener('change', function () {
        cust.hidden = nz.value !== 'custom';
        if (nz.value === 'custom') { cust.focus(); set('nozzle', cust.value); }
        else set('nozzle', nz.value);
        chtShown();
      });
      cust.addEventListener('input', function () { set('nozzle', cust.value); chtShown(); });
      var w = field(label('nozzle'), nz); w.appendChild(cust);
      hot.appendChild(w);
    };
    // CHT (three-channel high flow) exists from 0.4 mm up
    FW.cht = function () {
      chw = checkbox('cht');
      hot.appendChild(chw);
      chtShown();
    };
    FW.spool = function () {
      if (!TE.editable('spool', t.i, cx)) return;
      var sync = cx.tools.spool_sync, sp = typed('spool', 'number', { min: '0', step: '1', inputmode: 'numeric', placeholder: 'none' });
      var spw = field(label('spool'), sp);
      hint(spw, 'spool');
      if (sync === 'spoolman') {
        // fill material, color and temperature from the spool in Spoolman
        var fill = document.createElement('button');
        fill.type = 'button'; fill.textContent = 'Fill from Spoolman';
        var fmsg = document.createElement('span'); fmsg.className = 'hint';
        fill.addEventListener('click', function () {
          var id = parseInt(sp.value, 10), pre = cx.presets;
          if (!id) { fmsg.textContent = 'Type the spool ID first.'; return; }
          fmsg.textContent = 'Asking Spoolman…';
          fetch(INDX.mr.httpBase() + '/server/spoolman/proxy', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ request_method: 'GET', path: '/v1/spool/' + id }) })
            .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
            .then(function (j) {
              var s = j.result && (j.result.response || j.result), f = (s && s.filament) || {};
              if (!s || !f.material) throw new Error('no such spool');
              var m = String(f.material).toUpperCase().replace(/^PET$/, 'PETG'), base = m.split(/[-+ \/_]/)[0];
              var key = pre[m] ? m : pre[base] ? base : null;
              var matEl = $('tp-mat-' + t.i), tempEl = $('tp-temp-' + t.i), colEl = $('tp-color-' + t.i), abEl = $('tp-abrasive-' + t.i);
              if (key) { matEl.value = key; set('mat', key); }
              var tt = f.settings_extruder_temp || (key && pre[key].temp);
              if (tt) { tempEl.value = tt; set('temp', String(tt)); }
              if (f.color_hex) { var hx = String(f.color_hex).slice(0, 6).toLowerCase(); colEl.value = '#' + hx; set('color', hx); }
              if (/CF|GF/.test(m)) { abEl.checked = true; set('abrasive', true); }
              fmsg.textContent = (f.vendor && f.vendor.name ? f.vendor.name + ' ' : '') + (f.name || f.material) + (s.remaining_weight != null ? ', ' + Math.round(s.remaining_weight) + ' g left' : '') +
                (key ? '. Filled in: Save keeps it.' : '. ' + f.material + ' is not a filament preset: add it in Settings first.');
            })
            .catch(function (e) { fmsg.textContent = 'Spoolman: ' + e.message + '.'; });
        });
        var frow = document.createElement('div'); frow.className = 'row'; frow.append(fill, fmsg);
        spw.appendChild(frow);
      }
      hot.appendChild(spw);
    };
    // extra purge at every tool change, for a filament that starts badly
    FW.purgex = function () {
      var w = field(label('purgex'), typed('purgex', 'number', { min: '0', max: '20', step: '0.5', inputmode: 'decimal' }));
      unit(w, 'purgex'); hint(w, 'purgex');
      hot.appendChild(w);
    };
    // the tool's own refill adjustment after a purge station visit; without
    // its own: the printer's default (_TC_INFILL refill_adj_mm)
    FW.refadj = function () {
      var w = field(label('refadj'), typed('refadj', 'number', { min: '-5', max: '5', step: '0.1', inputmode: 'decimal' }));
      unit(w, 'refadj'); hint(w, 'refadj');
      hot.appendChild(w);
    };
    // the tool's own park total; empty: the printer's (Settings), saved as -1
    FW.parkret = function () {
      var glPr = +cx.infill.park_retract_mm;
      var w = field(label('parkret'), typed('parkret', 'number', { min: '0', max: '15', step: '0.5', inputmode: 'decimal', placeholder: isNaN(glPr) ? 'Settings' : String(glPr) }));
      unit(w, 'parkret'); hint(w, 'parkret');
      hot.appendChild(w);
    };
    FW.mat = function () {
      var pre = cx.presets, mat = document.createElement('select');
      mat.id = 'tp-mat-' + t.i;
      var keys = Object.keys(pre);
      if (cu.mat !== 'NONE' && keys.indexOf(cu.mat) < 0) keys.push(cu.mat);
      [['NONE', 'empty']].concat(keys.map(function (k) { return [k, k]; })).forEach(function (o) {
        var op = document.createElement('option'); op.value = o[0]; op.textContent = o[1]; mat.appendChild(op);
        // empty on a tool that has a material: locked in a print (app.js)
        if (o[0] === 'NONE') { op.setAttribute('data-plock', 'empty'); op.setAttribute('data-ptool', String(t.i)); }
      });
      mat.value = has('mat') ? e.mat : cu.mat;
      mat.addEventListener('change', function () {
        set('mat', mat.value);
        if (pre[mat.value]) { $('tp-temp-' + t.i).value = pre[mat.value].temp; set('temp', String(pre[mat.value].temp)); }
      });
      hot.appendChild(field(label('mat'), mat));
    };
    FW.temp = function () {
      var w = field(label('temp'), typed('temp', 'number', { min: '150', max: '300', step: '5', inputmode: 'numeric' }));
      unit(w, 'temp');
      hot.appendChild(w);
    };
    FW.color = function () {
      var col = document.createElement('input');
      col.type = 'color'; col.id = 'tp-color-' + t.i;
      var cc = has('color') ? e.color : cu.color;
      col.value = '#' + (cc ? String(cc).replace('#', '') : 'd71920');
      col.addEventListener('input', function () { set('color', col.value.replace('#', '').toLowerCase()); });
      hot.appendChild(field(label('color'), col));
    };
    FW.abrasive = function () {
      hot.appendChild(checkbox('abrasive'));
      var photos = ((INDX.ui && INDX.ui().photos) || {})[cu.name || ('T' + t.i)] || [];
      if (photos.length) {
        var pw = document.createElement('div'); pw.className = 'prop nozzle-photos';
        pw.appendChild(Object.assign(document.createElement('span'), { className: 'prop-label', textContent: 'Nozzle photos' }));
        photos.slice(-6).forEach(function (ph) {
          var a = document.createElement('a');
          a.href = INDX.mr.httpBase() + '/server/files/config/indx_photos/' + encodeURIComponent(ph.file);
          a.target = '_blank'; a.rel = 'noopener';
          a.textContent = new Date(ph.at * 1000).toISOString().slice(0, 10) + (ph.g ? ' (' + kg(ph.g) + ' abrasive)' : '');
          pw.appendChild(a);
        });
        hot.appendChild(pw);
      }
    };
    // the offsets: calibration results. Typed in, they are marked Manual
    // like the Setup tab's typed-in values; the reference tool has none
    function offsetField(k, axis) {
      var w = field(label(k), typed(k, 'number', { step: '0.001', inputmode: 'decimal' }));
      unit(w, k);
      offs.appendChild(w);
      return w;
    }
    function offsetFlag(axis, text) {
      var s = TE.offsetSource(t.i, cx, axis);
      offs.appendChild(Object.assign(document.createElement('span'), { className: 'src-flag src-' + s, textContent: text + ': ' + (s === 'manual' ? 'Manual' : s === 'hand' ? 'Marked by hand' : s === 'cal' ? 'Calibrated' : 'not set') }));
    }
    FW.offx = function () {
      if (t.isRef) { offs.appendChild(Object.assign(document.createElement('p'), { className: 'hint', textContent: 'Offsets: ' + TE.REF_NOTE + '.' })); return; }
      offs.appendChild(Object.assign(document.createElement('h4'), { textContent: 'Offsets' }));
      hint(offs, 'offx');
      offsetField('offx');
    };
    FW.offy = function () { if (!t.isRef) { offsetField('offy'); offsetFlag('xy', 'XY offset'); } };
    FW.offz = function () {
      if (t.isRef) return;
      hint(offs, 'offz');
      offsetField('offz'); offsetFlag('z', 'Z offset');
      offs.appendChild(Object.assign(document.createElement('p'), { className: 'hint', textContent: TE.OFFSET_NOTE }));
    };
    // the dock: its position (typed in waits for the card's Save), measure, check
    var dk = dockOf(t.i);
    ds.appendChild(Object.assign(document.createElement('h4'), { textContent: 'Dock T' + t.i }));
    ds.appendChild(Object.assign(document.createElement('p'), { className: 'hint', textContent: 'Position ' + (dk.x == null ? 'not set yet' : 'X ' + dk.x.toFixed(2) + ', Y ' + dk.y.toFixed(2)) + ' (' + dk.src + '). Measure it with the tool slid into the dock by hand, or type it in.' }));
    var dxy = document.createElement('div');
    dxy.className = 'dock-xy';
    ds.appendChild(dxy);
    FW.dockx = function () {
      var dx = typed('dockx', 'number', { step: '0.05', inputmode: 'decimal' }); dx.setAttribute('data-plock', 'dock');
      var w = field(label('dockx'), dx); unit(w, 'dockx');
      dxy.appendChild(w);
    };
    FW.docky = function () {
      var dy = typed('docky', 'number', { step: '0.05', inputmode: 'decimal' }); dy.setAttribute('data-plock', 'dock');
      var w = field(label('docky'), dy); unit(w, 'docky');
      dxy.appendChild(w);
    };
    // an ooze stopper in the dock: it stays with the dock
    FW.stopper = function () { ds.appendChild(checkbox('stopper')); };
    TE.covers('The Tools tab', Object.keys(FW));
    TE.KEYS.forEach(function (k) { FW[k](); });
    var drow = document.createElement('div');
    drow.className = 'row';
    [['Measure the dock', 'INDX_CAL_DOCK TOOL=' + t.i], ['Check the dock slowly', 'INDX_CAL_DOCK_CHECK TOOL=' + t.i]].forEach(function (b, k) {
      var bb = document.createElement('button');
      bb.type = 'button'; bb.textContent = b[0]; bb.setAttribute('data-cmd', b[1]);
      if (k === 1 && dk.x == null) bb.disabled = true;
      drow.appendChild(bb);
    });
    ds.appendChild(drow);
    ds.appendChild(Object.assign(document.createElement('p'), { className: 'hint', textContent: 'Measure: the motors go off, you slide the head into the dock with the tool on, then X and Y home; the result waits for Save. Check: the head drives slowly to just before the dock so you can see the pins line up.' }));
    chtShown();
    det.append(top, hot, offs, ds);
    pickSync();
    if (!Object.keys(e).length) det.classList.remove('changed');

    // the reference flag: Z homes on this tool, every offset is against it
    var rf = document.createElement('div');
    rf.className = 'props-swap';
    rf.appendChild(Object.assign(document.createElement('h4'), { textContent: 'Reference tool' }));
    if (t.isRef) {
      rf.appendChild(Object.assign(document.createElement('p'), { className: 'hint', textContent: 'T' + t.i + ' is the reference: Z homes on it and every tool\'s offset is measured against it.' }));
    } else if (t.noHeat) {
      rf.appendChild(Object.assign(document.createElement('p'), { className: 'hint', textContent: 'A tool without heating cannot be the reference: Z homes on the reference nozzle.' }));
    } else {
      var known = !t.warn.some(function (w) { return /offset/i.test(w); });
      rf.appendChild(Object.assign(document.createElement('p'), { className: 'hint', textContent: known
        ? 'Its offsets are known, so the other tools and the camera reference move by them: nothing needs measuring. The head must be empty.'
        : 'Its offsets are not all measured, so every dock would be marked to measure again. The head must be empty.' }));
      var mr = document.createElement('button');
      mr.type = 'button'; mr.textContent = 'Make T' + t.i + ' the reference';
      INDX.confirmClick(mr, function () { INDX.run('INDX_SET_REFERENCE TOOL=' + t.i + ' CONFIRM=1').then(function () { sigs.tiles = null; render(INDX.state); }); });
      rf.appendChild(mr);
    }
    det.appendChild(rf);
    det.classList.toggle('changed', Object.keys(e).length > 0);
    return det;
  }
  function tools() {
    var n = toolCount(), infos = [];
    for (var i = 0; i < n; i++) infos.push(toolInfo(i));
    // G48: remove stale edits for tools that no longer exist (e.g. after a restart)
    Object.keys(toolEdit).forEach(function (t) { if (+t >= n) delete toolEdit[t]; });
    // a redraw would lose what is being typed: wait while a field has focus
    var ae = document.activeElement;
    if (($('tool-tiles').contains(ae) || $('tool-stored').contains(ae) || $('dock-add').contains(ae)) && /^(INPUT|SELECT)$/.test(ae.tagName)) return;
    if (!changed('tiles', [infos, toolEdit, INDX.macro('LOAD_FILAMENT').filament_presets, INDX.sv().indx_tools_db, INDX.macro('_INDX_TOOLS').spool_sync, INDX.ref(), INDX.macro('TOOL_POSITIONS').tools, INDX.sv().indx_src, addOpen, TE.signature(TE.ctx())])) return;
    var box = $('tool-tiles');
    box.textContent = '';
    infos.forEach(function (t) {
      var d = document.createElement('article');
      d.className = 'tool-tile' + (t.on ? ' on-head' : '') + (t.warn.length ? ' has-warn' : '');
      d.setAttribute('aria-label', 'T' + t.i + (t.name ? ', ' + t.name : ''));
      var h = document.createElement('h3');
      var sw = document.createElement('span');
      sw.className = 'swatch' + (t.noHeat ? ' sw-tool' : t.color ? '' : t.empty ? ' sw-empty' : ' sw-none');
      if (t.color && !t.noHeat) sw.style.background = t.color;
      sw.setAttribute('aria-hidden', 'true');
      h.appendChild(sw);
      h.appendChild(Object.assign(document.createElement('span'), { className: 'tool-id', textContent: 'T' + t.i }));
      // the name and the Reference tag wrap among themselves, so the state
      // (docked, on the head) keeps its place at the top right
      var lbl = document.createElement('span');
      lbl.className = 'tool-label';
      if (t.name) lbl.appendChild(Object.assign(document.createElement('span'), { className: 'tool-name', textContent: t.name }));
      if (t.isRef) lbl.appendChild(Object.assign(document.createElement('span'), { className: 'ref-tag', textContent: 'Reference', title: 'Z homes on this tool and every offset is measured against it' }));
      if (lbl.childNodes.length) h.appendChild(lbl);
      var where = document.createElement('span');
      where.className = 'where';
      where.textContent = t.on ? 'on the head' : 'docked';
      h.appendChild(where);
      d.appendChild(h);
      var m = document.createElement('p');
      m.className = 'mat' + (t.empty || /not recorded/.test(t.mat) ? ' mat-none' : '');
      m.textContent = (t.nozzle && !t.noHeat ? t.nozzle + ' mm' + (t.cht ? ' CHT' : '') + ' · ' : '') + t.mat + (t.since > 0 ? ' · ' + t.since + ' tool change' + (t.since === 1 ? '' : 's') + ' since loading' : '');
      d.appendChild(m);
      var o = document.createElement('p');
      o.className = 'offs mono';
      o.textContent = t.offs;
      d.appendChild(o);
      if (t.on) {
        // filled by tileLive on every update, without redrawing the tile
        var lv = document.createElement('div');
        lv.className = 'tile-live'; lv.id = 'tile-live';
        lv.innerHTML = '<p class="tl-temp mono"></p><p class="lc-rating none"><strong class="tl-lc"></strong> <span class="tl-why"></span></p>';
        d.appendChild(lv);
      }
      if (!t.noHeat) {
        var u = document.createElement('p');
        u.className = 'use' + (t.due ? ' use-due' : '');
        u.textContent = 'Used ' + kg(t.used) + ' · ' + t.picks + ' tool change' + (t.picks === 1 ? '' : 's') + (t.ab > 0 || t.abrasive ? ' · abrasive ' + kg(t.ab) + ' since the last nozzle check' : '') + (t.spool ? ' · spool ' + t.spool : '');
        d.appendChild(u);
      }
      if (t.warn.length || t.info.length) {
        var ul = document.createElement('ul');
        ul.className = 'tool-notes';
        t.warn.forEach(function (w) { var li = document.createElement('li'); li.className = 'n-warn'; li.textContent = w; ul.appendChild(li); });
        t.info.forEach(function (w) { var li = document.createElement('li'); li.className = 'n-info'; li.textContent = w; ul.appendChild(li); });
        d.appendChild(ul);
      }
      d.appendChild(props(t));
      var row = document.createElement('div');
      row.className = 'row';
      function btn(label, cmd, cls) {
        var b = document.createElement('button');
        b.type = 'button'; b.textContent = label; b.setAttribute('data-cmd', cmd);
        b.setAttribute('aria-label', label + ' T' + t.i);
        if (cls) b.className = cls;
        row.appendChild(b);
      }
      // a single tool, no dock: it comes off by hand (the command asks first) [EL-SET-095]
      if (INDX.single()) { if (t.on) btn('Take off by hand', 'INDX_RELEASE_TOOL_BY_HAND'); }
      else if (!t.on) btn('Pick up', '_INDX_CHANGE_TOOL TOOL=' + t.i);
      else btn('Park', 'PARK_TOOL');
      // the head state was lost (a restart, a reset by mistake): record this
      // tool on the head; it asks whether it is locked on, nothing moves
      if (+(INDX.sv().active_tool != null ? INDX.sv().active_tool : -1) < 0) {
        btn('Seated', 'INDX_SEAT_TOOL_BY_HAND TOOL=' + t.i + ' LOCKED=1');
        row.lastChild.setAttribute('aria-label', 'Mark T' + t.i + ' as seated on the head');
        row.lastChild.title = 'Mark T' + t.i + ' as seated on the head (asks whether it is locked on; recording moves nothing)';
      }
      if (t.due) {
        var ib = document.createElement('button');
        ib.type = 'button'; ib.textContent = 'Nozzle inspected'; ib.setAttribute('aria-label', 'Nozzle inspected T' + t.i);
        INDX.confirmClick(ib, (function (n) { return function () { INDX.run('INDX_TOOL_INSPECTED TOOL=' + n); }; })(t.i));
        row.appendChild(ib);
      }
      if (!t.noHeat) {
        btn('Load', 'INDX_LOAD TOOL=' + t.i);
        if (!t.empty) btn('Unload', 'INDX_UNLOAD TOOL=' + t.i);
        // this tool's own heater model: INDX_CAL_HEATER fetches it like Load
        // and asks before it heats; a print locks it (printlock.js), and a
        // tool with filament is refused, so the button waits for an unload
        // [EL-UI-048]
        btn('Heater model', 'INDX_CAL_HEATER TOOL=' + t.i);
        var hb = row.lastChild;
        hb.setAttribute('aria-label', 'Calibrate the heater model of T' + t.i);
        if (t.hm && t.hm.loaded) {
          hb.disabled = true;
          hb.title = 'Unload T' + t.i + ' first: the heater model is measured on an empty tool';
        } else hb.title = 'Calibrate T' + t.i + '\'s own heater model: it asks first, then heats the nozzle in the air';
      }
      d.appendChild(row);
      box.appendChild(d);
    });
    if (n < 64) {
      var dbl = INDX.sv().indx_tools_db || {};
      addTile(box, Object.keys(dbl).filter(function (k) { return +dbl[k].slot < 0; }).sort());
    }
    storedList();
    propsSave();
  }

  // The tool on the head: its nozzle temperature and the load cell rating
  // (the same rating as the header: Good, OK or Check)
  function tileLive(state) {
    var box = $('tile-live');
    if (!box) return;
    var act = active(), ex = state.extruder || {}, noHeat = toolInfo(act).noHeat;
    box.querySelector('.tl-temp').textContent = noHeat ? 'Tool without heating' : ex.temperature == null ? '' :
      (+ex.temperature).toFixed(1) + ' °C' + (ex.target > 0 ? ' → ' + Math.round(ex.target) + ' °C' : ', heater off') + (ex.power > 0 ? ', heater ' + Math.round(ex.power * 100) + ' %' : '');
    var src = $('lc-rating'), lc = box.querySelector('.lc-rating');
    lc.className = src.className;
    box.querySelector('.tl-lc').textContent = $('lc-word').textContent;
    box.querySelector('.tl-why').textContent = $('lc-rating').getAttribute('data-rated') === '0' ? 'not rated yet.' : $('lc-why').textContent;
  }

  // Tools out of the docks, with their totals; Archive moves one to the
  // archive (Settings, Tool library), where it can be recalled or deleted
  function storedList() {
    var db = INDX.sv().indx_tools_db || {}, box = $('tool-stored');
    var names = Object.keys(db).filter(function (k) { return +db[k].slot < 0; }).sort();
    dockAdd(names);
    box.hidden = !names.length;
    box.textContent = '';
    if (!names.length) return;
    var v = INDX.sv(), n = toolCount();
    box.appendChild(Object.assign(document.createElement('h3'), { textContent: 'Tool library' }));
    // the first sentence stays, and what a tool put in the reference dock does;
    // the rest opens from More information [EL-UI-035]
    var libHint = Object.assign(document.createElement('p'), { className: 'hint' });
    INDX.moreHint(libHint, 'Your tools that are not in a dock, with their totals and offsets. Into the reference dock it becomes the reference and the other tools move by its offset.',
      'Your tools that are not in a dock, with their totals and offsets. Put one in a dock and its offsets come with it (a quick check is recommended); the tool in that dock is stored in its place. Into the reference dock it becomes the reference and the other tools move by its offset.', 'Tool library', 'more-use-library');
    box.appendChild(libHint);
    var ul = document.createElement('ul');
    names.forEach(function (k, idx) {
      var r = db[k], li = document.createElement('li');
      var info = document.createElement('div');
      info.className = 'stored-info';
      info.appendChild(Object.assign(document.createElement('strong'), { textContent: k }));
      info.appendChild(Object.assign(document.createElement('span'), { className: 'hint', textContent: 'Used ' + kg(+r.g || 0) + ', ' + (+r.tc || 0) + ' tool changes' + ((+r.abt || 0) > 0 ? ', abrasive ' + kg(+r.abt) + ' in all, ' + kg(+r.ab || 0) + ' since the last check' : '') + (r.nz ? ', ' + r.nz + ' mm nozzle' : '') }));
      li.appendChild(info);
      var row = document.createElement('div');
      row.className = 'row';
      var sel = document.createElement('select');
      sel.id = 'stored-dock-' + idx;
      sel.setAttribute('aria-label', 'Dock for ' + k);
      for (var i = 0; i < n; i++) {
        var op = document.createElement('option');
        op.value = String(i);
        op.textContent = 'T' + i + (v['t' + i + '_name'] ? ' (now ' + v['t' + i + '_name'] + ')' : '');
        sel.appendChild(op);
      }
      var put = document.createElement('button');
      put.type = 'button'; put.className = 'primary';
      function putLabel() { put.textContent = 'Put back in T' + sel.value; }
      putLabel();
      sel.addEventListener('change', putLabel);
      (function (safeName) {
        INDX.confirmClick(put, function () { INDX.run('INDX_TOOL_REACTIVATE TOOL=' + sel.value + ' NAME="' + safeName + '"').then(function () { sigs.tiles = null; render(INDX.state); }); });
        var b = document.createElement('button');
        b.type = 'button'; b.textContent = 'Archive'; b.setAttribute('aria-label', 'Archive ' + k + ' with its totals and offsets');
        INDX.confirmClick(b, function () { INDX.run('INDX_TOOL_ARCHIVE NAME="' + safeName + '"'); });
        row.append(sel, put, b);
        li.appendChild(row);
        ul.appendChild(li);
      }(k.replace(/"/g, '')));
    });
    box.appendChild(ul);
  }

  // Room for one more dock along X: the next step along from the last two
  // docks must lie inside the travel and keep 90 % of the usual spacing
  function nextDock(n) {
    var th = (INDX.state || {}).toolhead || {}, lo = th.axis_minimum, hi = th.axis_maximum;
    var a = dockOf(n - 1), b = n > 1 ? dockOf(n - 2) : null, prev = dockOf(n), gaps = [];
    for (var i = 1; i < n; i++) { var p = dockOf(i - 1), q = dockOf(i); if (p.x != null && q.x != null) gaps.push(Math.abs(q.x - p.x)); }
    var minDx = gaps.length ? Math.min.apply(null, gaps) * 0.9 : 36;
    var x = null, y = null, how = '';
    if (prev.x != null) { x = prev.x; y = prev.y; how = 'before'; }
    else if (a.x != null && b && b.x != null) { x = a.x + (a.x - b.x); y = a.y; how = 'step'; }
    var room = true, why = '';
    if (x != null && lo && hi && (x < lo[0] || x > hi[0])) { room = false; why = 'The next dock along would be at X ' + x.toFixed(1) + ', outside the X travel (' + lo[0].toFixed(0) + ' to ' + hi[0].toFixed(0) + ').'; }
    return { x: x, y: y, how: how, room: room, why: why, minDx: minDx };
  }

  // The last tile: a big plus that opens the form for one more dock (a new
  // tool or one from the library goes in it)
  var addOpen = false;
  function addTile(box, library) {
    var n = toolCount(), nd = nextDock(n);
    var tile = document.createElement('article');
    tile.className = 'tool-tile add-tile' + (addOpen ? ' open' : '');
    if (!addOpen) {
      var big = document.createElement('button');
      big.type = 'button'; big.className = 'add-big';
      big.setAttribute('aria-label', 'Add dock T' + n);
      big.appendChild(Object.assign(document.createElement('span'), { className: 'add-plus', textContent: '+', 'aria-hidden': 'true' }));
      big.appendChild(Object.assign(document.createElement('span'), { className: 'add-label', textContent: 'Add dock T' + n }));
      big.appendChild(Object.assign(document.createElement('span'), { className: 'add-sub', textContent: nd.room ? 'A new tool or one from your library' : 'No room along X in this row' }));
      if (!nd.room) tile.classList.add('no-room');
      big.addEventListener('click', function () { addOpen = true; sigs.tiles = null; render(INDX.state); setTimeout(function () { var w = $('dock-add-tool'); if (w) w.focus(); }, 50); });
      tile.appendChild(big);
      box.appendChild(tile);
      return;
    }
    tile.appendChild(Object.assign(document.createElement('h3'), { textContent: 'Add dock T' + n }));
    if (!nd.room) tile.appendChild(Object.assign(document.createElement('p'), { className: 'add-warn', textContent: nd.why + ' Type a position if this printer has room for a dock somewhere else (another row); it must keep ' + nd.minDx.toFixed(0) + ' mm from the docks in its row.' }));
      // suggested position: the next step along from the last two docks
      var prev = dockOf(n), sx = '', sy = '';   // a dock that was here before keeps its position
      if (nd.x != null && nd.room) { sx = nd.x.toFixed(2); sy = nd.y.toFixed(2); }
      var who = document.createElement('select');
      who.id = 'dock-add-tool';
      [['', 'A new tool']].concat(library.map(function (k) { return [k, k + ' (library)']; })).forEach(function (o) {
        var op = document.createElement('option'); op.value = o[0]; op.textContent = o[1]; who.appendChild(op);
      });
      var ax = document.createElement('input'), ay = document.createElement('input');
      [ax, ay].forEach(function (inp, k) { inp.type = 'number'; inp.step = '0.05'; inp.inputMode = 'decimal'; inp.id = 'dock-add-' + 'xy'[k]; inp.value = k ? sy : sx; });
      var wrap = document.createElement('div');
      wrap.className = 'dock-add-form';
      wrap.append(field('Tool in T' + n, who), field('Dock X', ax), field('Dock Y', ay));
      tile.appendChild(wrap);
      tile.appendChild(Object.assign(document.createElement('p'), { className: 'hint', textContent: 'A new tool gets a random name, starts empty (no filament recorded) and its offsets are marked to measure; a library tool brings its offsets.' }));
      if (sx) tile.appendChild(Object.assign(document.createElement('p'), { className: 'hint', textContent: nd.how === 'before' ? 'The position an earlier T' + n + ' had: adding at the typed position uses it again (first pickup slow). The slide measures it fresh.' : 'Suggested: the same step along from T' + (n - 1) + ' as between T' + (n - 2) + ' and T' + (n - 1) + '. The slide measures it instead: the head goes there first and you slide it onto the tool.' }));
      var row = document.createElement('div');
      row.className = 'row';
      // a typed position (INDX_TOOL_ADD X= Y=), or the setup guide's add:
      // the slide measures it and it is added when that is saved
      // (INDX_DOCK_ADD), the same action as the guide and the Tool library
      function addCmd(withPos) {
        var nm = who.value ? ' NAME="' + who.value + '"' : '';
        var x = parseFloat(ax.value), y = parseFloat(ay.value);
        if (withPos && !isNaN(x) && !isNaN(y)) return 'INDX_TOOL_ADD' + nm + ' X=' + x + ' Y=' + y;
        return 'INDX_DOCK_ADD' + nm;
      }
      var b2 = document.createElement('button');
      b2.type = 'button'; b2.className = 'primary'; b2.textContent = 'Add the next dock: slide onto it (T' + n + ')';
      INDX.confirmClick(b2, function () { INDX.run(addCmd(false)).then(function () { addOpen = false; sigs.tiles = null; render(INDX.state); }); });
      var b1 = document.createElement('button');
      b1.type = 'button'; b1.textContent = 'Add dock T' + n + ' at the typed position';
      INDX.confirmClick(b1, function () { INDX.run(addCmd(true)).then(function () { addOpen = false; sigs.tiles = null; render(INDX.state); }); });
      var cancel = document.createElement('button');
      cancel.type = 'button'; cancel.textContent = 'Cancel';
      cancel.addEventListener('click', function () { addOpen = false; sigs.tiles = null; render(INDX.state); });
      row.append(b2, b1, cancel);
      tile.appendChild(row);
        box.appendChild(tile);
  }

  // Docks: how many, and remove the last one (its tool goes back to the library)
  function dockAdd(library) {
    var box = $('dock-add'), n = toolCount(), v = INDX.sv(), ref = INDX.ref(), act = active();
    box.textContent = '';
    box.appendChild(Object.assign(document.createElement('h3'), { textContent: 'Docks' }));
    var dockHint = Object.assign(document.createElement('p'), { className: 'hint' });
    INDX.moreHint(dockHint, n + ' dock' + (n === 1 ? '' : 's') + ', counted by the setup.',
      n + ' dock' + (n === 1 ? '' : 's') + ', counted by the setup. Each holds one tool from your library; the tiles above are the docks, and the + tile adds one by its slide, as in the setup, as many as the X travel has room for (up to 64).', 'Docks', 'more-use-docks');
    box.appendChild(dockHint);
    if (n > 1) {
      var last = n - 1, why = last === ref ? 'T' + last + ' is the reference tool: make another tool the reference first.' : last === act ? 'T' + last + ' is on the head: park it first.' : '';
      var rr = document.createElement('div');
      rr.className = 'row dock-remove';
      var rb = document.createElement('button');
      rb.type = 'button'; rb.textContent = 'Remove dock T' + last;
      rb.disabled = !!why;
      INDX.confirmClick(rb, function () { INDX.run('INDX_TOOL_REMOVE').then(function () { sigs.tiles = null; render(INDX.state); }); });
      rr.appendChild(rb);
      rr.appendChild(Object.assign(document.createElement('span'), { className: 'hint', textContent: why || (v['t' + last + '_name'] ? v['t' + last + '_name'] + ' goes back to the library with its totals, offsets and lock data; the dock goes to the archive (Settings, Tool library).' : '') }));
      box.appendChild(rr);
    }
  }

  // Machine checks: what is homed, X/Y endstop accuracy, probe accuracy
  function homing(state) {
    var th = state.toolhead || {}, v = INDX.sv(), hc = v.indx_homing_check, pc = v.indx_probe_check, es = (INDX.cfg || {}).endstops || {};
    var sl = ['x', 'y'].filter(function (a) { return /virtual_endstop/.test(es[a] || ''); });
    setText('t-homed', 'Homed: ' + (th.homed_axes ? th.homed_axes.toUpperCase() : 'nothing') + '. X/Y homing: ' +
      (sl.length === 2 ? 'sensorless' : sl.length ? 'sensorless ' + sl.join(', ').toUpperCase() + ', switch on the other' : 'endstop switches') + '.');
    var axes = {}, txt = [];
    if (sl.length === 2) {
      txt.push('Endstops: sensorless homing cannot be checked this way (a StallGuard stall only fires while the motor moves). Sensorless homes can land whole motor steps apart; switch endstops are more repeatable.');
    } else if (!hc || !hc.axes) {
      txt.push('Endstops: not checked yet.');
    } else {
      Object.keys(hc.axes).forEach(function (a) { axes[a] = hc.axes[a]; });
      txt.push('Endstops ' + (hc.verdict === 'good' ? 'good' : hc.verdict === 'ok' ? 'OK' : 'not repeatable') + ': spread ' +
        Object.keys(hc.axes).sort().map(function (a) { return a.toUpperCase() + ' ' + (+hc.axes[a].range).toFixed(3) + ' mm'; }).join(', ') + ' over ' + hc.n + ' touches.');
    }
    if (!pc || !pc.pts) {
      txt.push('Probe: not checked yet.');
    } else {
      axes.z = { pts: pc.pts };
      txt.push('Probe ' + (pc.verdict === 'bad' ? 'not accurate enough' : 'good') + ': spread ' + (+pc.range).toFixed(4) + ' mm over ' + pc.n + ' taps' +
        (pc.verdict === 'bad' ? ', worse than ' + pc.limit + ' mm: something may be wrong with the machine (tool seating, a loose nozzle or bed, Z play, residue on the tip).' : ', within ' + pc.limit + ' mm.'));
    }
    if (changed('home', axes)) {
      if (Object.keys(axes).length) V.strips($('t-home'), axes, 0.01, 0.05, 'Machine checks: endstop trigger points (X, Y) and probe contacts (Z)');
      else $('t-home').textContent = '';
    }
    setText('t-home-text', txt.join(' '));
  }

  function telemetry(state) {
    if ($('panel-indx').hidden) return;
    machine(state); mapActRefresh(state); temps(state); loadCell(state); tools(); tileLive(state); homing(state);
  }
  INDX.mr.on('state', function (st) {
    if (st !== 'open') return;
    seedHistory();
    INDX.mr.dbGet('telemetry').then(function (p) { if (p && Array.isArray(p.hidden)) { prefs.hidden = p.hidden; sigs.temps = null; } }, function () {});
  });
  document.addEventListener('indx-tab', function () { sigs = {}; render(INDX.state); if (!$('panel-indx').hidden) drawChart(); });
  document.addEventListener('visibilitychange', function () { if (!document.hidden && !$('panel-indx').hidden) drawChart(); });
  function setText(id, t) { var e = $(id); if (e.textContent !== t) e.textContent = t; }

  $('u-cycle').addEventListener('click', function () { INDX.run('INDX_CYCLE_TOOLS ROUNDS=' + $('u-rounds').value); });
  // heats and moves without asking on the printer: a second step here
  INDX.confirmClick($('u-clean'), function () { INDX.run('INDX_CLEAN_TOOL TOOL=' + $('u-clean-tool').value + ' TEMP=' + $('u-clean-temp').value); });
  INDX.confirmClick($('u-clean-all'), function () { INDX.run('INDX_CLEAN_ALL TEMP=' + $('u-clean-temp').value); });
  INDX.confirmClick($('u-tc-reset'), function () { INDX.run('TC_RESET_COUNT'); });
  function presets() { return INDX.macro('LOAD_FILAMENT').filament_presets || {}; }
  // the presets, then a material a tool carries that has no preset (loaded
  // with its temperature given): it loads again with the temperature in the
  // form [EL-CAL-024]
  function matNames() {
    var pre = presets(), names = Object.keys(pre), v = INDX.sv();
    for (var k = 0; k < toolCount(); k++) {
      var m = v['t' + k + '_material'];
      if (m && m !== 'NONE' && m !== 'CUSTOM' && !pre[m] && names.indexOf(m) < 0) names.push(m);
    }
    return names;
  }
  function fillMaterials() {
    var pre = presets(), sel = $('u-fil-mat'), names = matNames();
    if (!changed('mats', names)) return;
    var keep = sel.value;
    sel.textContent = '';
    names.forEach(function (m) { var o = document.createElement('option'); o.value = m; o.textContent = pre[m] ? m + ' (' + pre[m].temp + ' °C)' : m + ' (no preset)'; sel.appendChild(o); });
    if (keep && names.indexOf(keep) >= 0) sel.value = keep;
    matDefaults();
  }
  // the form follows the tool: what is recorded for it, else the preset
  function matDefaults() {
    var t = $('u-fil-tool').value, v = INDX.sv(), pre = presets();
    var mat = v['t' + t + '_material'], col = v['t' + t + '_color'];
    if (mat && (pre[mat] || matNames().indexOf(mat) >= 0)) $('u-fil-mat').value = mat;
    var m = $('u-fil-mat').value;
    $('u-fil-temp').value = (mat === m && +v['t' + t + '_temp']) || (pre[m] ? pre[m].temp : '');
    if (/^[0-9a-f]{6}$/i.test(col || '')) $('u-fil-color').value = '#' + col;
  }
  $('u-fil-tool').addEventListener('change', matDefaults);
  $('u-fil-mat').addEventListener('change', function () { var pre = presets(), m = this.value; if (pre[m]) $('u-fil-temp').value = pre[m].temp; });
  function filArgs() {
    var temp = parseInt($('u-fil-temp').value, 10);
    return ' TYPE=' + $('u-fil-mat').value + (temp ? ' TEMP=' + temp : '') + ' COLOR=' + $('u-fil-color').value.replace('#', '');
  }
  $('u-load').addEventListener('click', function () { INDX.run('INDX_LOAD TOOL=' + $('u-fil-tool').value + filArgs() + ' ASK=1'); });
  // Load several tools [EL-SET-044]: a row per heated tool, marked when it has
  // no filament recorded; material and color from its record, else the preset
  function laRows() {
    var tp = INDX.macro('TOOL_POSITIONS'), n = toolCount(), noHeat = tp.no_heat_tools || [], pre = presets(), names = Object.keys(pre);
    var v = INDX.sv(), recs = [];
    for (var k = 0; k < n; k++) recs.push(v['t' + k + '_material'] || '');
    // rebuilt when a tool's recorded filament changes (after a load)
    if (!changed('la', [n, noHeat, names, recs])) return;
    var box = $('u-la-list');
    box.textContent = '';
    for (var i = 0; i < n; i++) {
      if (noHeat.indexOf(i) >= 0) continue;
      var mat = v['t' + i + '_material'] || '', col = v['t' + i + '_color'] || '';
      var row = document.createElement('div'); row.className = 'la-row'; row.dataset.tool = i;
      var lab = document.createElement('label'), cb = document.createElement('input');
      cb.type = 'checkbox'; cb.checked = !mat; cb.addEventListener('change', laSave);
      lab.appendChild(cb); lab.appendChild(document.createTextNode('T' + i));
      var sel = document.createElement('select'); sel.setAttribute('aria-label', 'Material for T' + i);
      names.forEach(function (m) { var o = document.createElement('option'); o.value = m; o.textContent = m + ' (' + pre[m].temp + ' °C)'; sel.appendChild(o); });
      if (pre[mat]) sel.value = mat;
      var c = document.createElement('input'); c.type = 'color'; c.setAttribute('aria-label', 'Color for T' + i);
      c.value = /^[0-9a-f]{6}$/i.test(col) ? '#' + col : '#d71920';
      row.appendChild(lab); row.appendChild(sel); row.appendChild(c); box.appendChild(row);
    }
    laSave();
  }
  function laPicked() {
    return Array.prototype.filter.call($('u-la-list').children, function (r) { return r.querySelector('input[type="checkbox"]').checked; })
      .map(function (r) { return { t: +r.dataset.tool, m: r.querySelector('select').value, c: r.querySelector('input[type="color"]').value.replace('#', '') }; });
  }
  function laSave() { $('u-la-go').disabled = $('u-la-unload').disabled = !laPicked().length; }
  INDX.confirmClick($('u-la-go'), function () {
    var p = laPicked();
    if (!p.length) return;
    INDX.run('INDX_LOAD_ALL TOOLS=' + p.map(function (x) { return x.t; }).join(',') + ' TYPES=' + p.map(function (x) { return x.m; }).join(',')
      + ' COLORS=' + p.map(function (x) { return x.c; }).join(',') + ' CONFIRM=1');
  }, { dialog: function () {
    var p = laPicked(), ref = INDX.ref();
    if (!p.length) return null;
    var list = p.map(function (x) { return 'T' + x.t + ' ' + x.m; }).join(', ');
    return { title: 'Load ' + (p.length === 1 ? 'T' + p[0].t : p.length + ' Tools') + '?',
      text: 'Push the filament into ' + p.map(function (x) { return 'T' + x.t; }).join(', ') + ' in the docks until it stops at the extruder gears, without forcing it past them. Then INDX loads ' + list
        + (p.length > 1 && p.some(function (x) { return x.t === ref; }) ? ', T' + ref + ' last so it ends on the head' : '')
        + '. Each pickup may lock short of the release (frozen): that is expected, the heat of the load carries it past. Each tool is heated, fed until the filament reaches the melt zone, primed in front of its own dock (at the purge station with one) and its tip shaped. Each leaves its own blob there: remove them before the next print.',
      ok: 'Filament is in: load' };
  } });
  // Unload marked tools [EL-UI-046]: INDX_UNLOAD TOOLS= with the marked tools (the macro asks first)
  $('u-la-unload').addEventListener('click', function () {
    var p = laPicked();
    if (p.length) INDX.run('INDX_UNLOAD TOOLS=' + p.map(function (x) { return x.t; }).join(','));
  });
  $('u-fil-tool').addEventListener('change', function () { INDX.lockSync(); });   // Mark empty is locked per tool
  $('u-unload').addEventListener('click', function () { INDX.run('INDX_UNLOAD TOOL=' + $('u-fil-tool').value); });
  $('u-unload-all').addEventListener('click', function () { INDX.run('INDX_UNLOAD TOOLS=all'); });   // the macro asks first
  $('u-record').addEventListener('click', function () { INDX.run('INDX_SET_MATERIAL TOOL=' + $('u-fil-tool').value + filArgs()); });
  $('u-empty').addEventListener('click', function () { INDX.run('INDX_SET_MATERIAL TOOL=' + $('u-fil-tool').value + ' TYPE=NONE'); });
  INDX.confirmClick($('u-nozzle'), function () { INDX.run('INDX_NOZZLE_CHANGED TOOL=' + $('u-m-tool').value); });
  // [EL-UI-019] Head: by hand, the row for a tool put on the head by hand: the
  // picker next to it names the tool; the macro asks whether it is locked on.
  // The other two rows are plain data-cmd buttons (release, forget); their
  // macros ask first.
  // [EL-TC-156] the confirm of a tool held on the head without proof
  // (js/headconfirm.js): shown only then, it asks in a dialog first
  var confirmView = { show: false };
  var emptyView = { show: false };
  function confirmRow() {
    var item = $('u-confirm-item');
    if (!item || !window.IndxHeadConfirm) return;
    confirmView = IndxHeadConfirm.view(INDX.sv());
    item.hidden = !confirmView.show;
    if (confirmView.show) setText('u-confirm-sub', confirmView.sub);
    // [EL-HOM-049] the confirm of an empty head, while no tool is recorded
    var ei = $('u-empty-item');
    if (ei && IndxHeadConfirm.viewEmpty) {
      emptyView = IndxHeadConfirm.viewEmpty(INDX.sv());
      ei.hidden = !emptyView.show;
      if (emptyView.show) setText('u-confirm-empty-sub', emptyView.sub);
    }
  }
  INDX.confirmClick($('u-confirm'), function () {
    if (confirmView.show) INDX.run(confirmView.cmd);
  }, { dialog: function () { return confirmView.show ? confirmView.dialog : null; } });
  INDX.confirmClick($('u-confirm-empty'), function () {
    if (emptyView.show) INDX.run(emptyView.cmd);
  }, { dialog: function () { return emptyView.show ? emptyView.dialog : null; } });

  $('u-seat').addEventListener('click', function () {
    var t = $('u-seat-tool').value;
    if (t === '' || t == null) { INDX.alert('Choose which tool is on the head first.'); return; }
    INDX.run('INDX_SEAT_TOOL_BY_HAND TOOL=' + t);
  });

  INDX.onStatus(render);
})();
