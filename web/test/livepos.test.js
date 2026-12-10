// Tests for web/js/livepos.js. Run: node web/test/livepos.test.js
// A head is driven along moves with Klipper's speed profile (accelerate,
// cruise, brake), reported four times a second with uneven timing and
// network delay, and drawn at 60 frames a second. The drawn head is
// compared with where the real head was at the moment that is drawn.
'use strict';
var L = require('../js/livepos.js');
var assert = require('assert');
var failed = 0, passed = 0;

function test(name, fn) {
  try { fn(); passed++; console.log('ok   ' + name); }
  catch (e) { failed++; console.log('FAIL ' + name + '\n     ' + e.message); }
}

var seed = 4242;
function rnd() { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; }

// ---- the real head: a list of moves, each a trapezoid in speed ----
// moves: [{to:[x,y,z], v: cruise mm/s, a: mm/s2} | {wait: s}]
function plan(start, moves) {
  var segs = [], p = start.slice(), t = 0;
  moves.forEach(function (mv) {
    if (mv.wait) { segs.push({ t0: t, t1: t + mv.wait, p0: p.slice(), d: [0, 0, 0], L: 0 }); t += mv.wait; return; }
    var d = [mv.to[0] - p[0], mv.to[1] - p[1], mv.to[2] - p[2]];
    var dist = Math.sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]);
    var v = mv.v, a = mv.a, da = v * v / (2 * a);
    if (2 * da > dist) { da = dist / 2; v = Math.sqrt(a * dist); }
    var ta = v / a, tc = (dist - 2 * da) / v;
    segs.push({ t0: t, t1: t + 2 * ta + tc, p0: p.slice(), d: d, L: dist, v: v, a: a, ta: ta, tc: tc, da: da });
    t += 2 * ta + tc; p = mv.to.slice();
  });
  return { segs: segs, end: t, last: p };
}
// {p, v} of the real head at time t
function truth(pl, t) {
  if (t <= 0) return { p: pl.segs[0].p0.slice(), v: 0 };
  if (t >= pl.end) return { p: pl.last.slice(), v: 0 };
  var g = pl.segs.filter(function (x) { return t >= x.t0 && t < x.t1; })[0];
  if (!g.L) return { p: g.p0.slice(), v: 0 };
  var u = t - g.t0, s, v;
  if (u < g.ta) { s = 0.5 * g.a * u * u; v = g.a * u; }
  else if (u < g.ta + g.tc) { s = g.da + g.v * (u - g.ta); v = g.v; }
  else { var w = u - g.ta - g.tc; s = g.da + g.v * g.tc + g.v * w - 0.5 * g.a * w * w; v = g.v - g.a * w; }
  var k = s / g.L;
  return { p: [g.p0[0] + g.d[0] * k, g.p0[1] + g.d[1] * k, g.p0[2] + g.d[2] * k], v: v };
}

