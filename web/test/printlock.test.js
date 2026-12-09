// What the interface locks while a print runs or is paused, and the "applies" label
// of each setting: web/js/printlock.js, tooledit.js (plan), settings.js (the
// table of rows), app.js and index.html (wiring read as text) [EL-SET-061].
// Run: node web/test/printlock.test.js
'use strict';
var fs = require('fs');
var path = require('path');
var vm = require('vm');
var assert = require('assert');
var failed = 0, passed = 0;
function plain(x) { return JSON.parse(JSON.stringify(x)); }
function same(a, b, m) { assert.deepStrictEqual(plain(a), plain(b), m); }
function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}
function src(f) { return fs.readFileSync(path.join(__dirname, '..', f), 'utf8'); }

var PL = require('../js/printlock.js');

function st(ps, over) {
  var s = { print_stats: { state: ps }, 'gcode_macro _TOOLCHANGE_VARS': { mode: 'normal' } };
  Object.keys(over || {}).forEach(function (k) { s[k] = over[k]; });
  return s;
}

// ---- the lock list: read in one place, with a fallback ----
test('the locked keys come from _INDX_SETTINGS.locked_in_print', function () {
  var s = st('printing', { 'gcode_macro _INDX_SETTINGS': { locked_in_print: ['TOOL_POSITIONS.z_hop', 'TOOL_POSITIONS.dock_dir'] } });
  same(PL.of(s).keys, ['TOOL_POSITIONS.z_hop', 'TOOL_POSITIONS.dock_dir']);
});
test('without the status the built-in list stands in', function () {
  same(PL.of(st('printing')).keys, ['TOOL_POSITIONS.dock_dir', 'TOOL_POSITIONS.tool_clearance_depth', 'TOOL_POSITIONS.no_heat_tools', 'TOOL_POSITIONS.single_tool', '_INDX_HOME_AXIS.order']);
  same(PL.of(st('printing', { 'gcode_macro _INDX_SETTINGS': {} })).keys, PL.FALLBACK_KEYS);
});
test('a list sent as one string is read too', function () {
  same(PL.of(st('printing', { 'gcode_macro _INDX_SETTINGS': { locked_in_print: 'A.b, C.d' } })).keys, ['A.b', 'C.d']);
});
test('only a printing or paused print locks', function () {
  ['printing', 'paused'].forEach(function (p) { assert.ok(PL.of(st(p)).printing, p); });
  ['standby', 'complete', 'cancelled', 'error', '', undefined].forEach(function (p) { assert.ok(!PL.of(st(p)).printing, String(p)); });
  assert.ok(!PL.of({}).printing);
});
test('a key is locked only in a print, and only when listed', function () {
  var on = PL.of(st('printing')), off = PL.of(st('standby'));
  assert.ok(PL.keyLocked(on, 'TOOL_POSITIONS.dock_dir'));
  assert.ok(PL.keyLocked(on, 'TOOL_POSITIONS.no_heat_tools'));
  assert.ok(!PL.keyLocked(on, 'TOOL_POSITIONS.z_hop'));
  assert.ok(!PL.keyLocked(off, 'TOOL_POSITIONS.dock_dir'));
});
test('the fields: dock and clearance always; empty only while printing; the kind follows the key', function () {
  var on = PL.of(st('paused')), off = PL.of(st('standby')), pr = PL.of(st('printing'));
  ['dock', 'clearance', 'heated'].forEach(function (f) { assert.ok(PL.fieldLocked(on, f), f); assert.ok(PL.fieldLocked(pr, f), f); assert.ok(!PL.fieldLocked(off, f), f); });
  assert.ok(PL.fieldLocked(pr, 'empty'), 'empty locked while printing');
  assert.ok(!PL.fieldLocked(on, 'empty'), 'empty open in a paused print');
  assert.ok(!PL.fieldLocked(off, 'empty'), 'empty open when no print runs');
  var noKind = PL.of(st('printing', { 'gcode_macro _INDX_SETTINGS': { locked_in_print: ['TOOL_POSITIONS.dock_dir'] } }));
  assert.ok(!PL.fieldLocked(noKind, 'heated'));
  assert.ok(PL.fieldLocked(noKind, 'dock'));
});

