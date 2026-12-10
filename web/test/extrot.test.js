// Tests for web/js/extrot.js and its wiring. Run: node web/test/extrot.test.js
// The status line's green check mark turns with the extruder motor: its
// angle follows the commanded extruder position (motion_report), with the
// motor's turn per mm from printer.cfg.
'use strict';
var X = require('../js/extrot.js');
var assert = require('assert');
var fs = require('fs');
var path = require('path');
var failed = 0, passed = 0;

function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}
function src(p) { return fs.readFileSync(path.join(__dirname, '..', p), 'utf8'); }
function near(a, b, tol, what) { assert.ok(Math.abs(a - b) <= tol, (what || '') + ' ' + a + ' vs ' + b); }

test('degrees per mm: rotation_distance, gear_ratio in either form, else the fixed ratio', function () {
  near(X.degPerMm({ rotation_distance: 5.7 }), 360 / 5.7, 1e-9);
  near(X.degPerMm({ rotation_distance: 22.6, gear_ratio: [[50, 17]] }), 360 * 50 / 17 / 22.6, 1e-9);
  near(X.degPerMm({ rotation_distance: 22.6, gear_ratio: '50:17' }), 360 * 50 / 17 / 22.6, 1e-9);
  near(X.degPerMm({ rotation_distance: 10, gear_ratio: '3:1, 2:1' }), 360 * 6 / 10, 1e-9);
  near(X.degPerMm({ rotation_distance: 10, gear_ratio: [] }), 36, 1e-9);
  assert.strictEqual(X.degPerMm(null), X.FALLBACK);
  assert.strictEqual(X.degPerMm({ rotation_distance: 0 }), X.FALLBACK);
  assert.strictEqual(X.degPerMm({}), X.FALLBACK);
});

// A drive: segments [{dur, v (signed mm/s)}] from e = 100. Reported every
// 0.25 s while something changes (Moonraker sends what changed), drawn at
// 60 frames a second. Returns the frames {t, deg, truth (deg), moving}.
function drive(segs, k) {
  var T = X.track(); if (k) T.ratio(k);
  var kk = k || X.FALLBACK, out = [], end = 0;
  segs.forEach(function (s) { end += s.dur; });
  function truth(t) {
    var e = 100, t0 = 0;
    for (var i = 0; i < segs.length; i++) {
      var s = segs[i], u = Math.min(s.dur, Math.max(0, t - t0));
      e += s.v * u; t0 += s.dur;
    }
    return e;
  }
  function vel(t) {
    var t0 = 0;
    for (var i = 0; i < segs.length; i++) { if (t < t0 + segs[i].dur) return segs[i].v; t0 += segs[i].dur; }
    return 0;
  }
  var nextRep = 0, lastE = null, lastV = null;
  for (var now = 0; now < end + 1.5; now += 1 / 60) {
    if (now >= nextRep) {
      var e = truth(now), v = Math.abs(vel(now));
      if (e !== lastE || v !== lastV) { T.push(now + 0.005, e, v); lastE = e; lastV = v; }
      nextRep += 0.25;
    }
    var f = T.frame(now + 0.005);
    out.push({ t: now, deg: f.deg, truth: (truth(now) - 100) * kk, moving: f.moving });
  }
  return out;
}

test('steady extrusion: the angle follows the extruded length, smoothly, never backwards', function () {
  var k = 360 / 5.7, fr = drive([{ dur: 0.5, v: 0 }, { dur: 4, v: 3 }, { dur: 1, v: 0 }], k);
  for (var i = 1; i < fr.length; i++) assert.ok(fr[i].deg >= fr[i - 1].deg - 1e-9, 'went back at ' + fr[i].t.toFixed(2));
  // in the middle of the run within about a sixth of a turn of the motor
  fr.filter(function (f) { return f.t > 1.5 && f.t < 4; }).forEach(function (f) { near(f.deg, f.truth, 60, 'at ' + f.t.toFixed(2)); });
  // no frame-to-frame step larger than the motor turns in three frames
  var big = 0; for (var j = 1; j < fr.length; j++) big = Math.max(big, fr[j].deg - fr[j - 1].deg);
  assert.ok(big < 3 * 3 * k / 60 + 5, 'a step of ' + big.toFixed(1) + ' degrees');
});