// ---- report it and draw it ----
// o: {jitter: s, latency: [min, max], skip: chance that a report is missed,
//     speed: false leaves the speed out of the reports}
// Returns the drawn frames [{t (drawn moment), p, v, idle, lag}]
function run(pl, o) {
  o = o || {};
  var T = L.track(), clockOff = 1000.5;       // the printer's clock is ahead by this
  if (o.accel) T.limit(o.vmax || 600, o.accel);   // the printer's limits known
  var reports = [], t = 0.1, lastP = null, lastV = null;
  while (t < pl.end + 2) {
    var tr = truth(pl, t), same = lastP && tr.p[0] === lastP[0] && tr.p[1] === lastP[1] && tr.p[2] === lastP[2] && tr.v === lastV;
    // Moonraker sends only what changed; a missed report is the 0.5 s gap
    // Klipper leaves now and then
    if (!same && !(o.skip && tr.v > 0 && rnd() < o.skip)) {
      var lat = o.latency ? o.latency[0] + rnd() * (o.latency[1] - o.latency[0]) : 0.005;
      reports.push({ t: t, at: t + lat, p: tr.p, v: o.speed === false ? null : tr.v });
      lastP = tr.p; lastV = tr.v;
    }
    t += 0.25 + (o.jitter ? (rnd() - 0.5) * 2 * o.jitter : 0);
  }
  var frames = [], k = 0;
  for (var now = 0; now < pl.end + 3; now += 1 / 60) {
    while (k < reports.length && reports[k].at <= now) { T.push(reports[k].t + clockOff, reports[k].p, reports[k].v, now); k++; }
    var f = T.frame(now);
    if (f) frames.push({ t: f.t - clockOff, p: f.p, v: f.v, idle: f.idle, lag: now - (f.t - clockOff) });
  }
  return frames;
}
function dist(a, b) { return Math.sqrt(Math.pow(a[0] - b[0], 2) + Math.pow(a[1] - b[1], 2) + Math.pow(a[2] - b[2], 2)); }
function stats(pl, frames) {
  var r = { posMax: 0, posRms: 0, vRms: 0, lagMax: 0, lagMean: 0, jump: 0, n: 0 };
  frames.forEach(function (f, i) {
    var tr = truth(pl, f.t), e = dist(f.p, tr.p);
    r.posMax = Math.max(r.posMax, e); r.posRms += e * e; r.vRms += Math.pow(f.v - tr.v, 2); r.n++;
    r.lagMax = Math.max(r.lagMax, f.lag); r.lagMean += f.lag;
    if (i) r.jump = Math.max(r.jump, dist(f.p, frames[i - 1].p));
  });
  r.posRms = Math.sqrt(r.posRms / r.n); r.vRms = Math.sqrt(r.vRms / r.n); r.lagMean /= r.n;
  return r;
}
// the same reports joined by straight lines at constant speed, for comparison
function linearSpeedRms(pl) {
  var e = 0, n = 0;
  for (var t = 0.1; t < pl.end; t += 1 / 60) {
    var a = 0.1 + Math.floor((t - 0.1) / 0.25) * 0.25, pa = truth(pl, a).p, pb = truth(pl, a + 0.25).p;
    e += Math.pow(dist(pa, pb) / 0.25 - truth(pl, t).v, 2); n++;
  }
  return Math.sqrt(e / n);
}

// A tool change sized path: long travel moves, a slow move into a dock, a
// short Z move, waits. Nothing here is a machine size: any numbers do.
var PATH = plan([50, 100, 10], [
  { wait: 0.8 },
  { to: [250, 100, 10], v: 300, a: 4000 },
  { to: [250, 20, 10], v: 300, a: 4000 },
  { to: [250, -5, 10], v: 30, a: 1500 },
  { wait: 0.6 },
  { to: [250, 20, 10], v: 60, a: 1500 },
  { to: [250, 20, 15], v: 15, a: 200 },
  { to: [120, 140, 15], v: 250, a: 3000 },
  { wait: 1.5 },
  { to: [121, 140, 15], v: 100, a: 3000 }
]);

test('a steady stream of reports: the drawn head follows the real one', function () {
  var st = stats(PATH, run(PATH, {}));
  console.log('     steady: position max ' + st.posMax.toFixed(1) + ' mm, rms ' + st.posRms.toFixed(1) + ' mm; speed rms ' + st.vRms.toFixed(0) + ' mm/s; behind by at most ' + st.lagMax.toFixed(2) + ' s');
  // the largest error is at a sharp corner taken at full speed: where the
  // corner lies between two reports is not known, so the curve cuts it
  assert(st.posMax < 20, 'position off by ' + st.posMax.toFixed(1) + ' mm');
  assert(st.posRms < 3, 'position rms ' + st.posRms.toFixed(1) + ' mm');
  assert(st.lagMax < 0.5, 'behind by ' + st.lagMax.toFixed(2) + ' s');
});

