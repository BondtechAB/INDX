// The head's motion between two status updates, for the machine map
// [EL-UI-021]. Klipper reports where the head is and how fast it moves
// (motion_report: live_position, live_velocity) about four times a second.
// Drawn as they come, the head jumps from report to report. Here the reports
// are kept for a moment and the head is drawn a little behind them, on a
// curve through the reported positions that has the reported speed at each
// of them: the drawn head speeds up, cruises and brakes with the real one.
// What happens inside a quarter of a second is not known and is smoothed.
//
// No DOM in this file: the interface feeds it and asks it where to draw
// (js/use.js), and the tests run it in Node (test/livepos.test.js).
(function (root) {
  'use strict';

  var KEEP = 16;          // reports kept
  var REPORT = 0.25;      // seconds between two reports while something changes
  var GAP = 0.6;          // no report for longer: the head stood still
  var DELAY_MIN = 0.27;   // drawn this far behind the printer's clock, at least: one report and a little
  var DELAY_MAX = 1.0;
  var MARGIN = 0.03;      // added to the report interval and the network's lateness
  var HOLD = 1.0;         // s: a moving head waits this long for a late report before it may go idle
  var REST = 0.01;        // mm/s under which the head counts as standing

  function sub(a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
  function len(a) { return Math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]); }
  function scale(a, k) { return [a[0] * k, a[1] * k, a[2] * k]; }

  function track() {
    var s = [];            // reports: {t, p:[x,y,z], v: mm/s or null, m: velocity vector once set}
    var gaps = [];         // the last intervals between reports, in motion
    var lates = [];        // how much later than the fastest report the last reports arrived
    var off = null;        // Klipper's clock minus this interface's clock
    var tr = null;         // the moment being drawn, on Klipper's clock
    var lastLocal = null;
    var vmax = 0;          // the printer's own speed limit (toolhead.max_velocity), 0: not known
    var amax = 0;          // the printer's own acceleration limit (toolhead.max_accel), 0: not known

    // The printer's limits as the printer reports them: speed in mm/s,
    // acceleration in mm/s2. A step between two reports that no move within
    // the speed limit explains is not a move: homing sets the position anew.
    // Such a step is drawn as a step. With the acceleration known the head is
    // drawn starting and stopping as sharply as the real one (profile below).
    function limit(v, a) { vmax = v > 0 ? +v : 0; amax = a > 0 ? +a : 0; }

    function reset() { s = []; gaps = []; lates = []; off = null; tr = null; lastLocal = null; }   // the speed limit stays

    // One report. t: Klipper's time of the report in seconds; p: [x, y, z];
    // v: the head's speed in mm/s, or null when it is not reported; local:
    // this interface's clock in seconds at arrival.
    function push(t, p, v, local) {
      t = +t;
      if (!p || isNaN(t) || isNaN(+p[0]) || isNaN(+p[1])) return;
      var q = [+p[0], +p[1], isNaN(+p[2]) ? 0 : +p[2]];
      v = v == null || isNaN(+v) ? null : Math.abs(+v);
      var last = s[s.length - 1];
      if (last && t < last.t - 2) { reset(); last = null; }      // the printer's clock started over
      if (last && t <= last.t) return;
      if (local != null) {
        var d = t - local;
        // the report that travelled fastest sets the difference of the clocks
        if (off == null || d > off || d < off - 2) off = d;
        lates.push(off - d);
        if (lates.length > 8) lates.shift();
      }
      if (last) {
        var dt = t - last.t;
        // Nothing is reported while nothing changes. A pause after a report
        // with speed 0 is the head standing (a stop always ends in such a
        // report); without reported speeds, a pause longer than GAP is.
        // The head then stood where it was until about one report before
        // this one. Any other pause is a late report, and the drawing keeps
        // further behind for a while.
        var stood = last.v != null ? last.v <= REST && dt > REPORT * 1.5 : dt > GAP;
        if (stood || dt > GAP) {
          last.v = 0; last.m = [0, 0, 0];
          if (t - REPORT > last.t) s.push({ t: t - REPORT, p: last.p, v: 0, m: [0, 0, 0] });
        } else {
          gaps.push(dt);
          if (gaps.length > 8) gaps.shift();
        }
      }
      var prev = s[s.length - 1];
      var jump = !!(prev && vmax && len(sub(q, prev.p)) / (t - prev.t) > 1.5 * vmax);
      if (jump) prev.m = [0, 0, 0];
      s.push({ t: t, p: q, v: v, m: jump ? [0, 0, 0] : null, jump: jump, local: local });
      if (s.length > KEEP) s.splice(0, s.length - KEEP);
    }

    // How far behind the printer's clock the head is drawn: one interval
    // between reports, how late the network brought the recent ones, and a
    // small margin, so the next position is known when the drawing gets
    // there. The interval is the second longest of the last ones: one missed
    // report (a 0.5 s gap now and then) does not hold the drawing back for
    // the next two seconds; the drawing waits for it instead (frame).
    function delay() {
      var g = REPORT;
      if (gaps.length) { var srt = gaps.slice().sort(function (a, b) { return b - a; }); g = srt[gaps.length > 2 ? 1 : 0]; }
      var late = lates.length ? Math.max.apply(null, lates) : 0;
      return Math.max(DELAY_MIN, Math.min(DELAY_MAX, g + late + MARGIN));
    }

    // The head's velocity at report i, set once and kept, so a curve that
    // was drawn does not change under the head. Direction: from the report
    // before to the report after (what is there). Size: the reported speed,
    // else the average speed between the neighbours. Never more than three
    // times the average speed of a segment next to it: no overshoot at a
    // stop, no loop on a short move.
    function vel(i) {
      var c = s[i];
      if (c.m) return c.m;
      var a = c.jump ? null : s[i - 1], b = s[i + 1] && !s[i + 1].jump ? s[i + 1] : null, m = [0, 0, 0];
      var d = a && b ? sub(b.p, a.p) : b ? sub(b.p, c.p) : a ? sub(c.p, a.p) : [0, 0, 0];
      var span = a && b ? b.t - a.t : b ? b.t - c.t : a ? c.t - a.t : 0;
      var dl = len(d);
      if (dl > 1e-9 && span > 0) {
        var speed = c.v != null ? c.v : dl / span;
        [[a, c], [c, b]].forEach(function (seg) {
          if (!seg[0] || !seg[1]) return;
          speed = Math.min(speed, 3 * len(sub(seg[1].p, seg[0].p)) / (seg[1].t - seg[0].t));
        });
        m = scale(d, speed / dl);
      }
      c.m = m;
      return m;
    }

    // The way from report i to the next: a curve through both with the
    // velocities at both ends, held to three times the segment's average
    // speed (a head that brakes to a stop between two reports is not drawn
    // past the stop; the velocity at a report is set before the next report
    // is known). point(u) for u from 0 to 1: {p, w: the derivative by time}.
    function curve(i) {
      var a = s[i], b = s[i + 1], h = b.t - a.t;
      var cap = 3 * len(sub(b.p, a.p)) / h;
      var ma = vel(i), mb = vel(i + 1), la = len(ma), lb = len(mb);
      if (la > cap) ma = scale(ma, la ? cap / la : 0);
      if (lb > cap) mb = scale(mb, lb ? cap / lb : 0);
      return function (u) {
        var u2 = u * u, u3 = u2 * u;
        var h00 = 2 * u3 - 3 * u2 + 1, h10 = u3 - 2 * u2 + u, h01 = -2 * u3 + 3 * u2, h11 = u3 - u2;
        var g00 = 6 * u2 - 6 * u, g10 = 3 * u2 - 4 * u + 1, g01 = -6 * u2 + 6 * u, g11 = 3 * u2 - 2 * u;
        var p = [0, 0, 0], w = [0, 0, 0];
        for (var k = 0; k < 3; k++) {
          p[k] = h00 * a.p[k] + h10 * h * ma[k] + h01 * b.p[k] + h11 * h * mb[k];
          w[k] = (g00 * a.p[k] + g10 * h * ma[k] + g01 * b.p[k] + g11 * h * mb[k]) / h;
        }
        return { p: p, w: w };
      };
    }

    // How the head covers a way of length L in the time h between two
    // reports, when it had the speed v0 at the first and v1 at the second and
    // changes speed at the printer's acceleration: what a printer does. A
    // head that stood at the first report stands until it has to start to be
    // in time; one that stands at the second arrived before it. Between two
    // reports in motion it takes one speed in between. Returns the phases
    // [[seconds, acceleration], ...] and the speed it starts with, or null
    // when no such run fits (then the way is covered evenly, as before).
    function profile(L, h, v0, v1, acc) {
      var ph = [], r0 = v0 <= REST, r1 = v1 <= REST, tc, w, tm, ta;
      function add(dt, a) { if (dt > 1e-9) ph.push([dt, a]); }
      if (L < 1e-6 || !(acc > 0) || !(h > 0)) return null;
      if (r0 && r1) {
        // a whole move inside: up, along, down, in the middle of the time
        var pk = Math.sqrt(acc * L);
        if (vmax && pk > vmax) pk = vmax;
        ta = pk / acc; tc = (L - pk * pk / acc) / pk; tm = 2 * ta + tc;
        if (tm > h) return null;
        w = (h - tm) / 2; add(w, 0); add(ta, acc); add(tc, 0); add(ta, -acc); add(w, 0);
        return { v: 0, ph: ph };
      }
      if (r0 || r1) {
        // from rest to the speed v, or from the speed v to rest
        var v = r0 ? v1 : v0, run = [];
        ta = v / acc;
        var da = v * v / (2 * acc);
        if (da <= L) { tc = (L - da) / v; w = h - ta - tc; if (w >= -1e-9) run = [[ta, acc], [tc, 0]]; }
        else { tm = 2 * L / v; w = h - tm; if (w >= -1e-9) run = [[tm, v / tm]]; }      // still speeding up at the report
        if (run.length) {
          if (r0) { add(w, 0); run.forEach(function (x) { add(x[0], x[1]); }); return { v: 0, ph: ph }; }
          run.reverse().forEach(function (x) { add(x[0], -x[1]); }); add(w, 0);
          return { v: v0, ph: ph };
        }
      }
      // in motion at both reports (or the head was faster in between than at
      // either): one speed in between, reached and left at the acceleration
      if (Math.abs(v0 - v1) / acc > h) return null;
      function dist(vc) {
        var t0 = Math.abs(vc - v0) / acc, t1 = Math.abs(vc - v1) / acc;
        return (v0 + vc) / 2 * t0 + vc * (h - t0 - t1) + (vc + v1) / 2 * t1;
      }
      var lo = Math.max(0, (v0 + v1 - acc * h) / 2), hi = (v0 + v1 + acc * h) / 2;
      if (vmax) hi = Math.min(hi, Math.max(vmax, v0, v1));
      if (L < dist(lo) - 1e-6 || L > dist(hi) + 1e-6) return null;
      for (var k = 0; k < 40; k++) { var mid = (lo + hi) / 2; if (dist(mid) < L) lo = mid; else hi = mid; }
      var vc = (lo + hi) / 2, t0 = Math.abs(vc - v0) / acc, t1 = Math.abs(vc - v1) / acc;
      add(t0, vc > v0 ? acc : -acc); add(h - t0 - t1, 0); add(t1, v1 > vc ? acc : -acc);
      return { v: v0, ph: ph };
    }
    // the way covered and the speed, tau seconds into a profile
    function along(pr, tau) {
      var v = pr.v, d = 0;
      for (var k = 0; k < pr.ph.length; k++) {
        var dt = pr.ph[k][0], a = pr.ph[k][1];
        if (tau <= dt) return { s: d + v * tau + 0.5 * a * tau * tau, v: Math.max(0, v + a * tau) };
        d += v * dt + 0.5 * a * dt * dt; v += a * dt; tau -= dt;
      }
      return { s: d, v: Math.max(0, v) };
    }
    // The plan for the segment that ends at report i + 1, made once and kept:
    // its curve, the curve's length, and how the head covers it in time
    var STEPS = 24;
    function plan(i) {
      var a = s[i], b = s[i + 1];
      if (b.plan) return b.plan;
      var c = curve(i), pl = { c: c, pr: null };
      if (amax && a.v != null && b.v != null) {
        var tab = [0], prev = c(0).p, L = 0;
        for (var k = 1; k <= STEPS; k++) { var q = c(k / STEPS).p; L += len(sub(q, prev)); tab.push(L); prev = q; }
        var pr = profile(L, b.t - a.t, a.v, b.v, amax);
        if (pr) {
          var total = along(pr, b.t - a.t).s;
          if (total > 1e-9) { pl.pr = pr; pl.tab = tab; pl.L = L; pl.k = L / total; }
        }
      }
      b.plan = pl;
      return pl;
    }

    // Where the head is at the moment t (Klipper's clock) and how fast.
    // {p, v, starved}; null without a report. starved: the drawing caught up
    // with the newest report while the head was still moving.
    function at(t) {
      var n = s.length;
      if (!n) return null;
      var last = s[n - 1];
      if (t >= last.t) return { p: last.p.slice(), v: 0, starved: (last.v || 0) > REST };
      if (t <= s[0].t) return { p: s[0].p.slice(), v: 0, starved: false };
      var i = n - 2;
      while (i > 0 && s[i].t > t) i--;
      var a = s[i], b = s[i + 1], h = b.t - a.t;
      if (b.jump) return { p: a.p.slice(), v: 0, starved: false };      // a step: stay, then be there
      var pl = plan(i);
      if (!pl.pr) {
        // evenly along the curve, as the curve's own speeds have it
        var e = pl.c((t - a.t) / h);
        return { p: e.p, v: len(e.w), starved: false };
      }
      // with the printer's acceleration: how far along the curve by now,
      // then where on the curve that is
      var g = along(pl.pr, t - a.t), want = Math.min(pl.L, g.s * pl.k), tab = pl.tab, k = 1;
      while (k < STEPS && tab[k] < want) k++;
      var span = tab[k] - tab[k - 1], u = (k - 1 + (span > 1e-12 ? (want - tab[k - 1]) / span : 0)) / STEPS;
      return { p: pl.c(u).p, v: g.v * pl.k, starved: false };
    }

    // One drawn frame. local: this interface's clock in seconds. Returns what
    // at() returns for the moment to draw, with idle: nothing more to draw
    // until the next report. The drawn moment follows the interface's clock and
    // is steered gently (at most 30 % faster or slower) to stay delay()
    // behind the printer's clock.
    function frame(local) {
      if (!s.length || off == null) return null;
      var want = local + off - delay();
      if (tr == null || lastLocal == null || Math.abs(want - tr) > 1.5 || local < lastLocal) tr = want;
      else {
        var dt = local - lastLocal;
        tr += dt * (1 + Math.max(-0.3, Math.min(0.3, (want - tr) / 0.5)));
      }
      lastLocal = local;
      // A report that is late while the head was moving: the drawing waits
      // at the newest report instead of standing there and jumping on when
      // the next comes, then catches up (the steering above). Not longer
      // than HOLD after that report arrived: a head that stopped without a
      // report at rest still goes idle.
      var nl = s[s.length - 1];
      if (tr > nl.t && (nl.v || 0) > REST && !nl.jump && (nl.local == null || local - nl.local < HOLD)) tr = Math.max(nl.t, Math.min(tr, nl.t));
      var r = at(tr), last = s[s.length - 1];
      r.t = tr;
      // idle: every report still ahead of the drawn moment is where the head
      // is drawn now, so nothing moves until a new report comes. A head that
      // was moving at the newest report is waited for, for two seconds.
      var ahead = s.filter(function (x) { return x.t > tr; });
      r.idle = ahead.every(function (x) { return len(sub(x.p, r.p)) < 1e-6; })
        && (!r.starved || tr - last.t > 2);
      return r;
    }

    // the newest report as it came: {t, p, v}
    function newest() { var l = s[s.length - 1]; return l ? { t: l.t, p: l.p.slice(), v: l.v } : null; }

    return { push: push, at: at, frame: frame, delay: delay, newest: newest, reset: reset, limit: limit };
  }

  // Which position to take from one status. Klipper's live position is blank
  // (0, 0, 0 with speed 0) when it has no move to read it from: seen on a
  // printer for one report right as a move starts after a stand, and it is
  // what a head that never moved reports. A blank report is left out when a
  // position is already known (known: true), so the head stays where it was
  // drawn; with nothing known yet the commanded position is taken, which is
  // where a head at rest is.
  // live, commanded: [x, y, z, ...] or null. Returns [x, y, z], or null for
  // a report to leave out.
  function pick(live, commanded, known) {
    var blank = !live || (+live[0] === 0 && +live[1] === 0 && +live[2] === 0);
    if (blank && known) return null;
    var p = blank && commanded && commanded.length >= 2 ? commanded : live;
    return p ? [+p[0], +p[1], +p[2] || 0] : null;
  }

  var api = { track: track, pick: pick };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.IndxLive = api;
})(typeof self !== 'undefined' ? self : this);
