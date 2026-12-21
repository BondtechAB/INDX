/* INDX Suite interface: image math for the nozzle camera.
 * Pure functions, no DOM. Loaded as a plain script in the interface
 * (window.IndxVision) and with require() in the tests (web/test/).
 *
 * Coordinates are raw image pixels (x right, y down) of the camera frame
 * as it arrives, before the interface's display rotation, flip and crop. Only
 * the display is rotated; every measurement stays in raw pixels, and the
 * pixel-to-mm matrix maps raw pixel moves to machine moves.
 */
(function (root) {
  'use strict';

  // Luma of RGBA pixel data (ImageData.data) as a Float32Array.
  function toGray(data, w, h) {
    var g = new Float32Array(w * h);
    for (var i = 0, j = 0; i < g.length; i++, j += 4) {
      g[i] = 0.299 * data[j] + 0.587 * data[j + 1] + 0.114 * data[j + 2];
    }
    return g;
  }

  function clampRoi(roi, w, h) {
    var x0 = Math.max(0, Math.floor(roi.x)), y0 = Math.max(0, Math.floor(roi.y));
    var x1 = Math.min(w, Math.ceil(roi.x + roi.w)), y1 = Math.min(h, Math.ceil(roi.y + roi.h));
    return { x: x0, y: y0, w: Math.max(0, x1 - x0), h: Math.max(0, y1 - y0) };
  }

  // Otsu threshold over the region of interest (gray 0..255).
  function otsu(gray, w, h, roi) {
    var r = clampRoi(roi || { x: 0, y: 0, w: w, h: h }, w, h);
    var hist = new Float64Array(256), n = 0, x, y;
    for (y = r.y; y < r.y + r.h; y++) {
      for (x = r.x; x < r.x + r.w; x++) {
        var v = gray[y * w + x] | 0;
        hist[v < 0 ? 0 : v > 255 ? 255 : v]++;
        n++;
      }
    }
    if (!n) return 128;
    var sum = 0, t;
    for (t = 0; t < 256; t++) sum += t * hist[t];
    var sumB = 0, wB = 0, best = 0, thr = 128;
    for (t = 0; t < 256; t++) {
      wB += hist[t];
      if (!wB) continue;
      var wF = n - wB;
      if (!wF) break;
      sumB += t * hist[t];
      var mB = sumB / wB, mF = (sum - sumB) / wF;
      var between = wB * wF * (mB - mF) * (mB - mF);
      if (between > best) { best = between; thr = t; }
    }
    return thr + 0.5;
  }

  // Connected regions of pixels on one side of the threshold inside the ROI
  // (4-connected). Returns [{area, cx, cy, edge: [[x,y],...], touches}].
  function blobs(gray, w, h, roi, thr, dark) {
    var r = clampRoi(roi, w, h);
    var mark = new Uint8Array(r.w * r.h);
    var queue = new Int32Array(r.w * r.h);
    var out = [];
    function inside(x, y) {
      var v = gray[(y + r.y) * w + (x + r.x)];
      return dark ? v < thr : v > thr;
    }
    for (var sy = 0; sy < r.h; sy++) {
      for (var sx = 0; sx < r.w; sx++) {
        var si = sy * r.w + sx;
        if (mark[si] || !inside(sx, sy)) continue;
        var head = 0, tail = 0, area = 0, mx = 0, my = 0, touches = false, edge = [];
        queue[tail++] = si; mark[si] = 1;
        while (head < tail) {
          var i = queue[head++], x = i % r.w, y = (i / r.w) | 0;
          area++; mx += x; my += y;
          if (x === 0 || y === 0 || x === r.w - 1 || y === r.h - 1) touches = true;
          var isEdge = false;
          var nb = [[x - 1, y], [x + 1, y], [x, y - 1], [x, y + 1]];
          for (var k = 0; k < 4; k++) {
            var nx = nb[k][0], ny = nb[k][1];
            if (nx < 0 || ny < 0 || nx >= r.w || ny >= r.h) { isEdge = true; continue; }
            if (!inside(nx, ny)) { isEdge = true; continue; }
            var ni = ny * r.w + nx;
            if (!mark[ni]) { mark[ni] = 1; queue[tail++] = ni; }
          }
          if (isEdge) edge.push([x + r.x + 0.5, y + r.y + 0.5]);
        }
        out.push({ area: area, cx: mx / area + r.x + 0.5, cy: my / area + r.y + 0.5, edge: edge, touches: touches });
      }
    }
    return out;
  }

  // Algebraic (Kasa) circle fit: x^2 + y^2 + D x + E y + F = 0.
  function fitCircle(pts) {
    var n = pts.length;
    if (n < 5) return null;
    var sx = 0, sy = 0, sxx = 0, syy = 0, sxy = 0, sxz = 0, syz = 0, sz = 0, i;
    for (i = 0; i < n; i++) {
      var x = pts[i][0], y = pts[i][1], z = x * x + y * y;
      sx += x; sy += y; sxx += x * x; syy += y * y; sxy += x * y;
      sxz += x * z; syz += y * z; sz += z;
    }
    // Normal equations for [D, E, F]
    var A = [[sxx, sxy, sx], [sxy, syy, sy], [sx, sy, n]];
    var b = [-sxz, -syz, -sz];
    var s = solve3(A, b);
    if (!s) return null;
    var cx = -s[0] / 2, cy = -s[1] / 2;
    var r2 = cx * cx + cy * cy - s[2];
    if (!(r2 > 0)) return null;
    var r = Math.sqrt(r2), e = 0;
    for (i = 0; i < n; i++) {
      var d = Math.hypot(pts[i][0] - cx, pts[i][1] - cy) - r;
      e += d * d;
    }
    return { x: cx, y: cy, r: r, rms: Math.sqrt(e / n) };
  }

  function solve3(A, b) {
    var m = [A[0].concat([b[0]]), A[1].concat([b[1]]), A[2].concat([b[2]])];
    for (var c = 0; c < 3; c++) {
      var p = c;
      for (var r = c + 1; r < 3; r++) if (Math.abs(m[r][c]) > Math.abs(m[p][c])) p = r;
      if (Math.abs(m[p][c]) < 1e-12) return null;
      var tmp = m[c]; m[c] = m[p]; m[p] = tmp;
      for (r = 0; r < 3; r++) {
        if (r === c) continue;
        var f = m[r][c] / m[c][c];
        for (var k = c; k < 4; k++) m[r][k] -= f * m[c][k];
      }
    }
    return [m[0][3] / m[0][0], m[1][3] / m[1][1], m[2][3] / m[2][2]];
  }

  // Nozzle center in the ROI. opts: {dark: true (the orifice is darker
  // than the face), minArea, maxArea, threshold (null = Otsu)}.
  // Picks the region nearest the ROI center that does not touch the ROI
  // edge, then fits a circle to its edge; the fit wins when it is round
  // enough, otherwise the centroid is used.
  // Percentile of the gray values inside a region
  function percentile(gray, w, h, r, q) {
    var hist = new Uint32Array(256), n = 0;
    var step = Math.max(1, Math.floor(Math.sqrt(r.w * r.h / 250000)));   // sample big regions
    for (var y = r.y; y < r.y + r.h; y += step) {
      // the interface's gray values are floats: round them into the 0..255 bins
      for (var x = r.x; x < r.x + r.w; x += step) { hist[Math.max(0, Math.min(255, Math.round(gray[y * w + x])))]++; n++; }
    }
    var want = q * n, acc = 0;
    for (var v = 0; v < 256; v++) { acc += hist[v]; if (acc >= want) return v; }
    return 255;
  }

  // Mean gray of a ring around (cx, cy) from r0 to r1 (sampled)
  function ringMean(gray, w, h, cx, cy, r0, r1) {
    var sum = 0, n = 0, steps = 48;
    for (var k = 0; k < steps; k++) {
      var a = 2 * Math.PI * k / steps, ca = Math.cos(a), sa = Math.sin(a);
      for (var rr = r0; rr <= r1; rr += Math.max(1, (r1 - r0) / 4)) {
        var x = Math.round(cx + rr * ca), y = Math.round(cy + rr * sa);
        if (x >= 0 && y >= 0 && x < w && y < h) { sum += gray[y * w + x]; n++; }
      }
    }
    return n ? sum / n : 0;
  }

  // The bore: a dark, round spot fully enclosed by brighter metal. Tried at a
  // few thresholds between the darkest and the brightest gray, each enclosed
  // dark spot scored by roundness and by how much brighter a ring just
  // outside it is than its inside. Independent of how bright a tool's face
  // is or whether its grooves break the face ring into arcs.
  function findBore(gray, w, h, r, rMin, maxFrac) {
    var lo = percentile(gray, w, h, r, 0.05), top = percentile(gray, w, h, r, 0.998);
    if (top - lo < 40) return null;
    var mx = r.x + r.w / 2, my = r.y + r.h / 2, half = Math.max(r.w, r.h) / 2;
    var best = null;
    [0.15, 0.25, 0.4].forEach(function (f) {
      var thr = lo + f * (top - lo);
      blobs(gray, w, h, r, thr, true).forEach(function (b) {
        if (b.touches || b.area < Math.PI * rMin * rMin || b.area > r.w * r.h * (maxFrac || 0.05)) return;
        var bd = b.edge.map(function (e) { return Math.hypot(e[0] - b.cx, e[1] - b.cy); });
        var bmax = Math.max.apply(null, bd);
        var fit = fitCircle(b.edge.filter(function (e, i) { return bd[i] >= 0.7 * bmax; }));
        if (!fit || fit.r < rMin) return;
        var round = Math.abs(Math.PI * fit.r * fit.r - b.area) / b.area;   // 0 for a disc
        if (round > 0.35 || fit.rms > 0.15 * fit.r) return;
        var inside = ringMean(gray, w, h, fit.x, fit.y, 0, 0.6 * fit.r);
        var ring = ringMean(gray, w, h, fit.x, fit.y, 1.3 * fit.r, 2.0 * fit.r);
        var contrast = ring - inside;
        if (contrast < 25) return;
        var score = contrast * (1 - round) / (1 + Math.hypot(fit.x - mx, fit.y - my) / half);
        if (!best || score > best.score) best = { score: score, x: fit.x, y: fit.y, r: fit.r, contrast: contrast, thr: thr };
      });
    });
    return best;
  }

  // Refine a bore with a threshold taken from the bore itself (halfway
  // between its inside and the ring around it), so the result does not
  // depend on which area was searched or at what size
  function refineBore(gray, w, h, b) {
    var inside = ringMean(gray, w, h, b.x, b.y, 0, 0.5 * b.r);
    var ring = ringMean(gray, w, h, b.x, b.y, 1.3 * b.r, 2.0 * b.r);
    var thr = (inside + ring) / 2;
    var roi = clampRoi({ x: b.x - 2.5 * b.r, y: b.y - 2.5 * b.r, w: 5 * b.r, h: 5 * b.r }, w, h);
    var best = null;
    blobs(gray, w, h, roi, thr, true).forEach(function (bl) {
      if (bl.touches) return;
      var d = Math.hypot(bl.cx - b.x, bl.cy - b.y);
      if (d > 0.5 * b.r || bl.area < 0.3 * Math.PI * b.r * b.r) return;
      if (!best || bl.area > best.area) best = bl;
    });
    if (!best) return null;
    var bd = best.edge.map(function (e) { return Math.hypot(e[0] - best.cx, e[1] - best.cy); });
    var bmax = Math.max.apply(null, bd);
    var fit = fitCircle(best.edge.filter(function (e, i) { return bd[i] >= 0.7 * bmax; }));
    if (!fit) return null;
    return { x: fit.x, y: fit.y, r: fit.r, contrast: ring - inside, thr: thr };
  }

  // The outer edge of the nozzle face around a point inside it (the bore).
  // Each of RAYS rays, averaged over a 2 degree wedge and 5 px (the face is
  // sparkly), is scanned from the outside in for the level halfway between
  // face and background, so speckle and grooves cannot fool it. A circle fit
  // drops the worst points until the rest fit within 2 px. Run twice, the
  // second time from the first fit's center.
  // The face is turned true with the nozzle body: its center is what the
  // inductive sensor sees; the bore can sit off it or be full of filament. [EL-UI-012]
  function faceEdge(gray, w, h, cx, cy, r0, r1) {
    var RAYS = 180, fit = null, SUB = [-1, -0.5, 0, 0.5, 1];
    for (var pass = 0; pass < 2; pass++) {
      var n = Math.floor(r1 - r0) + 1, profs = [];
      for (var k = 0; k < RAYS; k++) {
        var prof = new Float32Array(n), ok = true;
        for (var s2 = 0; s2 < SUB.length && ok; s2++) {
          var a = 2 * Math.PI * k / RAYS + SUB[s2] * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
          for (var i = 0; i < n; i++) {
            var x = Math.round(cx + (r0 + i) * ca), y = Math.round(cy + (r0 + i) * sa);
            if (x < 0 || y < 0 || x >= w || y >= h) { ok = false; break; }
            prof[i] += gray[y * w + x] / SUB.length;
          }
        }
        if (!ok) { profs.push(null); continue; }
        var sm = new Float32Array(n);   // 5 px box along the ray
        for (i = 0; i < n; i++) {
          var sum = 0, c = 0;
          for (var d = -2; d <= 2; d++) if (i + d >= 0 && i + d < n) { sum += prof[i + d]; c++; }
          sm[i] = sum / c;
        }
        profs.push(sm);
      }
      // face level: inner fifth of the band; background: outer fifth
      var inner = [], outer = [], q = Math.max(3, Math.floor(n / 5));
      profs.forEach(function (pr) {
        if (!pr) return;
        for (var m = 0; m < q; m++) { inner.push(pr[m]); outer.push(pr[n - 1 - m]); }
      });
      if (!inner.length) return null;
      inner.sort(function (u, v) { return u - v; }); outer.sort(function (u, v) { return u - v; });
      var faceLv = inner[inner.length >> 1], bgLv = outer[outer.length >> 1];
      if (faceLv - bgLv < 30) return null;
      var thr = (faceLv + bgLv) / 2, pts = [];
      profs.forEach(function (pr, k2) {
        if (!pr) return;
        for (var m = n - 1; m > 0; m--) {
          if (pr[m] < thr && pr[m - 1] >= thr) {
            var rr = r0 + m - (thr - pr[m]) / (pr[m - 1] - pr[m]);
            var a2 = 2 * Math.PI * k2 / RAYS;
            pts.push([cx + rr * Math.cos(a2), cy + rr * Math.sin(a2)]);
            return;
          }
          if (pr[m] >= thr) return;   // starts above the level: no clean background on this ray
        }
      });
      if (pts.length < RAYS / 3) return null;
      fit = fitCircle(pts);
      for (var it = 0; fit && it < 8; it++) {
        var res = pts.map(function (pt) { return Math.abs(Math.hypot(pt[0] - fit.x, pt[1] - fit.y) - fit.r); });
        var sorted = res.slice().sort(function (u, v) { return u - v; });
        var cut = Math.max(2, 2.5 * sorted[Math.floor(0.5 * sorted.length)]);
        var keep = pts.filter(function (pt, m) { return res[m] <= cut; });
        if (keep.length === pts.length || keep.length < RAYS / 3) break;
        pts = keep;
        fit = fitCircle(pts);
      }
      if (!fit) return null;
      fit.n = pts.length; fit.level = thr;
      cx = fit.x; cy = fit.y;
    }
    return fit;
  }

  // Where the nozzle face is, roughly: the face is the biggest bright disc
  // on a dark surround. On the image reduced 8x (block means), every center
  // and a few radii are scored by the mean inside a square of side 1.6 R
  // minus the mean of the ring out to 3 R (integral image, so it is fast).
  function brightDisc(gray, w, h, roi) {
    var S = 8, W = Math.floor(w / S), H = Math.floor(h / S);
    var I = new Float64Array((W + 1) * (H + 1));
    for (var y = 0; y < H; y++) {
      var row = 0;
      for (var x = 0; x < W; x++) {
        var sum = 0;
        for (var yy = 0; yy < S; yy += 2) for (var xx = 0; xx < S; xx += 2) sum += gray[(y * S + yy) * w + x * S + xx];
        row += sum / (S * S / 4);
        I[(y + 1) * (W + 1) + x + 1] = I[y * (W + 1) + x + 1] + row;
      }
    }
    function box(x0, y0, x1, y1) {   // mean over [x0, x1) x [y0, y1), clamped
      x0 = Math.max(0, x0); y0 = Math.max(0, y0); x1 = Math.min(W, x1); y1 = Math.min(H, y1);
      if (x1 <= x0 || y1 <= y0) return { s: 0, n: 0 };
      return { s: I[y1 * (W + 1) + x1] - I[y0 * (W + 1) + x1] - I[y1 * (W + 1) + x0] + I[y0 * (W + 1) + x0], n: (x1 - x0) * (y1 - y0) };
    }
    var rx0 = Math.floor(roi.x / S), ry0 = Math.floor(roi.y / S), rx1 = Math.ceil((roi.x + roi.w) / S), ry1 = Math.ceil((roi.y + roi.h) / S);
    var best = null;
    [4, 6, 9, 13, 19, 27, 38].forEach(function (R) {
      var a = Math.round(0.8 * R), b = 3 * R, st = Math.max(1, Math.floor(R / 4));
      for (var y = ry0 + a; y < ry1 - a; y += st) {
        for (var x = rx0 + a; x < rx1 - a; x += st) {
          var i = box(x - a, y - a, x + a, y + a), o = box(x - b, y - b, x + b, y + b);
          if (o.n <= i.n) continue;
          var sc = (i.s / i.n - (o.s - i.s) / (o.n - i.n)) * Math.sqrt(R);
          if (!best || sc > best.score) best = { score: sc, x: (x + 0.5) * S, y: (y + 0.5) * S, r: R * S };
        }
      }
    });
    return best;
  }

  // Face first: locate the face, fit its rim, then the bore inside it for the
  // nozzle check. Null when there is no clean face (the caller falls back to
  // the bore).
  function findFaceFirst(gray, w, h, r) {
    var seed = brightDisc(gray, w, h, r);
    if (!seed) return null;
    var f = faceEdge(gray, w, h, seed.x, seed.y, 0.5 * seed.r, 1.7 * seed.r);
    // a second go with the band around the radius found
    if (f) f = faceEdge(gray, w, h, f.x, f.y, 0.55 * f.r, 1.45 * f.r) || f;
    if (!f || f.n < 90 || f.rms > Math.max(3, 0.035 * f.r) || f.r < 0.01 * Math.min(w, h)) return null;
    if (f.x < r.x || f.y < r.y || f.x > r.x + r.w || f.y > r.y + r.h) return null;
    var out = { ok: true, x: f.x, y: f.y, r: f.r / 2.75, face: { x: f.x, y: f.y, r: f.r }, threshold: f.level };
    var bore = findBore(gray, w, h, clampRoi({ x: f.x - 0.75 * f.r, y: f.y - 0.75 * f.r, w: 1.5 * f.r, h: 1.5 * f.r }, w, h), 0.15 * f.r, 0.35);
    if (bore && Math.hypot(bore.x - f.x, bore.y - f.y) < 0.3 * f.r) {
      out.bore = { x: bore.x, y: bore.y, r: bore.r };
      out.ecc = { x: bore.x - f.x, y: bore.y - f.y };
      out.r = bore.r;
    }
    out.method = 'face rim (' + f.n + ' rays, ' + f.rms.toFixed(1) + ' px rms' + (out.ecc ? '; bore ' + Math.hypot(out.ecc.x, out.ecc.y).toFixed(1) + ' px off the center' : '') + ')';
    return out;
  }

  // The result for a nozzle located by its bore b: the face center when its
  // edge fits cleanly (most rays, round), else the bore. The bore and how far
  // it sits off the face come along for a nozzle check.
  function faceResult(gray, w, h, b, extra) {
    var f = cleanFace(gray, w, h, b);
    var out = { ok: true, bore: { x: b.x, y: b.y, r: b.r }, threshold: b.thr };
    for (var k in extra || {}) out[k] = extra[k];
    if (f) {
      out.x = f.x; out.y = f.y; out.r = b.r; out.face = { x: f.x, y: f.y, r: f.r };
      out.ecc = { x: b.x - f.x, y: b.y - f.y };
      out.method = 'face edge (' + f.n + ' rays, ' + f.rms.toFixed(1) + ' px rms; bore ' + Math.hypot(out.ecc.x, out.ecc.y).toFixed(1) + ' px off it)';
    } else {
      out.x = b.x; out.y = b.y; out.r = b.r;
      out.method = 'bore (the face edge was not clean' + (b.contrast != null ? '; contrast ' + b.contrast.toFixed(0) : '') + ')';
    }
    return out;
  }
  function cleanFace(gray, w, h, b) {
    var f = faceEdge(gray, w, h, b.x, b.y, 1.6 * b.r, 4.2 * b.r);
    // a nozzle face is 2.3 to 3.6 bore radii and fits within 2.5 px
    if (!f || f.n < 90 || f.rms > 2.5 || f.r < 2.0 * b.r || f.r > 4.0 * b.r || Math.hypot(f.x - b.x, f.y - b.y) > 0.3 * f.r) return null;
    return f;
  }

  // The nozzle as a camera looking up at it sees it: a bright, specular,
  // round face with the bore (darker) in its middle, on a dark background.
  // 1. the face: the biggest bright round blob near the search center,
  //    circle-fitted on its outer edge only;
  // 2. the bore inside it (a dark blob near the face center), whose center
  //    is the true orifice; when there is no clear bore the face center is used.
  // r is reported as the bore radius (face radius / 2.75 without a bore).
  function findNozzle(gray, w, h, roi, opts) {
    opts = opts || {};
    var r = clampRoi(roi || { x: 0, y: 0, w: w, h: h }, w, h);
    if (r.w < 8 || r.h < 8) return { ok: false, reason: 'The search area is too small.' };
    var rMin = 0.006 * Math.min(w, h), minFace = Math.PI * Math.pow(2.75 * rMin, 2);
    // The face rim first (see faceEdge); the bore is only a check [EL-UI-012]
    if (!opts.boreOnly && !opts.faceOnly && !opts._final) {
      var ff = findFaceFirst(gray, w, h, r);
      if (ff) return ff;
    }
    // The bore first: the clearest feature on every tool. Big images are
    // searched at half size first, then refined at full size around the hit.
    if (!opts.faceOnly) {
      var bore = null;
      if (r.w * r.h > 2500000) {
        var w2 = w >> 1, h2 = h >> 1, small = new Float32Array(w2 * h2);
        for (var yy = 0; yy < h2; yy++) {
          for (var xx = 0; xx < w2; xx++) {
            var i0 = (2 * yy) * w + 2 * xx;
            small[yy * w2 + xx] = (gray[i0] + gray[i0 + 1] + gray[i0 + w] + gray[i0 + w + 1]) / 4;
          }
        }
        var rs = clampRoi({ x: r.x / 2, y: r.y / 2, w: r.w / 2, h: r.h / 2 }, w2, h2);
        var b0 = findBore(small, w2, h2, rs, rMin / 2);
        if (b0) bore = { x: 2 * b0.x + 0.5, y: 2 * b0.y + 0.5, r: 2 * b0.r, contrast: b0.contrast, thr: b0.thr };
        else bore = findBore(gray, w, h, r, rMin);   // half size missed it: full size
      } else {
        bore = findBore(gray, w, h, r, rMin);
      }
      // refine until it settles (within 0.3 px, at most 4 rounds)
      for (var it = 0; bore && it < 4; it++) {
        var nb = refineBore(gray, w, h, bore);
        if (!nb) break;
        var moved = Math.hypot(nb.x - bore.x, nb.y - bore.y);
        bore = nb;
        if (moved < 0.3) break;
      }
      if (bore) return opts.boreOnly ? { ok: true, x: bore.x, y: bore.y, r: bore.r, method: 'bore (contrast ' + bore.contrast.toFixed(0) + ')', threshold: bore.thr }
        : faceResult(gray, w, h, bore);
    }
    var med = percentile(gray, w, h, r, 0.5), top = percentile(gray, w, h, r, 0.998);
    if (top - med < 25) return findDark(gray, w, h, roi, opts);
    var thrB = med + 0.5 * (top - med);
    var mx = r.x + r.w / 2, my = r.y + r.h / 2, half = Math.max(r.w, r.h) / 2;
    var faces = blobs(gray, w, h, r, thrB, false).filter(function (b) { return b.area >= minFace && !b.touches; });
    if (!faces.length) return findDark(gray, w, h, roi, opts);
    faces.sort(function (a, b) {
      return b.area / (1 + 2 * Math.hypot(b.cx - mx, b.cy - my) / half) - a.area / (1 + 2 * Math.hypot(a.cx - mx, a.cy - my) / half);
    });
    var face = faces[0];
    // Second pass over a fixed area around the face, so the thresholds (and
    // the answer) do not depend on where the search started
    if (!opts._final) {
      var R0 = Math.sqrt(face.area / Math.PI);
      var o2 = {}; for (var k in opts) o2[k] = opts[k]; o2._final = true;
      var again = findNozzle(gray, w, h, { x: face.cx - 2.5 * R0, y: face.cy - 2.5 * R0, w: 5 * R0, h: 5 * R0 }, o2);
      if (again.ok) { again.candidates = faces.length; return again; }
    }
    // outer edge only: the grooves and the bore make inner edges too
    var d = face.edge.map(function (e) { return Math.hypot(e[0] - face.cx, e[1] - face.cy); });
    var dmax = Math.max.apply(null, d);
    var outer = face.edge.filter(function (e, i) { return d[i] >= 0.75 * dmax; });
    var fit = fitCircle(outer);
    var fx = fit ? fit.x : face.cx, fy = fit ? fit.y : face.cy, fr = fit ? fit.r : Math.sqrt(face.area / Math.PI);
    // the bore, inside the face: only clearly dark pixels (the grooves are
    // darker than the face too, but not as dark as the bore)
    var sub = clampRoi({ x: fx - 0.62 * fr, y: fy - 0.62 * fr, w: 1.24 * fr, h: 1.24 * fr }, w, h);
    var lo = percentile(gray, w, h, sub, 0.03), mid = percentile(gray, w, h, sub, 0.6);
    var thrD = lo + 0.35 * (mid - lo);
    var bores = mid - lo < 40 ? [] : blobs(gray, w, h, sub, thrD, true).filter(function (b) {
      return b.area >= Math.PI * Math.pow(0.08 * fr, 2) && b.area <= Math.PI * Math.pow(0.6 * fr, 2) && Math.hypot(b.cx - fx, b.cy - fy) < 0.35 * fr;
    });
    bores.sort(function (a, b) { return Math.hypot(a.cx - fx, a.cy - fy) - Math.hypot(b.cx - fx, b.cy - fy); });
    if (bores.length) {
      var b = bores[0];
      var bd = b.edge.map(function (e) { return Math.hypot(e[0] - b.cx, e[1] - b.cy); });
      var bmax = Math.max.apply(null, bd);
      var bf = fitCircle(b.edge.filter(function (e, i) { return bd[i] >= 0.7 * bmax; }));
      var round = bf && bf.rms < Math.max(0.8, 0.15 * bf.r);
      var bb = { x: round ? bf.x : b.cx, y: round ? bf.y : b.cy, r: round ? bf.r : Math.sqrt(b.area / Math.PI), thr: thrD };
      return faceResult(gray, w, h, bb, { candidates: faces.length });
    }
    return { ok: true, x: fx, y: fy, r: fr / 2.75, face: { x: fx, y: fy, r: fr }, method: 'face circle fit', threshold: thrB, candidates: faces.length };
  }

  // The bore-only search: a dark round spot on its own (no clear face)
  function findDark(gray, w, h, roi, opts) {
    opts = opts || {};
    var r = clampRoi(roi || { x: 0, y: 0, w: w, h: h }, w, h);
    if (r.w < 8 || r.h < 8) return { ok: false, reason: 'The search area is too small.' };
    var dark = opts.dark !== false;
    var thr = opts.threshold != null ? opts.threshold : otsu(gray, w, h, r);
    // A nozzle bore is never a speck: at least about 0.6 % of the image
    // height in radius (13 px at 2160, 3 px at 480)
    var rMin = 0.006 * Math.min(w, h);
    var minA = opts.minArea || Math.max(12, Math.PI * rMin * rMin);
    var maxA = opts.maxArea || (r.w * r.h * 0.5);
    var list = blobs(gray, w, h, r, thr, dark).filter(function (b) {
      return b.area >= minA && b.area <= maxA && !b.touches;
    });
    if (!list.length) return { ok: false, reason: 'No ' + (dark ? 'dark' : 'bright') + ' round spot found. Check focus, light and the search area.', threshold: thr };
    // Big and central wins: area, discounted by distance from the search center
    var mx = r.x + r.w / 2, my = r.y + r.h / 2, half = Math.max(r.w, r.h) / 2;
    function score(b) { return b.area / (1 + 2 * Math.hypot(b.cx - mx, b.cy - my) / half); }
    list.sort(function (a, b) { return score(b) - score(a); });
    var best = list[0];
    var fit = fitCircle(best.edge);
    var round = fit && fit.rms < Math.max(0.6, 0.12 * fit.r) &&
      Math.abs(Math.PI * fit.r * fit.r - best.area) < 0.5 * best.area;
    return {
      ok: true,
      x: round ? fit.x : best.cx,
      y: round ? fit.y : best.cy,
      r: fit ? fit.r : Math.sqrt(best.area / Math.PI),
      area: best.area,
      rms: fit ? fit.rms : null,
      method: round ? 'circle fit' : 'centroid',
      threshold: thr,
      candidates: list.length
    };
  }

  // Focus measure: variance of the Laplacian inside the ROI.
  function sharpness(gray, w, h, roi) {
    var r = clampRoi(roi || { x: 0, y: 0, w: w, h: h }, w, h);
    var n = 0, s = 0, s2 = 0;
    for (var y = Math.max(1, r.y); y < Math.min(h - 1, r.y + r.h); y++) {
      for (var x = Math.max(1, r.x); x < Math.min(w - 1, r.x + r.w); x++) {
        var i = y * w + x;
        var l = 4 * gray[i] - gray[i - 1] - gray[i + 1] - gray[i - w] - gray[i + w];
        s += l; s2 += l * l; n++;
      }
    }
    if (!n) return 0;
    var m = s / n;
    return s2 / n - m * m;
  }

  // Best focus: parabola through log(sharpness) around the highest sample.
  function focusPeak(zs, vals) {
    if (!zs.length) return null;
    var i = 0;
    for (var k = 1; k < vals.length; k++) if (vals[k] > vals[i]) i = k;
    var a = Math.max(0, i - 3), b = Math.min(zs.length, i + 4);
    var xs = [], ys = [];
    for (k = a; k < b; k++) { if (vals[k] > 0) { xs.push(zs[k]); ys.push(Math.log(vals[k])); } }
    if (xs.length >= 3) {
      var c = polyfit2(xs, ys);
      if (c && c[2] < 0) {
        var z = -c[1] / (2 * c[2]);
        if (z >= xs[0] - 1e-9 && z <= xs[xs.length - 1] + 1e-9) return { z: z, fitted: true, index: i };
      }
    }
    return { z: zs[i], fitted: false, index: i };
  }

  // Least squares y = c0 + c1 x + c2 x^2 (x centered for stability).
  function polyfit2(xs, ys) {
    var n = xs.length, mx = 0, i;
    for (i = 0; i < n; i++) mx += xs[i];
    mx /= n;
    var S = [0, 0, 0, 0, 0], T = [0, 0, 0];
    for (i = 0; i < n; i++) {
      var x = xs[i] - mx, y = ys[i], p = 1;
      for (var k = 0; k < 5; k++) { S[k] += p; if (k < 3) T[k] += p * y; p *= x; }
    }
    var s = solve3([[S[0], S[1], S[2]], [S[1], S[2], S[3]], [S[2], S[3], S[4]]], T);
    if (!s) return null;
    // back to uncentered coefficients
    return [s[0] - s[1] * mx + s[2] * mx * mx, s[1] - 2 * s[2] * mx, s[2]];
  }

  // 2x2 matrices as [[a, b], [c, d]].
  function inv2(m) {
    var det = m[0][0] * m[1][1] - m[0][1] * m[1][0];
    if (Math.abs(det) < 1e-12) return null;
    return [[m[1][1] / det, -m[0][1] / det], [-m[1][0] / det, m[0][0] / det]];
  }

  function mul2v(m, v) {
    return [m[0][0] * v[0] + m[0][1] * v[1], m[1][0] * v[0] + m[1][1] * v[1]];
  }

  // Pixel-to-mm matrix from the nozzle center seen at +step and -step mm in
  // X and in Y (machine). J maps mm to px (columns: px per mm along X, Y);
  // M = inverse(J) maps a pixel difference to the machine move that causes it.
  function calibMatrix(xPlus, xMinus, yPlus, yMinus, stepMm) {
    var d = 2 * stepMm;
    var jx = [(xPlus.x - xMinus.x) / d, (xPlus.y - xMinus.y) / d];
    var jy = [(yPlus.x - yMinus.x) / d, (yPlus.y - yMinus.y) / d];
    var J = [[jx[0], jy[0]], [jx[1], jy[1]]];
    var M = inv2(J);
    if (!M) return null;
    var sx = Math.hypot(jx[0], jx[1]), sy = Math.hypot(jy[0], jy[1]);
    var rot = Math.atan2(jx[1], jx[0]) * 180 / Math.PI;
    var ortho = Math.atan2(jy[1], jy[0]) * 180 / Math.PI - rot;
    while (ortho > 180) ortho -= 360;
    while (ortho < -180) ortho += 360;
    return {
      J: J, M: M,
      pxPerMm: (sx + sy) / 2,
      mmPerPx: 2 / (sx + sy),
      rotationDeg: rot,
      axesDeg: ortho,               // +-90 for square axes; sign says mirrored or not
      aspect: sx / sy
    };
  }

  // Machine mm the nozzle sits from the target, from a pixel offset.
  function pxToMm(M, dx, dy) {
    return mul2v(M, [dx, dy]);
  }

  // Display transform: raw pixel -> view pixel for rotation (0, 90, 180,
  // 270, clockwise) and flips (applied after rotation), and back.
  function rawToView(x, y, w, h, rot, flipH, flipV) {
    var vx, vy, vw, vh;
    rot = ((rot % 360) + 360) % 360;
    if (rot === 90) { vx = h - y; vy = x; vw = h; vh = w; }
    else if (rot === 180) { vx = w - x; vy = h - y; vw = w; vh = h; }
    else if (rot === 270) { vx = y; vy = w - x; vw = h; vh = w; }
    else { vx = x; vy = y; vw = w; vh = h; }
    if (flipH) vx = vw - vx;
    if (flipV) vy = vh - vy;
    return { x: vx, y: vy, w: vw, h: vh };
  }

  function viewToRaw(vx, vy, w, h, rot, flipH, flipV) {
    rot = ((rot % 360) + 360) % 360;
    var vw = (rot === 90 || rot === 270) ? h : w, vh = (rot === 90 || rot === 270) ? w : h;
    if (flipH) vx = vw - vx;
    if (flipV) vy = vh - vy;
    if (rot === 90) return { x: vy, y: h - vx };
    if (rot === 180) return { x: w - vx, y: h - vy };
    if (rot === 270) return { x: w - vy, y: vx };
    return { x: vx, y: vy };
  }

  // WCAG 2.x contrast ratio of two #rrggbb colors (for the tests and the
  // accessibility notes).
  function contrast(a, b) {
    function lum(hex) {
      var c = [1, 3, 5].map(function (i) { return parseInt(hex.substr(i, 2), 16) / 255; })
        .map(function (v) { return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
      return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
    }
    var la = lum(a), lb = lum(b);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
  }

  // Drift over a calibration run: the reference reading at time at, linear
  // between the two reference readings around it (the nearest one outside
  // them). refs: [{x, y, at}], sorted or not.
  function refAt(refs, at) {
    var r = refs.slice().sort(function (p, q) { return p.at - q.at; });
    if (r.length === 1 || at <= r[0].at) return { x: r[0].x, y: r[0].y };
    for (var i = 1; i < r.length; i++) {
      if (at <= r[i].at) {
        var span = r[i].at - r[i - 1].at, f = span > 0 ? (at - r[i - 1].at) / span : 0.5;
        return { x: r[i - 1].x + (r[i].x - r[i - 1].x) * f, y: r[i - 1].y + (r[i].y - r[i - 1].y) * f };
      }
    }
    return { x: r[r.length - 1].x, y: r[r.length - 1].y };
  }
  // Each reading minus the reference interpolated to its own moment:
  // [{x, y}] in the order of meas ([{x, y, at}])
  function driftOffsets(refs, meas) {
    return meas.map(function (m) { var r = refAt(refs, m.at); return { x: m.x - r.x, y: m.y - r.y }; });
  }

  // The results of several frames of one view that show the same spot: those
  // within 2 % of the image's height of the middle one. In a plain, noisy
  // image the search finds a dark patch somewhere else in every frame: fewer
  // than two agree, and it is no nozzle [EL-UI-051]
  function agree(rs, h) {
    if (rs.length < 2) return [];
    var tol = Math.max(3, 0.02 * h);
    function near(a) { return rs.filter(function (b) { return Math.hypot(a.x - b.x, a.y - b.y) <= tol; }); }
    var best = rs.map(near).sort(function (a, b) { return b.length - a.length; })[0];
    return best.length >= 2 ? best : [];
  }

  // The same image, every pixel: a camera that runs never gives it twice (the
  // noise of its sensor), a stream that stands still does [EL-UI-054]
  function sameImage(a, b) {
    if (!a || !b || a.length !== b.length) return false;
    for (var i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
    return true;
  }

  var api = {
    agree: agree, sameImage: sameImage, refAt: refAt, driftOffsets: driftOffsets,
    toGray: toGray, otsu: otsu, blobs: blobs, fitCircle: fitCircle,
    findNozzle: findNozzle, faceEdge: faceEdge, sharpness: sharpness, focusPeak: focusPeak,
    polyfit2: polyfit2, inv2: inv2, mul2v: mul2v, calibMatrix: calibMatrix,
    pxToMm: pxToMm, rawToView: rawToView, viewToRaw: viewToRaw, contrast: contrast
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.IndxVision = api;
})(typeof self !== 'undefined' ? self : this);