// ---- commands ----
test('the locked commands come from _INDX_SETTINGS.locked_cmds and locked_cmds_printing', function () {
  var s = st('printing', { 'gcode_macro _INDX_SETTINGS': { locked_cmds: ['INDX_CAL_FAN', 'indx_hot_clean'], locked_cmds_printing: ['INDX_UNLOAD', 'INDX_CAL_LATCH'] } });
  var L = PL.of(s);
  same(L.cmds, ['INDX_CAL_FAN', 'INDX_HOT_CLEAN']);
  same(L.cmdsPrinting, ['INDX_UNLOAD', 'INDX_CAL_LATCH']);
  assert.ok(PL.cmdLocked('INDX_CAL_FAN', L) && PL.cmdLocked('INDX_HOT_CLEAN TOOL=1', L) && PL.cmdLocked('INDX_CAL_LATCH', L));
  assert.ok(!PL.cmdLocked('INDX_CAL_Z', L), 'a list from the status replaces the built-in one');
  var P = PL.of(st('paused', { 'gcode_macro _INDX_SETTINGS': s['gcode_macro _INDX_SETTINGS'] }));
  assert.ok(PL.cmdLocked('INDX_CAL_FAN', P) && !PL.cmdLocked('INDX_CAL_LATCH', P) && !PL.cmdLocked('INDX_UNLOAD', P));
  assert.ok(PL.cmdLocked('G28\nINDX_CAL_FAN', P), 'a script by any line');
  same(PL.of(st('printing', { 'gcode_macro _INDX_SETTINGS': { locked_cmds: 'A_B, C_D' } })).cmds, ['A_B', 'C_D']);
});
test('without the status the built-in command lists stand in', function () {
  ['printing', 'paused'].forEach(function (ps) {
    [st(ps), st(ps, { 'gcode_macro _INDX_SETTINGS': {} })].forEach(function (s) {
      var L = PL.of(s);
      same(L.cmds, ['INDX_CAL_Z', 'INDX_CAL_TRIGGER', 'INDX_CAL_HEATER', 'INDX_CAM_GOTO']);
      same(L.cmdsPrinting, ['INDX_UNLOAD']);
    });
  });
  same(PL.FALLBACK_CMDS, ['INDX_CAL_Z', 'INDX_CAL_TRIGGER', 'INDX_CAL_HEATER', 'INDX_CAM_GOTO']);
  same(PL.FALLBACK_CMDS_PRINTING, ['INDX_UNLOAD']);
});
test('the reason for a material set to empty names the way out', function () {
  assert.strictEqual(PL.REASON_EMPTY, 'Locked while a print runs: pause the print first, or record it empty after the print.');
  assert.strictEqual(PL.reasonFor('empty'), PL.REASON_EMPTY);
  assert.strictEqual(PL.reasonFor('dock'), PL.REASON);
});
test('measuring steps and the unload are locked commands, a script by any line', function () {
  ['INDX_CAL_Z', 'INDX_CAL_TRIGGER', 'INDX_CAL_HEATER', 'INDX_CAM_GOTO TOOL=1 PROMPT=0', 'INDX_UNLOAD TOOL=2', 'G28\nindx_unload TOOL=1'].forEach(function (c) { assert.ok(PL.cmdLocked(c), c); });
  ['INDX_CAL_XY', 'INDX_CAL_DOCK TOOL=1', 'INDX_FIRST_LAYER ADJUST=0.02', 'INDX_SET_Z_OFFSET TOOL=1 Z=0.1', 'INDX_SET_XY_OFFSET TOOL=1 X=0 Y=0', 'INDX_CAM_SAVE_TOOL TOOL=1', ''].forEach(function (c) { assert.ok(!PL.cmdLocked(c), c); });
});

