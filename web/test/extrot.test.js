// Tests for web/js/extrot.js and its wiring. Run: node web/test/extrot.test.js
// The status line's green check mark turns like the filament drive gear: one
// turn per rotation_distance mm of the commanded extruder position
// (motion_report), drawn every frame with its own speed, so a report never
// makes it jump.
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

var seed = 77;
function rnd() { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; }

test('one turn per rotation_distance mm, the gear ratio left out; else the fixed drive gear ratio', function () {
  near(X.degPerMm({ rotation_distance: 5.7 }), 360 / 5.7, 1e-9);
  near(X.degPerMm({ rotation_distance: 22.6, gear_ratio: [[50, 17]] }), 360 / 22.6, 1e-9);
  near(X.degPerMm({ rotation_distance: 22.6, gear_ratio: '50:17' }), 360 / 22.6, 1e-9);
  assert.strictEqual(X.degPerMm(null), X.FALLBACK);
  assert.strictEqual(X.degPerMm({ rotation_distance: 0 }), X.FALLBACK);
  assert.strictEqual(X.degPerMm({}), X.FALLBACK);
  near(X.FALLBACK, 360 / X.FALLBACK_MM, 1e-9);
  assert.ok(X.FALLBACK_MM > 15 && X.FALLBACK_MM < 35, 'a drive gear\'s order');
});

// A drive: segments [{dur, v (signed mm/s)}] from e = 100. Reported about
// every 0.25 s while something changes (Moonraker sends what changed), with
// o.jitter (s, either way) on each interval, o.late: [report index, s] late,
// o.lat: network delay range. Drawn at 60 frames a second the way app.js
// draws: frames run from a report until the mark says it stopped.
// Returns the frames {t, deg, truth (deg), moving, ran}.
function drive(segs, k, o) {
  o = o || {};
  var T = X.track(); T.ratio(k);
  var out = [], end = 0;
  segs.forEach(function (s) { end += s.dur; });
  function truth(t) {
    var e = 100, t0 = 0;
    for (var i = 0; i < segs.length; i++) { var s = segs[i], u = Math.min(s.dur, Math.max(0, t - t0)); e += s.v * u; t0 += s.dur; }
    return e;
  }
  function vel(t) {
    var t0 = 0;
    for (var i = 0; i < segs.length; i++) { if (t < t0 + segs[i].dur) return segs[i].v; t0 += segs[i].dur; }
    return 0;
  }
  // the reports: when Klipper made them, when they arrive
  var reps = [], lastE = null, lastV = null, n = 0;
  for (var t = 0; t < end + 1.5; t += 0.25 + (o.jitter ? (rnd() - 0.5) * 2 * o.jitter : 0)) {
    var e = truth(t), v = Math.abs(vel(t));
    if (e === lastE && v === lastV) continue;
    var lat = o.lat ? o.lat[0] + rnd() * (o.lat[1] - o.lat[0]) : 0.005;
    if (o.late && o.late[0] === n) lat += o.late[1];
    // one websocket: a late report holds back the ones after it, never reorders them
    var arr = Math.max(t + lat, reps.length ? reps[reps.length - 1].at + 0.001 : 0);
    reps.push({ at: arr, kt: t, e: e, v: v }); lastE = e; lastV = v; n++;
  }
  var running = false, k2 = 0;
  for (var now = 0; now < end + 2; now += 1 / 60) {
    while (k2 < reps.length && reps[k2].at <= now) { T.push(reps[k2].at, reps[k2].e, reps[k2].v, 500 + reps[k2].kt); running = true; k2++; }
    var f = null;
    if (running) { f = T.frame(now); running = f.moving; }
    var prev = out[out.length - 1];
    out.push({ t: now, deg: f ? f.deg : prev ? prev.deg : 0, truth: (truth(now) - 100) * k, moving: !!(f && f.moving), ran: !!f });
  }
  return out;
}
// the largest change of the angle between two frames, and of its speed
function steps(fr) {
  var big = 0, acc = 0;
  for (var i = 1; i < fr.length; i++) {
    big = Math.max(big, Math.abs(fr[i].deg - fr[i - 1].deg));
    if (i > 1) acc = Math.max(acc, Math.abs((fr[i].deg - fr[i - 1].deg) - (fr[i - 1].deg - fr[i - 2].deg)));
  }
  return { big: big, acc: acc };
}

var K = 360 / 5.7;   // the rotation_distance in examples/printer-indx.cfg
var PRINT = [{ dur: 0.5, v: 0 }, { dur: 4, v: 3 }, { dur: 1.5, v: 0 }];

