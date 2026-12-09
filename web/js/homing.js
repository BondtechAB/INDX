// Which axis the printer is homing, from the positions it reports, for the
// homing drawing on the machine map [EL-UI-024].
//
// Klipper homes an axis by setting its position far outside the travel, on
// the side away from the endstop, and moving toward the endstop until it
// triggers; then it sets the position to the endstop's. In the reports this
// reads: the axis' coordinate steps to a place outside the travel (the axis
// is being searched, toward the travel), and later it is inside the travel
// and at rest, or at the travel's end (the axis is found). Seen so on a
// printer with sensorless homing; Klipper's own homing with switches sets
// the position the same way.
//
// No DOM in this file: the interface feeds it every report (js/app.js) and draws
// from its state (js/homeviz.js); the tests run it in Node.
(function (root) {
  'use strict';

  var FAR = 0.25;        // of the travel: this far outside counts as a homing start, not as a stray value
  var SEARCH_MAX = 120;  // seconds a search may take before the drawing gives up
  var WAIT_MAX = 20;     // seconds a found axis waits for the other one to start
  var UNHOMED_MAX = 3;   // seconds without any homed axis before the drawing gives up
  var GRACE = 1.5;       // seconds at rest after one axis is found before a homing of that axis alone is done

  function track() {
    var ax, started, lastFound, lastMove, unhomedSince, done, last;
    function reset() {
      ax = [{ st: 'idle' }, { st: 'idle' }];      // x, y: {st: idle|search|found, dir, speed, at, since}
      started = null; lastFound = null; lastMove = null; unhomedSince = null; done = null; last = null;
    }
    reset();

    function active() { return ax[0].st !== 'idle' || ax[1].st !== 'idle'; }

    // The session is complete when nothing is searched any more and every
    // axis is either found in it or was homed before it. With one axis found
    // and the other homed before, the other may be homed next (a G28 on a
    // printer that is homed already: its axes stay "homed" all the way
    // through, and half a second lies between the two searches): done only
    // after the head has stood still for GRACE, so the found axis' line
    // stays and the head does not flash up in between [EL-UI-027]
    function settle(t, homed) {
      if (done || !active()) return;
      if (ax[0].st === 'search' || ax[1].st === 'search') return;
      var names = 'xy', ok = true;
      for (var a = 0; a < 2; a++) if (ax[a].st === 'idle' && (homed || '').indexOf(names[a]) < 0) ok = false;
      var both = ax[0].st === 'found' && ax[1].st === 'found';
      if (ok && !both && t - Math.max(lastFound || 0, lastMove || 0) < GRACE) ok = false;
      if (ok) done = { t: t, x: last ? last[0] : null, y: last ? last[1] : null, axes: [ax[0].st === 'found', ax[1].st === 'found'] };
    }

    // One report. t: Klipper's time in seconds; p: [x, y]; v: speed in mm/s
    // or null; lim: {min: [x, y], max: [x, y]} the travel; homed: Klipper's
    // homed_axes ("xy", "", ...)
    function feed(t, p, v, lim, homed) {
      if (!p || !lim || !lim.min || !lim.max || done) return;
      last = [+p[0], +p[1]];
      v = v == null || isNaN(+v) ? 0 : Math.abs(+v);
      if (v >= 1) lastMove = t;
      for (var a = 0; a < 2; a++) {
        var c = +p[a], lo = +lim.min[a], hi = +lim.max[a], span = hi - lo, s = ax[a];
        if (isNaN(c) || !(span > 0)) continue;
        var out = c < lo - FAR * span ? 1 : c > hi + FAR * span ? -1 : 0;     // the way back to the travel
        if (out) {
          if (s.st !== 'search') { ax[a] = s = { st: 'search', dir: out, speed: 0, since: t }; if (started == null) started = t; }
          s.speed = Math.max(s.speed, v);
        } else if (s.st === 'search') {
          // back inside the travel: found when at rest or at the travel's
          // end; a report from the middle of the search is still the search
          var end = s.dir > 0 ? hi : lo;
          if (v < 1 || Math.abs(c - end) < 1) { ax[a] = { st: 'found', dir: s.dir, speed: s.speed, at: c, since: t }; lastFound = t; }
          else s.speed = Math.max(s.speed, v);
        } else if (s.st === 'found') s.at = c;      // the back-off from the end: the line goes with it
      }
      settle(t, homed);
    }

    // Time passing without a report (every status update of the interface): the
    // drawing gives up on a search that never ends, on a found axis whose
    // partner never starts, and when the printer has no homed axis left
    // (homing failed, motors off).
    function tick(t, homed) {
      if (!active() || done) return;
      settle(t, homed);
      if (done) return;
      if (!(homed || '').length) { if (unhomedSince == null) unhomedSince = t; } else unhomedSince = null;
      var searching = ax[0].st === 'search' || ax[1].st === 'search';
      var since = Math.max(ax[0].since || 0, ax[1].since || 0);
      if ((searching && t - since > SEARCH_MAX) || (!searching && lastFound != null && t - lastFound > WAIT_MAX)
        || (unhomedSince != null && t - unhomedSince > UNHOMED_MAX)) reset();
    }

    // {active, x: {st, dir, speed, at}, y: {...}, done: null | {t, x, y, axes}}
    function state() { return { active: active(), x: ax[0], y: ax[1], done: done }; }
    // the drawing has shown the end: back to idle
    function finish() { reset(); }

    return { feed: feed, tick: tick, state: state, finish: finish, reset: reset };
  }

  var api = { track: track };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.IndxHoming = api;
})(typeof self !== 'undefined' ? self : this);