test('the unload is locked only while printing, not while paused; the other four in both', function () {
  var pr = PL.of(st('printing')), pa = PL.of(st('paused'));
  assert.ok(PL.cmdLocked('INDX_UNLOAD TOOL=1', pr));
  assert.ok(!PL.cmdLocked('INDX_UNLOAD TOOL=1', pa));
  assert.ok(!PL.cmdLocked('indx_unload', pa));
  assert.ok(PL.cmdLocked('G28\nINDX_UNLOAD TOOL=1\nINDX_CAL_Z', pa), 'another locked line still locks');
  assert.ok(!PL.cmdLocked('G28\nINDX_UNLOAD TOOL=1', pa));
  ['INDX_CAL_Z', 'INDX_CAL_TRIGGER', 'INDX_CAL_HEATER', 'INDX_CAM_GOTO TOOL=1'].forEach(function (c) {
    assert.ok(PL.cmdLocked(c, pr), c + ' printing'); assert.ok(PL.cmdLocked(c, pa), c + ' paused');
  });
  assert.ok(PL.cmdLocked('INDX_UNLOAD', undefined), 'without a lock it counts as locked');
});
test('app.js hands the lock to cmdLocked at all three places', function () {
  var a = src('js/app.js');
  assert.ok(/cmdLocked\(cmd, plk\)/.test(a) && /cmdLocked\(k\.slice\(4\), L\)/.test(a) && /cmdLocked\(b\.getAttribute\('data-cmd'\), L\)/.test(a));
});

// ---- speed modes ----
test('speed modes in a print: Race never, Stealth only when already stealth, Normal and Sport unless stealth', function () {
  function why(mode, cur, ps) { return PL.speedWhy(PL.of(st(ps || 'printing', { 'gcode_macro _TOOLCHANGE_VARS': { mode: cur } })), mode); }
  ['normal', 'sport', 'stealth', 'race'].forEach(function (cur) { assert.ok(why('race', cur), 'race in ' + cur); });
  assert.ok(why('stealth', 'normal') && why('stealth', 'sport') && why('stealth', 'race'));
  assert.strictEqual(why('stealth', 'stealth'), '');
  assert.strictEqual(why('normal', 'normal'), '');
  assert.strictEqual(why('sport', 'normal'), '');
  assert.strictEqual(why('normal', 'sport'), '');
  assert.ok(why('normal', 'stealth') && why('sport', 'stealth'));
  assert.strictEqual(why('normal', 'Stealth'), why('normal', 'stealth'), 'the mode is read in lower case');
  ['normal', 'sport', 'stealth', 'race'].forEach(function (m) { assert.strictEqual(why(m, 'normal', 'standby'), '', m + ' idle'); });
  assert.ok(why('race', 'normal', 'paused'), 'paused locks like printing');
});

// ---- a save leaves the locked changes out ----
test('partition holds the locked keys back and sends the rest', function () {
  var L = PL.of(st('printing'));
  var rows = [{ k: 'TOOL_POSITIONS.dock_dir' }, { k: 'TOOL_POSITIONS.z_hop' }, { k: 'TOOL_POSITIONS.tool_clearance_depth' }, { k: '_TC_INFILL.enabled' }];
  var p = PL.partition(L, rows, function (r) { return r.k; });
  same(p.send.map(function (r) { return r.k; }), ['TOOL_POSITIONS.z_hop', '_TC_INFILL.enabled']);
  same(p.held.map(function (r) { return r.k; }), ['TOOL_POSITIONS.dock_dir', 'TOOL_POSITIONS.tool_clearance_depth']);
  var idle = PL.partition(PL.of(st('standby')), rows, function (r) { return r.k; });
  assert.strictEqual(idle.send.length, 4);
  assert.strictEqual(idle.held.length, 0);
});
test('the held-back line is one line and says what to do', function () {
  assert.ok(/^1 change is locked while a print runs and not saved: change it after the print\.$/.test(PL.heldNote(1)));
  assert.ok(/^2 changes are locked/.test(PL.heldNote(2)));
  assert.ok(!/\n/.test(PL.heldNote(3)) && !/—/.test(PL.heldNote(3)));
});
test('the reason texts hold no em dash and no hotend', function () {
  [PL.REASON, PL.REASON_EMPTY, PL.speedWhy(PL.of(st('printing')), 'race'), PL.speedWhy(PL.of(st('printing')), 'stealth')].forEach(function (t) {
    assert.ok(!/—|hotend/i.test(t) && !/\n/.test(t), t);
  });
  assert.strictEqual(PL.REASON, 'Locked while a print runs: change it after the print.');
});