test('the drawn speed follows the real speed better than straight lines between reports', function () {
  var st = stats(PATH, run(PATH, {})), lin = linearSpeedRms(PATH);
  console.log('     speed rms: curve ' + st.vRms.toFixed(0) + ' mm/s, straight lines ' + lin.toFixed(0) + ' mm/s');
  assert(st.vRms < lin, st.vRms + ' vs ' + lin);
});

test('uneven reports, network delay and missed reports: still close, never far behind', function () {
  var st = stats(PATH, run(PATH, { jitter: 0.03, latency: [0.01, 0.08], skip: 0.15 }));
  console.log('     uneven: position max ' + st.posMax.toFixed(1) + ' mm, rms ' + st.posRms.toFixed(1) + ' mm; behind by at most ' + st.lagMax.toFixed(2) + ' s');
  // a missed report leaves half a second, 150 mm at this speed, unknown
  assert(st.posMax < 60, 'position off by ' + st.posMax.toFixed(1) + ' mm');
  assert(st.posRms < 8, 'position rms ' + st.posRms.toFixed(1) + ' mm');
  assert(st.lagMax < 1.2, 'behind by ' + st.lagMax.toFixed(2) + ' s');
});

test('how far behind the real head the map draws: about one report interval, not half a second', function () {
  // Before: drawn at least 0.4 s behind (0.42 s steady, up to 0.69 s with
  // uneven reports). Now one report interval, the network's lateness and
  // 0.03 s; a late or missed report is waited for and caught up.
  var st = stats(PATH, run(PATH, {}));
  seed = 4242;
  var un = stats(PATH, run(PATH, { jitter: 0.03, latency: [0.01, 0.08], skip: 0.15 }));
  console.log('     behind: steady ' + st.lagMean.toFixed(2) + ' s on average, at most ' + st.lagMax.toFixed(2) + ' s; uneven ' + un.lagMean.toFixed(2) + ' s, at most ' + un.lagMax.toFixed(2) + ' s');
  assert(st.lagMean < 0.3 && st.lagMax < 0.33, 'steady: ' + st.lagMean.toFixed(3) + ' / ' + st.lagMax.toFixed(3));
  assert(un.lagMean < 0.45, 'uneven: ' + un.lagMean.toFixed(3));
});

test('a late report while the head moves: the drawing waits at the newest report, then goes on without a jump', function () {
  var T = L.track(), fr = [];
  T.limit(600, 4000);
  // 200 mm/s along X, reports every 0.25 s, the one at 1.0 s comes 0.35 s late
  var rp = [];
  for (var k = 0; k <= 10; k++) rp.push({ t: 100 + k * 0.25, x: 50 * k, v: k < 10 ? 200 : 0, at: k * 0.25 + 0.005 + (k === 4 ? 0.35 : 0) });
  for (var now = 0; now < 3.5; now += 1 / 60) {
    rp.forEach(function (r) { if (!r.done && r.at <= now) { T.push(r.t, [r.x, 0, 0], r.v, now); r.done = true; } });
    var f = T.frame(now);
    if (f) fr.push(f.p[0]);
  }
  for (var i = 1; i < fr.length; i++) {
    assert(fr[i] >= fr[i - 1] - 1e-6, 'went back at frame ' + i);
    assert(fr[i] - fr[i - 1] < 8, 'a jump of ' + (fr[i] - fr[i - 1]).toFixed(1) + ' mm at frame ' + i);
  }
});

test('no jump between two frames larger than the fastest move allows', function () {
  var fr = run(PATH, { jitter: 0.03, latency: [0.01, 0.08], skip: 0.15 }), st = stats(PATH, fr);
  // 300 mm/s is 5 mm a frame; steering and the curve may add to it
  assert(st.jump < 12, 'a jump of ' + st.jump.toFixed(1) + ' mm in one frame');
});

test('the head stops where the real one stops, and the drawing goes idle', function () {
  var fr = run(PATH, { jitter: 0.03, latency: [0.01, 0.08] }), last = fr[fr.length - 1];
  assert(dist(last.p, PATH.last) < 1e-6, 'ends at ' + last.p);
  assert(last.idle, 'not idle at the end');
});

