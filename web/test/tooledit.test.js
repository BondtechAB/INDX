// The shared per-tool field list of the two tool editors (the Tools tab's Tool
// properties and Settings, Tool library): web/js/tooledit.js [EL-UI-032].
// Run: node web/test/tooledit.test.js
'use strict';
var fs = require('fs');
var path = require('path');
var vm = require('vm');
var assert = require('assert');
var failed = 0, passed = 0;
// values made in the interface's sandbox have its own Array: compare them as plain data
function plain(x) { return JSON.parse(JSON.stringify(x)); }
function same(a, b, m) { assert.deepStrictEqual(plain(a), plain(b), m); }
function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}
function src(f) { return fs.readFileSync(path.join(__dirname, '..', 'js', f), 'utf8'); }

var watched = [];
var box = { INDX: { watch: function (m, v) { watched.push(m + '.' + v); } } };
box.window = box;
vm.createContext(box);
vm.runInContext(src('tooledit.js'), box);
var TE = box.INDXToolEdit;

// a printer with 3 docks: T0 the reference, T1 a nozzle tool, T2 without heating
function ctx(over) {
  var c = {
    v: {
      t0_name: 'Alva', t1_name: 'Birk', t2_name: 'Pen',
      t0_nozzle: 0.4, t1_nozzle: 0.6, t1_cht: 1, t1_material: 'PLA', t1_temp: 210, t1_color: 'ff0000', t1_abrasive: 0,
      t1_spool: 7, t1_purge_extra_mm: 1, t1_refill_adj_mm: 0.5, t1_park_retract_mm: 4,
      t1_offset_x: 0.1, t1_offset_y: -0.2, t1_offset_z: 0.05, t2_offset_x: 0, t2_offset_y: 0, t2_offset_z: 0,
      t1_dock_x: 100, t1_dock_y: 20, t1_ooze_stopper: 0,
      indx_tools_db: { Alva: { slot: 0 }, Birk: { slot: 1, note: 'hello' }, Pen: { slot: 2 }, Old: { slot: -1 } },
      indx_archive: { tools: { Gone: {} } }, indx_src: {}
    },
    tp: { tool_count: 3, no_heat_tools: [2], t0_x: 50, t0_dock_y: 20, tools: [] },
    ref: 0, infill: { refill_adj_mm: 0, park_retract_mm: 5 }, tools: { spool_sync: 'spoolman', abrasive_limit: 1000 },
    presets: { PLA: { temp: 210 }, PETG: { temp: 240 } },
    axmin: [0, 0, 0, 0], axmax: [250, 250, 200, 0]
  };
  Object.keys(over || {}).forEach(function (k) { c[k] = over[k]; });
  return c;
}
function one(i, edits, c) { var e = {}; e[i] = edits; return TE.plan(e, c || ctx()); }
function cmds(i, edits, c) { var p = one(i, edits, c); same(p.errors, [], JSON.stringify(p.errors)); return p.cmds; }