test('a retraction turns it back, and extruding again turns it forward', function () {
  var k = 50, fr = drive([{ dur: 1, v: 2 }, { dur: 0.5, v: -4 }, { dur: 1, v: 2 }, { dur: 1, v: 0 }], k);
  var at = function (t) { return fr.filter(function (f) { return f.t >= t; })[0].deg; };
  assert.ok(at(1.5) < at(1.05) - 50, 'did not turn back: ' + at(1.05) + ' -> ' + at(1.5));
  assert.ok(at(2.5) > at(1.6) + 50, 'did not turn forward again');
  near(fr[fr.length - 1].deg, fr[fr.length - 1].truth, 15, 'ends');
});

test('a fast retraction caught halfway by a report is not carried on forward at its speed', function () {
  var T = X.track(), k = 50, top = 0;
  T.ratio(k);
  [[0, 0, 3], [0.25, 0.75, 3], [0.5, 1.5, 3], [0.75, 2.25, 3]].forEach(function (r) { T.push(r[0], r[1], r[2]); T.frame(r[0]); });
  // extruded on to about 2.98, then a 20 mm/s retraction, caught at 2.9
  T.push(1.0, 2.9, 20);
  for (var t = 1.0; t < 1.25; t += 1 / 60) top = Math.max(top, T.frame(t).deg);
  assert.ok(top <= 3.6 * k, 'carried on to ' + (top / k).toFixed(2) + ' mm (20 mm/s would be 7.9 mm)');
  T.push(1.25, 2.2, 0);
  var end = 0; for (t = 1.25; t < 2.5; t += 1 / 60) end = T.frame(t).deg;
  near(end, 2.2 * k, 1, 'ends at the retracted position');
});

test('nothing extrudes: the mark stands still and asks for no frames', function () {
  var fr = drive([{ dur: 1, v: 2 }, { dur: 3, v: 0 }], 40), tail = fr.filter(function (f) { return f.t > 2.2; });
  tail.forEach(function (f) { near(f.deg, tail[0].deg, 1e-6, 'moved at ' + f.t.toFixed(2)); assert.strictEqual(f.moving, false); });
  var T = X.track();
  T.push(0, 55, 0);
  var a = T.frame(0.1), b = T.frame(2);
  assert.strictEqual(a.deg, b.deg);
  assert.strictEqual(b.moving, false);
});

test('a jump no extruder makes (a blank report, a restart) does not spin the mark', function () {
  var T = X.track(); T.ratio(50);
  T.push(0, 1000, 0); T.frame(0); T.frame(0.2);
  var before = T.frame(0.3).deg;
  T.push(0.5, 0, 0);       // the position Klipper reports once its history is gone
  T.frame(0.6); var after = T.frame(1.5).deg;
  near(after, before, 1e-6, 'spun');
  T.push(1.75, 1, 4);      // then a real move from there
  T.frame(1.8); assert.ok(T.frame(2.5).deg > after, 'did not follow the move after the jump');
});

test('a new ratio from printer.cfg keeps the angle where it is', function () {
  var T = X.track();
  T.push(0, 10, 0); T.frame(0); T.push(0.25, 12, 0); T.frame(1); var a = T.frame(2).deg;
  T.ratio(120);
  near(T.frame(3).deg, a, 1e-6);
  T.push(3.25, 13, 0); near(T.frame(5).deg, a + 120, 0.5);
});

test('app.js: subscribes only to motion_report fields, spins only the green check, not with reduced motion', function () {
  var app = src('js/app.js'), html = src('index.html'), cfg = src('js/cfgread.js');
  assert.ok(/SUBSCRIBE\[o\] = \['live_position', 'live_velocity', 'live_extruder_velocity'\]/.test(app), 'the motion_report fields');
  assert.ok(!/angle_encoder|encoder/.test(src('js/extrot.js').replace(/optional angle\s+\/\/\s*encoder|angle encoder/g, '')), 'no encoder read');
  assert.ok(/reduce/.test(app) && /prefers-reduced-motion: reduce/.test(app), 'reduced motion checked');
  assert.ok(/function markSpin\(\)/.test(app) && /if \(statusLevel !== 'ok' \|\| markReduce/.test(app), 'spins only at level ok');
  assert.ok(/IndxExtRot\.degPerMm\(/.test(app), 'the ratio from the config');
  assert.ok(/extruderTurn/.test(cfg), 'cfgread reads rotation_distance and gear_ratio');
  assert.ok(html.indexOf('<script src="js/extrot.js">') > 0 && html.indexOf('<script src="js/extrot.js">') < html.indexOf('<script src="js/app.js">'));
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