test('no overshoot past a stop', function () {
  var pl = plan([0, 0, 0], [{ wait: 0.5 }, { to: [200, 0, 0], v: 300, a: 5000 }, { wait: 1 }]);
  [{}, { jitter: 0.04, latency: [0.01, 0.06] }, { speed: false }].forEach(function (o) {
    run(pl, o).forEach(function (f) {
      assert(f.p[0] > -0.5 && f.p[0] < 200.5, 'x ' + f.p[0].toFixed(2) + ' outside the move');
      assert(Math.abs(f.p[1]) < 0.01, 'y ' + f.p[1]);
    });
  });
});

// Reports as a printer sent them during a tool change (seconds, x, y, speed):
// fed with a few milliseconds of delay, drawn at 60 frames a second
function replay(reports, vmax, acc) {
  var T = L.track(), out = [], k = 0;
  if (vmax) T.limit(vmax, acc);
  for (var now = reports[0][0] - 0.1; now < reports[reports.length - 1][0] + 2; now += 1 / 60) {
    while (k < reports.length && reports[k][0] + 0.004 <= now) { T.push(reports[k][0] + 700, [reports[k][1], reports[k][2], 10], reports[k][3], now); k++; }
    var f = T.frame(now);
    if (f) out.push({ t: f.t - 700, p: f.p });
  }
  return out;
}

test('a head that brakes to a stop between two reports is not drawn past the stop', function () {
  // travel at speed, a report in the middle of the braking, the next one
  // late and at rest 4 mm on: seen on a printer, drawn 13 mm too far before
  var fr = replay([[0, 177, 142, 1], [0.25, 141, 110, 420], [0.51, 64, 38, 420], [0.76, 16, -19, 240], [1.2, 16, -23, 0], [1.45, 16, -23, 0]]);
  fr.forEach(function (f) {
    assert(f.p[0] > 16 - 2 && f.p[1] > -23 - 2, 'drawn at ' + f.p[0].toFixed(1) + ', ' + f.p[1].toFixed(1) + ', past the stop at 16, -23');
  });
  var last = fr[fr.length - 1];
  assert(Math.abs(last.p[0] - 16) < 1e-6 && Math.abs(last.p[1] + 23) < 1e-6, 'ends at ' + last.p);
});

test('homing sets the position anew: a step no move explains is drawn as a step', function () {
  // 271 mm in a quarter second is 1084 mm/s on a printer limited to 600
  var rp = [[0, 82, 309, 80], [0.25, 353, 309, 0], [0.5, 338, 309, 0], [0.75, 338, 309, 0]];
  replay(rp, 600).forEach(function (f) {
    assert(f.p[0] < 82.01 || f.p[0] > 337.99, 'drawn on the way at x ' + f.p[0].toFixed(1));
  });
  // without the printer's limit known the same reports are joined by a move
  assert(replay(rp, 0).some(function (f) { return f.p[0] > 120 && f.p[0] < 300; }), 'no move drawn');
});

test('a fast real move stays a move with the limit set', function () {
  var st = stats(PATH, (function () { var fr = run(PATH, {}); return fr; })());
  var T = L.track(); T.limit(600);
  T.push(100, [0, 0, 0], 0, 0); T.push(100.25, [40, 0, 0], 300, 0.25); T.push(100.5, [115, 0, 0], 300, 0.5);
  var x = T.at(100.375).p[0];
  assert(x > 40 && x < 115, 'x ' + x);
  assert(st.posRms < 3);
});