test('the field list holds every value both editors edit', function () {
  same(TE.KEYS, ['name', 'note', 'stopper', 'dockx', 'docky', 'heated', 'nozzle', 'cht', 'spool', 'purgex', 'refadj', 'parkret', 'mat', 'temp', 'color', 'abrasive', 'offx', 'offy', 'offz']);
});
test('every field builds the right command for a changed value', function () {
  same(cmds(1, { name: 'Cedar' }), ['INDX_SET_TOOL_NAME TOOL=1 NAME="Cedar"']);
  same(cmds(1, { note: 'a new note' }), ['INDX_TOOL_NOTE TOOL=1 NOTE="a new note"']);
  same(cmds(1, { stopper: true }), ['INDX_DOCK_STOPPER TOOL=1 ON=1']);
  same(cmds(1, { dockx: '101.5' }), ['INDX_SET_DOCK TOOL=1 X=101.5 Y=20']);
  same(cmds(1, { docky: '21', dockx: '99' }), ['INDX_SET_DOCK TOOL=1 X=99 Y=21']);
  same(cmds(1, { heated: false }), ['INDX_SETTING MACRO=TOOL_POSITIONS VAR=no_heat_tools VALUE=1,2']);
  same(cmds(2, { heated: true }), ['INDX_SETTING MACRO=TOOL_POSITIONS VAR=no_heat_tools VALUE=""']);
  same(cmds(1, { nozzle: '0.8' }), ['INDX_SET_NOZZLE TOOL=1 SIZE=0.8 TYPE=cht']);
  same(cmds(1, { cht: false }), ['INDX_SET_NOZZLE TOOL=1 SIZE=0.6 TYPE=standard']);
  same(cmds(1, { nozzle: '0.25' }), ['INDX_SET_NOZZLE TOOL=1 SIZE=0.25 TYPE=standard'], 'a CHT nozzle exists from 0.4 mm');
  same(cmds(1, { spool: '9' }), ['INDX_SET_SPOOL TOOL=1 ID=9']);
  same(cmds(1, { purgex: '2.5' }), ['SAVE_VARIABLE VARIABLE=t1_purge_extra_mm VALUE=2.5']);
  same(cmds(1, { refadj: '-1' }), ['SAVE_VARIABLE VARIABLE=t1_refill_adj_mm VALUE=-1']);
  same(cmds(1, { parkret: '6' }), ['SAVE_VARIABLE VARIABLE=t1_park_retract_mm VALUE=6']);
  same(cmds(1, { parkret: '' }), ['SAVE_VARIABLE VARIABLE=t1_park_retract_mm VALUE=-1'], 'empty: the printer\'s value');
  same(cmds(1, { mat: 'PETG' }), ['INDX_SET_MATERIAL TOOL=1 TYPE=PETG TEMP=210 COLOR=ff0000 ABRASIVE=0']);
  same(cmds(1, { temp: '215' }), ['INDX_SET_MATERIAL TOOL=1 TYPE=PLA TEMP=215 COLOR=ff0000 ABRASIVE=0']);
  same(cmds(1, { color: '#00FF00' }), ['INDX_SET_MATERIAL TOOL=1 TYPE=PLA TEMP=210 COLOR=00ff00 ABRASIVE=0']);
  same(cmds(1, { abrasive: true }), ['INDX_SET_MATERIAL TOOL=1 TYPE=PLA TEMP=210 COLOR=ff0000 ABRASIVE=1']);
  same(cmds(1, { mat: 'NONE' }), ['INDX_SET_MATERIAL TOOL=1 TYPE=NONE']);
  same(cmds(1, { offx: '0.3' }), ['INDX_SET_XY_OFFSET TOOL=1 X=0.3 Y=-0.2']);
  same(cmds(1, { offy: '0.25' }), ['INDX_SET_XY_OFFSET TOOL=1 X=0.1 Y=0.25']);
  same(cmds(1, { offz: '-0.1' }), ['INDX_SET_Z_OFFSET TOOL=1 Z=-0.1']);
});
test('every field sends nothing for the value it already has', function () {
  var c = ctx(), cu = TE.cur(1, c), sv = {};
  TE.KEYS.forEach(function (k) { sv[k] = typeof cu[k] === 'boolean' ? cu[k] : TE.text(k, cu[k]); });
  same(sv.parkret, '4');
  same(one(1, sv, c), { cmds: [], errors: [], skipped: [] });
  // each one alone, and as the interface types it (a number with its zeros, a color with its #)
  TE.KEYS.forEach(function (k) { var e = {}; e[k] = sv[k]; same(one(1, e, c).cmds, [], k); });
  same(cmds(1, { dockx: '100.00', offz: '0.050', color: '#ff0000', temp: '210', nozzle: '0.600' }), []);
});
test('the saved values are read as each editor shows them', function () {
  var cu = TE.cur(1, ctx());
  same([cu.name, cu.note, cu.dockx, cu.nozzle, cu.cht, cu.spool, cu.purgex, cu.refadj, cu.parkret, cu.mat, cu.temp, cu.color, cu.offx, cu.offz],
    ['Birk', 'hello', 100, 0.6, true, 7, 1, 0.5, 4, 'PLA', 210, 'ff0000', 0.1, 0.05]);
  var c0 = TE.cur(0, ctx());
  assert.strictEqual(c0.dockx, 50, 'a dock from indx.cfg');
  assert.strictEqual(c0.mat, 'NONE');
  assert.strictEqual(c0.parkret, -1);
  assert.strictEqual(c0.refadj, 0, 'without its own: the printer\'s default');
  assert.strictEqual(TE.cur(1, ctx({ infill: { refill_adj_mm: 0.3 } })).refadj, 0.5);
  assert.strictEqual(TE.cur(0, ctx({ infill: { refill_adj_mm: 0.3 } })).refadj, 0.3);
});
test('the commands go with the note before the name, and the kinds of all tools in one setting', function () {
  var c = ctx(), p = TE.plan({ 1: { name: 'Cedar', note: 'x', heated: false }, 0: { stopper: true } }, c);
  same(p.errors, []);
  same(p.cmds, ['INDX_SETTING MACRO=TOOL_POSITIONS VAR=no_heat_tools VALUE=1,2', 'INDX_DOCK_STOPPER TOOL=0 ON=1', 'INDX_TOOL_NOTE TOOL=1 NOTE="x"', 'INDX_SET_TOOL_NAME TOOL=1 NAME="Cedar"']);
  var c2 = ctx({ tp: { tool_count: 12, no_heat_tools: [2, 10], tools: [] } });
  same(TE.plan({ 3: { heated: false } }, c2).cmds, ['INDX_SETTING MACRO=TOOL_POSITIONS VAR=no_heat_tools VALUE=2,3,10'], 'numbers sort as numbers');
});