test('steady extrusion: follows the extruded length, never backwards, no frame step over the speed allows', function () {
  var fr = drive(PRINT, K);
  for (var i = 1; i < fr.length; i++) assert.ok(fr[i].deg >= fr[i - 1].deg - 1e-9, 'went back at ' + fr[i].t.toFixed(2));
  fr.filter(function (f) { return f.t > 1.5 && f.t < 4.3; }).forEach(function (f) { near(f.deg, f.truth, 60, 'at ' + f.t.toFixed(2)); });
  var st = steps(fr), one = 3 * K / 60;
  console.log('     steady 3 mm/s: ' + one.toFixed(1) + ' deg a frame at speed, largest step ' + st.big.toFixed(1) + ', largest change of step ' + st.acc.toFixed(2));
  assert.ok(st.big < 1.6 * one, 'a step of ' + st.big.toFixed(1) + ' degrees');
  assert.ok(st.acc < 0.4 * one, 'the speed changed by ' + st.acc.toFixed(2) + ' degrees a frame in one frame');
});

test('uneven and late reports: no jump, the speed changes gradually, still on the extruded length', function () {
  [{ jitter: 0.06, lat: [0.01, 0.12] }, { jitter: 0.03, lat: [0.005, 0.03], late: [7, 0.4] }, { jitter: 0.08, lat: [0.01, 0.2], late: [10, 0.25] }].forEach(function (o, j) {
    seed = 1000 + j;
    var fr = drive(PRINT, K, o), st = steps(fr), one = 3 * K / 60;
    console.log('     uneven ' + j + ': largest step ' + st.big.toFixed(1) + ' deg (' + one.toFixed(1) + ' at speed), largest change of step ' + st.acc.toFixed(2));
    assert.ok(st.big < 2 * one, 'uneven ' + j + ': a step of ' + st.big.toFixed(1));
    assert.ok(st.acc < 0.4 * one, 'uneven ' + j + ': the speed jumped by ' + st.acc.toFixed(2));
    for (var i = 1; i < fr.length; i++) assert.ok(fr[i].deg >= fr[i - 1].deg - 1e-9, 'uneven ' + j + ': went back at ' + fr[i].t.toFixed(2));
    near(fr[fr.length - 1].deg, fr[fr.length - 1].truth, 30, 'uneven ' + j + ': ends');
  });
});

test('a late report: coasts briefly at the speed, then eases to rest, then catches up gradually', function () {
  var T = X.track(); T.ratio(K);
  for (var i = 0; i <= 4; i++) { T.push(i * 0.25, 100 + 0.75 * i, 3); for (var u = 0; u < 15 && i < 4; u++) T.frame(i * 0.25 + u / 60); }
  var ws = [], prev = null, t;
  for (t = 1.0; t < 2.0; t += 1 / 60) { var d = T.frame(t).deg; if (prev != null) ws.push((d - prev) * 60); prev = d; }
  // still at the speed a quarter of a second on, at rest a second on
  near(ws[12], 3 * K, 0.15 * 3 * K, 'coasting');
  assert.ok(ws[ws.length - 1] < 2, 'not at rest: ' + ws[ws.length - 1]);
  for (i = 1; i < ws.length; i++) assert.ok(ws[i] <= ws[i - 1] + 1 && ws[i] >= -1e-9, 'not easing at frame ' + i);
  // the report comes: on again without a jump
  T.push(2.0, 100 + 3 + 3, 3);
  var big = 0;
  for (; t < 3.5; t += 1 / 60) { var d2 = T.frame(t).deg; big = Math.max(big, d2 - prev); prev = d2; }
  assert.ok(big < 2.2 * 3 * K / 60, 'caught up with a step of ' + big.toFixed(1));
});

test('extrusion ends: eases to a stop on the extruded length, the frames stop', function () {
  var fr = drive([{ dur: 2, v: 4 }, { dur: 2, v: 0 }], K), end = fr[fr.length - 1];
  near(end.deg, end.truth, 30, 'stops at');
  var tail = fr.filter(function (f) { return f.t > 3.3; });
  assert.ok(tail.every(function (f) { return !f.ran; }), 'frames still run when nothing extrudes');
  // no reversal and the speed falls smoothly after the last report
  var after = fr.filter(function (f) { return f.t > 2 && f.t < 3; }), st = steps(after);
  assert.ok(st.acc < 0.3 * 4 * K / 60, 'stopped abruptly: ' + st.acc.toFixed(2));
});

test('a fast run that ends late past its stop stays there: a later report does not creep it back', function () {
  var T = X.track(), prev = null, back = 0, t;
  T.ratio(K);
  // 60 mm/s (an unload), the stop reported 0.2 s late
  for (var i = 0; i <= 8; i++) {
    var kt = i * 0.25, e = 100 + 60 * Math.min(kt, 1.5), v = kt < 1.5 ? 60 : 0;
    T.push(kt + (v ? 0.005 : 0.2), e, v, 500 + kt);
    for (t = kt; t < kt + 0.25; t += 1 / 60) { var d = T.frame(t + 0.006).deg; if (prev != null && d < prev - 1e-9) back++; prev = d; }
  }
  for (t = 2.25; t < 4; t += 1 / 60) { var d2 = T.frame(t).deg; if (d2 < prev - 1e-9) back++; prev = d2; }
  T.push(4, 100 + 90, 0, 504);
  for (t = 4; t < 5; t += 1 / 60) { var d3 = T.frame(t).deg; if (d3 < prev - 1e-9) back++; prev = d3; }
  assert.strictEqual(back, 0, 'turned back in ' + back + ' frames');
});

