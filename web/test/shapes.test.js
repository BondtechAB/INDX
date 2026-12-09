// Tests for web/js/shapes.js. Run: node web/test/shapes.test.js
// The pieces the machine map draws are traced from the CAD drawing at 1:1:
// these checks hold the true scale and the features the interface relies on.
'use strict';
var S = require('../js/shapes.js');
var assert = require('assert');
var failed = 0, passed = 0;

function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}
function near(a, b, tol, what) { assert(Math.abs(a - b) <= tol, what + ': ' + a + ' vs ' + b); }
function arcs(d) { var m, re = /A([\d.]+) [\d.]+ 0 [01] [01] /g, out = []; while ((m = re.exec(d))) out.push(+m[1]); return out; }

test('every piece has an outline, a box and valid paths', function () {
  ['head', 'tool', 'toolOn', 'cpap', 'duct', 'dock'].forEach(function (n) {
    var o = S[n];
    assert(o && o.outline.length, n + ' has no outline');
    assert(o.box.length === 4 && o.box[0] < o.box[2] && o.box[1] < o.box[3], n + ' box');
    o.outline.concat(o.lines).forEach(function (d) { assert(/^M[-\d. LA]+Z$/.test(d), n + ' path: ' + d.slice(0, 40)); });
  });
});

test('true scale: the sizes of the pieces in millimetres', function () {
  near(S.head.box[2] - S.head.box[0], 50, 1, 'head width');
  near(S.head.box[3] - S.head.box[1], 77.7, 1, 'head depth');
  near(S.tool.box[2] - S.tool.box[0], 20, 0.6, 'tool width');
  near(S.cpap.box[2] - S.cpap.box[0], 62.6, 1, 'CPAP adapter width');
  near(S.duct.box[2] - S.duct.box[0], 74.5, 1, 'duct pair width');
  near(S.dock.box[2] - S.dock.box[0], 28.7, 1, 'dock width');
});

test('the nozzle is the origin: pieces that are symmetric lie around x 0', function () {
  ['head', 'tool', 'cpap', 'duct'].forEach(function (n) { near(S[n].box[0] + S[n].box[2], 0, 0.3, n + ' centre'); });
  near(S.tool.circles[0][0], 0, 0.01, 'nozzle x'); near(S.tool.circles[0][1], 0, 0.01, 'nozzle y');
});

test("the tool's top is one true arc of 10 mm around the nozzle", function () {
  var a = arcs(S.tool.outline[0]).filter(function (r) { return Math.abs(r - 10) < 0.2; });
  assert(a.length === 1, 'arcs of 10 mm: ' + arcs(S.tool.outline[0]).join(', '));
  near(S.tool.box[1], -10, 0.15, 'the top of the arc');
});

test('a tool on the head shows its body and its pin only: narrower than the whole tool', function () {
  assert(S.toolOn.outline.length === 2, 'body and pin');
  assert(S.toolOn.box[2] - S.toolOn.box[0] < 13, 'body width ' + (S.toolOn.box[2] - S.toolOn.box[0]));
  near(S.toolOn.box[3], S.tool.box[3], 0.4, 'the pin reaches as far as the whole tool');
});

test('the two ducts are mirror images', function () {
  assert(S.duct.outline.length === 2, 'two ducts');
  near(S.duct.box[0], -S.duct.box[2], 0.01, 'left and right');
});

test('the activation button is at the edge of the head toward the docks, left of the nozzle, over the dock magnet', function () {
  var t = S.head.trigger, m = S.dock.magnet;
  assert(t[0] + t[2] < 0, 'left of the nozzle');
  near(t[1] + t[3] / 2, S.head.box[3], 1, 'at the edge toward the docks');
  // at a dock the dock's magnet lies under the button: they overlap in x and touch in y
  assert(m[0] < t[0] + t[2] && m[0] + m[2] > t[0], 'the dock magnet lies under the button in x');
  near(m[1] + m[3], t[1], 1.5, 'the dock magnet reaches the button');
});

test('labels lie on their pieces', function () {
  var h = S.head.label, d = S.dock.label;
  assert(h[1] > S.head.box[1] && h[1] < 0, 'head label on the head, behind the nozzle');
  assert(d[0] > S.dock.box[0] && d[0] < S.dock.box[2] && d[1] > S.dock.box[1] && d[1] < S.dock.box[3], 'dock label on the dock');
});

console.log(passed + ' passed, ' + failed + ' failed');
if (failed) process.exit(1);