test('validation refuses what the macros refuse', function () {
  function err(i, e, re, c) { var p = one(i, e, c); assert.ok(p.errors.length, JSON.stringify(e) + ' was accepted'); assert.ok(re.test(p.errors[0].msg), p.errors[0].msg); same(p.cmds, []); }
  err(1, { name: '' }, /1 to 20/);
  err(1, { name: 'a"b' }, /1 to 20/);
  err(1, { name: 'x'.repeat(21) }, /1 to 20/);
  err(1, { name: 'Alva' }, /another tool has the name/);
  err(1, { name: 'Old' }, /another tool has the name/, ctx());
  err(1, { name: 'Gone' }, /archive/);
  err(1, { note: 'a"b' }, /a note is up to 60/);
  err(1, { note: 'x'.repeat(61) }, /a note is up to 60/);
  err(0, { note: 'hello' }, /no tool record/, ctx({ v: Object.assign(ctx().v, { indx_tools_db: {} }) }));
  err(1, { dockx: '251' }, /outside the travel/);
  err(1, { docky: '-1' }, /outside the travel/);
  err(1, { dockx: 'abc' }, /number/);
  err(1, { dockx: '' }, /both X and Y/);
  err(1, { nozzle: '0.05' }, /0\.1 to 2\.0/);
  err(1, { nozzle: '2.5' }, /0\.1 to 2\.0/);
  err(1, { nozzle: '' }, /0\.1 to 2\.0/);
  err(1, { nozzle: 'x' }, /number/);
  err(1, { spool: '-1' }, /whole number/);
  err(1, { spool: '1.5' }, /whole number/);
  err(1, { purgex: '21' }, /0 to 20/);
  err(1, { purgex: '-1' }, /0 to 20/);
  err(1, { refadj: '5.5' }, /-5 to 5/);
  err(1, { refadj: '-5.5' }, /-5 to 5/);
  err(1, { parkret: '16' }, /0 to 15/);
  err(1, { parkret: '-2' }, /0 to 15/);
  err(1, { mat: 'NYLON' }, /not a filament preset/);
  err(1, { temp: '0' }, /whole number/);
  err(1, { temp: '21.5' }, /whole number/);
  err(1, { color: 'red' }, /6 hex/);
  err(1, { offx: '3.5' }, /within 3 mm/);
  err(1, { offy: '-3.1' }, /within 3 mm/);
  err(1, { offz: '2.1' }, /within 2 mm/);
  err(1, { offz: '' }, /type the value/);
});
test('and accepts the edges of those ranges', function () {
  same(cmds(1, { nozzle: '0.1' }), ['INDX_SET_NOZZLE TOOL=1 SIZE=0.1 TYPE=standard']);
  same(cmds(1, { nozzle: '2' }), ['INDX_SET_NOZZLE TOOL=1 SIZE=2 TYPE=cht']);
  same(cmds(1, { purgex: '20' }), ['SAVE_VARIABLE VARIABLE=t1_purge_extra_mm VALUE=20']);
  same(cmds(1, { refadj: '-5' }), ['SAVE_VARIABLE VARIABLE=t1_refill_adj_mm VALUE=-5']);
  same(cmds(1, { parkret: '15' }), ['SAVE_VARIABLE VARIABLE=t1_park_retract_mm VALUE=15']);
  same(cmds(1, { offx: '3', offy: '-3' }), ['INDX_SET_XY_OFFSET TOOL=1 X=3 Y=-3']);
  same(cmds(1, { offz: '-2' }), ['INDX_SET_Z_OFFSET TOOL=1 Z=-2']);
  same(cmds(1, { dockx: '0', docky: '250' }), ['INDX_SET_DOCK TOOL=1 X=0 Y=250']);
});
test('a dock position needs both X and Y: one typed for a dock with none refuses', function () {
  var c = ctx(), e = { 2: { dockx: '10' } };
  var p = TE.plan(e, c);
  assert.strictEqual(p.errors.length, 1);
  assert.ok(/both X and Y/.test(p.errors[0].msg));
  same(p.cmds, []);
});
test('an XY offset needs both X and Y when the tool has none yet', function () {
  var c = ctx();
  delete c.v.t1_offset_x; delete c.v.t1_offset_y;
  var p = one(1, { offx: '0.2' }, c);
  assert.ok(/both X and Y/.test(p.errors[0].msg));
  same(cmds(1, { offx: '0.2', offy: '0' }, c), ['INDX_SET_XY_OFFSET TOOL=1 X=0.2 Y=0']);
});
test('one bad change among good ones sends nothing at all', function () {
  var p = TE.plan({ 1: { purgex: '2' }, 0: { stopper: true }, 2: { dockx: '10' } }, ctx());
  assert.strictEqual(p.errors.length, 1);
  same(p.cmds, []);
});

