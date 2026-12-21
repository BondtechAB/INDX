// Tests for web/js/vision.js. Run: node web/test/vision.test.js
'use strict';
var V = require('../js/vision.js');
var assert = require('assert');
var failed = 0, passed = 0;

function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}

function near(a, b, tol, what) {
  assert(Math.abs(a - b) <= tol, (what || '') + ' ' + a + ' vs ' + b + ' (tol ' + tol + ')');
}

// Deterministic noise
var seed = 12345;
function rnd() { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; }

// A bright face with a dark disc (the orifice), anti-aliased edge, noise.
function disc(w, h, cx, cy, r, opts) {
  opts = opts || {};
  var g = new Float32Array(w * h);
  var bg = opts.bg != null ? opts.bg : 200, fg = opts.fg != null ? opts.fg : 40;
  for (var y = 0; y < h; y++) {
    for (var x = 0; x < w; x++) {
      var d = Math.hypot(x + 0.5 - cx, y + 0.5 - cy) - r;
      var t = Math.max(0, Math.min(1, 0.5 - d));
      var v = bg + (fg - bg) * t + (rnd() - 0.5) * (opts.noise || 10);
      if (opts.blur) v = bg + (fg - bg) * Math.max(0, Math.min(1, 0.5 - d / opts.blur));
      g[y * w + x] = v;
    }
  }
  return g;
}

test('toGray uses luma weights', function () {
  var g = V.toGray(new Uint8ClampedArray([255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255]), 3, 1);
  near(g[0], 76.245, 0.01); near(g[1], 149.685, 0.01); near(g[2], 29.07, 0.01);
});

test('otsu splits a two-level image', function () {
  var g = new Float32Array(100);
  for (var i = 0; i < 100; i++) g[i] = i < 50 ? 30 : 220;
  var t = V.otsu(g, 10, 10);
  assert(t > 30 && t < 220, 't=' + t);
});

test('circle fit recovers an exact circle', function () {
  var pts = [];
  for (var a = 0; a < 360; a += 10) pts.push([50 + 12 * Math.cos(a * Math.PI / 180), 40 + 12 * Math.sin(a * Math.PI / 180)]);
  var f = V.fitCircle(pts);
  near(f.x, 50, 1e-6, 'x'); near(f.y, 40, 1e-6, 'y'); near(f.r, 12, 1e-6, 'r');
});

test('findNozzle finds a noisy disc to 0.3 px', function () {
  var w = 160, h = 120, cx = 83.37, cy = 57.81;
  var g = disc(w, h, cx, cy, 9.5, { noise: 20 });
  var r = V.findNozzle(g, w, h, { x: 30, y: 20, w: 100, h: 80 }, {});
  assert(r.ok, r.reason);
  near(r.x, cx, 0.3, 'x'); near(r.y, cy, 0.3, 'y');
});

test('findNozzle ignores a spot touching the search edge and picks the central one', function () {
  var w = 200, h = 150;
  var g = disc(w, h, 100.2, 75.6, 8, { noise: 6 });
  var g2 = disc(w, h, 34, 75, 10, { noise: 0 });
  for (var i = 0; i < g.length; i++) g[i] = Math.min(g[i], g2[i]);
  var r = V.findNozzle(g, w, h, { x: 30, y: 20, w: 140, h: 110 }, {});
  assert(r.ok, r.reason);
  near(r.x, 100.2, 0.4, 'x'); near(r.y, 75.6, 0.4, 'y');
});

test('findNozzle reports a clear reason when nothing is there', function () {
  var g = new Float32Array(100 * 100).fill(128);
  var r = V.findNozzle(g, 100, 100, { x: 10, y: 10, w: 80, h: 80 }, {});
  assert(!r.ok && /No dark round spot/.test(r.reason), JSON.stringify(r));
});

test('findNozzle bright polarity', function () {
  var g = disc(120, 120, 60.4, 59.2, 7, { bg: 30, fg: 230, noise: 8 });
  var r = V.findNozzle(g, 120, 120, { x: 20, y: 20, w: 80, h: 80 }, { dark: false });
  assert(r.ok, r.reason);
  near(r.x, 60.4, 0.3); near(r.y, 59.2, 0.3);
});

test('sharpness is higher for a sharp edge than a blurred one', function () {
  var sharp = V.sharpness(disc(80, 80, 40, 40, 15, { noise: 0 }), 80, 80);
  var soft = V.sharpness(disc(80, 80, 40, 40, 15, { noise: 0, blur: 6 }), 80, 80);
  assert(sharp > 3 * soft, sharp + ' vs ' + soft);
});

test('focusPeak finds the vertex of a log-parabola', function () {
  var zs = [], vs = [];
  for (var z = 2.5; z <= 3.501; z += 0.05) { zs.push(+z.toFixed(3)); vs.push(Math.exp(-40 * (z - 3.137) * (z - 3.137)) * 1000); }
  var p = V.focusPeak(zs, vs);
  assert(p.fitted); near(p.z, 3.137, 0.002);
});

