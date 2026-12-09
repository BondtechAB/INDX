// Small SVG drawings for the INDX Suite interface: the machine map, the temperature
// chart, the load cell gauge and the XY homing scatter. No library; colors
// come from CSS classes (css/indx.css), so both themes work.
(function (root) {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';

  function el(name, attrs, parent, text) {
    var e = document.createElementNS(NS, name);
    Object.keys(attrs || {}).forEach(function (k) { if (attrs[k] != null) e.setAttribute(k, attrs[k]); });
    if (text != null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }
  function svg(box, w, h, label) {
    box.textContent = '';
    var s = el('svg', { viewBox: '0 0 ' + w + ' ' + h, role: 'img', 'aria-label': label, class: 'viz' }, box);
    el('title', {}, s, label);
    return s;
  }
  function fmt(x, d) { return (x >= 0 ? '+' : '−') + Math.abs(x).toFixed(d); }

  // ---- the INDX pieces from above, at true scale (js/shapes.js) ----
  // One piece around the nozzle at 0,0, in millimetres: its outline (filled,
  // so it hides what lies under it), its inner lines, its circles
  // A tool's nozzle is drawn by nozzle() below: opt {color, active}
  function piece(name, parent, cls, opt) {
    var o = (root.IndxShapes || {})[name], g = el('g', { class: 'pc ' + (cls || '') }, parent);
    if (!o) return g;
    o.outline.forEach(function (d) { el('path', { d: d, class: 'pc-body' }, g); });
    o.lines.forEach(function (d) { el('path', { d: d, class: 'pc-line' }, g); });
    if (name === 'tool' || name === 'toolOn') nozzle(g, o.circles[0], opt || {});
    else o.circles.forEach(function (c) { el('circle', { cx: c[0], cy: c[1], r: c[2], class: 'pc-line' }, g); });
    return g;
  }
  // The nozzle of a tool: a ring in the color of the filament recorded for
  // the tool (grey when none is), with a fine edge so any color shows on any
  // ground; a red dot in its middle on the tool that is on the head.
  // c: [cx, cy, r] the ring's outer edge; color: "rrggbb" or nothing
  function nozzle(g, c, opt) {
    var w = c[2] * 0.42, ring = el('circle', { cx: c[0], cy: c[1], r: c[2] - w / 2, 'stroke-width': w, class: 'pc-ring' }, g);
    if (/^[0-9a-f]{6}$/i.test(opt.color || '')) ring.setAttribute('style', 'stroke:#' + opt.color);
    el('circle', { cx: c[0], cy: c[1], r: c[2], class: 'pc-ring-edge' }, g);
    if (opt.active) el('circle', { cx: c[0], cy: c[1], r: c[2] * 0.36, class: 'pc-dot' }, g);
  }
  // The head as it is: the head, a tool on it (its body and pin; the
  // heatsink lies under the head), the part cooling over both. cooling:
  // 'cpap', 'duct' or null (unknown, other or none: the head alone)
  function headPieces(parent, cooling, tool, color) {
    piece('head', parent, 'pc-head');
    if (tool) piece('toolOn', parent, 'pc-tool', { color: color, active: true });
    if (cooling === 'cpap' || cooling === 'duct') piece(cooling, parent, 'pc-cool');
  }
  function boxOf(names) {
    var SH = root.IndxShapes || {}, b = null;
    names.forEach(function (n) {
      var o = SH[n];
      if (!o) return;
      b = b ? [Math.min(b[0], o.box[0]), Math.min(b[1], o.box[1]), Math.max(b[2], o.box[2]), Math.max(b[3], o.box[3])] : o.box.slice();
    });
    return b || [0, 0, 0, 0];
  }

  // ---- machine map: top view, front (min Y) at the bottom ----
  // m: {min:[x,y], max:[x,y], docks:[{x,y,docked,label,color}], clearanceY,
  //     camera:{x,y}|null, sensor:{x,y}|null, zHome:{x,y}|null,
  //     head:{x,y,label,color}|null, cooling:'cpap'|'duct'|null,
  //     dockDir: 1 docks toward Y max, -1 toward Y min, clickable}
  // clickable: docks, camera, XY sensor, Z home and head become buttons
  // (data-hit = tool:<n>, camera, sensor, zhome, head) for the interface to act on
  //
  // The head, its part cooling, the tools and the docks are drawn at the
  // map's scale [EL-UI-023]. They reach past the nozzle's travel (the docks
  // stand outside it, and the head is wider than its nozzle), so the map
  // covers the travel and everything that can be drawn around it. The pieces
  // are drawn with their front toward the docks: turned half a turn when the
  // docks are toward Y max.
  function map(box, m) {
    var W = 360, pad = 10, SH = root.IndxShapes || {};
    var turn = m.dockDir > 0, f = turn ? -1 : 1;      // piece mm to screen: x * f right, y * f down
    // what a piece's box covers on the machine, around a nozzle at x, y
    function reach(b, x, y) { return turn ? [x - b[2], y + b[1], x - b[0], y + b[3]] : [x + b[0], y - b[3], x + b[2], y - b[1]]; }
    var hb = boxOf(['head', 'toolOn'].concat(m.cooling ? [m.cooling] : []));
    var lo = reach(hb, m.min[0], m.min[1]), hi = reach(hb, m.max[0], m.max[1]);
    var ext = [lo[0], lo[1], hi[2], hi[3]];
    var db = boxOf(['dock', 'tool']);
    (m.docks || []).forEach(function (d) {
      var r = reach(db, d.x, d.y);
      ext = [Math.min(ext[0], r[0]), Math.min(ext[1], r[1]), Math.max(ext[2], r[2]), Math.max(ext[3], r[3])];
    });
    var k = (W - 2 * pad) / (ext[2] - ext[0]), H = Math.round((ext[3] - ext[1]) * k + 2 * pad);
    function X(x) { return pad + (x - ext[0]) * k; }
    function Y(y) { return pad + (ext[3] - y) * k; }
    var sx = m.max[0] - m.min[0], sy = m.max[1] - m.min[1];
    var s = svg(box, W, H, m.label || 'Machine map');
    if (m.clickable) s.setAttribute('role', 'group');
    // on a large machine the pieces are small: their inner lines are left out
    if (k < 0.55) s.setAttribute('class', 'viz v-far');
    var place = 'rotate(' + (turn ? 180 : 0) + ') scale(' + k.toFixed(4) + ')';
    // a button around a mark, keyboard focusable; x, y: its middle
    function hit(id, label, x, y, w, h) {
      if (!m.clickable) return el('g', {}, s);
      var g = el('g', { class: 'v-hit', 'data-hit': id, role: 'button', tabindex: 0, 'aria-label': label }, s);
      el('rect', { x: x - w / 2, y: y - h / 2, width: w, height: h, rx: 4, class: 'v-hit-area' }, g);
      return g;
    }
    // the hit area of a piece box b (mm) around a point at screen x, y
    function hitBox(id, label, b, x, y) {
      var cx = (b[0] + b[2]) / 2 * k * f, cy = (b[1] + b[3]) / 2 * k * f;
      return hit(id, label, x + cx, y + cy, Math.max(28, (b[2] - b[0]) * k + 4), Math.max(28, (b[3] - b[1]) * k + 4));
    }
    el('rect', { x: X(m.min[0]), y: Y(m.max[1]), width: sx * k, height: sy * k, rx: 4, class: 'v-travel' }, s);
    if (m.min[1] < 0) {   // the bed starts at Y 0; in front of it is the dock zone
      el('rect', { x: X(Math.max(0, m.min[0])), y: Y(m.max[1]), width: (m.max[0] - Math.max(0, m.min[0])) * k, height: m.max[1] * k, rx: 3, class: 'v-bed' }, s);
    }
    if (m.clearanceY != null) {
      el('line', { x1: X(m.min[0]), x2: X(m.max[0]), y1: Y(m.clearanceY), y2: Y(m.clearanceY), class: 'v-clear' }, s);
      el('text', { x: X(m.min[0]) + 4, y: Y(m.clearanceY) + (turn ? 12 : -5), class: 'v-small' }, s, 'clearance line');
    }
    // the docks: each with its tool in it (the tool's pins reach into the
    // dock), or empty while its tool is on the head; the name on its block
    var lb = (SH.dock || {}).label || [0, 0];
    (m.docks || []).forEach(function (d) {
      var x = X(d.x), y = Y(d.y);
      var g = hitBox('tool:' + d.label.slice(1), d.label + (d.docked ? ' in its dock' : ' on the head') + ': actions', db, x, y);
      var pg = el('g', { transform: 'translate(' + x.toFixed(1) + ' ' + y.toFixed(1) + ') ' + place }, g);
      piece('dock', pg, 'pc-dock');
      if (d.docked) piece('tool', pg, 'pc-tool', { color: d.color });
      el('text', { x: x + lb[0] * k * f, y: y + lb[1] * k * f + 3, class: d.docked ? 'v-dock-t v-docked-t' : 'v-dock-t', 'text-anchor': 'middle' }, g, d.label);
    });
    function mark(p, cls, label, shape, below, id) {
      if (!p || p.x == null || p.y == null) return;
      var x = X(p.x), y = Y(p.y), g = hit(id, label + ': actions', x, y, 28, 28);
      if (shape === 'diamond') el('path', { d: 'M' + x + ' ' + (y - 6) + 'l6 6-6 6-6-6z', class: cls }, g);
      else if (shape === 'cross') el('path', { d: 'M' + (x - 6) + ' ' + y + 'h12M' + x + ' ' + (y - 6) + 'v12', class: cls }, g);
      else el('circle', { cx: x, cy: y, r: 6, class: cls }, g);
      el('text', { x: x + (x > W - 60 ? 6 : 0), y: below ? y + 20 : y - 10, class: 'v-small', 'text-anchor': x > W - 60 ? 'end' : 'middle' }, g, label);
    }
    mark(m.zHome, 'v-zhome', 'Z home', 'cross', false, 'zhome');
    // the camera and the XY sensor often sit close together: one label
    // above, one below
    mark(m.camera, 'v-cam', 'camera', null, true, 'camera');
    mark(m.sensor, 'v-sensor', 'XY sensor', 'diamond', false, 'sensor');
    if (m.head) {
      // The head is drawn around 0,0 and put in place with a transform, so
      // it can follow the real head without the map being drawn again:
      // s.indxHead(x, y) moves it (the nozzle's place, kept inside the travel)
      var tool = m.head.label !== '–';
      var hg = hitBox('head', 'The head, ' + (tool ? m.head.label : 'empty') + ': actions', hb, 0, 0);
      headPieces(el('g', { transform: place }, hg), m.cooling, tool, m.head.color);
      if (tool) {
        // the tool's name on the head's large rectangle
        var hl = (SH.head || {}).label || [0, 0], ly = hl[1] * k * f;
        el('rect', { x: -11, y: ly - 7, width: 22, height: 14, rx: 7, class: 'v-head' }, hg);
        el('text', { x: 0, y: ly + 4, class: 'v-head-t', 'text-anchor': 'middle' }, hg, m.head.label);
      }
      s.indxHead = function (x, y) {
        x = Math.max(m.min[0], Math.min(m.max[0], x)); y = Math.max(m.min[1], Math.min(m.max[1], y));
        hg.setAttribute('transform', 'translate(' + X(x).toFixed(1) + ' ' + Y(y).toFixed(1) + ')');
      };
      s.indxHead(m.head.x, m.head.y);
    }
    // for what is drawn over the map (js/homeviz.js): machine to map, and the travel's rectangle
    s.indxView = { X: X, Y: Y, k: k, x0: X(m.min[0]), x1: X(m.max[0]), y0: Y(m.max[1]), y1: Y(m.min[1]) };
    return s;
  }

  // ---- where the activation button is, and a magnet on it [EL-UI-023] ----
  // The head from above with a tool on it; the activation button at its front
  // edge is marked, and a second tool is held with its pin, which is a
  // magnet, against the button: what opens the latch away from a dock.
  var artN = 0;      // the drawing can be in the interface more than once: each its own clip
  function magnet(box) {
    var SH = root.IndxShapes;
    if (!SH) return null;
    var z = 3.3, W = 360, H = 286, cx = 108, cy = 126;
    var label = 'The head from above with a tool on it. The activation button is at the front edge, left of the middle. A second tool is held with its pin, a magnet, against the button.';
    var s = svg(box, W, H, label);
    s.setAttribute('class', 'viz v-art');
    var t = SH.head.trigger, pin = SH.tool.pin;
    var g = el('g', { transform: 'translate(' + cx + ' ' + cy + ') scale(' + z + ')' }, s);
    // the head, cut off toward its back: the front is what matters here
    var cid = 'v-art-clip' + (++artN), clip = el('clipPath', { id: cid }, s);
    el('rect', { x: -40, y: -36, width: 80, height: 62 }, clip);
    headPieces(el('g', { 'clip-path': 'url(#' + cid + ')' }, g), null, true);
    // the second tool, turned so its pin points at the button and touches it
    var tx = t[0] + t[2] / 2, ty = t[1] + t[3] + pin[1] + pin[3];
    var held = el('g', { transform: 'translate(' + tx + ' ' + ty + ') rotate(180)' }, g);
    piece('tool', held, 'pc-tool');
    el('rect', { x: pin[0], y: pin[1], width: pin[2], height: pin[3], rx: 0.6, class: 'pc-mark' }, held);
    el('rect', { x: t[0], y: t[1] - 0.4, width: t[2], height: t[3] + 0.8, rx: 0.5, class: 'pc-mark' }, g);
    // names, with a line to what they name
    function name(text, x, y, toX, toY) {
      el('path', { d: 'M' + x + ' ' + y + 'L' + (cx + toX * z).toFixed(1) + ' ' + (cy + toY * z).toFixed(1), class: 'v-lead' }, s);
      el('text', { x: x + 4, y: y + 4, class: 'v-note' }, s, text);
    }
    name('a tool on the head', 206, 136, 5, 9);
    name('activation button', 206, 196, t[0] + t[2], t[1] + t[3] / 2);
    name('the pin of a tool: a magnet', 206, 236, tx + pin[2] / 2, ty - pin[1] - pin[3] / 2);
    return s;
  }

  // ---- temperature chart: series [{name, cls, values:[], targets:[]|null}]
  // over the same time axis (seconds per sample = step) ----
  function chart(box, series, step, label) {
    var W = 360, H = 150, L = 40, R = 8, T = 10, B = 22;
    var s = svg(box, W, H, label || 'Temperatures');
    var all = [];
    series.forEach(function (se) {
      se.values.forEach(function (v) { if (v != null) all.push(v); });
      (se.targets || []).forEach(function (v) { if (v) all.push(v); });
    });
    if (!all.length) { el('text', { x: W / 2, y: H / 2, class: 'v-small', 'text-anchor': 'middle' }, s, 'No temperature history yet'); return s; }
    var lo = Math.floor(Math.min.apply(null, all) / 10) * 10, hi = Math.ceil(Math.max.apply(null, all) / 10) * 10;
    if (hi - lo < 20) hi = lo + 20;
    var n = Math.max.apply(null, series.map(function (se) { return se.values.length; }));
    function X(i) { return L + (W - L - R) * (n > 1 ? i / (n - 1) : 1); }
    function Y(v) { return T + (H - T - B) * (1 - (v - lo) / (hi - lo)); }
    // grid: 3 to 5 lines at round values
    var stepC = [10, 20, 25, 50, 100].filter(function (c) { return (hi - lo) / c <= 5; })[0] || 100;
    for (var g = Math.ceil(lo / stepC) * stepC; g <= hi; g += stepC) {
      el('line', { x1: L, x2: W - R, y1: Y(g), y2: Y(g), class: 'v-grid' }, s);
      el('text', { x: L - 4, y: Y(g) + 3, class: 'v-small', 'text-anchor': 'end' }, s, g + '°');
    }
    var mins = Math.round(n * step / 60);
    el('text', { x: L, y: H - 4, class: 'v-small' }, s, '−' + mins + ' min');
    el('text', { x: W - R, y: H - 4, class: 'v-small', 'text-anchor': 'end' }, s, 'now');
    function poly(vals, cls) {
      var off = n - vals.length, pts = [];
      vals.forEach(function (v, i) { if (v != null) pts.push(X(i + off).toFixed(1) + ',' + Y(v).toFixed(1)); });
      if (pts.length > 1) el('polyline', { points: pts.join(' '), class: cls }, s);
    }
    series.forEach(function (se) {
      if (se.targets && se.targets.some(function (v) { return v > 0; })) poly(se.targets.map(function (v) { return v > 0 ? v : null; }), 'v-line v-target ' + se.cls);
      poly(se.values, 'v-line ' + se.cls);
    });
    return s;
  }

  // ---- gauge: zones [{from, to, cls, label}], value, unit ----
  function gauge(box, zones, value, max, label) {
    var W = 360, H = 54, L = 14, R = 14, y = 14, h = 16;
    var s = svg(box, W, H, label || 'Gauge');
    function X(v) { return L + (W - L - R) * Math.max(0, Math.min(1, v / max)); }
    zones.forEach(function (z) {
      el('rect', { x: X(z.from), y: y, width: Math.max(0, X(Math.min(z.to, max)) - X(z.from)), height: h, class: 'v-zone ' + z.cls }, s);
    });
    zones.forEach(function (z, i) {
      if (i > 0 && z.from < max) el('text', { x: X(z.from), y: y + h + 16, class: 'v-small', 'text-anchor': 'middle' }, s, String(z.from));
    });
    if (value != null) {
      var x = X(Math.min(value, max));
      el('path', { d: 'M' + x + ' ' + (y - 2) + 'l-5 -8h10z', class: 'v-pointer' }, s);
      el('line', { x1: x, x2: x, y1: y - 2, y2: y + h + 2, class: 'v-pointer-line' }, s);
    }
    return s;
  }

  // ---- live: a signed value from lo to hi, logarithmic on each side of a
  // center (the neutral reading); k sets the linear width around the center
  function live(box, value, o, label) {
    var W = 360, H = 54, L = 18, R = 18, y = 14, h = 16;
    var s = svg(box, W, H, label || 'Live reading');
    var c = L + (W - L - R) / 2, half = (W - L - R) / 2;
    function X(v) {
      v = Math.max(o.lo, Math.min(o.hi, v));
      var d = v - o.center, D = d < 0 ? o.center - o.lo : o.hi - o.center;
      return c + (d < 0 ? -1 : 1) * half * Math.log(1 + Math.abs(d) / o.k) / Math.log(1 + D / o.k);
    }
    el('rect', { x: L, y: y, width: W - L - R, height: h, class: 'v-zone v-track' }, s);
    o.ticks.forEach(function (t) {
      el('line', { x1: X(t), x2: X(t), y1: y + h, y2: y + h + 4, class: 'v-grid' }, s);
      el('text', { x: X(t), y: y + h + 16, class: 'v-small', 'text-anchor': 'middle' }, s, (t > 0 ? '+' : '') + t);
    });
    if (value != null) {
      var x = X(value);
      el('rect', { x: Math.min(c, x), y: y + 3, width: Math.abs(x - c), height: h - 6, class: 'v-live-bar' }, s);
      el('path', { d: 'M' + x + ' ' + (y - 2) + 'l-5 -8h10z', class: 'v-pointer' }, s);
      el('line', { x1: x, x2: x, y1: y - 2, y2: y + h + 2, class: 'v-pointer-line' }, s);
    }
    return s;
  }

  // ---- endstop strips: per axis, the trigger points around their mean, with
  // the good and OK bands (half the allowed spread each side) ----
  function strips(box, axes, good, ok, label) {
    var names = Object.keys(axes).sort();
    var W = 360, row = 34, H = 22 + row * names.length, L = 26, R = 10;
    var s = svg(box, W, H, label || 'Endstop trigger points');
    var lim = ok;
    names.forEach(function (n) {
      var p = axes[n].pts, m = p.reduce(function (a, b) { return a + b; }, 0) / p.length;
      p.forEach(function (v) { lim = Math.max(lim, Math.abs(v - m) * 1.2); });
    });
    var c = L + (W - L - R) / 2, k = (W - L - R) / 2 / lim;
    names.forEach(function (n, j) {
      var y = 10 + row * j + row / 2, p = axes[n].pts;
      var m = p.reduce(function (a, b) { return a + b; }, 0) / p.length;
      el('rect', { x: c - ok / 2 * k, y: y - 9, width: ok * k, height: 18, rx: 3, class: 'v-zone v-z-ok' }, s);
      el('rect', { x: c - good / 2 * k, y: y - 9, width: good * k, height: 18, rx: 3, class: 'v-zone v-z-good' }, s);
      el('line', { x1: c, x2: c, y1: y - 11, y2: y + 11, class: 'v-grid' }, s);
      el('text', { x: 4, y: y + 4, class: 'v-label' }, s, n.toUpperCase());
      p.forEach(function (v) {
        var d = Math.abs(v - m) * 2;
        el('circle', { cx: c + (v - m) * k, cy: y, r: 4, class: 'v-pt ' + (d <= good ? 'v-pt-good' : d <= ok ? 'v-pt-ok' : 'v-pt-bad') }, s);
      });
    });
    el('text', { x: L, y: H - 4, class: 'v-small' }, s, '−' + lim.toFixed(3) + ' mm');
    el('text', { x: W - R, y: H - 4, class: 'v-small', 'text-anchor': 'end' }, s, '+' + lim.toFixed(3) + ' mm');
    return s;
  }

  root.IndxViz = { map: map, magnet: magnet, chart: chart, gauge: gauge, live: live, strips: strips, fmt: fmt };
})(typeof self !== 'undefined' ? self : this);