test('the reference tool gets no offset commands, and its fields are not editable', function () {
  var c = ctx();
  ['offx', 'offy', 'offz'].forEach(function (k) {
    var e = {}; e[k] = '0.2';
    var p = one(0, e, c);
    same(p.cmds, []);
    assert.ok(/reference tool has no offsets/.test(p.errors[0].msg), k);
    assert.strictEqual(TE.editable(k, 0, c), false);
    assert.strictEqual(TE.editable(k, 1, c), true);
  });
  // another tool becoming the reference moves it
  assert.strictEqual(TE.editable('offz', 1, ctx({ ref: 1 })), false);
  assert.strictEqual(TE.editable('offz', 0, ctx({ ref: 1 })), true);
});
test('the reference tool cannot be made a tool without heating', function () {
  var p = one(0, { heated: false });
  same(p.cmds, []);
  assert.ok(/reference/.test(p.errors[0].msg));
});
test('a tool without heating gets no nozzle or filament commands, and shows none of those fields', function () {
  var c = ctx(), heatedOnly = ['nozzle', 'cht', 'spool', 'purgex', 'refadj', 'parkret', 'mat', 'temp', 'color', 'abrasive'];
  var e = { nozzle: '0.8', cht: true, spool: '3', purgex: '1', refadj: '1', parkret: '1', mat: 'PETG', temp: '240', color: '00ff00', abrasive: true };
  same(one(2, e, c).cmds, []);
  heatedOnly.forEach(function (k) { assert.strictEqual(TE.editable(k, 2, c, false), false, k); assert.strictEqual(TE.editable(k, 1, c, true), true, k); });
  // made a nozzle tool in the same save, its nozzle goes in
  same(one(2, { heated: true, nozzle: '0.4' }).cmds, ['INDX_SETTING MACRO=TOOL_POSITIONS VAR=no_heat_tools VALUE=""', 'INDX_SET_NOZZLE TOOL=2 SIZE=0.4 TYPE=standard']);
  // made a tool without heating in the same save, what it had is not sent
  same(one(1, { heated: false, purgex: '3' }).cmds, ['INDX_SETTING MACRO=TOOL_POSITIONS VAR=no_heat_tools VALUE=1,2']);
  // its offsets, name, note and dock stay
  same(one(2, { offz: '0.1' }, ctx({ v: Object.assign(ctx().v, { t2_offset_z: 0 }) })).cmds, ['INDX_SET_Z_OFFSET TOOL=2 Z=0.1']);
});
test('the spool field is there only with a spool tracker', function () {
  assert.strictEqual(TE.editable('spool', 1, ctx({ tools: { spool_sync: 'off' } })), false);
  assert.strictEqual(TE.editable('spool', 1, ctx({ tools: {} })), false);
  assert.strictEqual(TE.editable('spool', 1, ctx({ tools: { spool_sync: 'macro' } })), true);
  same(one(1, { spool: '9' }, ctx({ tools: { spool_sync: 'off' } })).cmds, []);
});
test('a dock that gets another tool in this save keeps only what is the dock\'s own', function () {
  var p = TE.plan({ 1: { dockx: '90', stopper: true, name: 'Zed', purgex: '3', offz: '0.2' } }, ctx(), { swapped: { 1: true } });
  same(p.errors, []);
  same(p.cmds, ['INDX_DOCK_STOPPER TOOL=1 ON=1', 'INDX_SET_DOCK TOOL=1 X=90 Y=20']);
});