test('focusPeak falls back to the best sample at the edge', function () {
  var p = V.focusPeak([1, 2, 3], [5, 4, 3]);
  near(p.z, 1, 1e-9);
});

test('inv2 and mul2v', function () {
  var m = [[2, 1], [0.5, 3]], i = V.inv2(m);
  var v = V.mul2v(i, V.mul2v(m, [0.7, -1.3]));
  near(v[0], 0.7, 1e-12); near(v[1], -1.3, 1e-12);
  assert(V.inv2([[1, 2], [2, 4]]) === null);
});

test('calibMatrix recovers scale and rotation; pxToMm inverts it', function () {
  var ppm = 238.4, rot = 1.8 * Math.PI / 180;
  // camera seen from below: machine +Y shows as image -y (mirrored axes)
  var J = [[ppm * Math.cos(rot), ppm * Math.sin(rot)], [ppm * Math.sin(rot), -ppm * Math.cos(rot)]];
  var c0 = { x: 320.4, y: 241.9 };
  function at(mx, my) { var p = V.mul2v(J, [mx, my]); return { x: c0.x + p[0], y: c0.y + p[1] }; }
  var cal = V.calibMatrix(at(0.5, 0), at(-0.5, 0), at(0, 0.5), at(0, -0.5), 0.5);
  near(cal.pxPerMm, ppm, 1e-9, 'px/mm'); near(cal.rotationDeg, 1.8, 1e-9, 'rot');
  near(Math.abs(cal.axesDeg), 90, 1e-9, 'axes');
  var mm = V.pxToMm(cal.M, at(0.123, -0.045).x - c0.x, at(0.123, -0.045).y - c0.y);
  near(mm[0], 0.123, 1e-9, 'mx'); near(mm[1], -0.045, 1e-9, 'my');
});

test('calibMatrix with detection noise stays within 1 %', function () {
  var J = [[240, 3], [-2, -241]], c0 = { x: 300, y: 200 };
  function at(mx, my) { var p = V.mul2v(J, [mx, my]); return { x: c0.x + p[0] + (rnd() - 0.5) * 0.6, y: c0.y + p[1] + (rnd() - 0.5) * 0.6 }; }
  var cal = V.calibMatrix(at(0.5, 0), at(-0.5, 0), at(0, 0.5), at(0, -0.5), 0.5);
  near(cal.pxPerMm, 240.5, 2.5, 'px/mm');
});

test('rawToView and viewToRaw round trip for every rotation and flip', function () {
  [0, 90, 180, 270].forEach(function (rot) {
    [false, true].forEach(function (fh) {
      [false, true].forEach(function (fv) {
        var v = V.rawToView(123.5, 45.25, 640, 480, rot, fh, fv);
        var r = V.viewToRaw(v.x, v.y, 640, 480, rot, fh, fv);
        near(r.x, 123.5, 1e-9, 'x ' + rot + fh + fv); near(r.y, 45.25, 1e-9, 'y ' + rot + fh + fv);
      });
    });
  });
  var v = V.rawToView(0, 0, 640, 480, 90, false, false);
  near(v.x, 480, 0); near(v.y, 0, 0); near(v.w, 480, 0); near(v.h, 640, 0);
});

// A nozzle seen from below: a sparkly bright face (radius 150) on a dark
// background, its bore (radius 50, dark) 15 px off the face center, and a
// bright filament string running out from the rim.
function nozzle(w, h, fx, fy, bx, by) {
  var g = new Float32Array(w * h);
  for (var y = 0; y < h; y++) {
    for (var x = 0; x < w; x++) {
      var df = Math.hypot(x + 0.5 - fx, y + 0.5 - fy) - 150, db = Math.hypot(x + 0.5 - bx, y + 0.5 - by) - 50;
      var v = 20 + 6 * rnd();
      if (df < 0) v = 90 + 160 * rnd();                 // speckled machined face
      if (db < 0) v = 30 + 10 * rnd();                  // bore
      if (Math.abs(y + 0.5 - fy) < 4 && x > fx + 100 && x < fx + 230) v = 200;   // string
      g[y * w + x] = v;
    }
  }
  return g;
}

test('face rim, not the off-centre bore: the center is the face center', function () {
  var w = 800, h = 600, g = nozzle(w, h, 400.3, 300.6, 412.3, 291.6);
  var r = V.findNozzle(g, w, h, { x: 0, y: 0, w: w, h: h }, { dark: true });
  assert(r.ok, r.reason);
  assert(/face rim/.test(r.method), r.method);
  near(r.x, 400.3, 1.0, 'x'); near(r.y, 300.6, 1.0, 'y');
  near(r.face.r, 150, 2, 'face r');
  assert(r.ecc, 'bore check missing');
  near(r.ecc.x, 12, 2, 'ecc x'); near(r.ecc.y, -9, 2, 'ecc y');
});

