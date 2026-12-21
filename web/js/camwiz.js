/* INDX Suite interface, Camera tab: the camera XY offsets step by step
 * [EL-UI-051]. What step comes next, from the printer's state and the kept
 * record (which a reload or another device picks up), where the camera must
 * not stand, and a few checks on what the camera saw. No DOM and no commands
 * here: camera.js draws the steps and runs them, the tests run this in Node
 * (test/camwiz.test.js).
 */
(function (root) {
  'use strict';

  // The steps, in order. mark: what the step list calls it
  var STEPS = [
    { id: 'home', mark: 'Home and level' },
    { id: 'on', mark: 'The camera on the bed' },
    { id: 'reach', mark: 'The reference tool over the camera' },
    { id: 'z', mark: 'Down until the tip shows' },
    { id: 'focus', mark: 'Focus' },
    { id: 'center', mark: 'Center and save the camera position' },
    { id: 'tools', mark: 'Measure the tools' },
    { id: 'off', mark: 'The camera off the bed' }
  ];
  var DONE = 9;
  // The camera was moved [EL-UI-052]: the same steps up to the new camera
  // position; the tool offsets stay, so the tools are only checked, if at all
  function steps(mode) {
    return mode !== 'moved' ? STEPS : STEPS.map(function (s) { return s.id === 'tools' ? { id: 'tools', mark: 'Check one tool, if you like' } : s; });
  }

  function newRecord(mode, by, now) {
    return { v: 1, mode: mode || 'full', step: 1, coarseZ: null, focusZ: null, nolevel: false, tools: {}, by: by || '', at: now || 0 };
  }
  // A record read back from Moonraker's database: one this page can follow,
  // else null
  function readRecord(r) {
    if (!r || typeof r !== 'object' || r.v !== 1 || ['full', 'moved'].indexOf(r.mode) < 0) return null;
    var s = Math.floor(+r.step);
    if (!(s >= 1 && s <= 8)) return null;
    var o = newRecord(r.mode, String(r.by || ''), +r.at || 0);
    o.step = s;
    o.coarseZ = r.coarseZ == null || isNaN(+r.coarseZ) ? null : +r.coarseZ;
    o.focusZ = r.focusZ == null || isNaN(+r.focusZ) ? null : +r.focusZ;
    o.nolevel = !!r.nolevel;
    Object.keys(r.tools && typeof r.tools === 'object' ? r.tools : {}).forEach(function (t) {
      var x = r.tools[t];
      if (/^\d+$/.test(t) && x && ['open', 'saved', 'aside', 'check', 'left', 'checked'].indexOf(x.state) >= 0) o.tools[t] = x;
    });
    return o;
  }

  // The step to do now. The printer's state can pull a kept step back (homed
  // again, the camera off, the head gone from the camera), never forward: a
  // step is done only by its own button. p: homed, level, on (the camera
  // noted on the bed), finding (the find by hand runs, X and Y may be off),
  // atCam, refOn (the reference tool on the head), z, fresh (the camera
  // reference was saved since the last homing)
  function derive(rec, p) {
    if (!rec) return 0;
    var s = rec.step;
    if (s >= 8) return p.on ? 8 : DONE;
    if (p.finding && s <= 4 && !p.atCam) return 3;
    if (!p.homed || !(p.level || rec.nolevel)) return 1;
    if (!p.on) return s >= 2 ? 2 : 1;
    // the camera stands where it stood: the tools can go on
    if (s === 7 && p.fresh) return 7;
    if (!(p.atCam && p.refOn)) return 3;
    if (s === 6 && near(p.z, rec.focusZ, 0.6)) return 6;
    if ((s === 5 || s === 6) && near(p.z, rec.coarseZ, 1.6)) return 5;
    return 4;
  }
  function near(a, b, d) { return a != null && b != null && Math.abs(a - b) <= d + 1e-6; }

  // The long host stall (Klipper was held up): the printer refuses to move
  // until its clocks have settled, and says how long. null for any other error
  function isHold(msg) {
    if (!/Klipper was held up/.test(String(msg || ''))) return null;
    var m = /Wait (\d+) s/.exec(msg);
    return { wait: m ? +m[1] : 300 };
  }

  // Where the camera must not stand, in words and positions from the
  // printer's own configuration. c: clearY, dir (-1: the docks toward Y
  // minimum), homeX, homeY, points (of the gantry levelling)
  function placeList(c) {
    var out = [], f = function (v) { return String(Math.round(+v)); };
    if (typeof c.clearY === 'number' && isFinite(c.clearY)) out.push('The docks: ' + (c.dir < 0 ? 'in front of Y' : 'behind Y') + f(c.clearY) + '.');
    if (isFinite(c.homeX) && isFinite(c.homeY)) out.push('The Z home spot: X' + f(c.homeX) + ' Y' + f(c.homeY) + '.');
    var pts = (c.points || []).filter(function (p) { return p && isFinite(p[0]) && isFinite(p[1]); });
    if (pts.length) out.push('The levelling points: ' + pts.map(function (p) { return 'X' + f(p[0]) + ' Y' + f(p[1]); }).join(', ') + '.');
    return out;
  }

  // One step of the tool over the camera, before it is sent: t the height it
  // ends at; deep: over 1 mm lower than the saved focus height (asked once);
  // low: lower than where the nozzle was seen to clear the camera
  function zStep(z, d, sv) {
    var t = z + d, clear = sv.cam_clear_z;
    return { t: t, deep: d < 0 && deepAt(t, sv), low: clear != null && t < +clear - 1e-6 };
  }

  // over 1 mm lower than the saved focus height
  function deepAt(z, sv) { return sv.cam_pos_z != null && z < +sv.cam_pos_z - 1 - 1e-6; }

  // The saved scale still holds: a move of mm = [x, y] shifted the nozzle by
  // px = [x, y] in the image, and the scale M (mm per pixel) reads it back
  // within 3 % and 3 degrees. The camera turned or another one: false
  function scaleHolds(M, px, mm) {
    var gx = M[0][0] * px[0] + M[0][1] * px[1], gy = M[1][0] * px[0] + M[1][1] * px[1];
    var a = Math.hypot(gx, gy), b = Math.hypot(mm[0], mm[1]);
    if (!(a > 0) || !(b > 0)) return false;
    var cos = (gx * mm[0] + gy * mm[1]) / (a * b), ang = Math.acos(Math.max(-1, Math.min(1, cos))) * 180 / Math.PI;
    return Math.abs(a / b - 1) <= 0.03 && ang <= 3;
  }

  // How far the tool is from the middle of the image, in mm of the machine:
  // J the image shift per mm ([[xx, xy], [yx, yy]] px), px = [x, y] from the
  // nozzle to the middle. far: more than the nudges reach from here, so the
  // tool goes there above the camera (INDX_CAM_SHIFT)
  function toMiddle(J, px) {
    var det = J[0][0] * J[1][1] - J[0][1] * J[1][0];
    if (!det) return null;
    var x = (J[1][1] * px[0] - J[0][1] * px[1]) / det, y = (J[0][0] * px[1] - J[1][0] * px[0]) / det;
    return { x: x, y: y, far: Math.max(Math.abs(x), Math.abs(y)) > 2.5 };
  }
  // How the machine's X and Y lie in the image: x, y px per mm, angle between
  // them. ok: about the same length and at right angles, as they are for every
  // camera that looks straight up; anything else is a wrong spot found after
  // one of the moves
  function axes(J) {
    var sx = Math.hypot(J[0][0], J[1][0]), sy = Math.hypot(J[0][1], J[1][1]);
    var ax = Math.abs(Math.atan2(J[1][1], J[0][1]) - Math.atan2(J[1][0], J[0][0])) * 180 / Math.PI;
    if (ax > 180) ax = 360 - ax;
    return { x: sx, y: sy, angle: ax, ok: sx > 0 && sy > 0 && Math.abs(sx / sy - 1) <= 0.1 && Math.abs(ax - 90) <= 4 };
  }
  // The two moves of P mm that tell how far a mm is, judged: J the shift per
  // mm they gave. next: a longer move to measure with instead (few px are
  // mostly the noise of the find); why: what is wrong with them
  var PROBE_LEAST = 3, PROBE_GOOD = 20, PROBE_MAX = 0.8;   // px, px, mm
  function probe(J, P) {
    var a = axes(J), px = Math.min(a.x, a.y) * P;
    if (px < PROBE_GOOD && P < PROBE_MAX) return { next: Math.min(PROBE_MAX, Math.ceil(10 * P * 1.25 * PROBE_GOOD / Math.max(px, 0.1)) / 10) };
    if (px < PROBE_LEAST) return { why: 'The nozzle hardly moved in the image with the head (' + px.toFixed(1) + ' px for ' + P + ' mm). Is it the nozzle that is found? Clean the tip and look at the light, then try again.' };
    if (!a.ok) return { why: 'The moves of the head do not show in the image as they should: 1 mm in X is ' + a.x.toFixed(0) + ' px, 1 mm in Y ' + a.y.toFixed(0) + ' px, ' + a.angle.toFixed(0) + '° apart (should be the same and 90°). Is it the nozzle that is found? Clean the tip and look at the light, then try again.' };
    return {};
  }

  // After that move the nozzle stands near the middle: miss, px from it, is
  // less than half of what it moved (px), plus 20. If not, what was seen was
  // not the nozzle, or the camera is not where it seems
  function moveFits(moved, miss) { return miss <= 0.5 * moved + 20; }

  // Tools still to measure, and tools that wait for the person
  function openTools(rec) { return list(rec, ['open']); }
  function waiting(rec) { return list(rec, ['aside', 'check']); }
  function list(rec, st) {
    return Object.keys((rec && rec.tools) || {}).map(Number).sort(function (a, b) { return a - b; }).filter(function (t) { return st.indexOf(rec.tools[t].state) >= 0; });
  }

  // The record was written by another page a moment ago
  function elsewhere(rec, me, now) { return !!rec && !!rec.by && rec.by !== me && now - rec.at < 60000 && now >= rec.at; }

  var api = { STEPS: STEPS, steps: steps, toMiddle: toMiddle, moveFits: moveFits, DONE: DONE, newRecord: newRecord, readRecord: readRecord, derive: derive, isHold: isHold, placeList: placeList,
    zStep: zStep, deepAt: deepAt, axes: axes, probe: probe, scaleHolds: scaleHolds, openTools: openTools, waiting: waiting, elsewhere: elsewhere };
  if (typeof module !== 'undefined' && module.exports) { module.exports = api; return; }
  root.IndxCamWiz = api;
})(typeof self !== 'undefined' ? self : this);
