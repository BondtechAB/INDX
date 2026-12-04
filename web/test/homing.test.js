// Tests for web/js/homing.js. Run: node web/test/homing.test.js
// The first test replays the reports a printer sent during a real homing
// (sensorless, Y first, then X, both toward the travel's far end).
'use strict';
var H = require('../js/homing.js');
var assert = require('assert');
var failed = 0, passed = 0;

function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}

// the travel of the printer the recording is from: any numbers do
var LIM = { min: [0, -40], max: [353, 324] };
// seconds, x, y, speed, homed_axes
var REC = [
  [0, 0, 0, 15, ''], [0.26, 0, 0, 15, ''], [0.51, 0, 0, 15, ''], [0.77, 0, 0, 0, ''],
  [2.02, 0, -222, 0, 'y'], [2.77, 0, -222, 29, 'y'], [3.02, 0, -222, 80, 'y'],
  [7.03, 0, 119, 80, 'y'], [7.28, 0, 324, 0, 'y'], [7.53, 0, 309, 0, 'y'],
  [7.79, -176, 309, 0, 'xy'], [8.54, -176, 309, 80, 'xy'],
  [11.55, 82, 309, 80, 'xy'], [11.8, 353, 309, 0, 'xy'], [12.05, 338, 309, 0, 'xy'],
  [13.55, 317, 309, 100, 'xy'], [13.8, 313, 309, 0, 'xy'], [15.55, 332, 290, 40, 'xy']
];
function replay(rec, lim, each) {
  var T = H.track();
  rec.forEach(function (r) { T.feed(r[0], [r[1], r[2]], r[3], lim, r[4]); T.tick(r[0], r[4]); if (each) each(r, T.state(), T); });
  return T;
}

test('a recorded homing: Y searched toward its far end, found, then X, then done', function () {
  var log = [];
  replay(REC, LIM, function (r, s) {
    log.push(r[0] + ' x:' + s.x.st + ' y:' + s.y.st + (s.done ? ' done' : ''));
  });
  var by = {};
  replay(REC, LIM, function (r, s) { by[r[0]] = JSON.parse(JSON.stringify(s)); });
  assert(!by[0.77].active, 'active before the first step');
  assert.strictEqual(by[2.02].y.st, 'search'); assert.strictEqual(by[2.02].y.dir, 1, 'toward Y max');
  assert.strictEqual(by[3.02].y.speed, 80, 'the feedrate');
  assert.strictEqual(by[7.03].y.st, 'search', 'a report from the middle of the search is still the search');
  assert.strictEqual(by[7.28].y.st, 'found'); assert.strictEqual(by[7.28].y.at, 324);
  assert.strictEqual(by[7.53].y.at, 309, 'the line follows the back-off');
  assert(!by[7.53].done, 'done before X is known');
  assert.strictEqual(by[7.79].x.st, 'search'); assert.strictEqual(by[7.79].x.dir, 1);
  assert.strictEqual(by[11.55].x.st, 'search');
  assert.strictEqual(by[11.8].x.st, 'found'); assert.strictEqual(by[11.8].x.at, 353);
  assert(by[11.8].done, 'not done: ' + log.join(' | '));
  assert.deepStrictEqual(by[11.8].done.axes, [true, true]);
  assert.strictEqual(by[11.8].done.x, 353); assert.strictEqual(by[11.8].done.y, 309);
});

test('after the drawing has finished, later moves start nothing', function () {
  var T = replay(REC.slice(0, 14), LIM);
  assert(T.state().done);
  T.finish();
  REC.slice(14).forEach(function (r) { T.feed(r[0], [r[1], r[2]], r[3], LIM, r[4]); });
  assert(!T.state().active);
});

test('toward the near end, X first: the directions and the order follow the reports', function () {
  // Klipper sets the position one and a half travels from the endstop
  var rec = [[0, 0, 0, 0, ''], [1, 529.5, 0, 0, 'x'], [1.3, 529.5, 0, 50, 'x'], [6, 0, 0, 0, 'x'], [6.3, 5, 0, 0, 'x'],
    [7, 5, 506, 0, 'xy'], [7.3, 5, 506, 50, 'xy'], [12, 5, -40, 0, 'xy']];
  var seen = {};
  var T = replay(rec, LIM, function (r, s) { seen[r[0]] = JSON.parse(JSON.stringify(s)); });
  assert.strictEqual(seen[1].x.st, 'search'); assert.strictEqual(seen[1].x.dir, -1, 'toward X min');
  assert.strictEqual(seen[6].x.st, 'found'); assert(!seen[6].done);
  assert.strictEqual(seen[7].y.st, 'search'); assert.strictEqual(seen[7].y.dir, -1);
  assert(T.state().done);
});