test('contrast of black on white is 21', function () {
  near(V.contrast('#000000', '#ffffff'), 21, 1e-9);
});

// Drift interpolation of the camera's automatic run: a reference that
// creeps linearly drops out of every tool's offset
test('refAt interpolates between the reference readings and holds outside', function () {
  var refs = [{ x: 10, y: 20, at: 300 }, { x: 10.002, y: 20.010, at: 0 }, { x: 10.004, y: 20.020, at: 600 }];
  var r = V.refAt(refs, 150);
  near(r.x, 10.001, 1e-9, 'x'); near(r.y, 20.005, 1e-9, 'y');
  r = V.refAt(refs, 450);
  near(r.x, 10.002, 1e-9, 'x'); near(r.y, 20.010, 1e-9, 'y');
  r = V.refAt(refs, -50);
  near(r.y, 20.010, 1e-9, 'before the first');
  r = V.refAt(refs, 900);
  near(r.y, 20.020, 1e-9, 'after the last');
});

test('driftOffsets: a linear creep of the machine drops out', function () {
  // the whole machine creeps 0.4 um per second in Y; T1 sits +0.150, T2 -0.080
  function creep(at) { return 0.0004 * at; }
  var refs = [0, 250, 500].map(function (at) { return { x: 5, y: 7 + creep(at), at: at }; });
  var meas = [{ x: 5.150, y: 7 + creep(60), at: 60 }, { x: 4.920, y: 7.1 + creep(190), at: 190 }, { x: 5.150, y: 7 + creep(320), at: 320 }];
  var o = V.driftOffsets(refs, meas);
  near(o[0].x, 0.150, 1e-9, 'T1 x'); near(o[0].y, 0, 1e-9, 'T1 y');
  near(o[1].x, -0.080, 1e-9, 'T2 x'); near(o[1].y, 0.1, 1e-9, 'T2 y');
  near(o[2].y, 0, 1e-9, 'T1 again y');
  // against the first reference alone it would have been off by the creep
  assert(Math.abs((meas[2].y - refs[0].y) - 0) > 0.1, 'the creep is there without the interpolation');
});

// The camera steps look for a tip over the whole image, at any height and
// anywhere in the frame [EL-UI-051]
test('findNozzle finds a tip near each edge of the whole image', function () {
  var w = 320, h = 240, r = 9;
  [[16, 120], [304, 120], [160, 16], [160, 224], [17, 18], [303, 222]].forEach(function (c) {
    var f = V.findNozzle(disc(w, h, c[0], c[1], r, { noise: 12 }), w, h, { x: 0, y: 0, w: w, h: h }, {});
    assert(f.ok, c + ': ' + f.reason);
    near(f.x, c[0], 0.5, 'x at ' + c); near(f.y, c[1], 0.5, 'y at ' + c);
  });
});
test('findNozzle finds an unfocused tip to 1 px, and a plain noisy image has no spot that stays', function () {
  var w = 320, h = 240;
  [4, 8, 12].forEach(function (b) {
    var f = V.findNozzle(disc(w, h, 180.4, 101.7, 12, { blur: b, noise: 0 }), w, h, { x: 0, y: 0, w: w, h: h }, {});
    assert(f.ok, 'blur ' + b + ': ' + f.reason);
    near(f.x, 180.4, 1, 'x'); near(f.y, 101.7, 1, 'y');
  });
  for (var k = 0; k < 6; k++) {
    var rs = [0, 1, 2].map(function () { return V.findNozzle(disc(w, h, -100, -100, 5, { noise: 12 }), w, h, { x: 0, y: 0, w: w, h: h }, {}); }).filter(function (r) { return r.ok; });
    assert.strictEqual(V.agree(rs, h).length, 0, 'noise is no nozzle');
  }
});
test('agree keeps the frames that show the same spot', function () {
  var a = { x: 100, y: 80 }, b = { x: 101, y: 80.5 }, c = { x: 220, y: 30 };
  assert.deepStrictEqual(V.agree([a, c, b], 240), [a, b]);
  assert.deepStrictEqual(V.agree([a, c], 240), []);
  assert.deepStrictEqual(V.agree([a], 240), []);
});
test('sameImage: every pixel the same, as a stream that stands still gives', function () {
  var a = new Uint8Array([1, 2, 3]), b = new Uint8Array([1, 2, 3]), c = new Uint8Array([1, 2, 4]);
  assert.strictEqual(V.sameImage(a, b), true);
  assert.strictEqual(V.sameImage(a, c), false);
  assert.strictEqual(V.sameImage(null, a), false);
  assert.strictEqual(V.sameImage(a, new Uint8Array([1, 2])), false);
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
