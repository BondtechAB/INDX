// The green check mark of the status line turns like the filament drive gear.
// Every printer reports where the extruder has been commanded to be right
// now and how fast it moves (motion_report: the fourth value of
// live_position, and live_extruder_velocity), about four times a second
// while it changes. The mark makes one turn per rotation_distance mm of
// filament ([extruder] in printer.cfg; Klipper's rotation_distance is the
// filament one turn of the drive gear moves, or of the motor when there is no
// gear_ratio), else one turn per FALLBACK_MM.
//
// Drawn every frame, not from report to report: the mark has its own speed,
// which eases toward the extruder's (the filament moved between the last two
// reports) plus a bounded correction toward where the reports say it is. So
// a report never makes it jump; between reports it carries on at that speed
// for a moment, then eases to rest when no report comes; it turns back only
// when the extruder really goes back (a retraction), and stands still when
// nothing extrudes. The optional angle encoder is not used: this is the
// commanded position, on every printer.
//
// No DOM in this file: app.js feeds it and asks for the angle each frame, the
// tests run it in Node (test/extrot.test.js).
(function (root) {
  'use strict';

  // Without a rotation_distance: one turn per this many mm, a drive gear's
  // order (Klipper's documentation gives 22.68 mm for a Bondtech drive gear)
  var FALLBACK_MM = 22.6;
  var FALLBACK = 360 / FALLBACK_MM;
  var COAST = 0.3;       // s past a report carried on at the extruder's speed
  var EASE = 0.3;        // s after that over which a late report's speed eases to 0
  var TAU_V = 0.08;      // s: how fast the mark's speed follows the wanted one (half that to slow down)
  var TC = 0.4;         // s: a position error is corrected over about this long
  var CATCH = 120;       // deg/s: the correction's speed at least may reach this...
  var CATCH_K = 0.5;     // ...or half the extruder's own speed, whichever is more
  var FAST = 200;        // mm/s: a change faster than this is not a move (a restart, a blank report)
  var REST = 0.01;       // mm/s under which the extruder counts as standing
  var STILL_W = 1;       // deg/s: slower than this the mark counts as stopped
  var STILL_E = 0.5;     // deg: closer than this counts as there
  var SETTLE = 90;       // deg: a stop up to this far past the reported position stays (a gear does not creep
                         // back), or a fifth of a second at the run's top speed
  var DT_MAX = 0.1;      // s: a longer step between frames (a hidden tab) is not integrated

  // Degrees of the mark per mm of filament: one turn per rotation_distance
  // (the gear ratio is not in it: with one, rotation_distance already is the
  // drive gear's)
  function degPerMm(ex) {
    var rd = ex ? +ex.rotation_distance : NaN;
    return rd > 0 ? 360 / rd : FALLBACK;
  }

  function track() {
    var k = FALLBACK;
    var last = null;       // the newest report: {at (s, this interface's clock), kt (s, Klipper's), e, vt (mm/s, signed)}
    var e0 = 0, a0 = 0;    // where the reports put the mark: a0 + (e - e0) * k
    var th = null, w = 0, at = null, dir = 1;
    var mdir = 1;          // the way the mark itself last turned
    var peak = 0;          // the mark's top speed since it last stood still (deg/s)

    // where the reports put the mark at now, and how fast it turns there
    function ref(now) {
      if (!last) return { a: th || 0, w: 0 };
      var tau = Math.max(0, now - last.at), s = Math.min(tau, COAST), vc = last.vt;
      if (tau > COAST) {
        // a late report: the speed eases to 0, the way with it
        var u = Math.min(tau - COAST, EASE);
        s += u - u * u / (2 * EASE);
        vc = last.vt * Math.max(0, 1 - (tau - COAST) / EASE);
      }
      return { a: a0 + (last.e + last.vt * s - e0) * k, w: vc * k };
    }

    // The ratio in degrees per mm; the angle stays where it is
    function ratio(deg) {
      if (!(deg > 0) || deg === k) return;
      if (last) { a0 = a0 + (last.e - e0) * k; e0 = last.e; }
      k = deg;
    }

    // One report: now, this interface's clock in seconds; e: the extruder's
    // commanded position in mm; v: its speed in mm/s at that moment (Klipper
    // reports it without a sign: the direction comes from the positions); kt:
    // Klipper's time of the report in seconds (eventtime), now when not known
    function push(now, e, v, kt) {
      e = +e; now = +now; v = v == null || isNaN(+v) ? 0 : Math.abs(+v);
      kt = kt == null || !isFinite(+kt) ? now : +kt;
      if (!isFinite(e) || !isFinite(now)) return;
      var vt = 0;
      if (last) {
        if (now < last.at || kt <= last.kt) return;
        // the time between the two on the printer's clock: reports that come in
        // a burst after a stall in the network were still made apart
        var de = e - last.e, dt = kt - last.kt;
        if (Math.abs(de) > FAST * dt + 2) {
          // not a move: the mark stays, counted on from here
          a0 = ref(now).a; e0 = e;
        } else if (Math.abs(de) > 1e-6) {
          dir = de > 0 ? 1 : -1;
          // the speed the filament moved at since the last report, carried
          // on while the extruder still moved at the report. Stopped at the
          // report (the end of an extrusion, a retraction already finished):
          // the mark goes to the reported position and rests there.
          vt = v <= REST ? 0 : de / dt;
        }
      } else { e0 = e; a0 = th == null ? 0 : th; }
      last = { at: now, kt: kt, e: e, vt: vt };
    }

    // The angle to draw at now (seconds), in degrees, and whether it still
    // moves (another frame wanted)
    function frame(now) {
      var r = ref(now);
      if (th == null || at == null) { th = r.a; w = 0; at = now; return { deg: th, moving: Math.abs(r.w) > STILL_W }; }
      var dt = now - at;
      if (dt < 0) dt = 0;
      // the first frame after a pause (the loop stopped, a hidden tab): one
      // frame's step, not the whole pause
      if (dt > DT_MAX) dt = 1 / 60;
      at = now;
      var err = r.a - th;
      // far off (a tab that was hidden while the extruder ran): taken as it is
      if (Math.abs(err) > 720 + 0.5 * Math.abs(r.w)) { th = r.a; w = r.w; return { deg: th, moving: Math.abs(w) > STILL_W }; }
      var cap = Math.max(CATCH, CATCH_K * Math.abs(r.w));
      var want = r.w + Math.max(-cap, Math.min(cap, err / TC));
      // never back while the extruder runs on: ahead of the reports the mark
      // slows down and waits instead of turning back (at rest it settles on
      // the reported position, or stays when it stopped just past it)
      var settle = Math.max(SETTLE, 0.2 * peak);   // how far a fast run may end past its stop
      if (r.w !== 0 ? want * dir < 0 : want * mdir < 0 && Math.abs(err) < settle) want = 0;
      var tv = Math.abs(want) < Math.abs(w) ? TAU_V / 2 : TAU_V;
      w += (want - w) * (1 - Math.exp(-dt / tv));
      th += w * dt;
      if (Math.abs(w) > STILL_W) mdir = w > 0 ? 1 : -1;
      peak = Math.max(peak, Math.abs(w));
      var moving = Math.abs(w) > STILL_W || Math.abs(r.w) > STILL_W || (Math.abs(err) > STILL_E && !(err * mdir < 0 && Math.abs(err) < settle));
      // at rest just past the stop: that is where the gear stands now, the
      // reports count on from there (no creeping back at the next report)
      if (!moving) { w = 0; peak = 0; if (r.w === 0) a0 += th - r.a; }
      return { deg: th, moving: moving };
    }

    function reset() { last = null; th = null; w = 0; at = null; e0 = 0; a0 = 0; dir = 1; mdir = 1; peak = 0; }

    return { push: push, frame: frame, ratio: ratio, reset: reset };
  }

  var api = { degPerMm: degPerMm, track: track, FALLBACK: FALLBACK, FALLBACK_MM: FALLBACK_MM };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.IndxExtRot = api;
})(typeof self !== 'undefined' ? self : this);