// ---- the tool editor's plan ----
var box = { INDX: { watch: function () {} } };
box.window = box;
vm.createContext(box);
vm.runInContext(src('js/printlock.js'), box);
vm.runInContext(src('js/tooledit.js'), box);
var TE = box.INDXToolEdit;
function ctx(ps, over) {
  var c = {
    v: {
      t0_name: 'Alva', t1_name: 'Birk', t2_name: 'Pen',
      t0_nozzle: 0.4, t1_nozzle: 0.6, t1_material: 'PLA', t1_temp: 210, t1_color: 'ff0000', t1_abrasive: 0,
      t1_spool: 7, t1_offset_x: 0.1, t1_offset_y: -0.2, t1_offset_z: 0.05, t2_offset_x: 0, t2_offset_y: 0, t2_offset_z: 0,
      t1_dock_x: 100, t1_dock_y: 20, t2_material: '',
      indx_tools_db: { Alva: { slot: 0 }, Birk: { slot: 1 }, Pen: { slot: 2 } }, indx_archive: { tools: {} }, indx_src: {}
    },
    tp: { tool_count: 3, no_heat_tools: [2], t0_x: 50, t0_dock_y: 20, tools: [] },
    ref: 0, infill: { refill_adj_mm: 0, park_retract_mm: 5 }, tools: { spool_sync: 'spoolman', abrasive_limit: 1000 },
    presets: { PLA: { temp: 210 }, PETG: { temp: 240 } },
    axmin: [0, 0, 0, 0], axmax: [250, 250, 200, 0],
    lock: PL.of(st(ps))
  };
  Object.keys(over || {}).forEach(function (k) { c[k] = over[k]; });
  return c;
}
function one(i, edits, c) { var e = {}; e[i] = edits; return TE.plan(e, c); }

test('idle: dock, kind and empty are saved as before', function () {
  var p = one(1, { dockx: '101', docky: '21', heated: false, mat: 'NONE' }, ctx('standby'));
  same(p.errors, []); same(p.skipped, []);
  assert.ok(p.cmds.indexOf('INDX_SET_DOCK TOOL=1 X=101 Y=21') >= 0, p.cmds.join('|'));
  assert.ok(p.cmds.some(function (c) { return /no_heat_tools/.test(c); }));
});
test('in a print: a changed dock position is not sent and is listed', function () {
  var p = one(1, { dockx: '101', docky: '21', nozzle: '0.5' }, ctx('printing'));
  same(p.errors, []);
  assert.ok(!p.cmds.some(function (c) { return /INDX_SET_DOCK/.test(c); }), p.cmds.join('|'));
  assert.ok(p.cmds.some(function (c) { return /INDX_SET_NOZZLE TOOL=1 SIZE=0.5/.test(c); }), 'the other change goes: ' + p.cmds.join('|'));
  same(p.skipped, [{ tool: 1, key: 'dockx' }, { tool: 1, key: 'docky' }]);
});
test('in a print: the kind is not sent, nor checked', function () {
  var p = one(1, { heated: false }, ctx('paused'));
  same(p.cmds, []); same(p.skipped, [{ tool: 1, key: 'heated' }]);
  var r = one(0, { heated: false }, ctx('printing'));   // the reference tool: the error would stop a save, a held change does not
  same(r.errors, []); same(r.skipped, [{ tool: 0, key: 'heated' }]);
});
test('in a print: the kind stays open when the settings list does not lock it', function () {
  var c = ctx('printing');
  c.lock = PL.of(st('printing', { 'gcode_macro _INDX_SETTINGS': { locked_in_print: ['TOOL_POSITIONS.dock_dir'] } }));
  var p = one(1, { heated: false }, c);
  assert.ok(p.cmds.some(function (x) { return /no_heat_tools/.test(x); }));
  same(p.skipped, []);
});
test('in a paused print: material set to empty is sent (the macro allows it there)', function () {
  var p = one(1, { mat: 'NONE' }, ctx('paused'));
  same(p.skipped, []);
  assert.ok(p.cmds.some(function (x) { return /INDX_SET_MATERIAL TOOL=1 TYPE=NONE/.test(x); }), p.cmds.join('|'));
});
test('in a print: material set to empty is held, another material is not', function () {
  var p = one(1, { mat: 'NONE' }, ctx('printing'));
  same(p.cmds, []); same(p.skipped, [{ tool: 1, key: 'mat' }]);
  var q = one(1, { mat: 'PETG', temp: '240' }, ctx('printing'));
  assert.ok(q.cmds.some(function (x) { return /INDX_SET_MATERIAL TOOL=1 TYPE=PETG/.test(x); }), q.cmds.join('|'));
  same(q.skipped, []);
});
test('in a print: a tool that has no material may be set to empty (nothing to lose)', function () {
  var c = ctx('printing');
  c.v.t1_material = '';
  var p = one(1, { mat: 'PLA' }, c);   // loading is not locked either
  same(p.skipped, []);
});
test('in a print: offsets stay live, other fields stay open', function () {
  var p = one(1, { offx: '0.2', offy: '0', offz: '0.07', purgex: '2' }, ctx('printing'));
  same(p.errors, []); same(p.skipped, []);
  assert.ok(p.cmds.indexOf('INDX_SET_XY_OFFSET TOOL=1 X=0.2 Y=0') >= 0);
  assert.ok(p.cmds.indexOf('INDX_SET_Z_OFFSET TOOL=1 Z=0.07') >= 0);
});
test('a plan without a lock (older page state) sends everything', function () {
  var c = ctx('printing');
  delete c.lock;
  var p = one(1, { dockx: '101', docky: '21' }, c);
  assert.ok(p.cmds.some(function (x) { return /INDX_SET_DOCK/.test(x); }));
});
test('a held change does not hide a wrong one', function () {
  var p = one(1, { dockx: '101', docky: '21', nozzle: '9' }, ctx('printing'));
  assert.ok(p.errors.length === 1 && /nozzle/.test(p.errors[0].msg));
  same(p.cmds, []);
});
test('the editors say what was left out in one line', function () {
  var n = TE.heldNote([{ tool: 1, key: 'dockx' }, { tool: 1, key: 'docky' }, { tool: 2, key: 'mat' }]);
  assert.strictEqual(n, 'Locked while a print runs, not saved: T1 dock X, T1 dock Y, T2 material set to empty. Change it after the print.');
  assert.strictEqual(TE.heldNote([]), '');
});

