// The homing drawing on the machine map [EL-UI-024]. While an axis is
// searched, waves cross the whole travel the way the head searches, at the
// feedrate the printer reports. When the axis is found the waves gather into
// one line: the head is somewhere on it. When both are found the two lines
// draw together into their crossing, a ring opens there, and the head is
// drawn. Which axis, which way and when comes from js/homing.js; this file
// only draws, in the browser, and draws nothing with reduced motion set on
// the device.
(function (root) {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';
  var THICK = 50, SPACE = 84;                 // a wave and the distance to the next, in map units
  var RAMP = 0.35;                            // seconds the waves take to come up to speed
  var GATHER = 520, COLLAPSE = 520, RING = 560;   // milliseconds
  var IDLE_SPEED = 40;                        // mm/s for the waves when no speed is reported

  function el(name, attrs, parent, style) {
    var e = document.createElementNS(NS, name);
    Object.keys(attrs || {}).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    if (style) e.setAttribute('style', style);
    if (parent) parent.appendChild(e);
    return e;
  }
  function ease(u) { return u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2; }
  function easeIn(u) { return u * u * u; }
  var uid = 0;

  // o: {svg(): the map's svg or null, state(): js/homing.js state, finish(),
  //     visible(): the map shows, reduce: reduced motion, onHead(): the head
  //     may be drawn again}
  function create(o) {
    var raf = 0;
    var A = { x: { st: 'idle', phase: 0, vis: 0 }, y: { st: 'idle', phase: 0, vis: 0 } };
    var endAt = null, ring = null;

    // the drawing's own layer on the map (made again when the map is drawn again)
    function layer(s) {
      if (s.indxHome) return s.indxHome;
      var v = s.indxView, id = 'hv' + (++uid), defs = el('defs', {}, s);
      function grad(name, x1, y1, x2, y2) {
        var g = el('linearGradient', { id: id + name, x1: x1, y1: y1, x2: x2, y2: y2 }, defs);
        el('stop', { offset: 0 }, g, 'stop-color: var(--accent); stop-opacity: 0.6');
        el('stop', { offset: 0.12 }, g, 'stop-color: var(--accent); stop-opacity: 0.32');
        el('stop', { offset: 1 }, g, 'stop-color: var(--accent); stop-opacity: 0');
      }
      // the bright edge leads: one gradient for each way of travel
      grad('y1', 0, 0, 0, 1); grad('y-1', 0, 1, 0, 0); grad('x1', 1, 0, 0, 0); grad('x-1', 0, 0, 1, 0);
      el('rect', { x: v.x0, y: v.y0, width: v.x1 - v.x0, height: v.y1 - v.y0, rx: 4 }, el('clipPath', { id: id + 'c' }, defs));
      var g = el('g', { 'clip-path': 'url(#' + id + 'c)', class: 'v-homing', 'aria-hidden': 'true' }, s);
      var L = { id: id, g: g, bands: { x: [], y: [] }, line: {} };
      L.line.x = el('line', { class: 'v-axis-line', visibility: 'hidden' }, g);
      L.line.y = el('line', { class: 'v-axis-line', visibility: 'hidden' }, g);
      L.ring = el('circle', { class: 'v-ring', visibility: 'hidden' }, s);
      s.indxHome = L;
      return L;
    }
    // the bands of one axis: n of them, each put by how far its leading edge
    // has come from the side the search starts at
    function bands(s, L, axis, dir, each) {
      var v = s.indxView, len = axis === 'y' ? v.y1 - v.y0 : v.x1 - v.x0;
      var n = Math.ceil((len + THICK) / SPACE) + 1, list = L.bands[axis];
      while (list.length < n) list.push(el('rect', {}, L.g));
      var fill = 'url(#' + L.id + axis + dir + ')';
      list.forEach(function (r, i) {
        var b = i < n ? each(i, n) : null;
        if (!b) { r.setAttribute('visibility', 'hidden'); return; }
        var thick = Math.max(0.5, b.thick), lead, low;
        if (axis === 'y') {
          lead = dir > 0 ? v.y1 - b.s : v.y0 + b.s; low = dir > 0 ? lead : lead - thick;
          r.setAttribute('x', v.x0); r.setAttribute('width', v.x1 - v.x0); r.setAttribute('y', low); r.setAttribute('height', thick);
        } else {
          lead = dir > 0 ? v.x0 + b.s : v.x1 - b.s; low = dir > 0 ? lead - thick : lead;
          r.setAttribute('y', v.y0); r.setAttribute('height', v.y1 - v.y0); r.setAttribute('x', low); r.setAttribute('width', thick);
        }
        r.setAttribute('fill', fill); r.setAttribute('opacity', b.op); r.setAttribute('visibility', 'visible');
      });
    }
    function setLine(s, L, axis, at, shrink, toX, toY) {
      var v = s.indxView, ln = L.line[axis];
      if (axis === 'y') {
        var y = v.Y(at);
        ln.setAttribute('x1', v.x0 + (toX - v.x0) * shrink); ln.setAttribute('x2', v.x1 + (toX - v.x1) * shrink);
        ln.setAttribute('y1', y); ln.setAttribute('y2', y);
      } else {
        var x = v.X(at);
        ln.setAttribute('y1', v.y0 + (toY - v.y0) * shrink); ln.setAttribute('y2', v.y1 + (toY - v.y1) * shrink);
        ln.setAttribute('x1', x); ln.setAttribute('x2', x);
      }
    }
    function clear() {
      var s = o.svg();
      if (s && s.indxHome) { s.indxHome.g.remove(); s.indxHome.ring.remove(); s.indxHome = null; }
      A.x = { st: 'idle', phase: 0, vis: 0 }; A.y = { st: 'idle', phase: 0, vis: 0 }; endAt = null;
    }
    function end() {
      // the head may be drawn again; the ring opens where it appears
      o.finish();
      clear();
      o.onHead();
    }

    var last = null;
    function frame(ts) {
      raf = 0;
      var st = o.state();
      var s = o.visible() ? o.svg() : null;
      var dt = last == null ? 0 : Math.min(0.1, (ts - last) / 1000);
      last = ts;
      if (ring) {
        var r = s && s.indxView ? layer(s).ring : null, u = (ts - ring.t0) / RING;
        if (!r || u >= 1) { if (r) r.setAttribute('visibility', 'hidden'); ring = null; }
        else {
          var e = ease(u);
          r.setAttribute('cx', s.indxView.X(ring.x)); r.setAttribute('cy', s.indxView.Y(ring.y));
          r.setAttribute('r', 2 + 34 * e); r.setAttribute('opacity', 1 - e); r.setAttribute('visibility', 'visible');
        }
      }
      if (!st.active) { if (!ring) { last = null; return; } raf = requestAnimationFrame(frame); return; }
      if (o.reduce || !s || !s.indxView) {
        // nothing is drawn: the end is still taken, so the head comes back
        if (st.done) end();
        last = null;
        return;
      }
      var L = layer(s), v = s.indxView;
      ['x', 'y'].forEach(function (axis) {
        var a = st[axis], m = A[axis];
        if (a.st !== m.st) {
          if (a.st === 'search') { m.phase = 0; m.vis = 0; }
          if (a.st === 'found') m.foundAt = ts;
          m.st = a.st;
        }
        if (a.st === 'search') {
          // at the feedrate the printer reports, coming up to it as the head does
          m.vis = Math.min(1, m.vis + dt / RAMP);
          m.phase += (a.speed || IDLE_SPEED) * v.k * m.vis * dt;
          bands(s, L, axis, a.dir, function (i, n) { return { s: (m.phase + i * SPACE) % (n * SPACE), thick: THICK, op: m.vis }; });
          L.line[axis].setAttribute('visibility', 'hidden');
        } else if (a.st === 'found') {
          var u = (ts - m.foundAt) / GATHER;
          var lineS = axis === 'y' ? (a.dir > 0 ? v.y1 - v.Y(a.at) : v.Y(a.at) - v.y0) : (a.dir > 0 ? v.X(a.at) - v.x0 : v.x1 - v.X(a.at));
          if (u < 1) {
            // found: every wave runs to the line and thins into it
            var g = easeIn(Math.max(0, u));
            bands(s, L, axis, a.dir, function (i, n) {
              var from = (m.phase + i * SPACE) % (n * SPACE);
              return { s: from + (lineS - from) * g, thick: THICK + (2 - THICK) * g, op: Math.max(m.vis, 0.3) * (1 - 0.4 * g) };
            });
          } else bands(s, L, axis, a.dir, function () { return null; });
          L.line[axis].setAttribute('visibility', u > 0.6 ? 'visible' : 'hidden');
          L.line[axis].setAttribute('opacity', Math.min(1, Math.max(0, (u - 0.6) / 0.4)));
          setLine(s, L, axis, a.at, 0, 0, 0);
        } else {
          bands(s, L, axis, 1, function () { return null; });
          L.line[axis].setAttribute('visibility', 'hidden');
        }
      });
      if (st.done) {
        // both known: after the last gathering the lines draw together into
        // their crossing, where the head is
        if (endAt == null) endAt = Math.max(ts, Math.max(A.x.st === 'found' ? A.x.foundAt + GATHER : 0, A.y.st === 'found' ? A.y.foundAt + GATHER : 0));
        var hx = st.x.st === 'found' ? st.x.at : st.done.x, hy = st.y.st === 'found' ? st.y.at : st.done.y;
        var c = (ts - endAt) / COLLAPSE;
        if (c >= 1) {
          ring = { x: hx, y: hy, t0: ts };
          end();
          raf = requestAnimationFrame(frame);
          return;
        }
        if (c > 0) {
          var k2 = ease(c);
          if (st.y.st === 'found') setLine(s, L, 'y', hy, k2, v.X(hx), v.Y(hy));
          if (st.x.st === 'found') setLine(s, L, 'x', hx, k2, v.X(hx), v.Y(hy));
        }
      }
      raf = requestAnimationFrame(frame);
    }
    // a report came, or the map shows again: draw
    function kick() { if (!raf && window.requestAnimationFrame) raf = requestAnimationFrame(frame); }
    return { kick: kick };
  }

  root.IndxHomeViz = { create: create };
})(typeof self !== 'undefined' ? self : this);
