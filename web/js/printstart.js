/* INDX Suite interface, Print tab: the Print start card. Shows and edits what
 * INDX_PRINT_START does on this printer (INDX_PRINT_SETUP, saved as
 * indx_print over the defaults in _INDX_PRINT_DEFAULTS.cfg), and lists the
 * steps without running them (INDX_PRINT_START ... DRY=1).
 */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var INDX = window.INDX;
  if (!INDX || !$('ps-card')) return;

  // the setup keys, in INDX_PRINT_SETUP order, and the field each one uses
  var KEYS = ['level', 'level_cmd', 'level_args', 'rehome_z', 'mesh', 'mesh_cmd', 'mesh_args', 'soak', 'soak_when_hot', 'before_home', 'after_mesh', 'end_park'];
  var TEXT = { level_cmd: 'ps-level-cmd', level_args: 'ps-level-args', mesh_cmd: 'ps-mesh-cmd', mesh_args: 'ps-mesh-args', before_home: 'ps-before', after_mesh: 'ps-after' };
  // Klipper cuts a command line at ; # and *, and quotes would break the
  // saved value: refuse them here with a clear message
  var BAD = /["';#*]/;

  function defaults() { var c = INDX.macro('_INDX_PRINT_DEFAULTS').cfg; return c && typeof c === 'object' ? c : null; }
  function current() {
    var d = defaults();
    if (!d) return null;
    var s = INDX.sv().indx_print, c = {};
    Object.keys(d).forEach(function (k) { c[k] = s && typeof s === 'object' && k in s ? s[k] : d[k]; });
    return c;
  }
  function ready() { var w = INDX.state.webhooks; return INDX.mr.connected && w && w.state === 'ready'; }
  function isOn(v) { return v === true || v === 1 || /^(1|true|yes|on)$/i.test(String(v)); }

  // ---- the form <-> a setup object ----
  function read() {
    var f = {};
    f.level = $('ps-level').value;
    f.mesh = $('ps-mesh').value;
    f.soak = $('ps-soak').value === 'auto' ? 'auto' : (+$('ps-soak-min').value || 0);
    f.soak_when_hot = $('ps-soak-hot').value;
    f.rehome_z = $('ps-rehome').checked;
    f.end_park = $('ps-end-park').checked;
    Object.keys(TEXT).forEach(function (k) { f[k] = $(TEXT[k]).value.trim(); });
    return f;
  }
  function fill(c) {
    $('ps-level').value = c.level;
    $('ps-mesh').value = c.mesh;
    var auto = c.soak === 'auto' || c.soak == null;
    $('ps-soak').value = auto ? 'auto' : 'min';
    $('ps-soak-min').value = auto ? '' : String(c.soak);
    $('ps-soak-hot').value = c.soak_when_hot;
    $('ps-rehome').checked = isOn(c.rehome_z);
    $('ps-end-park').checked = isOn(c.end_park);
    Object.keys(TEXT).forEach(function (k) { $(TEXT[k]).value = c[k] == null ? '' : String(c[k]); });
    shows();
  }
  function same(k, a, b) {
    if (k === 'rehome_z' || k === 'end_park') return isOn(a) === isOn(b);
    if (k === 'soak') return String(a) === 'auto' ? String(b) === 'auto' : (String(b) !== 'auto' && +a === +b);
    return String(a == null ? '' : a) === String(b == null ? '' : b);
  }
  function changes() {
    var c = current();
    if (!c) return [];
    var f = read();
    return KEYS.filter(function (k) { return k in c && !same(k, f[k], c[k]); }).map(function (k) { return [k, f[k]]; });
  }
  // one parameter, the way Klipper reads it: quoted when it has a space or is empty
  function param(k, v) {
    if (k === 'rehome_z' || k === 'end_park') v = v ? '1' : '0';
    v = String(v);
    return k.toUpperCase() + '=' + (v === '' || /\s/.test(v) ? '"' + v + '"' : v);
  }

  // what the choices depend on: the custom fields, the minutes, the notes
  function shows() {
    var s = (INDX.cfg && INDX.cfg.sections) || null;
    $('ps-level-cmd-row').hidden = $('ps-level').value !== 'custom';
    $('ps-mesh-cmd-row').hidden = $('ps-mesh').value !== 'custom';
    $('ps-soak-min-row').hidden = $('ps-soak').value !== 'min';
    var found = !s ? null : s.quad_gantry_level ? 'QUAD_GANTRY_LEVEL' : (s.z_tilt || s.z_tilt_ng) ? 'Z_TILT_ADJUST' : '';
    $('ps-level-auto').textContent = found == null ? 'Automatic uses QUAD_GANTRY_LEVEL with [quad_gantry_level], Z_TILT_ADJUST with [z_tilt] or [z_tilt_ng], else none.'
      : 'Automatic on this printer: ' + (found || 'none (printer.cfg has no [quad_gantry_level], [z_tilt] or [z_tilt_ng])') + '.';
    var me = $('ps-mesh').value;
    var reuse = isOn(INDX.macro('_INDX_SCAN_MESH').mesh_reuse);
    // the scanner: INDX's own answer (scanner.js) [EL-SET-056]
    var sc = INDX.scanner ? INDX.scanner() : undefined;
    $('ps-mesh-scan-row').hidden = me !== 'scanner' || !(s && sc && sc.usable && s.bed_mesh);
    // the scanner choice: its first sentence stays, the rest opens from a
    // More information button (js/moreinfo.js) [EL-UI-035]
    var meshShort = null, tw = me === 'scanner' && INDX.scannerTwist ? INDX.scannerTwist() : '';
    var meshFull = s && !s.bed_mesh && (me === 'adaptive' || me === 'full' || me === 'scanner')
      ? 'printer.cfg has no [bed_mesh]: INDX skips the mesh until you add one.'
      : me === 'adaptive' ? 'BED_MESH_CALIBRATE ADAPTIVE=1, with the nozzles still cold.' : me === 'full' ? 'BED_MESH_CALIBRATE over the whole bed.'
      : me === 'scanner' ? (sc === null ? 'printer.cfg has no scanner (an INDX eddy scanner, a Beacon or a Cartographer): INDX meshes the full bed with the load cell instead.'
        : sc && !sc.usable ? 'No scanner mesh: ' + sc.why + ' INDX meshes the full bed with the load cell instead.'
        : (meshShort = 'INDX_SCANNER_MESH after the Z home, with the bed at temperature.' + (tw && ' ' + tw)) && 'INDX_SCANNER_MESH after the Z home, with the bed at temperature: the ' + (sc ? sc.label : 'scanner') + ' reads the whole bed in one pass, zeroed where the load cell set Z. ' + (tw || 'Without a twist map (INDX_CAL_SCANNER_TWIST) it scans too, with a warning.') + ' '
          + (reuse ? 'The scan made at the same bed temperature (within 2 C) is loaded instead, until the twist map or the mesh area changes. Scan again makes a new one. Settings, Machine, Purge lane and print start turns the reuse off.' : 'A new scan at every print start (Settings, Machine, Purge lane and print start).'))
      : '';
    if (INDX.moreHint) INDX.moreHint($('ps-mesh-note'), meshShort, meshFull, 'the scanner mesh', 'more-ps-mesh');
    else $('ps-mesh-note').textContent = meshFull;
  }
  INDX.confirmClick($('ps-mesh-scan'), function () {
    $('ps-msg').textContent = 'Scanning the bed…';
    INDX.run('INDX_SCANNER_MESH', { rethrow: true }).then(function () { $('ps-msg').textContent = 'Scan done: the console has the numbers.'; },
      function (e) { $('ps-msg').textContent = 'Scan not done: ' + String(e.message || e); });
  });
  ['ps-level', 'ps-mesh', 'ps-soak'].forEach(function (id) { $(id).addEventListener('change', shows); });

  var dirty = false;
  $('ps-form').addEventListener('input', function () { dirty = true; sync(); });
  $('ps-form').addEventListener('change', function () { dirty = true; sync(); });
  INDX.unsaved.register('Print start', $('ps-save'), function () { return dirty && changes().length > 0; });

  // ---- the console lines a command prints (INDX > ...) ----
  function capture(cmd) {
    var lines = [], hs = INDX.mr.handlers;
    function h(p) {
      (p || []).forEach(function (raw) {
        String(raw).split('\n').forEach(function (l) {
          if (/INDX >/.test(l)) lines.push(l.replace(/^(echo:|\/\/)\s*/, '').replace(/^INDX >\s?/, ''));
        });
      });
    }
    INDX.mr.on('notify_gcode_response', h);
    function off() { var a = hs.notify_gcode_response || []; var i = a.indexOf(h); if (i >= 0) a.splice(i, 1); }
    return INDX.run(cmd, { refresh: false, rethrow: true }).then(function () {
      return new Promise(function (r) { setTimeout(r, 400); });   // the last replies can follow the result
    }).then(function () { off(); return lines; }, function (e) { off(); throw e; });
  }

  // ---- save, reset, dry run ----
  $('ps-save').addEventListener('click', function () {
    var ch = changes();
    if (!ch.length) return;
    var bad = ch.filter(function (x) { return typeof x[1] === 'string' && BAD.test(x[1]); });
    if (bad.length) { $('ps-msg').textContent = 'Not saved: remove " \' ; # or * from ' + bad.map(function (x) { return x[0].toUpperCase(); }).join(', ') + '.'; return; }
    var f = read();
    var mins = $('ps-soak-min').value.trim();
    if ($('ps-soak').value === 'min' && (mins === '' || !(+mins >= 0))) { $('ps-msg').textContent = 'Not saved: enter the soak time in minutes (0 for no soak).'; $('ps-soak-min').focus(); return; }
    if (f.level === 'custom' && !f.level_cmd) { $('ps-msg').textContent = 'Not saved: My own command for leveling needs the leveling command.'; $('ps-level-cmd').focus(); return; }
    if (f.mesh === 'custom' && !f.mesh_cmd) { $('ps-msg').textContent = 'Not saved: My own command for the mesh needs the mesh command.'; $('ps-mesh-cmd').focus(); return; }
    var cmd = 'INDX_PRINT_SETUP ' + ch.map(function (x) { return param(x[0], x[1]); }).join(' ');
    $('ps-msg').textContent = 'Saving…';
    capture(cmd).then(function (lines) {
      dirty = false;
      $('ps-msg').textContent = lines.length ? lines.join(' ') : 'Saved.';
      sig = ''; sync();
    }, function (e) { $('ps-msg').textContent = 'Not saved: ' + String(e.message || e).replace(/^.*INDX_PRINT_SETUP:\s*/, ''); });
  });
  INDX.confirmClick($('ps-reset'), function () {
    capture('INDX_PRINT_SETUP RESET=1').then(function (lines) {
      dirty = false; sig = '';
      $('ps-msg').textContent = lines.length ? lines.join(' ') : 'Back to the defaults.';
      sync();
    }, function (e) { $('ps-msg').textContent = String(e.message || e); });
  });
  $('ps-dry').addEventListener('click', function () {
    $('ps-msg').textContent = 'Listing the steps…';
    capture('INDX_PRINT_START BED=60 EXTRUDER=210 TOOL=0 TOOLS=0 DRY=1').then(function (lines) {
      var steps = lines.filter(function (l) { return /^\s*\d+\./.test(l); });
      $('ps-steps').textContent = steps.map(function (l) { return l.trim(); }).join('\n');
      $('ps-steps-wrap').hidden = !steps.length;
      $('ps-msg').textContent = steps.length ? steps.length + ' steps listed below. Nothing ran.' + (dirty ? ' Unsaved changes are not in this list: save first.' : '') : 'INDX_PRINT_START listed no steps. See the Console tab.';
    }, function (e) { $('ps-msg').textContent = 'Could not list the steps: ' + String(e.message || e); });
  });

  // ---- keep in step with the printer ----
  var sig = '';
  function sync() {
    var c = current(), ok = ready();
    $('ps-form').hidden = !c;
    $('ps-state').textContent = !INDX.mr.connected ? 'Not connected: connect to see and change the print start.'
      : !c ? 'This printer has no INDX_PRINT_START yet: update INDX (Settings, System).' : '';
    var ch = c ? changes() : [];
    $('ps-save').disabled = !ok || !c || !dirty || !ch.length;
    $('ps-reset').disabled = $('ps-dry').disabled = !ok || !c;
    if (!c) return;
    var s = JSON.stringify([c, INDX.cfg && INDX.cfg.sections, INDX.cfg && INDX.cfg.twistMaps, INDX.scanner ? INDX.scanner() : null]);
    if (s === sig) return;
    sig = s;
    // never overwrite what is being typed
    if (!dirty) fill(c); else shows();
  }
  // Expert-level viewers (Settings, Show) get More open
  try { if (localStorage.getItem('indx.setlevel') === 'expert') $('ps-more').open = true; } catch (e) { /* ignore */ }
  INDX.onStatus(sync);
  sync();
})();