// ---- settings.js: the labels, read from the table ----
var sj = src('js/settings.js');
var AP = {};
(sj.match(/var AP = \{[\s\S]*?\n  \};/) || [''])[0].replace(/(\w+): '/g, function (m, k) { AP[k] = 1; return m; });
var ROWS = {};
// an item starts on its own line at six spaces of indent; ap is the last field of it
sj.split(/\n {6}\{ /).slice(1).forEach(function (chunk) {
  var mv = /m: '([^']+)', v: '([^']+)'/.exec(chunk), ap = /, ap: '(\w+)'(?:, dep: \{[^}]*\})? \}/.exec(chunk);
  if (mv) ROWS[mv[1] + '.' + mv[2]] = ap ? ap[1] : '';
});
test('the labels field: every ap is a word of the table, the table has the six words', function () {
  same(Object.keys(AP).sort(), ['end', 'homing', 'noprint', 'now', 'print', 'tc', 'unload']);
  Object.keys(ROWS).forEach(function (k) { assert.ok(!ROWS[k] || AP[ROWS[k]], k + ' has ap ' + ROWS[k]); });
  assert.ok(Object.keys(ROWS).length > 70, 'rows found: ' + Object.keys(ROWS).length);
});
test('the labels follow the map of what a save does', function () {
  var want = {
    'TOOL_POSITIONS.prime_enabled': 'print', '_PRIME_SETTINGS.lane_rows': 'print', '_PRIME_SETTINGS.bed_z_check': 'print', '_INDX_MACHINE.prime_without_fan': 'print', '_INDX_TOOL_EXP.max_err_mm': 'print', '_INDX_SCAN_MESH.mesh_reuse': 'print',
    '_PRIME_SETTINGS.z_check_limit': 'tc', '_PRIME_SETTINGS.prime_tune': 'tc', '_INDX_MACHINE.part_cooling': 'tc', '_INDX_PARK_COOL.blast_s': 'tc', '_INDX_PARK_COOL.station_z': 'tc', '_INDX_TOOLS.spool_sync': 'tc',
    'TOOL_POSITIONS.z_hop': 'tc', '_TC_INFILL.wipe_mm': 'tc', '_TC_INFILL.refill_loss_mm3': 'tc', 'TOOL_POSITIONS.home_min_force_g': 'tc', 'TOOL_POSITIONS.dock_dir': 'tc', 'TOOL_POSITIONS.tool_clearance_depth': 'tc',
    '_INDX_IDLE_LATCH.enabled': 'now', '_INDX_HEAT_WATCH.max_deviation': 'now', '_INDX_FEEDBACK.enabled': 'now', '_INDX_CONSOLE.detail': 'now', '_INDX_FUN.enabled': 'now', '_INDX_TOOLS.abrasive_limit': 'now', 'TOOL_POSITIONS.seat_max_g': 'now', 'TOOL_POSITIONS.cam_power_device': 'now',
    '_INDX_REF_CLEAN.enabled': 'homing', 'TOOL_POSITIONS.probe_x': 'homing', 'TOOL_POSITIONS.home_check_seat': 'homing',
    '_INDX_LEVEL.enabled': 'noprint', 'INDX_UNLOAD.unload_speed': 'unload'
  };
  Object.keys(want).forEach(function (k) { assert.strictEqual(ROWS[k], want[k], k); });
});
test('no hint where the map does not say: the read-only rows, the top temperature, the endstop touches', function () {
  ['TOOL_POSITIONS.home_z_cmd', 'TOOL_POSITIONS.lc_tare_cmd', '_INDX_TOOL_EXP.max_temp', 'INDX_CAL_HOMING.samples'].forEach(function (k) { assert.strictEqual(ROWS[k], '', k); });
  same(Object.keys(ROWS).filter(function (k) { return !ROWS[k]; }).sort(), ['INDX_CAL_HOMING.samples', 'TOOL_POSITIONS.home_z_cmd', 'TOOL_POSITIONS.lc_tare_cmd', '_INDX_TOOL_EXP.max_temp']);
});
test('the interface no longer says every change applies at once', function () {
  assert.ok(!/applies at once/i.test(src('index.html')));
  assert.ok(!/applies at once/i.test(sj.replace(/var AP = [\s\S]*?\n  \};/, '')));
  assert.ok(/Each setting says when a change takes effect/.test(src('index.html')));
});