test('offsets are marked as typed in or measured, as on the Setup tab', function () {
  var c = ctx();
  assert.strictEqual(TE.offsetSource(1, c, 'z'), 'cal');
  c.v.indx_src = { z_1: 'manual', xy_1: 'cal' };
  assert.strictEqual(TE.offsetSource(1, c, 'z'), 'manual');
  assert.strictEqual(TE.offsetSource(1, c, 'xy'), 'cal');
  delete c.v.t1_offset_z;
  assert.strictEqual(TE.offsetSource(1, c, 'z'), 'none');
});
test('an offset is sent only for a changed value: a to-measure mark is never cleared by saving the rest', function () {
  same(cmds(1, { purgex: '3', offx: '0.100', offy: '-0.2', offz: '0.05' }), ['SAVE_VARIABLE VARIABLE=t1_purge_extra_mm VALUE=3']);
  // the only commands that touch offsets are the setup's own
  var all = cmds(1, { offx: '0.2', offz: '0.1' }).join('\n');
  assert.ok(!/redo|CAL_REDO|SAVE_VARIABLE|INDX_SETTING/.test(all), all);
});

test('a saved value shows in the other editor: the signature follows every field', function () {
  var base = TE.signature(ctx());
  var changes = {
    t1_name: 'Z', t1_nozzle: 0.8, t1_cht: 0, t1_spool: 8, t1_purge_extra_mm: 2, t1_refill_adj_mm: 1, t1_park_retract_mm: 5, t1_material: 'PETG', t1_temp: 230,
    t1_color: '00ff00', t1_abrasive: 1, t1_offset_x: 0.5, t1_offset_y: 0.5, t1_offset_z: 0.5, t1_dock_x: 101, t1_dock_y: 21, t1_ooze_stopper: 1
  };
  Object.keys(changes).forEach(function (k) {
    var c = ctx(); c.v[k] = changes[k];
    assert.notStrictEqual(TE.signature(c), base, k);
  });
  var c2 = ctx(); c2.v.indx_tools_db.Birk.note = 'other';
  assert.notStrictEqual(TE.signature(c2), base, 'note');
  var c3 = ctx(); c3.tp.no_heat_tools = [1, 2];
  assert.notStrictEqual(TE.signature(c3), base, 'kind');
  var c4 = ctx(); c4.v.indx_src = { z_1: 'manual' };
  assert.notStrictEqual(TE.signature(c4), base, 'offset source');
  assert.strictEqual(TE.signature(ctx()), base);
});
test('the macro variables the editors read are watched, so the interface subscribes to them', function () {
  ['_TC_INFILL.refill_adj_mm', '_TC_INFILL.park_retract_mm', '_INDX_TOOLS.spool_sync', '_INDX_TOOLS.abrasive_limit', 'LOAD_FILAMENT.filament_presets'].forEach(function (w) {
    assert.ok(watched.indexOf(w) >= 0, w);
  });
  var app = src('app.js');
  // the ones the interface watches whole need no call
  assert.ok(/'gcode_macro TOOL_POSITIONS': null/.test(app));
  assert.ok(/'gcode_macro _INDX_TOOLS': \[[^\]]*'spool_sync'/.test(app));
});

