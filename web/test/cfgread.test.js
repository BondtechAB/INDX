// Tests for web/js/cfgread.js. Run: node web/test/cfgread.test.js
// What the interface reads from printer.cfg: INDX's small copy first, the whole
// config once the printer stands still; the same shape from both.
// [EL-API-009]
'use strict';
var C = require('../js/cfgread.js');
var assert = require('assert');
var failed = 0, passed = 0;

function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}

var SETTINGS = {
  load_cell_probe: { reference_tare_counts: [14537, -3257], sensor_orientation: 'inverted', counts_per_gram: 222.09 },
  stepper_x: { endstop_pin: 'tmc5160_stepper_x: virtual_endstop' }, stepper_y: { endstop_pin: '^PA2' },
  extruder: { filament_diameter: 1.75 },
  'indx_station bucket': { zone: [1, 2, 3, 4] },
  'probe_eddy_current btt': { sensor_type: 'ldc1612' },
  indx_tool_align: { sensor_x: 100, sensor_y: -20 },
  'temperature_sensor host': { sensor_type: 'temperature_host' },
  'gcode_macro _indx_tools': { variable_abrasive_limit: '0.6' },
  quad_gantry_level: { points: [[1, 2]] }, bed_mesh: {},
  axis_twist_compensation: {}, 'axis_twist_compensation scanner': { points: [[0.01, 0]] }, 'axis_twist_compensation beacon_proximity': {}
};
// the copy _INDX_CFG_LOAD makes of it (tools/test_cfg_cache.py checks the loader)
var COPY_S = {
  load_cell_probe: { reference_tare_counts: [14537, -3257], sensor_orientation: 'inverted' },
  stepper_x: { endstop_pin: 'tmc5160_stepper_x:virtual_endstop' }, stepper_y: { endstop_pin: '^PA2' },
  extruder: { filament_diameter: 1.75 }, 'indx_station bucket': {}, quad_gantry_level: { points: [[1, 2]] }
};
var COPY_R = { 'probe_eddy_current btt': {}, indx_tool_align: {} };

test('the whole config: everything the interface uses', function () {
  var g = C.fromSettings(SETTINGS);
  assert.strictEqual(g.lc, SETTINGS.load_cell_probe);
  assert.strictEqual(g.cfg.full, true);
  assert.deepStrictEqual(g.cfg.stations, ['bucket']);
  assert.deepStrictEqual(g.cfg.sensorTypes, { 'temperature_sensor host': 'temperature_host' });
  assert.deepStrictEqual(g.cfg.xySensor, { x: 100, y: -20 });
  assert.deepStrictEqual(Object.keys(g.cfg.macros), ['gcode_macro _indx_tools']);
  assert.strictEqual(g.cfg.filamentDiameter, 1.75);
  assert.deepStrictEqual(g.cfg.twistMaps, ['scanner'], 'only the probes with a measured map');
  assert.deepStrictEqual(g.cfg.sections, { quad_gantry_level: true, z_tilt: false, bed_mesh: true, scanner_z_seek: false });
});

test('no config (Klipper answered without one): empty values, as before', function () {
  var g = C.fromSettings(undefined);
  assert.strictEqual(g.lc, null);
  assert.deepStrictEqual(g.cfg.endstops, { x: '', y: '' });
  assert.strictEqual(g.cfg.xySensor, null);
});

test('the copy: the load cell zero, the stations, the endstops and the filament the same as from the config', function () {
  var a = C.fromSettings(SETTINGS), b = C.fromCopy(COPY_S, COPY_R);
  assert.deepStrictEqual(b.lc.reference_tare_counts, a.lc.reference_tare_counts);
  assert.strictEqual(b.lc.sensor_orientation, a.lc.sensor_orientation);
  ['stations', 'filamentDiameter'].forEach(function (k) { assert.deepStrictEqual(b.cfg[k], a.cfg[k], k); });
  // the pin without its space: still sensorless (use.js looks for virtual_endstop)
  assert.ok(/virtual_endstop/.test(b.cfg.endstops.x) && !/virtual_endstop/.test(b.cfg.endstops.y));
  assert.strictEqual(b.cfg.full, false);
});

test('the copy: what it does not hold stays unknown (macros, sections), not wrong', function () {
  var b = C.fromCopy(COPY_S, COPY_R);
  assert.strictEqual(b.cfg.macros, null);
  assert.strictEqual(b.cfg.sections, null);
  assert.strictEqual(b.cfg.xySensor, null);
  assert.deepStrictEqual(b.cfg.sensorTypes, {});
});

test('the copy not loaded yet (the first second after a start, or older macros): null, the interface waits for the config', function () {
  assert.strictEqual(C.fromCopy({}, {}), null);
  assert.strictEqual(C.fromCopy(undefined, undefined), null);
  assert.strictEqual(C.fromCopy('', ''), null);
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
