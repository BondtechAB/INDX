// The green check mark of the status line turns with the extruder motor.
// Every printer reports where the extruder has been commanded to be right
// now and how fast it moves (motion_report: the fourth value of
// live_position, and live_extruder_velocity), about four times a second
// while it changes. The mark's angle follows that length: the motor's own
// turn per mm from printer.cfg ([extruder] rotation_distance and
// gear_ratio) when known, else a fixed ratio. Between two reports it carries
// on at the reported speed for at most one report's time, so it turns
// smoothly; it turns back only when the extruder really goes back (a
// retraction), and stands still when nothing extrudes. The optional angle
// encoder is not used: this is the commanded position, on every printer.
//
// No DOM in this file: app.js feeds it and asks for the angle, the tests run
// it in Node (test/extrot.test.js).
(function (root) {
  'use strict';

  var FALLBACK = 60;     // degrees per mm of filament without a rotation_distance
  var AHEAD = 0.3;       // seconds carried on past a report at its speed, at most
  var TAU = 0.06;        // seconds: how fast the drawn angle closes on the motor's
  var FAST = 200;        // mm/s: a change faster than this is not a move (a restart, a blank report)
  var STILL = 0.05;      // degrees: closer than this counts as there

  // The motor's degrees per mm of filament. ex: {rotation_distance,
  // gear_ratio} as printer.cfg has them (configfile.settings: gear_ratio a
  // list of [a, b] pairs; the raw config: "50:17, 1:1"). The motor turns
  // gear_ratio times per turn of the gear that moves rotation_distance mm.
  function degPerMm(ex) {
    var rd = ex ? +ex.rotation_distance : NaN;
    if (!(rd > 0)) return FALLBACK;
    var g = ex.gear_ratio, ratio = 1;
    var pairs = Array.isArray(g) ? g : typeof g === 'string' && g.trim() ? g.split(',').map(function (p) { return p.split(':'); }) : [];
    pairs.forEach(function (p) {
      var a = +p[0], b = +p[1];
      if (a > 0 && b > 0) ratio *= a / b;
    });
    return 360 * ratio / rd;
  }

  function track() {
    var k = FALLBACK;
    var last = null;       // the newest report: {at (s, this interface's clock), e, v, s: the speed carried on}
    var e0 = 0, a0 = 0;    // the angle is a0 + (e - e0) * k
    var shown = null, at = null, dir = 1;

    function target(now) {
      if (!last) return 0;
      var e = last.e;
      // carried on at the reported speed, in the direction the extruder last
      // went, for at most AHEAD seconds past the report. Never faster than it
      // went since the report before: a retraction caught halfway has a high
      // speed but no steady direction yet, and is not carried on far.
      if (last.s > 0) e += dir * last.s * Math.min(AHEAD, Math.max(0, now - last.at));
      return a0 + (e - e0) * k;
    }

    // The ratio in degrees per mm; the angle drawn now stays where it is
    function ratio(deg) {
      if (!(deg > 0) || deg === k) return;
      if (last) { a0 = a0 + (last.e - e0) * k; e0 = last.e; }
      k = deg;
    }

    // One report: now, this interface's clock in seconds; e: the extruder's
    // commanded position in mm; v: its speed in mm/s (Klipper reports it
    // without a sign: the direction comes from the positions)
    function push(now, e, v) {
      e = +e; v = v == null || isNaN(+v) ? 0 : Math.abs(+v);
      if (!isFinite(e) || !isFinite(+now)) return;
      var s = 0;
      if (last) {
        var de = e - last.e, dt = Math.max(1e-3, now - last.at);
        if (Math.abs(de) > FAST * dt + 2) {
          // not a move: the angle stays, counted on from here
          a0 = target(now); e0 = e;
        } else if (Math.abs(de) > 1e-6) { dir = de > 0 ? 1 : -1; s = Math.min(v, Math.abs(de) / dt); }
      } else { e0 = e; a0 = shown == null ? 0 : shown; }
      last = { at: +now, e: e, v: v, s: s };
    }

    // The angle to draw at now (seconds), in degrees, and whether it still
    // moves (another frame wanted)
    function frame(now) {
      var t = target(now);
      if (shown == null || at == null) { shown = t; at = now; return { deg: shown, moving: !!(last && last.s > 0) }; }
      var dt = Math.max(0, now - at);
      at = now;
      var gap = t - shown;
      // never back unless the extruder went back: a speed carried on too far
      // waits for the motor instead of turning back (a step that is not a
      // move and a new ratio keep the angle where it is, so nothing else
      // makes the target fall behind in the direction of travel)
      if (gap * dir < 0) gap = 0;
      shown += gap * (1 - Math.exp(-dt / TAU));
      var ahead = last && last.s > 0 && now - last.at < AHEAD;
      return { deg: shown, moving: !!ahead || Math.abs(gap) > STILL };
    }

    function reset() { last = null; shown = null; at = null; e0 = 0; a0 = 0; dir = 1; }

    return { push: push, frame: frame, ratio: ratio, reset: reset };
  }

  var api = { degPerMm: degPerMm, track: track, FALLBACK: FALLBACK };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.IndxExtRot = api;
})(typeof self !== 'undefined' ? self : this);
