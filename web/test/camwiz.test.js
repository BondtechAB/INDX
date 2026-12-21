// Tests for web/js/camwiz.js, the camera steps of the Camera tab [EL-UI-051].
// Run: node web/test/camwiz.test.js
'use strict';
var W = require('../js/camwiz.js');
var assert = require('assert');
var failed = 0, passed = 0;
function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}
function rec(step, more) { return Object.assign(W.newRecord('full', 'a', 1000), { step: step }, more || {}); }
function pr(more) { return Object.assign({ homed: true, level: true, on: true, finding: false, atCam: true, refOn: true, z: 24.3, fresh: true }, more || {}); }

test('a new record starts at step 1, and only its button goes on', function () {
  assert.strictEqual(W.derive(rec(1), pr({ on: false })), 1);
  assert.strictEqual(W.derive(rec(1), pr({ homed: false, on: false })), 1);
  assert.strictEqual(W.derive(null, pr()), 0);
});
test('not homed or not level: back to step 1 from every step before the last', function () {
  for (var s = 1; s <= 7; s++) {
    assert.strictEqual(W.derive(rec(s), pr({ homed: false })), 1, 'homed ' + s);
    assert.strictEqual(W.derive(rec(s), pr({ level: false })), 1, 'level ' + s);
  }
  assert.strictEqual(W.derive(rec(3, { nolevel: true }), pr({ level: false, atCam: false })), 3, 'a printer that does not level');
});
test('the camera off again: step 2; the head gone from the camera: step 3', function () {
  assert.strictEqual(W.derive(rec(5), pr({ on: false })), 2);
  assert.strictEqual(W.derive(rec(5, { coarseZ: 24.3 }), pr({ atCam: false })), 3);
  assert.strictEqual(W.derive(rec(6, { focusZ: 24.3 }), pr({ refOn: false })), 3, 'another tool on the head');
});
test('the printer never pulls a step forward', function () {
  assert.strictEqual(W.derive(rec(3), pr()), 4, 'over the camera: the height is looked at first');
  assert.strictEqual(W.derive(rec(4), pr()), 4);
});
test('focus and center only near the height they were left at', function () {
  assert.strictEqual(W.derive(rec(5, { coarseZ: 24.8 }), pr()), 5);
  assert.strictEqual(W.derive(rec(5, { coarseZ: 27 }), pr()), 4);
  assert.strictEqual(W.derive(rec(6, { focusZ: 24.3, coarseZ: 24.3 }), pr()), 6);
  assert.strictEqual(W.derive(rec(6, { focusZ: 24.3, coarseZ: 24.3 }), pr({ z: 25.5 })), 5);
  assert.strictEqual(W.derive(rec(6, { focusZ: 24.3, coarseZ: 24.3 }), pr({ z: 30 })), 4);
  assert.strictEqual(W.derive(rec(5), pr({ z: null })), 4);
});
test('the tools need a camera reference saved since the last homing', function () {
  assert.strictEqual(W.derive(rec(7), pr({ atCam: false, refOn: false })), 7);
  assert.strictEqual(W.derive(rec(7), pr({ fresh: false, atCam: false })), 3);
  assert.strictEqual(W.derive(rec(7), pr({ fresh: false })), 4);
});
test('the find by hand has X and Y off: step 3 until the head is back at the camera', function () {
  assert.strictEqual(W.derive(rec(3), pr({ finding: true, homed: false, atCam: false, level: false })), 3);
  assert.strictEqual(W.derive(rec(3), pr({ finding: true })), 4);
});
test('the last step ends when the camera is noted off', function () {
  assert.strictEqual(W.derive(rec(8), pr({ homed: false })), 8);
  assert.strictEqual(W.derive(rec(8), pr({ on: false })), W.DONE);
});

test('a record from the database is read, anything else is not', function () {
  var r = rec(7, { tools: { 1: { state: 'saved' }, 2: { state: 'odd' }, x: { state: 'open' } }, coarseZ: '24.5' });
  var o = W.readRecord(JSON.parse(JSON.stringify(r)));
  assert.strictEqual(o.step, 7); assert.strictEqual(o.coarseZ, 24.5); assert.deepStrictEqual(Object.keys(o.tools), ['1']);
  [null, 5, 'x', {}, { v: 2, mode: 'full', step: 3 }, { v: 1, mode: 'odd', step: 3 }, { v: 1, mode: 'full', step: 12 }, { v: 1, mode: 'full' }].forEach(function (b) {
    assert.strictEqual(W.readRecord(b), null, JSON.stringify(b));
  });
});
test('another page used it in the last minute', function () {
  var r = rec(4, { at: 100000, by: 'a' });
  assert.strictEqual(W.elsewhere(r, 'b', 130000), true);
  assert.strictEqual(W.elsewhere(r, 'a', 130000), false);
  assert.strictEqual(W.elsewhere(r, 'b', 161000), false);
});

test('a held up Klipper: the seconds to wait, from the printer\'s own words', function () {
  var m = "INDX_CAM_NUDGE: Klipper was held up 10.2 s (12 s ago), and the machine's clocks need to settle before anything moves. Wait 288 s more, or run FIRMWARE_RESTART. Nothing moved.";
  assert.deepStrictEqual(W.isHold(m), { wait: 288 });
  assert.deepStrictEqual(W.isHold('INDX_CAM_Z: Klipper was held up 3 s.'), { wait: 300 }, 'no number: the longest');
  assert.strictEqual(W.isHold('T0 was not picked up. Wait 10 s'), null);
  assert.strictEqual(W.isHold(null), null);
});