// ---- with the printer's acceleration known ----
// A path whose moves all use one acceleration, as a printer's limit is one
var ACC = 4000;
var PATH_A = plan([50, 100, 10], [
  { wait: 0.8 },
  { to: [250, 100, 10], v: 300, a: ACC },
  { to: [250, 20, 10], v: 300, a: ACC },
  { to: [250, -5, 10], v: 30, a: ACC },
  { wait: 0.6 },
  { to: [250, 20, 10], v: 60, a: ACC },
  { to: [120, 140, 10], v: 250, a: ACC },
  { wait: 1.5 },
  { to: [121, 140, 10], v: 100, a: ACC }
]);
// how long the drawn head takes from a tenth to nine tenths of the speed vc,
// between the drawn moments t0 and t1
function rampTime(frames, t0, t1, vc) {
  var a = null, b = null;
  frames.forEach(function (f) {
    if (f.t < t0 || f.t > t1) return;
    if (a == null && f.v >= 0.1 * vc) a = f.t;
    if (b == null && f.v >= 0.9 * vc) b = f.t;
  });
  return a != null && b != null ? b - a : Infinity;
}

test("with the printer's acceleration known the drawn head starts and stops as sharply as the real one", function () {
  var soft = run(PATH_A, {}), sharp = run(PATH_A, { accel: ACC });
  // the first move starts from rest at 0.8 s and reaches 300 mm/s: the real
  // head takes 0.06 s from a tenth to nine tenths of that
  var r0 = rampTime(soft, 0.5, 1.4, 300), r1 = rampTime(sharp, 0.5, 1.4, 300), s0 = stats(PATH_A, soft), s1 = stats(PATH_A, sharp);
  console.log('     from rest to speed: ' + (r0 * 1000).toFixed(0) + ' ms without the limit, ' + (r1 * 1000).toFixed(0) + ' ms with it (the real head: 60 ms)');
  console.log('     speed rms ' + s0.vRms.toFixed(0) + ' -> ' + s1.vRms.toFixed(0) + ' mm/s; position rms ' + s0.posRms.toFixed(1) + ' -> ' + s1.posRms.toFixed(1) + ' mm, max ' + s0.posMax.toFixed(1) + ' -> ' + s1.posMax.toFixed(1) + ' mm');
  assert(r1 < 0.1, 'from rest to speed in ' + (r1 * 1000).toFixed(0) + ' ms');
  assert(r0 > 1.5 * r1, 'not sharper than before: ' + r0 + ' -> ' + r1);
  assert(s1.vRms < s0.vRms, 'speed not closer: ' + s0.vRms + ' -> ' + s1.vRms);
  assert(s1.posRms <= s0.posRms + 0.2, 'position worse: ' + s0.posRms + ' -> ' + s1.posRms);
});

test('the acceleration known: uneven reports, missed reports and other accelerations in the moves still follow', function () {
  // the same uneven reports with and without the limit: no worse with it
  var rough = { jitter: 0.03, latency: [0.01, 0.08], skip: 0.15 };
  [11, 222, 3333].forEach(function (sd) {
    seed = sd; var base = stats(PATH_A, run(PATH_A, rough));
    seed = sd; var st = stats(PATH_A, run(PATH_A, { accel: ACC, jitter: rough.jitter, latency: rough.latency, skip: rough.skip }));
    assert(st.posRms <= base.posRms + 1 && st.posMax <= base.posMax + 10,
      'uneven (' + sd + '): rms ' + base.posRms.toFixed(1) + ' -> ' + st.posRms.toFixed(1) + ', max ' + base.posMax.toFixed(1) + ' -> ' + st.posMax.toFixed(1));
  });
  // the printer's limit is higher than what the moves use (the usual case)
  var st2 = stats(PATH, run(PATH, { accel: 10000 }));
  assert(st2.posMax < 22 && st2.posRms < 3.5, 'other accelerations: max ' + st2.posMax.toFixed(1) + ', rms ' + st2.posRms.toFixed(1));
  var last = run(PATH, { accel: 10000 }).pop();
  assert(dist(last.p, PATH.last) < 1e-6 && last.idle, 'does not end on the last report');
});