// both editors use every field of the shared list
function code(f) { return src(f).replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, ''); }
['use.js', 'toolmgr.js'].forEach(function (f) {
  test(f + ' has a widget for every field of the list, and for none that is not in it', function () {
    var s = code(f), have = [];
    var re = /\bFW\.(\w+)\s*=\s*function/g, m;
    while ((m = re.exec(s))) have.push(m[1]);
    same(have.slice().sort(), TE.KEYS.slice().sort());
    assert.ok(/TE\.covers\('/.test(s), 'it checks its widgets against the list at load');
    assert.ok(/TE\.KEYS\.forEach\(function \(k\) \{[^}]*FW\[k\]/.test(s), 'it builds a widget for each key of the list');
  });
  test(f + ' builds its save commands from the shared plan, with none of its own', function () {
    var s = code(f);
    assert.ok(/TE\.plan\(/.test(s));
    // (use.js has INDX_SET_MATERIAL once more: the Filament card's Record and Mark empty, an action of the card)
    ['INDX_SET_NOZZLE', 'INDX_SET_XY_OFFSET', 'INDX_SET_Z_OFFSET', 'INDX_SET_SPOOL', 'INDX_SET_DOCK', 'INDX_TOOL_NOTE', 'INDX_SET_TOOL_NAME', 'INDX_DOCK_STOPPER', 'SAVE_VARIABLE', 'no_heat_tools VALUE'].forEach(function (c) {
      assert.ok(s.indexOf(c) < 0, f + ' builds ' + c + ' itself');
    });
    assert.ok((s.match(/INDX_SET_MATERIAL/g) || []).length === (f === 'use.js' ? 2 : 0), 'INDX_SET_MATERIAL only in the Filament card');
  });
});
test('tooledit.js loads before both editors in the interface', function () {
  var h = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
  var a = h.indexOf('js/tooledit.js'), b = h.indexOf('js/use.js'), c = h.indexOf('js/toolmgr.js');
  assert.ok(a > 0 && a < b && a < c);
  assert.ok(h.indexOf('js/app.js') < a, 'after app.js, which provides INDX.watch');
});
test('the Tools tab save stops whole on a bad change, before anything is sent [EL-UI-032]', function () {
  var s = code('use.js'), i = s.indexOf("INDX.confirmClick($('tt-save')"), j = s.indexOf('INDX.run(', i);
  var body = s.slice(i, j);
  assert.ok(/planAll\(\)/.test(body) && /errors\.length\) \{ propsSave\(\); return; \}/.test(body), 'the check returns from the save itself');
  assert.ok(!/disabled = true;\s*return;/.test(body), 'no check that only leaves a callback');
  assert.ok(/errs\.length > 0/.test(s), 'Save is disabled while a change is bad');
});
test('the library save refuses whole too', function () {
  var s = code('toolmgr.js'), i = s.indexOf("$('tm-save').addEventListener"), j = s.indexOf('INDX.run(', i);
  assert.ok(/errors\.length\) \{ say\('Not saved: '[^\n]*return; \}/.test(s.slice(i, j)));
});

// [EL-UI-048] the tool card's heater model line and its button
test('a tool with its own heater model shows it and its date', function () {
  var c = ctx();
  c.v.t1_heater_model = { kind: 'cht', nz: 0.6, max_power: 40, thermal_capacity: 2, to_ambient_r: 25 };
  c.v.indx_tools_db.Birk.cald = { heater_model: 20261210 };
  var h = TE.heaterModel(1, c);
  same([h.own, h.day, h.loaded, h.text], [true, '2026-12-10', true, 'Heater model: its own, calibrated 2026-12-10']);
});
test('without a date (INDX Macros) it says so; a model of another kind is not its own', function () {
  var c = ctx();
  c.v.t1_heater_model = { kind: 'cht', max_power: 40, thermal_capacity: 2, to_ambient_r: 25 };
  same(TE.heaterModel(1, c).text, 'Heater model: its own, calibrated (date not recorded)');
  c.v.t1_heater_model.kind = 'standard';
  same([TE.heaterModel(1, c).own, TE.heaterModel(1, c).text], [false, 'Heater model: the CHT nozzles\' model, none of its own yet']);
});
test('a tool without its own runs on its kind\'s; empty, the button is open', function () {
  var c = ctx();
  same([TE.heaterModel(0, c).own, TE.heaterModel(0, c).loaded, TE.heaterModel(0, c).text], [false, false, 'Heater model: the Standard nozzles\' model, none of its own yet']);
  c.v.t0_material = '';
  c.v.t0_fil_density = 1.24;
  assert.ok(TE.heaterModel(0, c).loaded, 'a filament density counts as loaded, as the macro checks it');
});
test('the card has the button, the print lock and the loaded refusal', function () {
  var s = src('use.js');
  assert.ok(s.indexOf("btn('Heater model', 'INDX_CAL_HEATER TOOL=' + t.i)") > 0, 'the button runs INDX_CAL_HEATER for that tool, without CONFIRM (the macro asks)');
  assert.ok(/if \(t\.hm && t\.hm\.loaded\) \{\s*hb\.disabled = true;/.test(s), 'a loaded tool: the button waits for an unload');
  var pl = src('printlock.js');
  assert.ok(/FALLBACK_CMDS = \[[^\]]*'INDX_CAL_HEATER'/.test(pl), 'a print locks INDX_CAL_HEATER');
});

console.log(passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