test('where the camera must not stand, from the printer\'s own positions', function () {
  var l = W.placeList({ clearY: 260, dir: 1, homeX: 165, homeY: 150.4, points: [[30, 20], [30, 220]] });
  assert.deepStrictEqual(l, ['The docks: behind Y260.', 'The Z home spot: X165 Y150.', 'The levelling points: X30 Y20, X30 Y220.']);
  assert.deepStrictEqual(W.placeList({ clearY: 70, dir: -1, homeX: NaN, homeY: NaN }), ['The docks: in front of Y70.']);
  assert.deepStrictEqual(W.placeList({ clearY: null }), []);
  // positions only: no distance to keep, no rule with a number
  assert(!/mm|at least|away/.test(l.join(' ')));
});

test('a step down: deep over 1 mm below the saved focus, low under the clear height', function () {
  var sv = { cam_pos_z: 24.3, cam_clear_z: 27.3 };
  assert.deepStrictEqual(W.zStep(28, -1, sv), { t: 27, deep: false, low: true });
  assert.strictEqual(W.zStep(23.5, -0.2, sv).deep, false, 'exactly 1 mm is not deep');
  assert.strictEqual(W.zStep(23.3, -0.2, sv).deep, true);
  assert.strictEqual(W.zStep(22, 1, sv).deep, false, 'up is never asked');
  assert.deepStrictEqual(W.zStep(23, -1, {}), { t: 22, deep: false, low: false });
});

test('the kept scale: holds within 3 % and 3 degrees', function () {
  var M = [[0.016, 0], [0, -0.016]];
  assert.strictEqual(W.scaleHolds(M, [12.5, 0], [0.2, 0]), true);
  assert.strictEqual(W.scaleHolds(M, [12.8, 0.3], [0.2, 0]), true);
  assert.strictEqual(W.scaleHolds(M, [13.1, 0], [0.2, 0]), false, 'another scale');
  assert.strictEqual(W.scaleHolds(M, [12.46, 1.1], [0.2, 0]), false, 'turned 5 degrees');
  assert.strictEqual(W.scaleHolds(M, [-12.5, 0], [0.2, 0]), false, 'turned half round');
  assert.strictEqual(W.scaleHolds(M, [0, 0], [0.2, 0]), false, 'nothing moved');
});

test('the camera was moved: the same steps, the tools only checked', function () {
  assert.strictEqual(W.steps('full'), W.STEPS);
  assert.strictEqual(W.steps('moved').length, 8);
  assert(/^Check one tool/.test(W.steps('moved')[6].mark) && W.steps('moved')[5] === W.STEPS[5]);
});
test('how far to the middle of the image, and when the nudges do not reach', function () {
  var J = [[60, 0], [0, -60]];
  assert.deepStrictEqual(W.toMiddle(J, [60, 60]), { x: 1, y: -1, far: false });
  var d = W.toMiddle(J, [-270, 12]);
  assert(Math.abs(d.x + 4.5) < 1e-9 && Math.abs(d.y + 0.2) < 1e-9 && d.far);
  // a camera turned 90 degrees
  d = W.toMiddle([[0, 60], [60, 0]], [180, 60]);
  assert(Math.abs(d.x - 1) < 1e-9 && Math.abs(d.y - 3) < 1e-9 && d.far);
  assert.strictEqual(W.toMiddle([[0, 0], [0, 0]], [1, 1]), null);
  assert.strictEqual(W.moveFits(270, 15), true);
  assert.strictEqual(W.moveFits(270, 270), false, 'it did not move');
});

test('the moves that tell how far a mm is: longer when few px, refused when wrong', function () {
  // 62 px per mm, turned 6 degrees: 0.1 mm is 6 px, mostly noise
  var c = Math.cos(0.105) * 62, s = Math.sin(0.105) * 62, J = [[c, s], [s, -c]];
  assert.strictEqual(W.probe(J, 0.1).next, 0.5);
  assert.deepStrictEqual(W.probe(J, 0.5), {});
  assert.deepStrictEqual(W.probe([[250, 0], [0, -250]], 0.1), {}, '25 px: enough');
  assert.strictEqual(W.probe([[0, 0], [0, 0]], 0.1).next, 0.8, 'never more than 0.8 mm');
  assert(/hardly moved/.test(W.probe([[1, 0], [0, 1]], 0.8).why));
  assert(/should be the same and 90/.test(W.probe([[250, 0], [0, 200]], 0.1).why), 'not the same length');
  assert(/should be the same and 90/.test(W.probe([[250, 60], [0, 243]], 0.1).why), 'not at right angles');
});
test('over 1 mm below the saved focus height', function () {
  assert.strictEqual(W.deepAt(23.2, { cam_pos_z: 24.3 }), true);
  assert.strictEqual(W.deepAt(23.3, { cam_pos_z: 24.3 }), false);
  assert.strictEqual(W.deepAt(1, {}), false, 'no height saved');
});

test('the tools left to measure, and those that wait for the person', function () {
  var r = rec(7, { tools: { 10: { state: 'open' }, 2: { state: 'open' }, 1: { state: 'saved' }, 3: { state: 'aside' }, 4: { state: 'check' }, 5: { state: 'left' } } });
  assert.deepStrictEqual(W.openTools(r), [2, 10]);
  assert.deepStrictEqual(W.waiting(r), [3, 4]);
  assert.deepStrictEqual(W.openTools(null), []);
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