test('a retraction turns it back, and extruding again turns it forward', function () {
  var fr = drive([{ dur: 1, v: 2 }, { dur: 0.5, v: -4 }, { dur: 1, v: 2 }, { dur: 1, v: 0 }], 50);
  var at = function (t) { return fr.filter(function (f) { return f.t >= t; })[0].deg; };
  assert.ok(at(1.6) < at(1.05) - 50, 'did not turn back: ' + at(1.05) + ' -> ' + at(1.6));
  assert.ok(at(2.6) > at(1.7) + 50, 'did not turn forward again');
  near(fr[fr.length - 1].deg, fr[fr.length - 1].truth, 30, 'ends');
  assert.ok(steps(fr).big < 2 * 4 * 50 / 60, 'a jump at the reversal: ' + steps(fr).big.toFixed(1));
});

test('a fast retraction caught halfway by a report is not carried on forward', function () {
  var T = X.track(), k = 50, top = 0;
  T.ratio(k);
  [[0, 0, 3], [0.25, 0.75, 3], [0.5, 1.5, 3], [0.75, 2.25, 3]].forEach(function (r) { T.push(r[0], r[1], r[2]); T.frame(r[0]); });
  T.push(1.0, 2.9, 20);
  for (var t = 1.0; t < 1.25; t += 1 / 60) top = Math.max(top, T.frame(t).deg);
  assert.ok(top <= 3.6 * k, 'carried on to ' + (top / k).toFixed(2) + ' mm');
  T.push(1.25, 2.2, 0);
  var end = 0; for (t = 1.25; t < 3.5; t += 1 / 60) end = T.frame(t).deg;
  near(end, 2.2 * k, 30, 'ends at the retracted position');
});

test('nothing extrudes: the mark stands still and asks for no frames', function () {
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
  T.push(0.5, 0, 0);
  for (var t = 0.5; t < 1.5; t += 1 / 60) T.frame(t);
  var after = T.frame(1.5).deg;
  near(after, before, 1e-6, 'spun');
  T.push(1.75, 1, 4);
  for (t = 1.75; t < 2.5; t += 1 / 60) T.frame(t);
  assert.ok(T.frame(2.5).deg > after, 'did not follow the move after the jump');
});

test('a hidden tab: back after the extruder ran on, the mark is taken where it is, no long spin', function () {
  var T = X.track(); T.ratio(K);
  for (var i = 0; i <= 4; i++) { T.push(i * 0.25, 100 + 3 * i * 0.25, 3); T.frame(i * 0.25); }
  // frames stop (hidden), reports go on for 60 s
  for (i = 5; i < 245; i++) T.push(i * 0.25, 100 + 3 * i * 0.25, 3);
  var d = T.frame(61.0).deg;
  near(d, (3 * 61) * K, 3 * K, 'not taken where it is');
});

test('a new ratio from printer.cfg keeps the angle where it is', function () {
  var T = X.track();
  T.push(0, 10, 0); T.frame(0); T.push(0.25, 12, 0);
  for (var t = 0; t < 3; t += 1 / 60) T.frame(t);
  var a = T.frame(3).deg;
  T.ratio(120);
  near(T.frame(3.1).deg, a, 1);
  T.push(3.25, 13, 0);
  for (t = 3.25; t < 6; t += 1 / 60) T.frame(t);
  near(T.frame(6).deg, a + 120, 1);
});

test('app.js: motion_report fields only, a frame loop only while it turns, only the green check, not with reduced motion', function () {
  var app = src('js/app.js'), html = src('index.html'), cfg = src('js/cfgread.js');
  assert.ok(/SUBSCRIBE\[o\] = \['live_position', 'live_velocity', 'live_extruder_velocity'\]/.test(app), 'the motion_report fields');
  assert.ok(!/angle_encoder/.test(src('js/extrot.js')), 'no encoder read');
  assert.ok(/prefers-reduced-motion: reduce/.test(app), 'reduced motion checked');
  assert.ok(/function markSpin\(\)/.test(app) && /if \(statusLevel !== 'ok' \|\| markReduce/.test(app), 'spins only at level ok');
  assert.ok(/if \(f\.moving\) markRaf = requestAnimationFrame\(markFrame\)/.test(app), 'the loop stops when the mark stops');
  assert.ok(/style\.transform = 'rotate\(/.test(app) && !/setInterval\([^)]*mark/.test(app), 'transform only, no timer');
  assert.ok(/IndxExtRot\.degPerMm\(/.test(app) && /extruderTurn/.test(cfg));
  assert.ok(html.indexOf('<script src="js/extrot.js">') > 0 && html.indexOf('<script src="js/extrot.js">') < html.indexOf('<script src="js/app.js">'));
});

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