// ---- the wiring, read as text ----
var appj = src('js/app.js');
test('app.js: the status is subscribed, a locked command is not sent, the lock follows every status', function () {
  assert.ok(/'gcode_macro _INDX_SETTINGS': \['locked_in_print', 'locked_cmds', 'locked_cmds_printing'\]/.test(appj));
  assert.ok(/if \(L\.state === 'paused'\) return '';[\s\S]{0,160}PL\.reasonFor\('empty'\)/.test(appj), 'the empty button follows the print state');
  assert.ok(/IndxPrintLock\.cmdLocked\(cmd, plk\)/.test(appj));
  assert.ok(/listeners\.forEach[^\n]*\n\s*lockSync\(\);/.test(appj));
  assert.ok(/#u-mode \[data-mode\]/.test(appj));
});
test('the locked list is read in one place', function () {
  ['app.js', 'settings.js', 'tooledit.js', 'use.js', 'stepedit.js', 'toolmgr.js', 'extras.js'].forEach(function (f) {
    assert.ok(!/locked_in_print|locked_cmds/.test(src('js/' + f)) || f === 'app.js', f + ' reads the locked lists');
  });
  assert.ok(/locked_in_print/.test(src('js/printlock.js')));
});
test('settings.js: Save goes through partition, Reset all and the locked rows ask for the lock', function () {
  assert.ok(/IndxPrintLock\.partition\(INDX\.lock\(\), all/.test(sj));
  assert.ok(/resetAll\.setAttribute\('data-plock', 'always'\)/.test(sj));
  assert.ok(/ctl\.setAttribute\('data-plock', 'key:'/.test(sj) && /reset\.setAttribute\('data-plock', 'key:'/.test(sj));
});
test('index.html: the interface loads printlock.js before app.js; Unload, Mark empty and the restore ask for the lock', function () {
  var h = src('index.html');
  assert.ok(h.indexOf('js/printlock.js') > 0 && h.indexOf('js/printlock.js') < h.indexOf('<script src="js/app.js">'));
  assert.ok(/id="u-unload" data-plock="cmd:INDX_UNLOAD"/.test(h));
  assert.ok(/id="u-empty" data-plock="empty"/.test(h));
  assert.ok(/id="u-clean" class="primary" data-plock="cmd:INDX_CLEAN_TOOL"/.test(h), 'the clean button is greyed in a print');
  assert.ok(/id="bk-restore"[^>]*data-plock="always"/.test(h) && /id="bk-file" type="file" data-plock="always"/.test(h));
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