test('one axis homed again while the other is homed: done once the head has stood still a moment after it is found', function () {
  var rec = [[0, 100, 100, 0, 'xyz'], [1, -176.5, 100, 0, 'xyz'], [1.3, -176.5, 100, 80, 'xyz'], [5, 353, 100, 0, 'xyz']];
  var T = replay(rec, LIM);
  assert.strictEqual(T.state().x.st, 'found');
  assert(!T.state().done, 'done at once: the other axis could be homed next');
  T.tick(5.5, 'xyz'); assert(!T.state().done, 'done after half a second');
  T.tick(6.6, 'xyz'); assert(T.state().done, 'not done after the wait');
  assert.deepStrictEqual(T.state().done.axes, [true, false]);
});

// the reports of a real G28 on a printer that was homed already: both axes
// stay "homed" throughout, and X starts half a second after Y is found
var REC_HOMED = [
  [0, 137, -6, 0, 'xyz'], [2.51, 137, -222, 0, 'xyz'], [3.51, 137, -222, 80, 'xyz'], [7.52, 137, 114, 80, 'xyz'],
  [7.77, 137, 324, 0, 'xyz'], [8.03, 137, 309, 0, 'xyz'], [8.28, -176, 309, 0, 'xyz'], [9.03, -176, 309, 80, 'xyz'],
  [11.79, 58, 309, 80, 'xyz'], [12.04, 338, 309, 0, 'xyz'], [13.54, 318, 309, 100, 'xyz'], [13.79, 313, 309, 0, 'xyz']
];
test('a recorded G28 on a homed printer: no end between Y found and the X search, the head stays hidden', function () {
  var by = {}, ends = [];
  replay(REC_HOMED, LIM, function (r, s) { by[r[0]] = JSON.parse(JSON.stringify(s)); if (s.done) ends.push(r[0]); });
  assert.strictEqual(by[7.77].y.st, 'found');
  assert(by[7.77].active && !by[7.77].done, 'done when Y was found');
  assert(by[8.03].active && !by[8.03].done, 'done in the half second before X starts');
  assert.strictEqual(by[8.03].y.at, 309, 'the Y line follows the back-off');
  assert.strictEqual(by[8.28].x.st, 'search'); assert.strictEqual(by[8.28].y.st, 'found', 'the Y line is kept while X is searched');
  assert.strictEqual(by[11.79].x.st, 'search');
  assert.strictEqual(ends[0], 12.04, 'the homing ends when X is found, not before: ' + ends.join(','));
  assert.deepStrictEqual(by[12.04].done.axes, [true, true]);
});

test('a slow second approach after an axis is found does not end the homing: the wait counts from the last motion', function () {
  var T = H.track();
  T.feed(0, [100, -222], 80, LIM, 'xyz'); T.feed(4, [100, 324], 0, LIM, 'xyz');
  [4.5, 5, 5.5, 6, 6.5, 7].forEach(function (t) { T.feed(t, [100, 321], 3, LIM, 'xyz'); T.tick(t, 'xyz'); });
  assert(!T.state().done, 'done while the head still moved');
  T.feed(7.5, [100, 324], 0, LIM, 'xyz'); T.tick(8, 'xyz'); assert(!T.state().done);
  T.tick(8.6, 'xyz'); assert(T.state().done);
});

test('an unhomed printer whose zero lies a little outside the travel starts nothing', function () {
  var T = H.track();
  T.feed(0, [0, 0], 0, { min: [5, 5], max: [300, 300] }, '');
  T.feed(1, [0, 0], 0, { min: [5, 5], max: [300, 300] }, '');
  assert(!T.state().active);
});

test('a search that never ends is given up', function () {
  var T = H.track();
  T.feed(0, [0, -222], 0, LIM, 'y');
  assert(T.state().active);
  T.tick(60, 'y'); assert(T.state().active);
  T.tick(121, 'y'); assert(!T.state().active);
});

test('homing that fails (no axis homed any more) is given up after a moment', function () {
  var T = H.track();
  T.feed(0, [0, -222], 80, LIM, 'y');
  T.tick(1, ''); assert(T.state().active);
  T.tick(5, ''); assert(!T.state().active);
});

test('a found axis whose partner never starts is given up', function () {
  var T = H.track();
  T.feed(0, [0, -222], 80, LIM, 'y'); T.feed(4, [0, 324], 0, LIM, 'y');
  assert.strictEqual(T.state().y.st, 'found'); assert(!T.state().done);
  T.tick(10, 'y'); assert(T.state().active);
  T.tick(25, 'y'); assert(!T.state().active);
});

test('bad input is ignored', function () {
  var T = H.track();
  T.feed(0, null, 0, LIM, ''); T.feed(0, [NaN, 1], 0, LIM, ''); T.feed(0, [1, 1], 0, null, ''); T.feed(0, [1, 1], 0, { min: [0, 0], max: [0, 0] }, '');
  assert(!T.state().active);
});

console.log(passed + ' passed, ' + failed + ' failed');
if (failed) process.exit(1);