test('the acceleration known: no overshoot past a stop, on a made-up move and on the recorded one', function () {
  var pl = plan([0, 0, 0], [{ wait: 0.5 }, { to: [200, 0, 0], v: 300, a: 5000 }, { wait: 1 }]);
  [{ accel: 5000 }, { accel: 5000, jitter: 0.04, latency: [0.01, 0.06] }, { accel: 20000 }, { accel: 800 }].forEach(function (o) {
    run(pl, o).forEach(function (f) {
      assert(f.p[0] > -0.5 && f.p[0] < 200.5, 'x ' + f.p[0].toFixed(2) + ' outside the move (accel ' + o.accel + ')');
    });
  });
  var fr = replay([[0, 177, 142, 1], [0.25, 141, 110, 420], [0.51, 64, 38, 420], [0.76, 16, -19, 240], [1.2, 16, -23, 0], [1.45, 16, -23, 0]], 600, 10000);
  fr.forEach(function (f) { assert(f.p[0] > 16 - 2 && f.p[1] > -23 - 2, 'drawn at ' + f.p[0].toFixed(1) + ', ' + f.p[1].toFixed(1)); });
  // never backwards along a straight move
  var xs = run(pl, { accel: 5000 }).map(function (f) { return f.p[0]; });
  for (var i = 1; i < xs.length; i++) assert(xs[i] >= xs[i - 1] - 1e-6, 'went back at frame ' + i);
});

test('reports without a speed (no live_velocity): still follows', function () {
  var st = stats(PATH, run(PATH, { speed: false }));
  assert(st.posMax < 15, 'position off by ' + st.posMax.toFixed(1) + ' mm');
});

test('a head that stands still: one report, drawn there, idle', function () {
  var T = L.track();
  assert.strictEqual(T.frame(1), null);
  T.push(500, [10, 20, 30], 0, 1);
  var f = T.frame(1.1);
  assert.deepStrictEqual(f.p, [10, 20, 30]);
  assert(f.idle);
});

test('after a long stand the head does not creep toward the next report early', function () {
  var T = L.track();
  T.push(100, [0, 0, 0], 0, 0);
  T.push(110, [50, 0, 0], 200, 10.01);       // first report of a move after 10 s
  // 9.6 s: well before the move began (it began after 9.75 s at the earliest)
  assert(Math.abs(T.at(109.6).p[0]) < 1e-9, 'moved early: ' + T.at(109.6).p[0]);
});

test("the printer's clock starting over drops the old reports", function () {
  var T = L.track();
  T.push(5000, [1, 1, 1], 0, 10);
  T.push(12, [9, 9, 9], 0, 11);
  assert.deepStrictEqual(T.newest().p, [9, 9, 9]);
  assert.deepStrictEqual(T.frame(11.5).p, [9, 9, 9]);
});

test('a blank live position: the commanded one when nothing is known, else left out', function () {
  assert.deepStrictEqual(L.pick([0, 0, 0, 0], [97.35, -6.35, 10.17, 0]), [97.35, -6.35, 10.17]);
  // as a move starts the commanded position is already the move's end
  assert.strictEqual(L.pick([0, 0, 0, 0], [15.5, -32, 10, 0], true), null);
  assert.deepStrictEqual(L.pick([12, 0, 0, 3], [97.35, -6.35, 10.17, 0], true), [12, 0, 0]);
  assert.deepStrictEqual(L.pick([12, 0, 0, 3], [97.35, -6.35, 10.17, 0]), [12, 0, 0]);
  assert.deepStrictEqual(L.pick(null, [1, 2, 3, 4]), [1, 2, 3]);
  assert.deepStrictEqual(L.pick([0, 0, 0, 0], null), [0, 0, 0]);
  assert.strictEqual(L.pick(null, null), null);
});

test('bad input is ignored', function () {
  var T = L.track();
  T.push(NaN, [1, 2, 3], 0, 0); T.push(1, null, 0, 0); T.push(1, ['a', 2, 3], 0, 0);
  assert.strictEqual(T.newest(), null);
  T.push(1, [1, 2], 5, 0);                    // no Z: drawn at 0
  assert.deepStrictEqual(T.newest().p, [1, 2, 0]);
});

console.log(passed + ' passed, ' + failed + ' failed');
if (failed) process.exit(1);
