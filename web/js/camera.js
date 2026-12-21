/* INDX Suite interface: nozzle camera module.
 * View: camera pick, rotation, flip, crop (drag and pinch, buttons, keys),
 * a two-tone crosshair moved by touch, mouse, arrow keys or buttons.
 * Calibration: focus sweep (INDX_CAM_FOCUS_STEP), nozzle center by
 * threshold and centroid / circle fit, pixel-to-mm matrix from +/-0.5 mm
 * moves (INDX_CAM_NUDGE). Per tool: measure, then Save or adjust by hand.
 * Settings live in Moonraker's database, namespace indx, key camera.
 * All measurements are in raw image pixels; rotation, flip and crop only
 * change the display.
 */
(function () {
  'use strict';
  var INDX = window.INDX, V = window.IndxVision, mr = INDX.mr;
  var $ = function (id) { return document.getElementById(id); };

  var TAINT = 'The interface cannot read the camera pixels: the image comes from another address without CORS. ' +
    'Serve the camera through the same nginx as this interface (the usual /webcam/ path), or allow CORS on the camera server. ' +
    'The view and the hand crosshair still work.';

  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var cam = {
    id: '', stream: '', snapshot: '', service: '',
    rotation: 0, flipH: false, flipV: false,
    crop: { zoom: 1, u: 0.5, v: 0.5 },
    matrix: null, cal: null,
    polarity: 'dark', roi: 0.35
  };
  var src = { img: null, bmp: null, w: 0, h: 0 };   // what is drawn
  var live = !reduce;
  var found = null;                                 // last nozzle result
  var roiUntil = 0;         // the search box shows only while (and just after) searching
  var mark = null;          // the nozzle marker (image px) a tool offset is read from
  var mkTool = -1;          // the tool the marker belongs to
  var mkStep = 5;           // camera pixels per marker press
  var busy = false, cancel = false;
  // The detection ring (dashed circle and dot) shows only while an
  // automatic run works, or for a moment after a deliberate find (Find the
  // nozzle, Read the offset); a head move clears it. Manual jogging never
  // draws it: the user lines the nozzle up with the crosshair by eye.
  var autoRun = false, ringUntil = 0, RING_MS = 8000, ringTimer = null;
  function ringShow() {
    ringUntil = Date.now() + RING_MS;
    clearTimeout(ringTimer);
    ringTimer = setTimeout(draw, RING_MS + 50);
  }
  function ringOn() { return autoRun || Date.now() < ringUntil; }
  var dlg = null;           // the camera view inside a printer dialog (built on first use)
  var visible = false;
  var canvas = $('cam-canvas'), ctx = canvas.getContext('2d');

  // ---------- settings in Moonraker's database ----------
  var saveTimer = null;
  function save() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(function () {
      if (mr.connected) mr.dbSet('camera', cam).catch(function (e) { status('Camera settings not saved: ' + e.message); });
    }, 400);
  }

  function status(t) { $('cam-status').textContent = t; if (dlg) dlg.status.textContent = t; }
  function calText(t) { $('cal-text').textContent = t; if (!$('auto-banner').hidden) autoText(t); }

  // ---------- camera list ----------
  var cams = [];
  // A webcam the camera step can use shows an image the nozzle can be found
  // in. An iframe webcam is a web page, and the installer's INDX card is the
  // page's own card (service iframe, web/card.html): neither is a camera
  // [EL-UI-045]. The card is told by what the installer writes, not by name.
  var NO_CAMERA = 'No camera was found in Moonraker. Add the nozzle camera as a webcam in Mainsail or Fluidd (Settings, Webcams) with its MJPEG stream address, or type the stream address below.';
  function camUsable(c) {
    if (!c) return false;
    if (/^iframe$/i.test(c.service || '')) return false;
    return !/\/server\/indx\/web\/card\.html/.test(c.stream_url || '');
  }
  function loadCameras() {
    return mr.webcams().then(function (all) {
      var list = all.filter(camUsable);
      cams = list;
      // a camera chosen before this fix may be the card: forget it
      if (cam.stream && /\/server\/indx\/web\/card\.html/.test(cam.stream)) { cam.id = ''; cam.stream = ''; cam.snapshot = ''; cam.service = ''; }
      var sel = $('cam-select');
      sel.textContent = '';
      list.forEach(function (c, i) {
        var o = document.createElement('option');
        o.value = String(i);
        o.textContent = c.name + (c.service ? ' (' + c.service + ')' : '');
        sel.appendChild(o);
      });
      var o2 = document.createElement('option');
      o2.value = 'custom';
      o2.textContent = 'Other address (type it below)';
      sel.appendChild(o2);
      var idx = list.findIndex(function (c) { return (c.uid || c.name) === cam.id; });
      if (idx < 0 && !cam.stream && list.length) idx = list.findIndex(function (c) { return /nozzle|tip|indx/i.test(c.name); });
      if (idx < 0 && !cam.stream && list.length) idx = 0;
      if (idx >= 0) { sel.value = String(idx); pickCamera(idx, !cam.id); }
      else { sel.value = 'custom'; $('cam-url').value = cam.stream; if (!cam.stream) status(NO_CAMERA); }
      dlgCamList();
    }, function () { status('Moonraker has no camera list here. Type the stream address.'); });
  }

  function pickCamera(i, takeTransform) {
    var c = cams[i];
    if (!c) return;
    cam.id = c.uid || c.name;
    cam.service = c.service || '';
    cam.stream = mr.absUrl(c.stream_url);
    cam.snapshot = mr.absUrl(c.snapshot_url);
    if (takeTransform) {
      cam.rotation = +c.rotation || 0;
      cam.flipH = !!c.flip_horizontal;
      cam.flipV = !!c.flip_vertical;
    }
    $('cam-url').value = cam.stream;
    syncControls();
    startSource();
    save();
    dlgCamList();
  }

  $('cam-select').addEventListener('change', function () {
    if (this.value === 'custom') { $('cam-url').focus(); return; }
    pickCamera(+this.value, true);
  });
  $('cam-url').addEventListener('change', function () {
    var u = this.value.trim();
    cam.id = '';
    cam.service = /action=stream/.test(u) ? 'mjpegstreamer' : '';
    cam.stream = u;
    // Only set a snapshot URL when action=stream is present and was replaced;
    // otherwise leave it empty so startSource does not poll the stream URL as a snapshot
    cam.snapshot = /action=stream/.test(u) ? u.replace('action=stream', 'action=snapshot') : '';
    $('cam-select').value = 'custom';
    startSource();
    save();
  });

  // ---------- image source ----------
  var pollTimer = null, pollGen = 0;
  // Snapshots back to back: the next one is asked for when the last has
  // arrived, never more often than SNAP_MIN_MS from start to start, so a
  // quick camera shows several images a second and a slow one is never
  // asked twice at once. One failed, or nothing to show (the tab hidden, a
  // measurement running, the camera off): a second's wait. After SNAP_RATE_N
  // images that took longer than SNAP_SLOW_MS on average, the status line
  // says how long one takes. [EL-UI-038]
  var SNAP_MIN_MS = 250, SNAP_IDLE_MS = 1000, SNAP_SLOW_MS = 1500, SNAP_RATE_N = 3;
  function stopPoll() { pollGen++; clearTimeout(pollTimer); pollTimer = null; }
  function pollSnapshots(why) {
    stopPoll();
    var gen = pollGen, n = 0, sum = 0, told = false;
    (function next() {
      if (gen !== pollGen) return;
      var t0 = Date.now();
      var show = visible && !busy && !(camDevice() && !camIsOn());
      (show ? refreshSnapshot() : Promise.resolve(null)).then(function (ok) {
        if (gen !== pollGen) return;
        var took = Date.now() - t0;
        if (ok === true) {
          n++; sum += took;
          if (!told && n >= SNAP_RATE_N) {
            told = true;
            if (sum / n > SNAP_SLOW_MS) {
              status(why + ' One image takes about ' + (sum / n / 1000).toFixed(1) +
                ' s to arrive from the camera: try a lower camera resolution, and close other views of this camera.');
            }
          }
        }
        pollTimer = setTimeout(next, ok === true ? Math.max(SNAP_MIN_MS - took, 0) : SNAP_IDLE_MS);
      });
    })();
  }
  var WHY_NOT_MJPEG = 'Live view from snapshots: this camera is not set up as an MJPEG stream. ' +
    'For a smooth view, set its service to MJPEG-Streamer in the Mainsail or Fluidd camera settings, with a stream address that has action=stream.';
  var WHY_NO_STREAM = 'Live view from snapshots: the stream did not load.';
  function isMjpeg() { return /mjpeg/i.test(cam.service) || /action=stream/.test(cam.stream); }

  // The stream image is drawn onto the canvas, and it is kept in the interface
  // while it streams (1 px, nearly transparent): Firefox only decodes the
  // parts of a multipart MJPEG stream into an image that is in the document,
  // so a detached one draws its first frame forever. Dropped from the interface
  // and its connection closed whenever it stops being the source. [EL-UI-016]
  function dropImg() {
    if (!src.img) return;
    var im = src.img;
    src.img = null;
    im.src = '';
    if (im.parentNode) im.parentNode.removeChild(im);
  }

  function startSource() {
    stopPoll();
    dropImg();
    if (!cam.stream && !cam.snapshot) { status('Pick a camera.'); return; }
    if (live && isMjpeg() && cam.stream) {
      var img = new Image();
      img.crossOrigin = sameOrigin(cam.stream) ? null : 'anonymous';
      img.onload = function () { src.w = img.naturalWidth; src.h = img.naturalHeight; layout(); };
      img.onerror = function () {
        if (src.img !== img) return;
        if (!atCam() && camDevice()) { status('Camera off. It turns on when a tool goes to the camera (or Turn the camera on).'); return; }
        // the stream dropped (camera restart, too many viewers): show snapshots instead
        dropImg();
        status(WHY_NO_STREAM);
        pollSnapshots(WHY_NO_STREAM);
      };
      img.alt = '';
      img.setAttribute('aria-hidden', 'true');
      // not display:none and not opacity 0: Firefox stops decoding those too
      img.style.cssText = 'position:absolute;left:0;top:0;width:1px;height:1px;opacity:0.01;pointer-events:none';
      img.src = cam.stream;
      src.img = img;
      $('viewer').appendChild(img);
      src.bmp = null;
      status('Live view. Pause it for a still image.');
    } else if (live) {
      // Not an MJPEG stream (WebRTC, HLS, or a bare stream address): use snapshots
      if (!cam.snapshot) {
        status('The camera address does not look like an MJPEG stream URL (action=stream is missing). ' +
          'Give a snapshot URL that returns a JPEG frame, or use the full MJPEG stream address.');
        return;
      }
      status(WHY_NOT_MJPEG);
      pollSnapshots(WHY_NOT_MJPEG);
    } else {
      refreshSnapshot();
      status('Paused: a still image. Take a snapshot for a new one.');
    }
  }

  function sameOrigin(u) {
    try { return new URL(u, location.href).origin === location.origin; } catch (e) { return true; }
  }

  // resolves true when a new image is shown, false when it failed (said in the status line)
  function refreshSnapshot() {
    return grabBitmap().then(function (b) {
      dropImg();
      src.bmp = b; src.w = b.width; src.h = b.height; layout();
      return true;
    }, function (e) {
      // a switched camera that is off answers 502: say so instead
      if (camDevice() && !camIsOn()) status('Camera off. It turns on when a tool goes to the camera (or Turn the camera on, under Camera and View).');
      else status(e.message);
      return false;
    });
  }

  // A fresh frame as an ImageBitmap (pixels readable unless tainted)
  function grabBitmap() {
    var u = cam.snapshot || cam.stream;
    if (!u) return Promise.reject(new Error('No camera address.'));
    if (!cam.snapshot && isMjpeg() && src.img) {
      // no snapshot address: copy the current stream frame
      return createImageBitmap(src.img);
    }
    var url = u + (u.indexOf('?') < 0 ? '?' : '&') + '_=' + Date.now();
    return fetch(url, { cache: 'no-store', mode: sameOrigin(url) ? 'same-origin' : 'cors' })
      .then(function (r) {
        if (!r.ok) throw new Error('The camera snapshot failed: HTTP ' + r.status + ' from ' + u);
        return r.blob();
      }, function (e) {
        if (sameOrigin(url)) throw new Error('The camera snapshot failed: ' + (e && e.message ? e.message : 'network error'));
        throw new Error(TAINT);
      })
      .then(function (b) { return createImageBitmap(b); });
  }

  // Gray pixels of a fresh frame. Waits, drops one frame, then reads one,
  // so the image is from after the last move.
  function grabGray(waitMs) {
    return sleep(waitMs == null ? 600 : waitMs).then(grabBitmap).then(grabPixels);
  }
  function grabPixels() {
    return grabBitmap()
      .then(function (b) {
        var off = document.createElement('canvas');
        off.width = b.width; off.height = b.height;
        var c = off.getContext('2d');
        c.drawImage(b, 0, 0);
        var data;
        try { data = c.getImageData(0, 0, b.width, b.height).data; }
        catch (e) { throw new Error(TAINT); }
        if (!live || !isMjpeg()) { src.bmp = b; src.w = b.width; src.h = b.height; }
        return { gray: V.toGray(data, b.width, b.height), w: b.width, h: b.height };
      });
  }

  // INDX cannot feel the camera: nothing goes down at it without images that
  // arrive now. Without a snapshot address the stream's last frame is copied,
  // and a stream that stands still looks just like a running one; so two
  // frames must differ. That holds for a snapshot too [EL-UI-054]
  var FRESH_MS = 2000;
  function stillImage() { return new Error('The camera image stands still: it stayed exactly the same for 2 s. So the tool was not lowered. Check the camera and its stream, then try again.'); }
  function noImage() { return new Error('No image came from the camera within 2 s, so the tool was not lowered. Check the camera, then try again.'); }
  function within(ms, job, e) { return Promise.race([job, sleep(ms).then(function () { throw e(); })]); }
  function freshImage() {
    return within(FRESH_MS, grabPixels(), noImage).then(function (first) {
      var t0 = Date.now();
      // a slow camera gets the time its second image takes
      function again() {
        return within(2 * FRESH_MS, sleep(100).then(grabPixels), noImage).then(function (f) {
          if (!V.sameImage(first.gray, f.gray)) return;
          if (Date.now() - t0 > FRESH_MS) throw stillImage();
          return again();
        });
      }
      return again();
    });
  }
  // a frame after a move, other than LAST, the one before the move
  function grabNew(waitMs, last) {
    var t0 = Date.now();
    function again(f) {
      if (!V.sameImage(last, f.gray)) return f;
      if (Date.now() - t0 > waitMs + FRESH_MS) throw stillImage();
      return sleep(100).then(grabPixels).then(again);
    }
    return grabGray(waitMs).then(again);
  }

  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

  // ---------- geometry ----------
  // raw -> view affine, then crop and scale to the canvas
  function viewAffine() {
    var W = src.w, H = src.h, r = ((cam.rotation % 360) + 360) % 360, m;
    if (r === 90) m = [0, 1, -1, 0, H, 0];
    else if (r === 180) m = [-1, 0, 0, -1, W, H];
    else if (r === 270) m = [0, -1, 1, 0, 0, W];
    else m = [1, 0, 0, 1, 0, 0];
    var vw = (r === 90 || r === 270) ? H : W, vh = (r === 90 || r === 270) ? W : H;
    // m = [a, b, c, d, e, f]: vx = a x + c y + e, vy = b x + d y + f
    if (cam.flipH) { m[0] = -m[0]; m[2] = -m[2]; m[4] = vw - m[4]; }
    if (cam.flipV) { m[1] = -m[1]; m[3] = -m[3]; m[5] = vh - m[5]; }
    return { m: m, vw: vw, vh: vh };
  }

  function cropBox(A) {
    var z = Math.max(1, Math.min(20, cam.crop.zoom || 1));
    var cw = A.vw / z, ch = A.vh / z;
    var left = Math.max(0, Math.min(A.vw - cw, cam.crop.u * A.vw - cw / 2));
    var top = Math.max(0, Math.min(A.vh - ch, cam.crop.v * A.vh - ch / 2));
    return { left: left, top: top, w: cw, h: ch, s: canvas.width / cw };
  }

  function screenTransform() {
    var A = viewAffine(), C = cropBox(A), m = A.m, s = C.s;
    return { t: [s * m[0], s * m[1], s * m[2], s * m[3], s * (m[4] - C.left), s * (m[5] - C.top)], A: A, C: C };
  }

  function rawToScreen(x, y) {
    var T = screenTransform().t;
    return { x: T[0] * x + T[2] * y + T[4], y: T[1] * x + T[3] * y + T[5] };
  }

  function screenToRaw(sx, sy) {
    var S = screenTransform();
    var vx = sx / S.C.s + S.C.left, vy = sy / S.C.s + S.C.top;
    return V.viewToRaw(vx, vy, src.w, src.h, cam.rotation, cam.flipH, cam.flipV);
  }

  // The crosshair is the camera's image center. The reference tool's reference is the head
  // position that puts its nozzle there, and every tool is measured by
  // moving the head until its nozzle is there too.
  function xh() { return src.w ? { x: src.w / 2, y: src.h / 2 } : { x: 0, y: 0 }; }

  // ---------- drawing ----------
  function layout() {
    if (!src.w) return;
    var A = viewAffine();
    var box = $('viewer');
    box.style.aspectRatio = A.vw + ' / ' + A.vh;
    var dpr = window.devicePixelRatio || 1;
    var w = Math.max(1, Math.round(box.clientWidth * dpr));
    var h = Math.max(1, Math.round(w * A.vh / A.vw));
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    draw();
  }

  function twoTone(pathFn, width) {
    ctx.lineWidth = width + 2;
    ctx.strokeStyle = '#000000';
    pathFn(); ctx.stroke();
    ctx.lineWidth = width;
    ctx.strokeStyle = '#ffffff';
    pathFn(); ctx.stroke();
  }

  function draw() {
    if (!src.w) return;
    var S = screenTransform(), T = S.t;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.fillStyle = '#000000';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    var im = src.bmp || src.img;
    if (im) {
      ctx.setTransform(T[0], T[1], T[2], T[3], T[4], T[5]);
      try { ctx.drawImage(im, 0, 0); } catch (e) { /* not decoded yet */ }
      ctx.setTransform(1, 0, 0, 1, 0, 0);
    }
    var dpr = window.devicePixelRatio || 1;
    var p = xh(), c = rawToScreen(p.x, p.y), L = 30 * dpr, g = 6 * dpr;
    // search area, only while searching
    if (Date.now() < roiUntil) {
      var half = cam.roi * Math.min(src.w, src.h) / 2;
      var corners = [[p.x - half, p.y - half], [p.x + half, p.y - half], [p.x + half, p.y + half], [p.x - half, p.y + half]].map(function (q) { return rawToScreen(q[0], q[1]); });
      ctx.setLineDash([6 * dpr, 6 * dpr]);
      twoTone(function () { ctx.beginPath(); ctx.moveTo(corners[0].x, corners[0].y); for (var i = 1; i < 4; i++) ctx.lineTo(corners[i].x, corners[i].y); ctx.closePath(); }, 1 * dpr);
      ctx.setLineDash([]);
    }
    // crosshair: white core, black outline, gap in the middle
    twoTone(function () {
      ctx.beginPath();
      ctx.moveTo(c.x - L, c.y); ctx.lineTo(c.x - g, c.y);
      ctx.moveTo(c.x + g, c.y); ctx.lineTo(c.x + L, c.y);
      ctx.moveTo(c.x, c.y - L); ctx.lineTo(c.x, c.y - g);
      ctx.moveTo(c.x, c.y + g); ctx.lineTo(c.x, c.y + L);
    }, 2 * dpr);
    var mp = ringOn() ? (mark || (found && found.ok ? found : null)) : null;
    if (mp) {
      var f = rawToScreen(mp.x, mp.y), rr = Math.max((found && found.ok ? found.r : 20) * S.C.s, 4 * dpr);
      ctx.setLineDash([4 * dpr, 4 * dpr]);
      twoTone(function () { ctx.beginPath(); ctx.arc(f.x, f.y, rr, 0, Math.PI * 2); }, 2 * dpr);
      ctx.setLineDash([]);
      // the marker center: a dot, so it can't be mistaken for the crosshair
      twoTone(function () { ctx.beginPath(); ctx.arc(f.x, f.y, 2.5 * dpr, 0, Math.PI * 2); }, 2 * dpr);
      // labeled, so the ring is not read as a second crosshair
      ctx.font = '600 ' + Math.round(13 * dpr) + 'px system-ui, sans-serif';
      ctx.textBaseline = 'bottom';
      // centered above the ring, kept inside the view
      var tw = ctx.measureText('Nozzle found').width;
      var lx = Math.max(4 * dpr, Math.min(canvas.width - tw - 4 * dpr, f.x - tw / 2));
      var ly = f.y - rr - 6 * dpr < 18 * dpr ? f.y + rr + 20 * dpr : f.y - rr - 6 * dpr;
      ctx.lineWidth = 3 * dpr; ctx.strokeStyle = '#000000'; ctx.strokeText('Nozzle found', lx, ly);
      ctx.fillStyle = '#ffffff'; ctx.fillText('Nozzle found', lx, ly);
    }
    describe();
  }

  function describe() {
    var p = xh();
    var t = 'Crosshair at x ' + p.x.toFixed(1) + ', y ' + p.y.toFixed(1) + ' (image pixels, ' + src.w + ' by ' + src.h + '). Zoom ' + (+cam.crop.zoom).toFixed(1) + '.';
    if ($('xhair-text').textContent !== t) $('xhair-text').textContent = t;
    canvas.setAttribute('aria-label', 'Nozzle camera image, ' + (live ? 'live' : 'paused') + '. ' + t +
      (found && found.ok ? ' Nozzle found ' + Math.hypot(found.x - p.x, found.y - p.y).toFixed(1) + ' pixels from the crosshair.' : ''));
  }

  function loop() {
    if (visible && live && src.img && !document.hidden) draw();
    setTimeout(function () { requestAnimationFrame(loop); }, 66);
  }
  requestAnimationFrame(loop);
  window.addEventListener('resize', layout);
  document.addEventListener('indx-tab', function (e) {
    visible = e.detail === 'tab-camera' || !!(dlg && dlg.on);
    if (visible) layout();
  });
  visible = !$('panel-camera').hidden;

  // the crosshair is fixed at the image center [EL-UI-010]

  // ---------- keyboard, mouse and touch on the view ----------
  var viewer = $('viewer');
  viewer.addEventListener('keydown', function (e) {
    var k = e.key;
    if (k === 'ArrowLeft') headNudge(-1, 0, curStep());
    else if (k === 'ArrowRight') headNudge(1, 0, curStep());
    else if (k === 'ArrowUp') headNudge(0, 1, curStep());
    else if (k === 'ArrowDown') headNudge(0, -1, curStep());
    else if (k === '+' || k === '=') zoomBy(1.25);
    else if (k === '-' || k === '_') zoomBy(0.8);
    else if (k === '0') zoomReset();
    else if (k === 'c' || k === 'C') centreView();
    else return;
    e.preventDefault();
  });

  function dragMode() {
    var r = document.querySelector('input[name="drag"]:checked');
    return r ? r.value : 'crop';
  }

  function canvasPoint(e) {
    var r = canvas.getBoundingClientRect();
    return { x: (e.clientX - r.left) * canvas.width / r.width, y: (e.clientY - r.top) * canvas.height / r.height };
  }

  var pointers = {};
  var pinch = null;
  // No dragging or pinching on the view: zoom is automatic, plus the zoom
  // buttons and the mouse wheel. [EL-UI-010]
  function up() {}
  canvas.addEventListener('wheel', function (e) {
    e.preventDefault();
    zoomBy(e.deltaY < 0 ? 1.15 : 1 / 1.15, canvasPoint(e));
  }, { passive: false });

  function clampCrop() {
    var z = cam.crop.zoom, h = 0.5 / z;
    cam.crop.u = Math.max(h, Math.min(1 - h, cam.crop.u));
    cam.crop.v = Math.max(h, Math.min(1 - h, cam.crop.v));
  }

  // zoom keeping the view point under `at` (canvas px) in place
  function zoomBy(f, at) {
    var A = viewAffine(), C = cropBox(A);
    at = at || { x: canvas.width / 2, y: canvas.height / 2 };
    var vx = at.x / C.s + C.left, vy = at.y / C.s + C.top;
    cam.crop.zoom = Math.max(1, Math.min(20, cam.crop.zoom * f));
    var cw = A.vw / cam.crop.zoom, ch = A.vh / cam.crop.zoom;
    var left = vx - at.x / canvas.width * cw, top = vy - at.y / canvas.height * ch;
    cam.crop.u = (left + cw / 2) / A.vw;
    cam.crop.v = (top + ch / 2) / A.vh;
    clampCrop(); draw(); save();
  }
  function zoomReset() { cam.crop = { zoom: 1, u: 0.5, v: 0.5 }; draw(); save(); }
  // the zoom stays, the crosshair (the image center) back in the middle
  function centreView() { cam.crop.u = 0.5; cam.crop.v = 0.5; clampCrop(); draw(); save(); }
  $('zoom-in').addEventListener('click', function () { zoomBy(1.25); });
  $('zoom-out').addEventListener('click', function () { zoomBy(0.8); });
  $('zoom-reset').addEventListener('click', zoomReset);
  $('zoom-centre').addEventListener('click', centreView);

  // ---------- view controls ----------
  function syncControls() {
    $('cam-rot').value = String(cam.rotation);
    $('cam-fliph').checked = !!cam.flipH;
    $('cam-flipv').checked = !!cam.flipV;
    $('cam-polarity').value = cam.polarity;
    $('cam-roi').value = String(cam.roi);
    $('cam-live').setAttribute('aria-pressed', live ? 'true' : 'false');
    $('cam-live').textContent = live ? 'Live (press to pause)' : 'Paused (press for live)';
    if (cam.cal) calText(calSummary());
  }
  $('cam-rot').addEventListener('change', function () { cam.rotation = +this.value; layout(); save(); });
  $('cam-fliph').addEventListener('change', function () { cam.flipH = this.checked; layout(); save(); });
  $('cam-flipv').addEventListener('change', function () { cam.flipV = this.checked; layout(); save(); });
  $('cam-polarity').addEventListener('change', function () { cam.polarity = this.value; save(); });
  $('cam-roi').addEventListener('change', function () { cam.roi = +this.value; draw(); save(); });
  $('cam-live').addEventListener('click', function () { live = !live; syncControls(); startSource(); });
  // A nozzle photo for the tool on the head, kept with the printer's files
  // (config/indx_photos) and listed in its Tool properties, to compare wear
  $('cam-photo').addEventListener('click', function () {
    var v = INDX.sv(), t = parseInt(v.active_tool, 10);
    if (!(t >= 0)) { answer('Pick up the tool first, take it to the camera, then save the photo.', true); return; }
    if (!cam.snapshot) { answer('No snapshot address for this camera.', true); return; }
    var name = v['t' + t + '_name'] || ('T' + t);
    var file = name.replace(/[^A-Za-z0-9åäöÅÄÖ_-]/g, '_') + '_' + new Date().toISOString().slice(0, 16).replace(/[:T]/g, '-') + '.jpg';
    fetch(cam.snapshot + (cam.snapshot.indexOf('?') >= 0 ? '&' : '?') + 't=' + Date.now())
      .then(function (r) { if (!r.ok) throw new Error('snapshot ' + r.status); return r.blob(); })
      .then(function (b) {
        var fd = new FormData();
        fd.append('root', 'config'); fd.append('path', 'indx_photos'); fd.append('file', b, file);
        return fetch(mr.httpBase() + '/server/files/upload', { method: 'POST', body: fd });
      })
      .then(function (r) {
        if (!r.ok) throw new Error('upload ' + r.status);
        var ui = INDX.ui(), ph = ui.photos || (ui.photos = {});
        (ph[name] = ph[name] || []).push({ file: file, at: Math.round(Date.now() / 1000), g: +((v.indx_tools_db || {})[name] || {}).abt || 0 });
        INDX.uiSave();
        answer('Saved ' + file + ' with ' + name + '\'s record.', false);
      })
      .catch(function (e) { answer('The photo was not saved: ' + e.message, true); });
  });

  $('cam-snap').addEventListener('click', function () {
    live = false; syncControls(); stopPoll();
    refreshSnapshot().then(function () { status('Paused on a new snapshot.'); });
  });

  // ---------- printer side ----------
  // Z is gcode_move's: the machine Z before a loaded bed mesh, the one the
  // camera commands count in (toolhead.position has the mesh in it) [EL-CAL-030]
  function machinePos() {
    var p = INDX.state.toolhead && INDX.state.toolhead.position, g = (INDX.state.gcode_move || {}).position;
    return p ? { x: p[0], y: p[1], z: g ? g[2] : p[2] } : null;
  }
  // Where the head is now, asked of the printer. The status comes up to a
  // quarter of a second after a move: what is saved or measured from it would
  // be the place before the last move [EL-UI-053]
  function posNow() {
    return mr.query({ toolhead: ['position'], gcode_move: ['position'] }).then(function (r) {
      var s = (r && r.status) || {};
      ['toolhead', 'gcode_move'].forEach(function (k) { if (s[k]) INDX.state[k] = Object.assign({}, INDX.state[k], s[k]); });
      return machinePos();
    });
  }
  function atCam() { return !!INDX.macro('_CAL_GOTO_CAMPOS').at_cam; }
  function activeTool() { var v = INDX.sv().active_tool; return v == null ? -1 : v; }
  function run(cmd) {
    // A head move makes the last find stale: hide the circle until the
    // nozzle is found again in a frame taken after the move
    if (/^INDX_CAM_(NUDGE|GOTO|HERE|FOCUS_STEP|START|LEAVE|Z|SHIFT)\b/.test(cmd)) { found = null; mark = null; ringUntil = 0; draw(); }
    return INDX.run(cmd, { refresh: false, rethrow: true });
  }
  // a head move from anywhere (the Tools tab, the console) clears the ring too
  var lastPos = null;
  INDX.onStatus(function () {
    var p = machinePos(), k = p ? p.x.toFixed(3) + ',' + p.y.toFixed(3) + ',' + p.z.toFixed(3) : '';
    if (lastPos !== null && k !== lastPos && ringUntil && !autoRun) { ringUntil = 0; draw(); }
    lastPos = k;
  });

  function fillTools() {
    var n = INDX.macro('TOOL_POSITIONS').tool_count || 0, ref = INDX.ref();
    function fill(sel, withRef) {
      var sig = n + ':' + ref + ':' + withRef;
      if (sel.getAttribute('data-sig') === sig) return;
      sel.setAttribute('data-sig', sig);
      var keep = sel.value;
      sel.textContent = '';
      for (var i = 0; i < n; i++) {
        if (i === ref && !withRef) continue;
        var o = document.createElement('option'); o.value = i; o.textContent = 'T' + i + (i === ref ? ' (reference)' : ''); sel.appendChild(o);
      }
      if (keep) sel.value = keep;
    }
    fill($('bar-tool'), true);
    fill($('auto-tool'), false);
  }
  INDX.onStatus(fillTools);

  // ---------- camera power ----------
  // The macros switch the camera (TOOL_POSITIONS cam_power_device, through a
  // Moonraker power device): on when a tool goes to it, off when the head
  // leaves. The interface shows the state, waits for the image after a move to
  // the camera, and has a manual switch (INDX_CAM_POWER).
  function camDevice() { return String(INDX.macro('TOOL_POSITIONS').cam_power_device || ''); }
  function camIsOn() { return !!(+INDX.macro('_INDX_CAM_POWER').value); }
  function syncPower() {
    var b = $('cam-power'), on = camIsOn();
    b.hidden = !camDevice();
    $('cam-power-help').hidden = !!camDevice();
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
    b.textContent = on ? 'Turn the camera off' : 'Turn the camera on';
  }
  INDX.onStatus(syncPower);
  function waitForImage(ms) {
    if (!camDevice()) return Promise.resolve();
    var t0 = Date.now();
    function again() {
      return grabBitmap().then(function () { startSource(); }, function () {
        if (Date.now() - t0 > ms) { status('The camera is switched on, but no image yet. Check the camera.'); return; }
        return sleep(700).then(again);
      });
    }
    status('Starting the camera...');
    return again();
  }
  var wasOn = null;
  INDX.onStatus(function () {
    var on = camIsOn();
    if (wasOn === true && !on && camDevice()) {
      dropImg();
      stopPoll();
      status('Camera off: no tool at the camera.');
    }
    wasOn = on;
  });
  $('cam-power').addEventListener('click', function () {
    var on = !camIsOn();
    run('INDX_CAM_POWER ON=' + (on ? 1 : 0)).then(function () { if (on) return waitForImage(20000); }, function () {});
  });

  // Manual: bring a tool to the camera. The head stops at the reference
  // spot; the arrows on the image do the rest.
  function goTo(t) {
    return guard(function () {
      return camStart('INDX_CAM_GOTO TOOL=' + t).then(function () { return run('INDX_CAM_GOTO TOOL=' + t + ' PROMPT=0'); }).then(function () { return sleep(500); }).then(function () {
        if (!atCam()) return;
        return waitForImage(20000).then(afterMove).then(function () { return findAnywhere(); }).then(function (r) {
          if (r && r.ok) {
            autoZoom(r);
            answer('T' + t + ' is at the camera. Move it with the orange arrows until the nozzle sits on the cross, then Read the offset.', false);
          } else {
            answer('T' + t + ' is at the camera, but no nozzle is found in the image. Check the light and focus, or move the head with the arrows.', true);
          }
        });
      });
    }, { manual: true });
  }

  // Before the first INDX_CAM_GOTO of a job: homed, the gantry level and the
  // camera noted on the bed. INDX_CAM_START does what is missing with the
  // camera off the bed and ends in a dialog this page shows (home first, the
  // camera off, the camera on); the job stops here then. All there already:
  // it moves nothing and the job goes on, its trips without dialogs
  // (PROMPT=0). THEN: what the dialog's answer runs. [EL-CAL-025]
  function inDlg() { return dlg && dlg.on ? 'INDX_CAL_XY_CAMERA' : ''; }   // a run from the camera dialog comes back to it
  function camStart(then) {
    return run('INDX_CAM_START' + (then ? ' THEN=' + then.replace(/ /g, '~') : '')).then(function () { return sleep(500); }).then(function () {
      var homed = ((INDX.state.toolhead || {}).homed_axes || '').length === 3;
      if (homed && +INDX.sv().cam_on_bed === 1) return;
      throw new Error(then ? 'The camera is not ready yet: answer the dialog, it goes on from there. Nothing was saved.'
        : 'The camera is not ready yet: answer the dialog (the camera goes on the bed once the printer is homed and level), then start this again. Nothing was saved.');
    });
  }

  function afterMove() { found = null; mark = null; showMarker(false); if (!live || !isMjpeg()) return refreshSnapshot(); draw(); }

  // ---------- long jobs: one at a time, cancellable between steps ----------
  // opts.manual: a move the user asked for by hand (no red banner);
  // opts.still: nothing moves (no banner either)
  function guard(job, opts) {
    opts = opts || {};
    if (busy) return Promise.resolve();
    busy = true; cancel = false;
    INDX.alert('');
    setButtons(true);
    var auto = !opts.manual && !opts.still;
    autoRun = auto;
    $('auto-banner').hidden = !auto;
    if (auto) { autoText('Working.'); answer(opts.say || 'Automatic run in progress. Stop ends it after the current step; nothing is saved until you press Save.', false); }
    return Promise.resolve().then(job).catch(function (e) {
      if (e && e.message !== 'cancelled') { INDX.alert(e.message); calText(e.message); answer(e.message, true); dlgSay(e.message, true); }
      else if (e) { answer('Stopped. Nothing was saved.', true); dlgSay('Stopped. Nothing was saved.', true); }
    }).then(function () {
      busy = false;
      // the last automatic result stays drawn for a moment, until the head moves
      if (autoRun) { autoRun = false; ringShow(); }
      setButtons(false); $('auto-banner').hidden = true;
    });
  }
  function autoText(t) { $('auto-banner-text').textContent = t; if (dlg && busy) dlgSay(t, false); if (W.on && busy) wizSay(t); }
  function setButtons(on) {
    ['cal-centre', 'cal-find', 'cal-focus', 'cal-scale', 'bar-go', 'bar-measure', 'bar-tool', 'ov-cal', 'ov-tool', 'auto-tool', 'auto-all'].forEach(function (id) { $(id).disabled = on; });
    document.querySelectorAll('#panel-camera [data-cmd]').forEach(function (b) { b.disabled = on; });
    $('cal-cancel').disabled = !on;
    $('mk-pad').hidden = on || !atCam();
    if (dlg) dlgSync();
    wizDraw();
  }
  $('cal-cancel').addEventListener('click', function () { cancel = true; calText('Stopping after this step...'); autoText('Stopping after this step...'); });
  function check() { if (cancel) throw new Error('cancelled'); }
  // An error about one tool's image only (no nozzle found in it): an
  // automatic run may set that tool aside and go on. Every other error (a
  // move, a pickup, the camera image, the focus, a stop) ends the run, so it
  // is made with new Error, never with this. [EL-CAL-022]
  function softErr(msg) { var e = new Error(msg); e.soft = true; return e; }

  // Search area: around the crosshair, or around AT ({x, y}) when given
  function roiHalf() { return cam.roi * Math.min(src.w, src.h) / 2; }
  function roi(at) {
    var p = at || xh(), half = roiHalf();
    return { x: p.x - half, y: p.y - half, w: 2 * half, h: 2 * half };
  }

  function findNozzle(waitMs, at) {
    roiUntil = Date.now() + 4000;
    return grabGray(waitMs).then(function (f) {
      if (src.w !== f.w) { src.w = f.w; src.h = f.h; layout(); }
      found = V.findNozzle(f.gray, f.w, f.h, roi(at), { dark: cam.polarity !== 'bright' });
      draw();
      var p = xh();
      $('find-text').textContent = found.ok
        ? 'Nozzle center at x ' + found.x.toFixed(1) + ', y ' + found.y.toFixed(1) + ' (' + found.method + ', radius ' + found.r.toFixed(1) + ' px), ' + Math.hypot(found.x - p.x, found.y - p.y).toFixed(1) + ' px from the crosshair.'
        : found.reason;
      return found;
    });
  }
  function findPress() { return guard(function () { return findNozzle(0).then(function (r) { ringShow(); draw(); return r; }); }, { still: true }); }
  $('cal-find').addEventListener('click', findPress);

  // Focus: sweep Z from 0.5 below to 0.5 above, upward, sharpness per frame
  function focusSweep() {
    if (!atCam()) return Promise.reject(new Error('Go to the camera first (Go to the camera).'));
    var floor = +INDX.macro('_CAL_GOTO_CAMPOS').z_floor || 0.2;
    // where the nozzle is: kept here, as every move forgets the last find
    var at = found && found.ok ? { x: found.x, y: found.y } : { x: src.w / 2, y: src.h / 2 };
    var zs = [], vals = [], i = 0, last = null;
    function step() {
      check();
      if (i >= zs.length) return;
      var z = zs[i];
      return run('INDX_CAM_FOCUS_STEP Z=' + z.toFixed(4)).then(function () { return grabNew(300, last); }).then(function (f) {
        last = f.gray;
        vals.push(V.sharpness(f.gray, f.w, f.h, roi(at)));
        i++;
        INDX.busy('Focus ' + i + ' of ' + zs.length);
        return step();
      });
    }
    // it goes 0.5 mm down first, and INDX cannot feel the camera
    return freshImage('the tool did not go down for the focus').then(posNow).then(function (p0) {
      for (var k = -10; k <= 10; k++) { var z = +(p0.z + k * 0.05).toFixed(4); if (z >= floor) zs.push(z); }
      calText('Focus sweep: ' + zs.length + ' steps of 0.05 mm, upward.');
      return run('INDX_CAM_FOCUS_STEP BEGIN=1');
    }).then(step).then(function () {
      var pk = V.focusPeak(zs.slice(0, vals.length), vals);
      if (!pk) throw new Error('No focus result.');
      var best = Math.max(floor, Math.min(zs[zs.length - 1], pk.z));
      calText('Sharpest at Z ' + best.toFixed(3) + (pk.fitted ? ' (fitted)' : ' (best frame, at the edge of the sweep: run it again from there)') + '.');
      // edge: the best is one of the last two samples on that side (-1 the
      // lowest, 1 the highest), so it may be sharper beyond; floor: the sweep
      // began at the Z floor; flat: the sharpness hardly changed over the
      // sweep, so what looks best is the noise of the image, not the focus
      var edge = pk.index <= 1 ? -1 : pk.index >= vals.length - 2 ? 1 : 0;
      return run('INDX_CAM_FOCUS_STEP Z=' + best.toFixed(4)).then(function () { return { z: best, edge: edge, floor: zs[0] <= floor + 0.05, flat: Math.max.apply(null, vals) < 1.15 * Math.min.apply(null, vals) }; });
    });
  }
  $('cal-focus').addEventListener('click', function () { guard(focusSweep); });

  // Scale and rotation: nozzle center at +/- STEP mm in X and Y. A 0.1 mm
  // probe in X and Y first estimates how far the nozzle moves on screen, so
  // STEP (at most 0.5 mm) keeps it inside the search area on any camera, and
  // each search is centered where the nozzle is expected, not at the crosshair.
  function measureScale() {
    if (!atCam()) return Promise.reject(new Error('Go to the camera first (Go to the camera).'));
    var pts = {}, STEP = 0.5, PROBE = 0.1, perMm = { x: { x: 0, y: 0 }, y: { x: 0, y: 0 } };
    var first = found && found.ok ? { x: found.x, y: found.y } : null;
    function expect(name) {
      var s0 = pts.start;
      if (!s0 || name === 'start' || name === 'end') return s0 || first;
      var ax = name.charAt(0), sg = name.charAt(1) === '+' ? 1 : -1, d = name.charAt(2) === 'p' ? PROBE : STEP;
      return { x: s0.x + sg * d * perMm[ax].x, y: s0.y + sg * d * perMm[ax].y };
    }
    function at(name, move, back) {
      check();
      return (move ? run('INDX_CAM_NUDGE ' + move + ' PROMPT=0') : Promise.resolve())
        .then(function () { return findAnywhere(1000); })
        .then(function (r) {
          if (!r.ok) {
            // put the head back before giving up, so it ends where it started
            var err = new Error('Scale: no nozzle found at ' + name.slice(0, 2) + '. ' + r.reason);
            return (back ? run('INDX_CAM_NUDGE ' + back + ' PROMPT=0') : Promise.resolve()).then(function () { throw err; });
          }
          var e = expect(name), why = '';
          // the same nozzle: compare the face size when both finds saw a face
          var fr0 = pts.start && pts.start.face, fr1 = r.face && r.face.r;
          if (fr0 && fr1 && Math.abs(fr1 - fr0) > 0.35 * fr0) {
            why = 'found something of a different size (face radius ' + fr1.toFixed(0) + ' px, the nozzle was ' + fr0.toFixed(0) + ' px)';
          } else if (e && pts.start && name !== 'start') {
            var exp = Math.hypot(e.x - pts.start.x, e.y - pts.start.y);
            if (name.charAt(2) !== 'p' && Math.hypot(r.x - e.x, r.y - e.y) > 0.5 * exp + 20) why = 'the nozzle is not where the move should have put it';
          }
          if (why) {
            var err2 = new Error('Scale at ' + name.slice(0, 2) + ': ' + why + '. Center the nozzle in the image (nudge the head with the reference tool) and check focus and light, then try again.');
            return (back ? run('INDX_CAM_NUDGE ' + back + ' PROMPT=0') : Promise.resolve()).then(function () { throw err2; });
          }
          pts[name] = { x: r.x, y: r.y, r: r.r, face: r.face ? r.face.r : 0 };
          return back ? run('INDX_CAM_NUDGE ' + back + ' PROMPT=0') : null;
        });
    }
    calText('Measuring scale: a 0.1 mm probe, then up to 0.5 mm each way in X and Y.');
    return at('start')
      .then(function () { return at('x+p', 'X=' + PROBE, 'X=' + (-PROBE)); })
      .then(function () { return at('y+p', 'Y=' + PROBE, 'Y=' + (-PROBE)); })
      .then(function () {
        perMm.x = { x: (pts['x+p'].x - pts.start.x) / PROBE, y: (pts['x+p'].y - pts.start.y) / PROBE };
        perMm.y = { x: (pts['y+p'].x - pts.start.x) / PROBE, y: (pts['y+p'].y - pts.start.y) / PROBE };
        var pxPerMm = Math.max(Math.hypot(perMm.x.x, perMm.x.y), Math.hypot(perMm.y.x, perMm.y.y));
        if (!(pxPerMm > 0)) throw new Error('Scale: the nozzle did not move on screen with the head. Check that the camera sees this nozzle.');
        // the nozzle may move at most 60 % of the search half-width
        STEP = Math.min(0.5, Math.floor(0.6 * roiHalf() / pxPerMm * 100) / 100);
        if (STEP < 0.1) STEP = 0.1;
        calText('Measuring scale: ' + STEP.toFixed(2) + ' mm each way in X and Y.');
      })
      .then(function () { return at('x+', 'X=' + STEP, 'X=' + (-STEP)); })
      .then(function () { return at('x-', 'X=' + (-STEP), 'X=' + STEP); })
      .then(function () { return at('y+', 'Y=' + STEP, 'Y=' + (-STEP)); })
      .then(function () { return at('y-', 'Y=' + (-STEP), 'Y=' + STEP); })
      .then(function () { return at('end'); })
      .then(function () {
        if (mr.connected) mr.dbSet('camera_debug', { at: new Date().toISOString(), step: STEP, pts: pts, w: src.w, h: src.h }).catch(function () {});
        // +STEP and -STEP must mirror each other around the start
        ['x', 'y'].forEach(function (ax) {
          var a = pts[ax + '+'], b = pts[ax + '-'], s0 = pts.start;
          var pa = Math.hypot(a.x - s0.x, a.y - s0.y), pb = Math.hypot(b.x - s0.x, b.y - s0.y);
          var mid = Math.hypot((a.x + b.x) / 2 - s0.x, (a.y + b.y) / 2 - s0.y);
          if (Math.abs(pa - pb) > 0.15 * Math.max(pa, pb) || mid > 0.15 * Math.max(pa, pb)) {
            throw new Error('Scale: the ' + ax.toUpperCase() + '+ and ' + ax.toUpperCase() + '- moves do not mirror each other (' + pa.toFixed(0) + ' and ' + pb.toFixed(0) + ' px). That is a measuring problem, not the axis: center the nozzle in the image, check focus and light, and run it again.');
          }
        });
        var c = V.calibMatrix(pts['x+'], pts['x-'], pts['y+'], pts['y-'], STEP);
        if (!c) throw new Error('Scale: the four positions do not give a usable matrix. Check focus and light.');
        var rep = Math.hypot(pts.end.x - pts.start.x, pts.end.y - pts.start.y);
        cam.matrix = c.M;
        cam.cal = { mmPerPx: c.mmPerPx, pxPerMm: c.pxPerMm, rotationDeg: c.rotationDeg, axesDeg: c.axesDeg, repeatPx: rep, at: new Date().toISOString() };
        save();
        orientDisplay();
        var chk = calCheck();
        calText(calSummary() + (chk.ok ? '' : ' ' + chk.why));
        answer(chk.ok ? 'Camera calibrated: ' + cam.cal.mmPerPx.toFixed(4) + ' mm per pixel. Measure T' + INDX.ref() + ' first (the reference), then the other tools.' : chk.why, !chk.ok);
        return c;
      });
  }
  // The pixel-to-mm matrix must have about the same scale in X and Y and
  // square axes; anything else means a bad calibration (a wrong spot found
  // in one of the moves), and offsets from it would be wrong.
  function calCheck() {
    if (!cam.matrix) return { ok: false, why: 'The camera is not calibrated yet: Calibrate the camera first.' };
    var M = cam.matrix, det = M[0][0] * M[1][1] - M[0][1] * M[1][0];
    if (!det) return { ok: false, why: 'The camera calibration is unusable: Calibrate the camera again.' };
    var J = [[M[1][1] / det, -M[0][1] / det], [-M[1][0] / det, M[0][0] / det]];
    var a = window.IndxCamWiz.axes(J);
    if (!a.ok) {
      return { ok: false, why: 'The camera calibration looks wrong: X is ' + (1 / a.x).toFixed(4) + ' and Y ' + (1 / a.y).toFixed(4) + ' mm per pixel, axes ' + a.angle.toFixed(0) + '° apart (should be the same and 90°). Auto-calibrate again; offsets are not saved until then.' };
    }
    return { ok: true };
  }
  // Show the image so machine +X points right and +Y points up: of the
  // eight rotations and flips, take the one that lines both axes up best
  function orientDisplay() {
    if (!cam.matrix) return;
    var M = cam.matrix, det = M[0][0] * M[1][1] - M[0][1] * M[1][0];
    var jx = [M[1][1] / det, -M[1][0] / det], jy = [-M[0][1] / det, M[0][0] / det];   // px per mm along X, Y
    var best = null, keep = { rotation: cam.rotation, flipH: cam.flipH, flipV: cam.flipV };
    [0, 90, 180, 270].forEach(function (rot) {
      [false, true].forEach(function (fh) {
        cam.rotation = rot; cam.flipH = fh; cam.flipV = false;
        var m = viewAffine().m;
        var vx = [m[0] * jx[0] + m[2] * jx[1], m[1] * jx[0] + m[3] * jx[1]];
        var vy = [m[0] * jy[0] + m[2] * jy[1], m[1] * jy[0] + m[3] * jy[1]];
        var score = vx[0] / Math.hypot(vx[0], vx[1]) - vy[1] / Math.hypot(vy[0], vy[1]);   // +X right, +Y up (screen y down)
        if (!best || score > best.score) best = { score: score, rotation: rot, flipH: fh };
      });
    });
    cam.rotation = best.rotation; cam.flipH = best.flipH; cam.flipV = false;
    if (cam.rotation !== keep.rotation || cam.flipH !== keep.flipH || cam.flipV !== keep.flipV) {
      syncControls(); layout(); save();
    }
  }
  function calSummary() {
    var c = cam.cal;
    if (!c) return '';
    return c.mmPerPx.toFixed(4) + ' mm per pixel, rotated ' + c.rotationDeg.toFixed(1) + '°, repeatable to ' + c.repeatPx.toFixed(1) + ' px (' + (c.repeatPx * c.mmPerPx).toFixed(3) + ' mm). ' +
      (Math.abs(Math.abs(c.axesDeg) - 90) > 3 ? 'The axes are not square (' + c.axesDeg.toFixed(1) + '°): check the camera mount. ' : '') +
      'Measured ' + (c.at ? c.at.replace('T', ' ').slice(0, 16) : '') + '.';
  }
  $('cal-scale').addEventListener('click', function () { guard(measureScale); });

  // ---------- center the nozzle on the camera's image center ----------
  // Measure in the middle of the image (lens distortion, scale moves stay in
  // view): INDX_CAM_NUDGE steps until the nozzle is within 2 px.
  // The median of three frames: single frames are noisy. [EL-UI-009]
  function findAnywhere(waitMs) {
    roiUntil = 0;
    var got = [];
    function one(w) {
      return grabGray(w).then(function (f) {
        var r = V.findNozzle(f.gray, f.w, f.h, { x: 0, y: 0, w: f.w, h: f.h }, { dark: cam.polarity !== 'bright' });
        if (r.ok) got.push(r);
        return r;
      });
    }
    return one(waitMs).then(function () { return one(0); }).then(function () { return one(0); }).then(function (last) {
      var any = got.length;
      got = V.agree(got, src.h);
      if (!got.length) { found = any ? { ok: false, reason: 'What looks like a nozzle is somewhere else in every image: the image is too dark, too noisy or out of focus.' } : last; draw(); return found; }
      function med(k) { var v = got.map(function (r) { return r[k]; }).sort(function (a, b) { return a - b; }); return v[(v.length - 1) >> 1]; }
      var r = got[0];
      var ge = got.filter(function (g) { return g.ecc; });
      found = { ok: true, x: med('x'), y: med('y'), r: med('r'), face: r.face, ecc: ge.length ? ge[ge.length >> 1].ecc : null, method: r.method + ' (median of ' + got.length + ' frames)' };
      draw();
      return found;
    });
  }
  function nudge(dx, dy) {
    var m = Math.max(Math.abs(dx), Math.abs(dy)), k = m > 1 ? 1 / m : 1;   // 1 mm per call at most
    return run('INDX_CAM_NUDGE X=' + (dx * k).toFixed(4) + ' Y=' + (dy * k).toFixed(4) + ' PROMPT=0');
  }
  function centreNozzle() {
    if (!atCam()) return Promise.reject(new Error('Go to the camera first (Go to the camera).'));
    var J = null;   // mm -> px
    if (calCheck().ok) {
      var M = cam.matrix, det = M[0][0] * M[1][1] - M[0][1] * M[1][0];
      J = [[M[1][1] / det, -M[0][1] / det], [-M[1][0] / det, M[0][0] / det]];
    }
    var i = 0;
    function step() {
      check();
      return findAnywhere().then(function (r) {
        if (!r.ok) throw softErr('Center: no nozzle in the image. ' + r.reason + ' Nudge the head by hand until the nozzle is in view.');
        var ex = src.w / 2 - r.x, ey = src.h / 2 - r.y;
        calText('Centering the nozzle: ' + Math.hypot(ex, ey).toFixed(1) + ' px from the image center.');
        if (Math.hypot(ex, ey) <= 3) return r;
        if (++i > 5) throw new Error('Center: still ' + Math.hypot(ex, ey).toFixed(1) + ' px off after 5 moves. Check focus and light.');
        return (J ? Promise.resolve(J) : perMm(r)).then(function (j) {
          J = j;
          var det = J[0][0] * J[1][1] - J[0][1] * J[1][0];
          var dx = (J[1][1] * ex - J[0][1] * ey) / det, dy = (-J[1][0] * ex + J[0][0] * ey) / det;
          return nudge(dx, dy);
        }).then(step);
      });
    }
    calText('Centering the nozzle on the image center...');
    return step();
  }
  $('cal-centre').addEventListener('click', function () { guard(function () { return centreNozzle().then(function () { calText('Nozzle centered on the image center.'); }); }); });


  // ---------- per tool ----------
  var pending = null;
  // The camera reference holds only until the next homing: a manual tool
  // offset needs the reference tool saved as reference since then. The
  // printer keeps that (INDX_CAM_SET_REF fresh, refFresh below), so a reload
  // of this page does not lose it. [EL-UI-005]
  // Manual: read the offset where the head is now (nothing moves)
  function readOffset() {
    var t = activeTool();
    if (!atCam() || t < 0) { answer('Go to the camera with a tool first (Manual: Go to the camera).', true); return Promise.resolve(); }
    return guard(function () { return findAnywhere(0).then(function (r) { ringShow(); showToolResult(t, r); draw(); }); }, { still: true });
  }

  // The pad on the image moves the head (INDX_CAM_NUDGE: every position is
  // reached from the same side, so backlash stays out). After each nudge the
  // nozzle is found again and the result updated.
  function showMarker(on) {
    $('mk-pad').hidden = !atCam() || busy;
    if (!on) $('mk-text').textContent = '';
  }
  INDX.onStatus(function () { $('mk-pad').hidden = !atCam() || busy; });
  var HN = [0.01, 0.05, 0.2], hnStep = 0.05, nudging = false;
  function hnLabel() {
    var b = $('mk-step');
    b.textContent = hnStep + ' mm';
    b.setAttribute('aria-label', 'Head step ' + hnStep + ' mm. Press for ' + HN[(HN.indexOf(hnStep) + 1) % HN.length] + ' mm.');
  }
  $('mk-step').addEventListener('click', function () { hnStep = HN[(HN.indexOf(hnStep) + 1) % HN.length]; hnLabel(); });
  hnLabel();
  // step: mm per press (the dialog's pad has its own 0.1 / 0.02 toggle)
  // A click while a nudge is in flight is kept, not dropped [EL-UI-045]: the
  // pending clicks are summed per axis into one following nudge, never more
  // than INDX_CAM_NUDGE's step limit (max_step, 1 mm) per axis; the macro's
  // own total limit around the camera spot still applies. A failed nudge
  // drops what was pending.
  var NUDGE_MAX = 1.0, nudgeQ = null;
  function headNudge(sx, sy, step) {
    if (busy || !atCam()) return;   // never during an automatic run
    step = step || hnStep;
    if (nudging) {
      nudgeQ = nudgeQ || { x: 0, y: 0 };
      nudgeQ.x = Math.max(-NUDGE_MAX, Math.min(NUDGE_MAX, nudgeQ.x + sx * step));
      nudgeQ.y = Math.max(-NUDGE_MAX, Math.min(NUDGE_MAX, nudgeQ.y + sy * step));
      return;
    }
    nudgeMm(sx * step, sy * step);
  }
  // While it runs nothing else is pressed: a save in that moment would take
  // the place before the last press. A result read before the move no longer
  // fits it: the find after the nudge gives the new one [EL-UI-053]
  function nudgeMm(dx, dy) {
    nudging = true;
    if (pending && pending.kind === 'one') { pending = null; $('tool-save').disabled = true; }
    nudgeLock();
    run('INDX_CAM_NUDGE X=' + dx.toFixed(3) + ' Y=' + dy.toFixed(3) + ' PROMPT=0')
      .then(function () { return findNozzle(250); })
      .then(function (r) { return posNow().then(function () { return r; }); })
      .then(function (r) { if (!$('tool-result').hidden && activeTool() >= 0) showToolResult(activeTool(), r); })
      .catch(function (e) { nudgeQ = null; if (dlg && e && e.message) dlgSay(e.message, true); })
      .then(function () {
        nudging = false;
        if (dlg) dlgRead();
        var q = nudgeQ;
        nudgeQ = null;
        if (q && (Math.abs(q.x) >= 0.0005 || Math.abs(q.y) >= 0.0005) && !busy && atCam()) nudgeMm(q.x, q.y);
        else nudgeLock();
      });
  }
  function nudgeLock() { if (dlg) dlgSync(); wizDraw(); }
  document.querySelectorAll('[data-hn]').forEach(function (b) {
    b.addEventListener('click', function () {
      var d = b.getAttribute('data-hn').split(',').map(Number);
      headNudge(d[0], d[1], curStep());
    });
  });

  // Zoom to the nozzle's size: its face (about 2.75 bore radii) fills about
  // 60 % of the view height. The view stays centered on the crosshair (the
  // image center maps to the view center under any rotation or flip), so the
  // crosshair sits in the middle and the nozzle is seen moving onto it.
  function autoZoom(r) {
    r = r || found;
    if (!r || !r.ok || !src.w) return;
    var A = viewAffine(), m = A.m;
    var vx = m[0] * r.x + m[2] * r.y + m[4], vy = m[1] * r.x + m[3] * r.y + m[5];
    var face = 2.75 * Math.max(r.r, 1);
    // not so close that a nozzle still off the crosshair leaves the view
    var fit = Math.min(A.vw / (2 * (Math.abs(vx - A.vw / 2) + face)), A.vh / (2 * (Math.abs(vy - A.vh / 2) + face)));
    var z = Math.max(1, Math.min(12, 0.109 * A.vh / Math.max(r.r, 1), fit));
    cam.crop = { zoom: z, u: 0.5, v: 0.5 };
    clampCrop(); draw(); save();
  }

  function answer(text, warn) {
    var a = $('cam-answer');
    if (a.textContent !== text) a.textContent = text;
    a.className = 'cam-answer' + (warn ? ' warn' : '');
  }

  function resState(kind) {
    var e = $('res-state');
    e.className = 'res-state' + (kind === 'unsaved' ? ' unsaved' : kind === 'saved' ? ' saved' : '');
    e.textContent = kind === 'unsaved' ? 'Not saved yet' : kind === 'saved' ? 'Saved' : kind || '';
  }
  function showToolResult(t, r) {
    var box = $('tool-result'), txt = $('tool-result-text');
    box.hidden = false;
    $('all-table').hidden = true;
    pending = null;
    resState('nothing to save');
    var v = INDX.sv(), p = xh(), pos = machinePos();
    if (!r.keep) { mark = r.ok ? { x: r.x, y: r.y } : null; mkTool = t; }
    if (!cam.matrix) {
      answer('The camera is not calibrated yet: Calibrate the camera first (below).', true);
      showMarker(!!mark);
      if (mark) { var c1 = xh(); $('mk-text').textContent = 'Marker ' + (mark.x - c1.x).toFixed(1) + ', ' + (mark.y - c1.y).toFixed(1) + ' px from the crosshair (image axes). Calibrate the camera to get mm.'; }
      txt.textContent = 'T' + t + ': ' + (r.ok ? 'nozzle found, but the camera scale is not measured yet.' : r.reason) + ' Calibrate the camera first: offsets need the pixel-to-mm scale.';
      $('tool-save').disabled = true;
      return;
    }
    if (!mark) {
      showMarker(false);
      txt.textContent = 'T' + t + ': ' + r.reason + ' Or by hand: move with the arrows instead.';
      $('tool-save').disabled = true;
      return;
    }
    showMarker(true);
    var chk = calCheck();
    if (!chk.ok) {
      answer(chk.why, true);
      txt.textContent = chk.why;
      $('tool-save').disabled = true;
      return;
    }
    var d = V.pxToMm(cam.matrix, mark.x - p.x, mark.y - p.y);
    var dx = +d[0].toFixed(4), dy = +d[1].toFixed(4);
    $('mk-text').textContent = 'Marker ' + (mark.x - p.x).toFixed(1) + ', ' + (mark.y - p.y).toFixed(1) + ' px from the crosshair = X ' + dx.toFixed(3) + ', Y ' + dy.toFixed(3) + ' mm. One press: ' + mkStep + ' px, about ' + (mkStep * cam.cal.mmPerPx).toFixed(3) + ' mm.';
    var words = 'nozzle center ' + Math.abs(dx).toFixed(3) + ' mm toward ' + (dx >= 0 ? '+X' : '-X') + ' and ' + Math.abs(dy).toFixed(3) + ' mm toward ' + (dy >= 0 ? '+Y' : '-Y') + ' from the crosshair (' + r.method + ')';
    // Nozzle check: how far the bore sits off the face center (the offset is
    // taken from the face, which is what the nozzle body and the sensor share)
    if (r.ecc) {
      var e = V.pxToMm(cam.matrix, r.ecc.x, r.ecc.y), em = Math.hypot(e[0], e[1]);
      words += '. Bore ' + em.toFixed(3) + ' mm off the face center' + (em > 0.04 ? ' (more than usual: a worn or damaged nozzle, or residue in the bore)' : '');
    }
    if (t === INDX.ref()) {
      txt.textContent = 'T' + t + ': ' + words + '. Save makes this the camera reference' + (v.cam_pos_x != null ? ' (it moves by ' + Math.hypot(pos.x - dx - v.cam_pos_x, pos.y - dy - v.cam_pos_y).toFixed(3) + ' mm)' : '') + '.';
      answer('T' + t + ' (the reference tool) measured. Save makes this the camera reference, which the next single-tool calibrations count from.', false);
    } else {
      if (v.cam_pos_x == null || !refFresh()) {
        txt.textContent = 'T' + t + ': ' + words + '.';
        answer('Read the reference tool T' + INDX.ref() + ' at the camera and save it as the reference first: the reference only holds until the printer homes again. Or use Calibrate T' + t + ' (Automatic), which measures the reference in the same run.', true);
        $('tool-save').disabled = true; return;
      }
      var ox = pos.x - dx - v.cam_pos_x, oy = pos.y - dy - v.cam_pos_y;
      var moved = false;   // the crosshair is fixed at the image center
      txt.textContent = 'T' + t + ': ' + words + '. Offset becomes X ' + ox.toFixed(3) + ', Y ' + oy.toFixed(3) + ' (was ' + fmt(v['t' + t + '_offset_x']) + ', ' + fmt(v['t' + t + '_offset_y']) + ').' +
        (moved ? ' The crosshair moved since the reference: put it back or take the reference again.' : '');
      answer(moved ? 'The reference crosshair was moved: put it back before saving.'
        : 'T' + t + ' offset: X ' + (ox >= 0 ? '+' : '') + ox.toFixed(3) + ' mm, Y ' + (oy >= 0 ? '+' : '') + oy.toFixed(3) + ' mm (saved now: ' + fmt(v['t' + t + '_offset_x']) + ', ' + fmt(v['t' + t + '_offset_y']) + '). Save, or Discard.', !!moved);
      if (moved) { $('tool-save').disabled = true; return; }
    }
    pending = { kind: 'one', t: t, dx: dx, dy: dy };
    resState('unsaved');
    $('tool-save').disabled = false;
    $('tool-save').textContent = t === INDX.ref() ? 'Save as the reference' : 'Save the T' + t + ' offset';
    if (!r.keep) $('tool-save').focus();
  }
  function fmt(x) { return x == null ? 'not set' : (+x).toFixed(3); }

  // a whole run saved here (OFF_X saves do not run the setup guide on): the
  // guide's XY check once, unless the camera dialog still lists tools for
  // the person [EL-CAL-022]
  $('tool-save').addEventListener('click', function () {
    if (!pending || nudging) return;
    var p = pending;
    savePending(p).then(function () { if (p.kind === 'all') { allSaved(p); drawHandoff(); } }, function () {});
  });
  // Save a measured result (the Camera tab's Save, the dialog's Save and its
  // autosave): the reference first, then each tool
  function savePending(p) {
    var job;
    if (p.kind === 'all') {
      // tools first, reference last: a failed tool save leaves the existing
      // reference intact; saving the reference after all tools is consistent
      job = Promise.resolve();
      Object.keys(p.offs).forEach(function (t) {
        job = job.then(function () { return INDX.run('INDX_CAM_SAVE_TOOL TOOL=' + t + ' OFF_X=' + p.offs[t].x.toFixed(4) + ' OFF_Y=' + p.offs[t].y.toFixed(4), { rethrow: true }); });
      });
      job = job.then(function () { return INDX.run('INDX_CAM_SET_REF X=' + p.ref.x.toFixed(4) + ' Y=' + p.ref.y.toFixed(4), { rethrow: true }); });
    } else {
      if (!atCam() || activeTool() !== p.t) { answer('T' + p.t + ' is no longer at the camera: measure again, then Save.', true); return Promise.reject(new Error('T' + p.t + ' is no longer at the camera: measure again, then Save.')); }
      job = INDX.run((p.t === INDX.ref() ? 'INDX_CAM_SET_REF' : 'INDX_CAM_SAVE_TOOL') + ' DX=' + p.dx + ' DY=' + p.dy, { rethrow: true });
    }
    $('tool-save').disabled = true;
    return job.then(function () {
      var what = p.kind === 'all' ? 'the camera reference' + (Object.keys(p.offs).length ? ' and ' + Object.keys(p.offs).map(function (t) { return 'T' + t; }).join(', ') : '') : p.t === INDX.ref() ? 'the camera reference' : 'the T' + p.t + ' offset';
      $('tool-result-text').textContent = 'Saved ' + what + '.';
      answer('Saved ' + what + '.', false);
      resState('saved');
      pending = null;
      mark = null; showMarker(false); draw();
      return what;
    }, function (e) { $('tool-save').disabled = false; throw e; });
  }
  $('tool-discard').addEventListener('click', function () {
    pending = null;
    $('tool-result').hidden = true;
    resState('discarded, nothing saved');
    answer('Discarded. Nothing was saved.', false);
  });

  // ---------- one-button calibrations ----------
  // Calibrate camera: the reference tool to the camera, center, focus, center,
  // scale, center, then its head position becomes the camera reference.
  function calCamera() {
    var sv = INDX.sv();
    if (sv.cam_pos_x == null && !atCam()) {
      answer('First time: jog the reference tool T' + INDX.ref() + ' over the camera (Jog, or the Tools tab), then Calibrate the camera again.', true);
      return Promise.resolve();
    }
    return guard(calCameraJob);
  }
  function calCameraJob() {
    var sv = INDX.sv();
    if (sv.cam_pos_x == null && !atCam()) throw new Error('First time: jog the reference tool T' + INDX.ref() + ' over the camera (Jog, or the Tools tab), then try again.');
    var ref = INDX.ref();
    var get = (atCam() && activeTool() === ref) ? Promise.resolve()
      : sv.cam_pos_x == null ? run('INDX_CAM_HERE')
        : camStart(inDlg()).then(function () { return run('INDX_CAM_GOTO TOOL=' + ref + ' PROMPT=0'); });
    return get.then(function () { return sleep(500); }).then(function () {
      if (!atCam() || activeTool() !== ref) throw new Error('T' + ref + ' (the reference tool) is not at the camera (not homed? answer the dialog, then try again).');
      return waitForImage(20000);
    }).then(centreNozzle).then(focusSweep).then(centreNozzle).then(measureScale)
      .then(centreNozzle).then(function () { return findAnywhere(0); }).then(function (r) {
        if (!r.ok) throw new Error('Calibrate the camera: lost the nozzle at the end. ' + r.reason);
        var chk = calCheck();
        if (!chk.ok) throw new Error(chk.why);
        autoZoom(r);
        showToolResult(ref, r);
        answer('Camera calibrated: ' + cam.cal.mmPerPx.toFixed(4) + ' mm per pixel (kept with the camera settings). Save sets T' + ref + ' here as the reference; then Calibrate all tools.', false);
      });
  }
  // ---------- Automatic: Calibrate all tools / this tool ----------
  // The reference tool, the tools, the reference again after every
  // CAM_REF_EVERY tools; each offset is against the reference interpolated in
  // time (IndxVision.driftOffsets), for machine drift. The first reference
  // reading is a settle pass, discarded. [EL-UI-004] The reference is
  // measured in every run: a stored reference holds only until the next
  // homing [EL-UI-005]. Save writes its last reading and the offsets.
  // Steps: a reference reading more than CAM_REF_STEP (plus CAM_DRIFT_RATE per
  // minute) from the one before is read again on a fresh pickup: back where
  // it was, the pickup was an outlier; still moved, the camera moved and the
  // tools since the last good reference reading are read again. A second move or a third
  // disagreeing reading stops the run with nothing saved. CAM_REF_STEP is
  // the run's first-to-last limit: a bigger step is a fault on its own.
  var CAM_REF_EVERY = 4, CAM_REF_STEP = 0.02, CAM_DRIFT_RATE = 0.001;
  // No camera reference saved (a new setup clears cam_pos_x; the camera
  // scale stays in Moonraker's database, so calCheck still passes): every
  // INDX_CAM_GOTO would be refused. The camera is found first. [EL-CAL-022]
  function noRef() { return INDX.sv().cam_pos_x == null; }
  var NO_REF = 'Find the camera first: no camera reference is saved yet (a new setup clears it). ';
  function calAll(only) {
    var n = INDX.macro('TOOL_POSITIONS').tool_count || 0;
    var ref = INDX.ref();
    if (noRef()) { answer(NO_REF + 'Jog the reference tool T' + ref + ' over the camera (Jog, or the Tools tab), then Calibrate the camera and Save it as the reference.', true); return Promise.resolve(); }
    if (!calCheck().ok) { answer('Calibrate the camera (with the reference tool T' + ref + ') first. ' + calCheck().why, true); return Promise.resolve(); }
    if (n < 2) { answer('Only one tool configured: nothing to calibrate against the reference.', true); return Promise.resolve(); }
    return guard(function () { return calAllJob(only).then(function (got) { camLog(only, showAll(got), false); }); });
  }
  // '' when reference reading b is within CAM_REF_STEP plus the drift allowance of
  // reading a, else the step as text
  function camStep(a, b) {
    var lim = CAM_REF_STEP + CAM_DRIFT_RATE * Math.abs(b.at - a.at) / 60000, dx = b.x - a.x, dy = b.y - a.y;
    if (Math.abs(dx) <= lim && Math.abs(dy) <= lim) return '';
    function sg(v) { return (v >= 0 ? '+' : '\u2212') + Math.abs(v).toFixed(3); }
    return 'X ' + sg(dx) + ' Y ' + sg(dy) + ' mm';
  }
  // The measuring run of calAll, unguarded: resolves with the centers found
  // (got.steps: the steps of the reference, [{kind: outlier|moved, step}]).
  // only: one tool, or a list of tools. opts (the steps of the card):
  // onSegment(a, b, tools) at each reference reading b that agrees with the
  // one before it, a, with the tools read between them; onAside(t, why) when
  // a tool is set aside
  function calAllJob(only, opts) {
    opts = opts || {};
    var n = INDX.macro('TOOL_POSITIONS').tool_count || 0;
    var ref = INDX.ref();
    if (!calCheck().ok) throw new Error('Calibrate the camera (with the reference tool T' + ref + ') first. ' + calCheck().why);
    if (noRef()) throw new Error(NO_REF + 'Nothing was saved.');
    if (n < 2) throw new Error('Only one tool configured: nothing to calibrate against the reference.');
    // the reference first and last, the tools between, and the reference
    // again after every CAM_REF_EVERY tools
    var tools = [];
    if (Array.isArray(only)) tools = only.slice();
    else if (only != null) tools.push(only);
    else for (var i = 0; i < n; i++) { if (i !== ref) tools.push(i); }
    var label = tools.length === 1 && only != null ? 'Calibrate T' + tools[0] : Array.isArray(only) ? 'Measure the tools' : 'Calibrate all tools';
    var total = 2 + tools.length + Math.floor((tools.length - 1) / CAM_REF_EVERY);
    var got = [], steps = [], since = [], last = null, count = 0, skipped = [];
    // one visit: T to the camera, centered and read; the very first one (the
    // reference) is a settle pass, read again
    function visit(t, what) {
      check();
      count++;
      autoText(label + ': T' + t + (what ? ' ' + what : '') + ' (' + Math.min(count, total) + ' of ' + total + ').');
      return ((atCam() && activeTool() === t) ? Promise.resolve() : run('INDX_CAM_GOTO TOOL=' + t + ' PROMPT=0'))
        .then(function () { return sleep(500); })
        .then(function () {
          if (!atCam() || activeTool() !== t) throw new Error('T' + t + ' did not reach the camera (not homed? answer the dialog, then try again). Nothing was saved.');
          return waitForImage(20000);
        })
        .then(function () { return $('tool-focus').checked ? focusSweep() : null; })
        .then(centreNozzle)
        .then(function () { return findAnywhere(0); })
        .then(function (r) {
          // the settle pass: the first reading of the run is discarded, the
          // reference approached again (INDX_CAM_NUDGE comes in from the same
          // side every time) and read again
          if (count > 1 || !r.ok) return r;
          autoText(label + ': T' + t + ' again (the first reading settles the machine and is discarded).');
          return nudge(0, 0).then(centreNozzle).then(function () { return findAnywhere(0); });
        })
        .then(function (r) {
          if (!r.ok) throw softErr('T' + t + ': no nozzle found. ' + r.reason + ' Nothing was saved.');
          return posNow().then(function (pos) { return read(r, pos); });
        });
        function read(r, pos) {
          var p = xh(), d = V.pxToMm(cam.matrix, r.x - p.x, r.y - p.y);
          var e = r.ecc ? V.pxToMm(cam.matrix, r.ecc.x, r.ecc.y) : null;
          autoZoom(r);
          return { t: t, ref: t === ref, at: Date.now(), x: pos.x - d[0], y: pos.y - d[1], ecc: e ? Math.hypot(e[0], e[1]) : null };
        }
    }
    // A tool the camera cannot read (no nozzle found in its image: a soft
    // error, softErr) no longer ends the run: it is set aside with its
    // reason, for the person to center by hand, and the run goes on with the
    // next tool. Everything else still ends it with nothing saved: a stop, a
    // failed or refused INDX_CAM_GOTO (a failed pickup, a tool that may still
    // be on the head), a lost camera image, the focus sweep, a centering that
    // does not converge, and every reference reading. [EL-CAL-022]
    function tool(t, what) {
      return visit(t, what).then(function (g) {
        skipped = skipped.filter(function (s) { return s.t !== t; });
        got.push(g); since.push(g);
      }, function (e) {
        if (!e || !e.soft) throw e;
        skipped = skipped.filter(function (s) { return s.t !== t; });
        // the reason without its tool name and its 'Nothing was saved'
        var why = String(e.message || e).replace(/ Nothing was saved\.$/, '').replace(/^T\d+: /, '').replace(/\.+$/, '');
        skipped.push({ t: t, why: why });
        if (opts.onAside) opts.onAside(t, why);
        autoText(label + ': T' + t + ' set aside (' + why + '). Going on with the next tool.');
      });
    }
    // the tools read since the good reference reading a, held by b, which agrees
    function segment(a, b) {
      var tl = since;
      since = [];
      return a && tl.length && opts.onSegment ? opts.onSegment(a, b, tl) : null;
    }
    // a reference reading, checked against the one before it (see Steps)
    function refRead() {
      return visit(ref).then(function (g) {
        var bad = last ? camStep(last, g) : '';
        if (!bad) { var a = last; got.push(g); last = g; return segment(a, g); }
        // read again on a fresh pickup: another tool to the camera first
        var other = since.length ? since[since.length - 1].t : tools[0];
        autoText(label + ': T' + ref + ' (the reference) stepped ' + bad + ' since its last reading. Picking it up again to read it again.');
        total++;
        return run('INDX_CAM_GOTO TOOL=' + other + ' PROMPT=0').then(function () { return visit(ref, 'again'); }).then(function (g2) {
          if (!camStep(last, g2)) {
            var a2 = last;
            steps.push({ kind: 'outlier', step: bad });
            got.push(g2); last = g2;
            return segment(a2, g2);
          }
          var moved = steps.some(function (s) { return s.kind === 'moved'; });
          if (moved || camStep(g, g2)) throw new Error('The camera or its mount is moving: T' + ref + ' (the reference) stepped ' + bad + (moved ? ' for the second time in this run' : ' and read differently again') + '. Nothing was saved. Check the camera mount, then run it again.');
          // the camera moved and stayed: the tools since the last good
          // reading are read again against the new place
          steps.push({ kind: 'moved', step: bad });
          var redo = since;
          since = [];
          got = got.filter(function (x) { return redo.indexOf(x) < 0; });
          got.push(g, g2); last = g2;
          total += redo.length + (redo.length ? 1 : 0);
          var c = Promise.resolve();
          redo.forEach(function (x) { c = c.then(function () { return tool(x.t, 'again, after the camera moved'); }); });
          return c.then(function () { if (redo.length) return refRead(); });
        });
      });
    }
    // homed, level and the camera on the bed once, before the first visit:
    // no visit asks again [EL-CAL-025]
    var chain = camStart(inDlg()).then(refRead);
    tools.forEach(function (t, j) {
      chain = chain.then(function () { return tool(t); });
      if ((j + 1) % CAM_REF_EVERY === 0 && j < tools.length - 1) chain = chain.then(refRead);
    });
    return chain.then(refRead).then(function () { got.steps = steps; got.skipped = skipped; return got; });
  }
  function showAll(got) {
    var refs = got.filter(function (g) { return g.ref; }), meas = got.filter(function (g) { return !g.ref; });
    var a = refs[0], b = refs[refs.length - 1];
    // the reference saved: the reference tool's last reading, the newest
    var ref = { x: b.x, y: b.y }, drift = Math.hypot(b.x - a.x, b.y - a.y);
    var dofs = V.driftOffsets(refs, meas);
    var v = INDX.sv(), offs = {}, tb = $('all-table').tBodies[0], notes = [], fails = [], rows = [];
    // runFails: the camera or the reference itself is in doubt, so no tool's
    // result holds. toolFails: one tool's own problem; the other tools stand.
    var runFails = [], toolFails = {};
    function toolFail(t, why) { (toolFails[t] = toolFails[t] || []).push(why); }
    tb.textContent = '';
    function cell(tr, text) { var td = document.createElement('td'); td.textContent = text; tr.appendChild(td); }
    function sg(x) { return (x >= 0 ? '+' : '−') + Math.abs(x).toFixed(3); }
    meas.forEach(function (g, k) {
      var o = dofs[k];
      offs[g.t] = o;
      var ox = +v['t' + g.t + '_offset_x'] || 0, oy = +v['t' + g.t + '_offset_y'] || 0;
      rows.push({ t: g.t, x: o.x, y: o.y, was: v['t' + g.t + '_offset_x'] != null ? { x: ox, y: oy } : null });
      // INDX_CAM_SAVE_TOOL refuses more than 3 mm: the head was not at the reference spot
      if (Math.abs(o.x) > 3 || Math.abs(o.y) > 3) { fails.push('T' + g.t + ': ' + sg(o.x) + ' / ' + sg(o.y) + ' mm is more than 3 mm from the reference, so it was not at the reference spot'); toolFail(g.t, sg(o.x) + ' / ' + sg(o.y) + ' mm is more than 3 mm from the reference'); }
      var tr = document.createElement('tr');
      cell(tr, 'T' + g.t); cell(tr, sg(o.x) + ' / ' + sg(o.y)); cell(tr, sg(ox) + ' / ' + sg(oy)); cell(tr, sg(o.x - ox) + ' / ' + sg(o.y - oy));
      tb.appendChild(tr);
    });
    got.forEach(function (g) {
      if (g.ecc != null && g.ecc > 0.04 && (!g.ref || g === a)) {
        notes.push('T' + g.t + ' bore ' + g.ecc.toFixed(3) + ' mm off its face center (worn or damaged nozzle, or residue)');
        if (g.ref) runFails.push('T' + g.t + ' (the reference): bore ' + g.ecc.toFixed(3) + ' mm off its face center (worn or damaged nozzle, or residue)');
        else toolFail(g.t, 'bore ' + g.ecc.toFixed(3) + ' mm off its face center (worn or damaged nozzle, or residue)');
      }
    });
    var steps = got.steps || [], jumps = steps.filter(function (s) { return s.kind === 'moved'; }), outl = steps.filter(function (s) { return s.kind === 'outlier'; });
    // report camera jumps first; skip the generic drift warning when a jump explains the movement
    jumps.forEach(function (s) { runFails.push('T' + a.t + ' (the reference): the camera moved ' + s.step + ' during the run'); fails.unshift('T' + a.t + ' (the reference): the camera moved ' + s.step + ' during the run and stayed there. The tools around it were read again against the new place, but a camera that moves once can move again: check its mount'); });
    if (drift > 0.02 && jumps.length === 0) runFails.push('T' + a.t + ' (the reference) moved ' + drift.toFixed(3) + ' mm between its first and last visit');
    if (drift > 0.02 && jumps.length === 0) fails.unshift('T' + a.t + ' (the reference) moved ' + drift.toFixed(3) + ' mm between its first and last visit, more than 0.02 mm: something shifted during the run');
    var outText = outl.map(function (s) { return 'One T' + a.t + ' pickup read ' + s.step + ' off; read again it was back, so that pickup was left out.'; });
    fails = fails.concat(notes);
    // the tools the camera could not read: no measurement, nothing to save
    var skipped = got.skipped || [];
    skipped.forEach(function (sk) {
      fails.push('T' + sk.t + ': ' + sk.why);
      var tr = document.createElement('tr');
      cell(tr, 'T' + sk.t); cell(tr, 'not measured'); cell(tr, v['t' + sk.t + '_offset_x'] != null ? sg(+v['t' + sk.t + '_offset_x']) + ' / ' + sg(+v['t' + sk.t + '_offset_y']) : 'not set'); cell(tr, '');
      tb.appendChild(tr);
    });
    $('tool-result').hidden = false;
    $('all-table').hidden = false;
    $('tool-result-text').textContent = 'Center minus the reference T' + a.t + ', in mm. It moved ' + drift.toFixed(3) + ' mm between its first and last visit (each tool is taken against it interpolated to its own reading)' +
      (drift > 0.02 ? ' (more than 0.02: something shifted during the run, consider running it again)' : '') + '.' + (outText.length ? ' ' + outText.join(' ') : '') + (notes.length ? ' Nozzle check: ' + notes.join('; ') + '.' : '');
    pending = { kind: 'all', ref: ref, offs: offs };
    resState('unsaved');
    $('tool-save').disabled = false;
    // the words follow what was measured and what was set aside, one tool or
    // more, none measured at all [EL-CAL-022]
    function tlist(l) { return l.map(function (x) { return 'T' + x.t; }).join(', '); }
    var one = meas.length === 1;
    $('tool-save').textContent = !meas.length ? 'Save the camera reference' : one ? 'Save the T' + meas[0].t + ' offset' : skipped.length ? 'Save the measured offsets' : 'Save all offsets';
    var said = !meas.length ? 'No tool measured: ' + tlist(skipped) + (skipped.length > 1 ? ' were' : ' was') + ' set aside (no nozzle found).'
      : skipped.length ? tlist(meas) + (one ? ' was' : ' were') + ' measured against the reference T' + a.t + '; ' + tlist(skipped) + (skipped.length > 1 ? ' were' : ' was') + ' set aside (no nozzle found).'
      : one ? 'T' + meas[0].t + ' measured against the reference T' + a.t + '.' : 'All tools measured.';
    answer(said + ' Check the table, then Save, or Discard.', drift > 0.02 || skipped.length > 0);
    if (!(dlg && dlg.on)) $('tool-save').focus();
    // fails: every check that did not pass, each naming its tool
    return { ref: a.t, refXY: ref, drift: drift, rows: rows, offs: offs, fails: fails, runFails: runFails, toolFails: toolFails, skipped: skipped };
  }

  // ---------- the Automatic and Manual panels ----------
  var lastBarTool = null;
  function syncBar() {
    // the Manual tool follows the tool on the head when it changes
    var a = activeTool(), bar = $('bar-tool');
    if (a >= 0 && a !== lastBarTool) bar.value = String(a);
    lastBarTool = a;
    $('ov-tool').textContent = 'Calibrate T' + ($('auto-tool').value || 1);
  }
  INDX.onStatus(syncBar);
  $('auto-tool').addEventListener('change', syncBar);
  $('bar-go').addEventListener('click', function () { goTo(+$('bar-tool').value); });
  $('bar-measure').addEventListener('click', readOffset);
  $('ov-cal').addEventListener('click', calCamera);
  $('ov-tool').addEventListener('click', function () { calAll(+$('auto-tool').value); });
  $('auto-all').addEventListener('click', function () { calAll(); });

  // ---------- the camera view inside a printer dialog ----------
  // The camera XY dialogs (INDX_CAL_XY_CAMERA, the INDX_CAM_NUDGE prompt)
  // in this interface: the Camera tab's own view (the same canvas, crosshair and
  // finder, moved into the dialog while it is open and back afterwards), the
  // automatic calibration first, then a jog pad to do it by hand. app.js
  // decides which dialogs these are and calls INDX.camDialog.
  var DLG_STEPS = [0.1, 0.02];
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function btn(text, cls, fn) { var b = el('button', cls, text); b.type = 'button'; b.addEventListener('click', fn); return b; }
  function modeTag(text, manual) { return el('span', 'mode-tag' + (manual ? ' mode-tag-manual' : ''), text); }
  function sgn(x) { return (x >= 0 ? '+' : '−') + Math.abs(x).toFixed(3); }
  function curStep() { return dlg && dlg.on ? dlg.step : hnStep; }

  function dlgBuild() {
    var d = { on: false, step: DLG_STEPS[0], home: document.createComment('camera view') };
    d.box = el('div', 'cdlg');
    d.off = el('p', 'cdlg-off');
    d.off.append(el('span', '', 'The nozzle camera is off. '), btn('Switch the camera on', 'primary', function () {
      run('INDX_CAM_POWER ON=1').then(function () { return waitForImage(20000); }).then(dlgSync, function (e) { dlgSay(e.message, true); });
    }));
    d.slot = el('div', 'cdlg-view');
    var vb = el('div', 'cdlg-viewbar');
    vb.setAttribute('role', 'group');
    vb.setAttribute('aria-label', 'View');
    vb.append(btn('Zoom out', '', function () { zoomBy(0.8); }), btn('Zoom in', '', function () { zoomBy(1.25); }), btn('Center the view', '', centreView));
    d.status = el('p', 'cdlg-status hint');
    d.status.setAttribute('role', 'status');
    d.status.textContent = $('cam-status').textContent;
    d.read = el('div', 'cdlg-read');
    // Automatic, the first choice
    var au = el('section', 'cdlg-part cdlg-auto');
    var ah = el('h3');
    ah.append(modeTag('Automatic'), ' Finds, focuses and centers each tool against T' + INDX.ref() + '. The printer moves by itself. Saved by itself when every result passes its checks.');
    d.all = btn('Calibrate every tool automatically', 'primary', function () { dlgRun(null); });
    d.oneSel = el('select');
    d.oneSel.setAttribute('aria-label', 'Tool to calibrate automatically');
    d.one = btn('One tool automatically', 'auto', function () { dlgRun(+d.oneSel.value); });
    var pair = el('span', 'pair');
    pair.append(d.oneSel, d.one);
    d.stop = btn('Stop', 'stop', function () { cancel = true; dlgSay('Stopping after this step. Nothing is saved.', false); });
    // the same, one step at a time with its own buttons, on the Camera tab
    d.steps = busyOff(btn('Step by step on the Camera tab', '', function () {
      if (busy) return;
      INDX.run('_INDX_PROMPT_END', { refresh: false }).catch(function () {});
      $('tab-camera').click();
      if (W.rec) wizGoOn(); else wizStart('full');
      $('cam-wiz').scrollIntoView({ block: 'start' });
    }));
    var row = el('div', 'row');
    row.append(d.all, pair, d.steps, d.stop);
    d.prog = el('p', 'cdlg-prog');
    d.prog.setAttribute('role', 'status');
    d.prog.setAttribute('aria-live', 'polite');
    d.res = el('div', 'cdlg-res');
    // the camera choice, only where more than one usable camera exists [EL-UI-045]
    d.camSel = el('select');
    d.camSel.setAttribute('aria-label', 'Camera');
    d.camSel.addEventListener('change', function () {
      $('cam-select').value = d.camSel.value;
      pickCamera(+d.camSel.value, true);
    });
    d.camRow = el('p', 'hint');
    d.camRow.append(el('span', '', 'Camera: '), d.camSel);
    d.camRow.hidden = true;
    au.append(ah, d.camRow, row, d.prog, d.res);
    // By hand: the Camera tab's own orange arrows on the image (moved in
    // with the view; they step by the dialog's step), and right below the
    // image the step toggle and the automatic centering
    d.jog = el('div', 'cdlg-jog');
    d.jog.setAttribute('role', 'group');
    d.jog.setAttribute('aria-label', 'By hand: move the head at the camera');
    d.stepBtn = btn('', 'manual cdlg-step', function () { d.step = DLG_STEPS[(DLG_STEPS.indexOf(d.step) + 1) % DLG_STEPS.length]; stepLabel(); });
    function stepLabel() {
      d.stepBtn.textContent = 'Arrow step ' + d.step + ' mm';
      d.stepBtn.setAttribute('aria-label', 'Arrow step ' + d.step + ' mm per press. Press for ' + DLG_STEPS[(DLG_STEPS.indexOf(d.step) + 1) % DLG_STEPS.length] + ' mm.');
    }
    stepLabel();
    d.centre = btn('Find the nozzle and center it', 'auto', function () {
      guard(function () { return centreNozzle().then(function () { dlgSay('Nozzle centered on the crosshair. Check it, then save.', false); }); });
    });
    d.jog.append(d.stepBtn, d.centre);
    d.handNote = el('p', 'hint', 'By hand: pick a tool below. It goes to the camera on the safe route, then the orange arrows on the image move it.');
    // automatic above the image, jogging on and right below it
    d.box.append(d.off, au, d.slot, d.jog, d.status, d.read, d.handNote, vb);
    d.au = au;
    return d;
  }

  function dlgSay(t, warn) {
    if (!dlg) return;
    dlg.prog.textContent = t;
    dlg.prog.className = 'cdlg-prog' + (warn ? ' warn' : '');
  }

  function dlgRead() {
    if (!dlg || !dlg.on) return;
    var p = machinePos(), v = INDX.sv(), t = activeTool(), ref = INDX.ref(), lines = [];
    if (p) lines.push('Head X ' + p.x.toFixed(3) + ', Y ' + p.y.toFixed(3) + ', Z ' + p.z.toFixed(3) + (atCam() ? ', at the camera' : ''));
    if (p && atCam() && t >= 0 && v.cam_pos_x != null) {
      var ox = p.x - v.cam_pos_x, oy = p.y - v.cam_pos_y;
      if (t === ref) lines.push('T' + t + ' (the reference): ' + sgn(ox) + ', ' + sgn(oy) + ' mm from the saved camera reference');
      else lines.push('T' + t + ' offset so far: X ' + sgn(ox) + ', Y ' + sgn(oy) + ' mm (saved: ' + (v['t' + t + '_offset_x'] != null ? sgn(+v['t' + t + '_offset_x']) + ', ' + sgn(+v['t' + t + '_offset_y']) : 'not set') + ')');
    } else if (v.cam_pos_x == null) lines.push('No camera reference yet: T' + ref + ' sets it.');
    if (found && found.ok && cam.matrix && atCam() && src.w) {
      var dd = V.pxToMm(cam.matrix, found.x - src.w / 2, found.y - src.h / 2);
      lines.push('Nozzle found ' + Math.hypot(dd[0], dd[1]).toFixed(3) + ' mm from the crosshair');
    }
    var sig = lines.join('\n');
    if (dlg.read.getAttribute('data-sig') === sig) return;
    dlg.read.setAttribute('data-sig', sig);
    dlg.read.textContent = '';
    lines.forEach(function (l) { dlg.read.appendChild(el('span', 'cdlg-line', l)); });
  }

  // the dialog's camera choice follows the usable cameras and the one in use
  function dlgCamList() {
    if (!dlg) return;
    var d = dlg, sig = cams.map(function (c) { return c.uid || c.name; }).join('|');
    d.camRow.hidden = cams.length < 2;
    if (d.camSel.getAttribute('data-sig') !== sig) {
      d.camSel.setAttribute('data-sig', sig);
      d.camSel.textContent = '';
      cams.forEach(function (c, i) { var o = el('option', '', c.name); o.value = String(i); d.camSel.appendChild(o); });
    }
    var cur = $('cam-select').value;
    if (cur !== 'custom') d.camSel.value = cur;
    d.camSel.disabled = busy;
  }

  function dlgSync() {
    if (!dlg || !dlg.on) return;
    dlgCamList();
    var d = dlg, n = INDX.macro('TOOL_POSITIONS').tool_count || 0, ref = INDX.ref(), here = atCam();
    d.off.hidden = !(camDevice() && !camIsOn());
    var sig = n + ':' + ref;
    if (d.oneSel.getAttribute('data-sig') !== sig) {
      d.oneSel.setAttribute('data-sig', sig);
      d.oneSel.textContent = '';
      for (var i = 0; i < n; i++) { if (i !== ref) { var o = el('option', '', 'T' + i); o.value = i; d.oneSel.appendChild(o); } }
      var a = activeTool();
      if (a >= 0 && a !== ref) d.oneSel.value = String(a);
    }
    [d.all, d.one, d.oneSel].forEach(function (b) { b.disabled = busy || n < 2; });
    d.stop.hidden = !busy;
    d.handNote.hidden = here || d.kind === 'focus';
    d.jog.hidden = !here || d.kind === 'focus';
    d.stepBtn.disabled = d.centre.disabled = busy;
    // the dialog's own macro buttons wait while a run moves the head
    document.querySelectorAll('#prompt-groups button, #prompt-buttons button').forEach(function (b) { b.disabled = busy || nudging || !mr.connected; });
    // so do the hand-off list's and Find the camera: an INDX_CAM_GOTO never
    // lands in the middle of a run [EL-CAL-022]
    d.box.querySelectorAll('.cdlg-busyoff').forEach(function (b) { b.disabled = busy || nudging || !mr.connected; });
    dlgRead();
  }
  INDX.onStatus(dlgSync);
  function busyOff(b) { b.classList.add('cdlg-busyoff'); b.disabled = busy || !mr.connected; return b; }

  // The automatic run from the dialog: camera scale first when it is not
  // measured yet, then the tools; autosave when every check passes
  function dlgRun(only) {
    if (busy) return;
    dlg.res.textContent = '';
    var ref = INDX.ref();
    // no camera reference, and T<ref> not held at the camera: every
    // INDX_CAM_GOTO would be refused, so the camera is found first
    // (INDX_CAL_XY_CAMERA leads there) [EL-CAL-022]
    if (noRef() && !atCam()) {
      dlgSay(NO_REF + 'Find the camera: T' + ref + ' goes over it and that spot is saved as the reference. Then calibrate the tools.', true);
      var fr = el('div', 'row');
      fr.appendChild(busyOff(btn('Find the camera', 'primary', function () {
        if (busy) return;
        dlg.res.textContent = '';
        INDX.run('INDX_CAL_XY_CAMERA').catch(function () {});
      })));
      dlg.res.appendChild(fr);
      return;
    }
    if (only == null) { handoff = null; drawHandoff(); }
    guard(function () {
      var pre = Promise.resolve();
      if (!calCheck().ok || noRef()) {
        pre = pre.then(function () { autoText('The camera scale first, with T' + ref + ': center, focus, scale.'); return calCameraJob(); })
          .then(function () {
            // a first camera reference: the other tools are driven there
            if (noRef() && pending && pending.kind === 'one') {
              autoText('No camera reference yet: T' + ref + ' sets it, so the other tools can be driven there.');
              return savePending(pending);
            }
          });
      }
      return pre.then(function () { return calAllJob(only); }).then(function (got) {
        var res = showAll(got);
        // the camera or the reference in doubt: nothing holds, nothing saved
        if (res.runFails.length) {
          camLog(only, res, false);
          dlgResult(res);
          dlgSay('Not saved: the camera or the reference tool did not pass its check (below), so no tool\'s result holds.', true);
          return;
        }
        // every tool that passed is saved, with the reference (last, as
        // always); the others wait for the person, one by one (hand-off)
        var bad = {};
        res.skipped.forEach(function (sk) { bad[sk.t] = { t: sk.t, why: sk.why, off: null }; });
        Object.keys(res.toolFails).forEach(function (t) { bad[t] = { t: +t, why: res.toolFails[t].join('; '), off: res.offs[t] }; });
        var good = {};
        Object.keys(res.offs).forEach(function (t) { if (!bad[t]) good[t] = res.offs[t]; });
        var list = Object.keys(bad).map(function (t) { return bad[t]; }).sort(function (x, y) { return x.t - y.t; });
        autoText(!list.length ? 'Every check passed. Saving.' : Object.keys(good).length ? 'Saving the tools that passed and the camera reference.' : 'Saving the camera reference.');
        return savePending({ kind: 'all', ref: res.refXY, offs: good }).then(function (what) {
          if (only != null && handoff) mergeHandoff(only, list);
          else startHandoff(list);
          camLog(only, res, true);
          // the saves above (OFF_X) do not run the setup guide on: it runs
          // on from here, once, when no tool is left for the person
          handoffSettled();
          dlgResult(res, true);
          if (!list.length) dlgSay('Saved ' + what + '. Every check passed.', false);
          else dlgSay('Saved ' + what + '. ' + list.map(function (b) { return 'T' + b.t; }).join(', ') + (list.length > 1 ? ' need' : ' needs') + ' you: below.', true);
        });
      });
    });
  }

  // Each automatic camera run in the support log (full install), one line:
  // per tool pass, check (its own check failed) or aside (no nozzle found),
  // the reference's drift, the run-level checks that failed and whether it
  // was saved. The log keeps its own size. [EL-CAL-022]
  function camLog(only, res, saved) {
    if (!(INDX.state || {}).indx_clog) return;
    var r = res.rows.map(function (x) { return { t: x.t, c: res.toolFails[x.t] ? 'check' : 'pass' }; })
      .concat(res.skipped.map(function (x) { return { t: x.t, c: 'aside' }; }))
      .sort(function (a, b) { return a.t - b.t; }).map(function (x) { return x.t + ':' + x.c; });
    INDX.run('INDX_SUPPORT_LOG CAM_XY=1 ONE=' + (only != null ? 1 : 0) + ' REF=' + res.ref + ' DRIFT=' + res.drift.toFixed(4) +
      ' RUNFAIL=' + res.runFails.length + ' SAVED=' + (saved ? 1 : 0) + ' RES=' + (r.join(',') || 'none'), { refresh: false }).catch(function () {});
  }

  // The setup guide's XY check (_INDX_GUIDE_XY_CHECK: with every tool's
  // offset saved, the guide runs on), only while the guide is on [EL-CAL-022]
  INDX.watch('_INDX_GUIDE', 'on');
  function guideCheck() {
    if (!+INDX.macro('_INDX_GUIDE').on) return;
    INDX.run('_INDX_GUIDE_XY_CHECK', { refresh: false }).catch(function () {});
  }

  function dlgResult(res, saved) {
    var d = dlg.res;
    d.textContent = '';
    var tb = el('table', 'all-table');
    var hr = el('tr');
    ['Tool', 'X / Y vs T' + res.ref + ', mm', 'Saved before', 'Result'].forEach(function (h) { var th = el('th', '', h); th.scope = 'col'; hr.appendChild(th); });
    tb.appendChild(el('thead')).appendChild(hr);
    var body = tb.appendChild(el('tbody'));
    res.rows.forEach(function (r) {
      var tr = el('tr');
      var tf = res.toolFails && res.toolFails[r.t];
      tr.append(el('td', '', 'T' + r.t), el('td', 'mono', sgn(r.x) + ' / ' + sgn(r.y)), el('td', 'mono', r.was ? sgn(r.was.x) + ' / ' + sgn(r.was.y) : 'not set'),
        el('td', tf ? 'warn' : '', tf ? 'check failed: ' + tf.join('; ') : (saved ? 'saved' : 'passed')));
      body.appendChild(tr);
    });
    (res.skipped || []).forEach(function (sk) {
      var tr = el('tr');
      tr.append(el('td', '', 'T' + sk.t), el('td', 'mono', 'not measured'), el('td', 'mono', ''), el('td', 'warn', sk.why));
      body.appendChild(tr);
    });
    var wrap = el('div', 'table-wrap');
    wrap.appendChild(tb);
    d.appendChild(wrap);
    d.appendChild(el('p', 'hint', 'T' + res.ref + ' moved ' + res.drift.toFixed(3) + ' mm between its first and last visit.'));
    if (saved) { drawHandoff(); return; }
    if (res.runFails.length) {
      var ul = el('ul', 'cdlg-fails');
      res.runFails.forEach(function (f) { ul.appendChild(el('li', '', f)); });
      d.append(el('p', 'cdlg-failh', 'A check did not pass, so nothing was saved:'), ul);
      var row = el('div', 'row');
      row.append(btn('Run again', 'primary', function () { dlgRun(res.rows.length === 1 ? res.rows[0].t : null); }),
        btn('Save these offsets anyway', '', function () {
          if (!pending) return;
          // guarded: the save commands end their prompt, the dialog stays
          var p = pending;
          guard(function () { return savePending(p).then(function (what) { allSaved(p); dlgSay('Saved ' + what + '.', false); dlgResult(res, true); }); }, { still: true });
        }),
        btn('Discard', '', function () { pending = null; d.textContent = ''; dlgSay('Discarded. Nothing was saved.', false); }));
      d.appendChild(row);
    }
  }

  // ---------- hand-off: the tools an automatic run left for the person ----------
  // Each problem tool gets its own row: center it by hand (INDX_CAM_GOTO
  // BACK=1 drives it to the camera and opens the nudge dialog with its own
  // Save; that save brings the camera dialog back), try it automatically
  // again (a one-tool run), save the measured offset anyway (a tool whose
  // only problem was a check, within the 3 mm INDX_CAM_SAVE_TOOL takes), or
  // leave it for now. A row centered by hand is done when that tool's saved
  // offset changes. The list lives outside the dialog's result box, so it
  // survives the nudge dialog replacing the camera dialog and coming back.
  // Its buttons are off while a run is busy. Once no row is open the setup
  // guide's XY check runs, once. [EL-CAL-022]
  var handoff = null;
  function startHandoff(list) {
    var v = INDX.sv();
    handoff = list.length ? list.map(function (b) {
      return { t: b.t, why: b.why, off: b.off, before: [v['t' + b.t + '_offset_x'], v['t' + b.t + '_offset_y']], state: 'open' };
    }) : null;
  }
  // a one-tool run while the list is up: only that tool's row changes (a
  // tool not in the list that is left too joins it)
  function mergeHandoff(t, list) {
    var h = handoff.filter(function (x) { return x.t === t; })[0], b = list.filter(function (x) { return x.t === t; })[0];
    if (!h) {
      if (b) { var v = INDX.sv(); handoff.push({ t: b.t, why: b.why, off: b.off, before: [v['t' + b.t + '_offset_x'], v['t' + b.t + '_offset_y']], state: 'open' }); }
      return;
    }
    h.hand = false;
    if (b) { h.why = b.why; h.off = b.off; h.state = 'open'; }
    else h.state = 'saved';
  }
  function handoffOpen() { return !!handoff && handoff.some(function (h) { return h.state === 'open'; }); }
  // a whole result saved outside a dialog run (Save, Save these offsets
  // anyway): the rows it saved are done, then the guide's check if none is open
  function allSaved(p) {
    if (handoff) handoff.forEach(function (h) { if (h.state === 'open' && p.offs[h.t]) h.state = 'saved'; });
    handoffSettled();
  }
  // no row open any more: the guide's check, once per list
  function handoffSettled() {
    if (handoffOpen()) return;
    if (handoff) { if (handoff.checked) return; handoff.checked = true; }
    guideCheck();
  }
  // A saved offset that changed: the interface's own saves run while busy (and
  // set their rows themselves), so a change seen while idle is a save by
  // hand. Centered by hand from the list (INDX_CAM_GOTO BACK=1), that save
  // left the guide's check to this interface; saved any other way, the save ran
  // it itself.
  function handoffCheck() {
    if (!handoff || busy) return;
    var v = INDX.sv(), changed = false, mine = false;
    handoff.forEach(function (h) {
      if (h.state !== 'open') return;
      if (v['t' + h.t + '_offset_x'] !== h.before[0] || v['t' + h.t + '_offset_y'] !== h.before[1]) { h.state = 'saved'; changed = true; if (h.hand) mine = true; }
    });
    if (!changed) return;
    if (mine) handoffSettled();
    else if (!handoffOpen()) handoff.checked = true;
    drawHandoff();
  }
  INDX.onStatus(handoffCheck);
  function drawHandoff() {
    if (!dlg) return;
    var old = dlg.box.querySelector('.cdlg-handoff');
    if (old) old.remove();
    if (!handoff) return;
    var box = el('section', 'cdlg-handoff');
    var open = handoff.filter(function (h) { return h.state === 'open'; });
    box.appendChild(el('p', open.length ? 'cdlg-failh' : 'hint', !open.length ? 'Every tool the automatic run left is done.'
      : 'The automatic run saved the camera reference and every tool that passed. ' + (open.length > 1 ? 'These need you, one at a time:' : 'This one needs you:')));
    var ul = el('ul', 'cdlg-fails');
    handoff.forEach(function (h) {
      var li = el('li');
      li.appendChild(el('strong', '', 'T' + h.t + ': '));
      li.appendChild(document.createTextNode(h.state === 'saved' ? 'saved.' : h.state === 'left' ? 'left for now (its old offset stays).' : h.why + '.'));
      if (h.state === 'open') {
        var row = el('div', 'row');
        [
          btn('Center T' + h.t + ' by hand', 'primary', function () {
            if (busy) return;
            h.hand = true;
            dlgSay('T' + h.t + ' goes to the camera. Center it with the arrows (or Find the nozzle and center it), then use Centered: save the T' + h.t + ' offset.', false);
            // BACK=1: its save by hand brings the camera dialog back
            guard(function () { return run('INDX_CAM_GOTO TOOL=' + h.t + ' BACK=1'); }, { manual: true });
          }),
          btn('Try T' + h.t + ' automatically again', 'auto', function () { if (!busy) dlgRun(h.t); }),
          h.off && Math.abs(h.off.x) <= 3 && Math.abs(h.off.y) <= 3 ? btn('Save the measured offset anyway', '', function () {
            guard(function () {
              return INDX.run('INDX_CAM_SAVE_TOOL TOOL=' + h.t + ' OFF_X=' + h.off.x.toFixed(4) + ' OFF_Y=' + h.off.y.toFixed(4), { rethrow: true })
                .then(function () { h.state = 'saved'; handoffSettled(); drawHandoff(); dlgSay('Saved the T' + h.t + ' offset as measured.', false); });
            }, { still: true });
          }) : null,
          btn('Leave it for now', '', function () { if (busy) return; h.state = 'left'; handoffSettled(); drawHandoff(); })
        ].forEach(function (b) { if (b) row.appendChild(busyOff(b)); });
        li.appendChild(row);
      }
      ul.appendChild(li);
    });
    box.appendChild(ul);
    if (!open.length) handoff = null;
    dlg.res.after(box);
  }

  // Show the view in the dialog's container; app.js passes the container and
  // the kind of dialog: 'focus' (the camera just found by hand, no reference
  // yet: INDX_XY_LOCATE's Z dialog) shows the view only, its Z buttons are
  // the macro's; 'nudge' and 'pick' add the automatic run and the jog pad
  function dlgShow(container, kind) {
    if (!dlg) dlg = dlgBuild();
    dlg.kind = kind;
    dlg.au.hidden = kind === 'focus';
    // the focus dialog keeps its own Z buttons: no arrows on its image
    dlg.box.classList.toggle('cdlg-focus', kind === 'focus');
    if (dlg.box.parentNode !== container) { container.textContent = ''; container.appendChild(dlg.box); }
    if (!dlg.on) {
      viewer.parentNode.insertBefore(dlg.home, viewer);
      dlg.slot.appendChild(viewer);
      dlg.on = true;
      if (!busy) { dlgSay('', false); dlg.res.textContent = ''; }
      drawHandoff();
    }
    visible = true;
    if (!src.img && !src.bmp) startSource();
    else if (src.img && !src.img.naturalWidth && !(camDevice() && !camIsOn())) startSource();
    requestAnimationFrame(layout);
    dlgSync();
  }
  // closed: the user closed the dialog (a run stops after its current step);
  // otherwise another dialog took its place and a run carries on
  function dlgHide(closed) {
    if (!dlg || !dlg.on) return;
    if (dlg.home.parentNode) { dlg.home.parentNode.insertBefore(viewer, dlg.home); dlg.home.parentNode.removeChild(dlg.home); }
    dlg.on = false;
    visible = !$('panel-camera').hidden;
    if (closed && busy) { cancel = true; calText('Stopping after this step (the dialog was closed). Nothing is saved.'); }
    requestAnimationFrame(layout);
  }
  INDX.camDialog = {
    show: dlgShow,
    hide: dlgHide,
    // the steps on the Camera tab do what a camera dialog asks [EL-UI-051]
    take: wizTake,
    // keep the dialog open while its run works: the macros it calls end
    // their own prompts (_INDX_PROMPT_END)
    hold: function () { return !!(dlg && dlg.on && busy); }
  };

  // ---------- step by step [EL-UI-051] ----------
  // The card at the top of the Camera tab: one step at a time, each with its
  // own button. What comes next is js/camwiz.js (derive: the printer's state
  // and the kept record); here the steps are drawn and run. The record is in
  // Moonraker's database, namespace indx, key cam_wizard, so a reload or
  // another device goes on where it was. Nothing is sent again by itself:
  // after an error, a lost connection or a held up Klipper every step starts
  // over from its button, with a fresh look at the image, and never repeats
  // a relative move.
  var CW = window.IndxCamWiz;
  // this page, kept over a reload: who wrote the record last
  var SID = Date.now().toString(36) + Math.floor(Math.random() * 1e6).toString(36);
  try { SID = sessionStorage.getItem('indx.camwiz') || SID; sessionStorage.setItem('indx.camwiz', SID); } catch (e) { /* storage blocked */ }
  // on: the person works with the steps on this page. err, note: shown under
  // the step. hold: {until, text} a held up Klipper. z, side: the step down
  // or up and sideways; seen: the
  // nozzle was found in the image at this height; deepOk: lower than the
  // saved focus height was confirmed; low: the last sweep ended at its lower
  // edge; hand: the tool that is centered by hand; look: what the last look
  // at the image says; findEnd: when a find by hand ended with the camera
  // saved
  function wizNew(rec) { return { rec: rec, on: !!rec, err: '', note: '', hold: null, z: 1, side: 1, seen: false, deepOk: false, low: false, hand: -1, findEnd: 0, look: '', allOpen: false }; }
  var W = wizNew(null);
  // when the printer last stood still, or ran a step of this page
  var idleAt = 0;
  INDX.watch('_INDX_CFG_HOME', 's');
  INDX.watch('INDX_CAM_SET_REF', 'fresh');
  INDX.watch('INDX_XY_LOCATE', 'active');
  INDX.watch('INDX_XY_LOCATE', 'what');

  function levelled() {
    // the section the printer has (_INDX_LEVEL takes the same order); none: level
    var l = ['quad_gantry_level', 'z_tilt_ng', 'z_tilt'].map(function (k) { return (INDX.state[k] || {}).applied; }).filter(function (v) { return v !== undefined; });
    return !l.length || !!l[0];
  }
  function isHomed() { return ((INDX.state.toolhead || {}).homed_axes || '').length === 3; }
  // the camera reference was saved since the last homing
  // (fresh: another number with each save). Every change of the homed axes
  // ends it here too, whatever homed them: a reference counts again only with
  // the next save's number [EL-CAL-031]
  var homedWas = null, refLost = 0;
  function refNo() { return +INDX.macro('INDX_CAM_SET_REF').fresh || 0; }
  INDX.onStatus(function () {
    var h = (INDX.state.toolhead || {}).homed_axes, n = refNo();
    if (h == null) return;
    if (!n) refLost = 0;
    if (homedWas !== null && h !== homedWas && n) refLost = n;
    homedWas = h;
  });
  function refFresh() { return isHomed() && !!refNo() && refNo() !== refLost; }
  function finding() { var l = INDX.macro('INDX_XY_LOCATE'); return !!+l.active && l.what === 'cam'; }
  function wizP() {
    var p = machinePos(), st = (INDX.state.print_stats || {}).state;
    return {
      ready: mr.connected && (INDX.state.webhooks || {}).state === 'ready', printing: st === 'printing' || st === 'paused',
      moving: !busy && (INDX.state.idle_timeout || {}).state === 'Printing' && Date.now() - idleAt > 1500,
      homed: isHomed(), level: levelled(), on: +INDX.sv().cam_on_bed === 1, finding: finding(),
      atCam: atCam(), refOn: activeTool() === INDX.ref(), z: p ? p.z : null, fresh: refFresh()
    };
  }
  function wizPut(patch) {
    if (!W.rec) return;
    Object.keys(patch || {}).forEach(function (k) { W.rec[k] = patch[k]; });
    W.rec.at = Date.now(); W.rec.by = SID;
    if (mr.connected) mr.dbSet('cam_wizard', W.rec).catch(function () {});
  }
  function wizSay(t) { if ($('cw-say').textContent !== t) $('cw-say').textContent = t; }
  function wizStart(mode) {
    if (busy) return;
    W = wizNew(CW.newRecord(mode, SID, Date.now()));
    wizSay(''); wizPut(); wizDraw(true);
  }
  // Take up the kept record, as it is now: another device may have gone on
  function wizGoOn() {
    if (busy) return Promise.resolve();
    return mr.dbGet('cam_wizard').catch(function () { return null; }).then(function (r) {
      var rec = CW.readRecord(r) || W.rec;
      W = wizNew(rec);
      wizPut(); wizDraw(true);
    });
  }
  function wizOver(text) {
    W = wizNew(null); W.note = text || '';
    wizSay('');
    if (mr.connected) mr.dbSet('cam_wizard', null).catch(function () {});
    wizDraw(true);
  }

  // One job of the steps: guarded like every run here, its errors shown in
  // the card under the step it belongs to
  function wizJob(job, opts) {
    if (busy) return Promise.resolve();
    W.err = ''; W.note = ''; wizSay('');
    var p = guard(function () { return Promise.resolve().then(job).then(function () { wizSay(W.look); W.look = ''; }, wizFail); }, Object.assign({ say: 'Automatic run in progress. Stop ends it after the current step.' }, opts));
    wizDraw();
    return Promise.resolve(p).then(function () { if (!opts || !(opts.still || opts.manual)) answer('The steps above say how it went.', false); wizDraw(true); });
  }
  function wizFail(e) {
    var m = String((e && e.message) || e), h = CW.isHold(m), saved = W.rec && Object.keys(W.rec.tools).some(function (t) { return W.rec.tools[t].state === 'saved'; });
    wizSay('');
    if (h) { W.hold = { until: Date.now() + h.wait * 1000, text: m.replace(/^!!\s*/, '') }; wizTick(); return; }
    if (m === 'cancelled') W.note = 'Stopped. The button takes this step up again.';
    else if (e && e.offline) W.err = 'The connection to the printer was lost. Nothing is sent again by itself. Once it is back, the button takes this step up again.';
    else W.err = m.replace(/ Nothing was saved\.$/, saved ? ' The tools saved so far stay saved.' : ' Nothing was saved.');
  }
  // the countdown of a held up Klipper: redrawn each second, then the way on
  function wizTick() {
    if (!W.hold) return;
    wizDraw();
    if (Date.now() < W.hold.until) setTimeout(wizTick, 1000);
  }

  // After a find by hand the steps do what its last dialogs ask
  // for (bring it into focus, center it, the list of tools): no dialog over
  // them (app.js showPrompt), closed on the other screens too, so none is
  // left open. Any other camera dialog is what a person asked for
  function wizTake(kind) {
    if (!W.on || !W.rec || !(finding() || Date.now() - W.findEnd < 10000) || $('panel-camera').hidden || (dlg && dlg.on)) return false;
    if (kind === 'pick' && !finding()) W.findEnd = 0;   // the last of them
    INDX.run('_INDX_PROMPT_END', { refresh: false }).catch(function () {});
    setTimeout(function () { wizDraw(true); }, 300);
    return true;
  }

  // ---- what each step runs ----
  function wizHome() {
    return wizJob(function () {
      autoText('Homing and levelling.');
      return run('INDX_CAM_START OFF=1 HOME=1 PROMPT=0').then(function () { return sleep(600); }).then(function () {
        if (!isHomed()) throw new Error('The printer is not homed yet. Look at its message, then try again.');
        // homed and still not level: this printer skips its levelling (its
        // points, or switched off), so the steps do not wait for it
        wizPut({ step: 2, nolevel: !levelled() });
        autoText('');
      });
    }, { still: true });
  }
  function wizCamOn() { return wizJob(function () { return run('INDX_CAM_ON_BED').then(function () { return sleep(300); }).then(function () { wizPut({ step: 3 }); }); }, { still: true }); }
  function wizArrived() {
    if (!atCam() || activeTool() !== INDX.ref()) throw new Error('T' + INDX.ref() + ' did not reach the camera. Look at the printer\'s message, then try again.');
    W.seen = false; W.low = false; W.deepOk = false; W.z = 1;
    wizPut({ step: 4, coarseZ: null, focusZ: null });
    return waitForImage(20000).then(afterMove).then(wizLook);
  }
  function wizReach() {
    return wizJob(function () {
      autoText('T' + INDX.ref() + ' goes over the camera and stops above it.');
      return run('INDX_CAM_GOTO TOOL=' + INDX.ref() + ' PROMPT=0 HIGH=1').then(function () { return sleep(500); }).then(wizArrived);
    }, { manual: true });
  }
  // the dialogs of the find lead through it; the steps go on once the tool is
  // back over the camera
  function wizFind() {
    return wizJob(function () { wizPut({ step: 3 }); return run('INDX_XY_LOCATE WHAT=cam'); }, { still: true });
  }

  // one look at the whole image: the nozzle in it or not (nothing moves; no
  // image is no error here, the person sees it)
  function wizLook() {
    function one(wait) {
      return grabGray(wait).then(function (f) {
        if (src.w !== f.w || src.h !== f.h) { src.w = f.w; src.h = f.h; layout(); }
        return V.findNozzle(f.gray, f.w, f.h, { x: 0, y: 0, w: f.w, h: f.h }, { dark: cam.polarity !== 'bright' });
      });
    }
    return one(250).then(function (a) {
      return a.ok ? one(0).then(function (b) { return b.ok && V.agree([a, b], src.h).length ? b : { ok: false }; }) : a;
    }).then(function (r) {
      if (r.ok) { if (!W.seen) W.z = 0.2; found = r; ringShow(); }
      W.seen = r.ok;
      draw();
      W.look = r.ok ? 'A nozzle is found in the image.' : 'No nozzle is found in the image at this height.';
    }, function () { W.seen = false; });
  }
  function askDeep() {
    return INDX.confirmDialog('Lower than the saved focus height?', 'The camera was in focus at Z ' + (+INDX.sv().cam_pos_z).toFixed(1) + ' last time. Lower is right only when the camera stands lower now or is another one. INDX cannot feel the camera: look at the gap.', 'There is a gap: go lower')
      .then(function (ok) { if (ok) W.deepOk = true; return ok; });
  }
  // one press, one step: the job holds the buttons until the move has ended
  function wizZ(d) {
    var p = wizP();
    if (busy || p.z == null) return Promise.resolve();
    var s = CW.zStep(p.z, d, INDX.sv());
    return (s.deep && !W.deepOk ? askDeep() : Promise.resolve(true)).then(function (ok) {
      if (!ok) return;
      W.low = false;
      return wizJob(function () {
        return (d < 0 ? freshImage() : Promise.resolve()).then(function () { return run('INDX_CAM_Z DZ=' + d + (s.deep ? ' DEEP=1' : '')); })
          .then(function () { return live && isMjpeg() ? null : refreshSnapshot(); }).then(wizLook);
      }, { manual: true });
    });
  }

  // The camera stands beside the nozzle: sideways above it, one press one move.
  // INDX_CAM_SHIFT goes up for it and stays up, so Down follows again
  function wizSide(dx, dy) {
    return wizJob(function () {
      W.low = false;
      wizPut({ step: 4, coarseZ: null, focusZ: null });
      return run('INDX_CAM_SHIFT DX=' + dx + ' DY=' + dy).then(function () { return live && isMjpeg() ? null : refreshSnapshot(); }).then(wizLook);
    }, { manual: true });
  }

  // Focus from here: sweeps of 0.5 mm down and up. Sharpest at the upper edge:
  // again from there, by itself. At the lower edge: only with a press
  function wizSweep(n) {
    return focusSweep().then(function (f) {
      if (f.flat && !f.edge) { wizPut({ step: 4 }); throw new Error('The image is about as sharp at every height of the sweep, so the focus is not near here. Lower or raise T' + INDX.ref() + ' until its tip gets clearly sharper, then focus again.'); }
      if (f.edge > 0 && n < 4) { autoText('Still sharper higher up: another sweep from there.'); return wizSweep(n + 1); }
      if (f.edge > 0) throw new Error('The image gets sharper all the way up. Raise T' + INDX.ref() + ' by hand until the tip is sharp, then focus again.');
      return f;
    });
  }
  function wizFocus() {
    return wizJob(function () {
      W.low = false;
      autoText('Finding the sharpest height.');
      return posNow().then(function (p) { wizPut({ step: 5, coarseZ: p.z, focusZ: null }); return findAnywhere(300); }).then(function (r) {
        if (!r.ok) { wizPut({ step: 4 }); throw new Error('No nozzle is found in the image yet. Raise or lower T' + INDX.ref() + ' until its tip shows, then focus again. ' + r.reason); }
        return wizSweep(0);
      }).then(function (f) {
        wizPut({ coarseZ: f.z });
        if (f.edge < 0) {
          if (f.floor) throw new Error('The sharpest height is at the Z floor, as low as the nozzle may go. Raise the camera a little, then focus again.');
          W.low = true;
          return;
        }
        wizPut({ step: 6, focusZ: f.z });
        return wizCenterJob();
      });
    });
  }

  // The scale kept with the camera settings still fits: one 0.2 mm move in X
  // and back. Turned, another lens or height: forgotten, measured again
  function scaleCheck() {
    if (!calCheck().ok) { cam.matrix = null; return Promise.resolve(false); }
    var a, S = 0.2;
    return findAnywhere().then(function (r) { if (!r.ok) throw new Error('No nozzle is found in the image. ' + r.reason); a = r; return nudge(S, 0); })
      .then(function () { return findAnywhere(); })
      .then(function (b) {
        return nudge(-S, 0).then(function () {
          var ok = b.ok && CW.scaleHolds(cam.matrix, [b.x - a.x, b.y - a.y], [S, 0]);
          if (!ok) { cam.matrix = null; calText('The camera scale does not fit this camera any more: it is measured again.'); }
          return ok;
        });
      });
  }
  // The image shift per mm of X and Y: from the kept scale, else from two
  // moves of P mm (0.1 first), longer ones when the nozzle hardly moves in the
  // image, and refused when they do not look as two moves at right angles do
  // (camwiz.js probe): what is worked out from it is a move of many mm
  function perMm(r0, P) {
    if (calCheck().ok) return Promise.resolve(V.inv2(cam.matrix));
    P = P || 0.1;
    var a, b;
    function look(r) { if (!r.ok) throw softErr('The nozzle was lost after a ' + P + ' mm move. ' + r.reason); return r; }
    return nudge(P, 0).then(function () { return findAnywhere(); }).then(function (r) { a = look(r); return nudge(-P, P); })
      .then(function () { return findAnywhere(); }).then(function (r) { b = look(r); return nudge(0, -P); })
      .then(function () {
        var J = [[(a.x - r0.x) / P, (b.x - r0.x) / P], [(a.y - r0.y) / P, (b.y - r0.y) / P]], s = CW.probe(J, P);
        if (s.next) return findAnywhere().then(function (r) { return perMm(look(r), s.next); });
        if (s.why) throw new Error(s.why);
        return J;
      });
  }
  // Near enough to the middle of the image for the nudges (3 mm around where
  // the head came down). Farther off, where the camera was moved: there above
  // the camera, down to the same height, and a look that the nozzle moved in
  // the image as it should [EL-UI-052]
  function wizTowards() {
    var J = null, first = true;
    function look() {
      check();
      return findAnywhere().then(function (r) {
        if (!r.ok) throw new Error('No nozzle is found in the image. ' + r.reason);
        return (J ? Promise.resolve(J) : perMm(r)).then(function (j) {
          J = j;
          var px = [src.w / 2 - r.x, src.h / 2 - r.y], d = CW.toMiddle(J, px);
          if (!d) throw new Error('The nozzle did not move in the image with the head. Is it the nozzle that is found? Clean the tip and look at the light, then try again.');
          if (!d.far) return;
          if (!first) throw new Error('The nozzle is still ' + Math.hypot(d.x, d.y).toFixed(1) + ' mm from the middle of the image. Look at what is found there, then try again.');
          first = false;
          autoText('The camera stands ' + Math.hypot(d.x, d.y).toFixed(1) + ' mm away: T' + INDX.ref() + ' goes up, over it and down again.');
          var deep = CW.deepAt(machinePos().z, INDX.sv());
          return (deep && !W.deepOk ? askDeep() : Promise.resolve(true)).then(function (ok) {
            if (!ok) throw new Error('cancelled');
            return freshImage();
          }).then(function () { return run('INDX_CAM_SHIFT DX=' + d.x.toFixed(3) + ' DY=' + d.y.toFixed(3) + ' BACK=1' + (deep ? ' DEEP=1' : '')); }).then(function () { return findAnywhere(); }).then(function (b) {
            if (!b.ok || !CW.moveFits(Math.hypot(px[0], px[1]), Math.hypot(src.w / 2 - b.x, src.h / 2 - b.y))) throw new Error('The nozzle is not where it should be in the image after the move, so it was not the nozzle that was found, or the camera moved. Nothing more moves. Look at the image and the gap, then try again.');
            return look();
          });
        });
      });
    }
    return look();
  }
  function wizCenterJob() {
    var ref = INDX.ref();
    autoText('Centering T' + ref + ' and measuring the camera scale.');
    return scaleCheck().then(wizTowards).then(centreNozzle).then(measureScale).then(centreNozzle).then(function () { return findAnywhere(0); }).then(function (r) {
      if (!r.ok) throw new Error('The nozzle was lost at the end. ' + r.reason);
      var chk = calCheck();
      if (!chk.ok) throw new Error(chk.why);
      autoZoom(r);
      return wizSaveRef(r);
    });
  }
  function wizSaveRef(r) { return posNow().then(function (p) { return wizSaveRefAt(r, p); }); }
  function wizSaveRefAt(r, p) {
    var sv = INDX.sv(), d = V.pxToMm(cam.matrix, r.x - src.w / 2, r.y - src.h / 2), x = p.x - d[0], y = p.y - d[1];
    var far = !finding() && sv.cam_pos_x != null && (Math.abs(x - sv.cam_pos_x) > 3 || Math.abs(y - sv.cam_pos_y) > 3);
    var moved = W.rec.mode === 'moved', was = sv.cam_pos_x != null ? { x: +sv.cam_pos_x, y: +sv.cam_pos_y } : null;
    far = far || (moved && !finding());
    return run('INDX_CAM_SET_REF' + (far ? ' MOVED=1' : '') + ' DX=' + d[0].toFixed(4) + ' DY=' + d[1].toFixed(4)).then(function () { return sleep(500); }).then(function () {
      var n = INDX.macro('TOOL_POSITIONS').tool_count || 0, tools = W.rec.tools;
      if (!moved) for (var i = 0; i < n; i++) if (i !== INDX.ref() && !tools[i]) tools[i] = { state: 'open' };
      wizPut({ step: 7, tools: tools });
      W.note = 'The camera position is saved with T' + INDX.ref() + (moved && was ? ': ' + xyText({ x: x - was.x, y: y - was.y }) + ' mm from the old one. The tool offsets stay as they are' : '') + '.';
    });
  }

  // The tools, saved at every reference reading that agrees with the one
  // before: a run that ends early keeps what it has. The reference is saved
  // last, as everywhere here
  function wizTools(list) {
    if (!list.length) return Promise.resolve();
    return wizJob(function () {
      W.hand = -1;
      return calAllJob(list, { onSegment: wizSegment, onAside: function (t, why) { wizTool(t, { state: 'aside', why: why }); } }).then(function (got) {
        var moved = (got.steps || []).filter(function (s) { return s.kind === 'moved'; });
        if (moved.length) W.note = 'The camera moved once during the run (' + moved[0].step + '). The tools around it were read again and hold, but check the camera mount.';
        return wizRowsDone();
      });
    });
  }
  // One tool measured against the new camera position, to see that its offset
  // still holds: shown beside the saved one, saved only with its own button
  function wizCheckOne(t) {
    return wizJob(function () {
      return calAllJob([t], {
        onSegment: function (a, b, meas) { var o = V.driftOffsets([a, b], meas)[0]; wizTool(t, { state: 'checked', off: { x: +o.x.toFixed(4), y: +o.y.toFixed(4) }, was: savedOffset(t) }); },
        onAside: function (k, why) { wizTool(k, { state: 'aside', why: why }); }
      });
    });
  }
  function wizTool(t, o) { var tools = W.rec.tools; tools[t] = o; wizPut({ tools: tools }); wizDraw(); }
  function savedOffset(t) {
    var v = INDX.sv(), x = v['t' + t + '_offset_x'], y = v['t' + t + '_offset_y'];
    return x != null && y != null ? { x: +x, y: +y } : null;
  }
  function saveOffset(t, o) { return run('INDX_CAM_SAVE_TOOL TOOL=' + t + ' OFF_X=' + (+o.x).toFixed(4) + ' OFF_Y=' + (+o.y).toFixed(4)); }
  function wizSegment(a, b, meas) {
    var off = V.driftOffsets([a, b], meas), job = Promise.resolve();
    meas.forEach(function (g, k) {
      var o = { x: +off[k].x.toFixed(4), y: +off[k].y.toFixed(4) }, was = savedOffset(g.t), why = '';
      if (Math.abs(o.x) > 3 || Math.abs(o.y) > 3) why = 'more than 3 mm from T' + INDX.ref() + ', so it was not at the reference spot';
      else if (g.ecc != null && g.ecc > 0.04) why = 'its bore is ' + g.ecc.toFixed(3) + ' mm off the middle of its face (a worn or damaged nozzle, or residue)';
      if (why) { wizTool(g.t, { state: 'check', why: why, off: o, was: was }); return; }
      job = job.then(function () { return saveOffset(g.t, o); }).then(function () { wizTool(g.t, { state: 'saved', off: o, was: was }); });
    });
    return job.then(function () { return run('INDX_CAM_SET_REF X=' + b.x.toFixed(4) + ' Y=' + b.y.toFixed(4)); });
  }
  // no tool left for the run or the person: the head leaves the camera
  function wizRowsDone() {
    if (W.rec.mode !== 'moved' && (CW.openTools(W.rec).length || CW.waiting(W.rec).length)) return;
    W.hand = -1;
    wizPut({ step: 8 });
    return atCam() ? run('INDX_CAM_LEAVE').then(function () { return sleep(300); }) : null;
  }
  function wizHand(t) {
    return wizJob(function () {
      return run('INDX_CAM_GOTO TOOL=' + t + ' PROMPT=0').then(function () { return sleep(500); }).then(function () {
        if (!atCam() || activeTool() !== t) throw new Error('T' + t + ' did not reach the camera.');
        W.hand = t;
        return waitForImage(20000).then(afterMove);
      });
    }, { manual: true });
  }
  function wizHandSave(t) {
    return wizJob(function () {
      var was = savedOffset(t);
      if (!atCam() || activeTool() !== t) throw new Error('T' + t + ' is not at the camera any more: press By hand again.');
      // without OFF_X and OFF_Y the printer takes the place the head is at
      // when it runs, after every arrow press [EL-UI-053]
      return run('INDX_CAM_SAVE_TOOL TOOL=' + t + ' GUIDE=0').then(function () { return sleep(500); }).then(function () {
        var o = savedOffset(t);
        W.hand = -1; wizTool(t, { state: 'saved', off: o, was: was }); return wizRowsDone(); });
    }, { manual: true });
  }
  function wizSaveMeasured(t) {
    var o = W.rec.tools[t].off, was = W.rec.tools[t].was;
    return wizJob(function () { return saveOffset(t, o).then(function () { wizTool(t, { state: 'saved', off: o, was: was }); return W.rec.mode === 'moved' ? null : wizRowsDone(); }); }, { still: true });
  }
  function wizLeaveTool(t) { return wizJob(function () { W.hand = -1; wizTool(t, { state: 'left' }); return wizRowsDone(); }, { still: true }); }
  function wizLeave() { return wizJob(function () { return run('INDX_CAM_LEAVE').then(function () { return sleep(300); }); }, { still: true }); }
  function wizCamOff() {
    return wizJob(function () {
      return run('INDX_CAM_OFF_BED').then(function () {
        var t = W.rec.tools, of = function (s) { return Object.keys(t).filter(function (k) { return t[k].state === s; }).map(function (k) { return 'T' + k; }); };
        var left = of('left');
        wizOver('Done. ' + (W.rec.mode === 'moved' ? 'The new camera position is saved, the tool offsets stay as they were' + (of('saved').length ? ', but for ' + of('saved').join(', ') : '') + '.' : of('saved').length ? 'Saved: ' + of('saved').join(', ') + '.' : 'The camera position is saved.') + (left.length ? ' Left as before: ' + left.join(', ') + '.' : ''));
        guideCheck();
      });
    }, { still: true });
  }
  function wizRestart() {
    return INDX.confirmDialog('Restart the firmware?', 'The machine is not homed afterwards, and the camera comes off the bed before it homes again. The tools that are saved stay saved.', 'Restart').then(function (ok) {
      if (!ok) return;
      INDX.run('FIRMWARE_RESTART', { refresh: false }).catch(function () {});
      W.hold = null; wizDraw(true);
    });
  }

  // ---- drawing ----
  function wizBtn(key, text, cls, fn, off) {
    var b = btn(text, cls, fn);
    b.setAttribute('data-k', key);
    b.disabled = !!off;
    return b;
  }
  function wizRow() { var r = el('div', 'row'); [].slice.call(arguments).forEach(function (b) { if (b) r.appendChild(b); }); return r; }
  function xyText(o) { return 'X ' + sgn(+o.x) + ' Y ' + sgn(+o.y); }
  var wizSig = '';
  function wizDraw(force) {
    var box = $('cw-body'), p = wizP(), rec = W.rec, cur = rec ? CW.derive(rec, p) : 0, left = W.hold ? Math.max(0, Math.ceil((W.hold.until - Date.now()) / 1000)) : 0;
    var sv = INDX.sv();
    var sig = JSON.stringify([p.ready, p.printing, p.moving, p.homed, p.on, p.finding, p.atCam, p.refOn, p.fresh, p.z == null ? 0 : p.z.toFixed(2), cur, !!busy, nudging, left, W.on, W.err, W.note, W.z, W.side, W.seen, W.low, W.hand, !!INDX.headUncertain(), rec && [rec.mode, rec.tools], sv.cam_pos_x, sv.cam_pos_z, sv.cam_clear_z, INDX.ref(), mr.connected]);
    if (!force && sig === wizSig) return;
    wizSig = sig;
    var had = document.activeElement && box.contains(document.activeElement) ? document.activeElement.getAttribute('data-k') : null;
    box.textContent = '';
    // the image beside the step (on a phone above it) while the tool is at
    // the camera: the gap and the tip are watched while the buttons are pressed
    var look = W.on && cur >= 3 && cur <= 7 && p.atCam, panel = $('panel-camera');
    if (panel.classList.contains('cam-look') !== look) { panel.classList.toggle('cam-look', look); layout(); }
    if (!rec || cur === CW.DONE) wizIntro(box, p);
    else if (!W.on) wizResume(box, p, cur);
    else wizStep(box, p, cur, left);
    if (had) { var f = box.querySelector('[data-k="' + had + '"]:not([disabled])') || box.querySelector('button:not([disabled])'); if (f) f.focus(); }
  }
  function wizOff(p) { return !!busy || nudging || !p.ready || p.printing || p.moving; }
  function wizWhyOff(box, p) {
    var t = !mr.connected ? 'No connection to the printer. The steps go on once it is back.' : !p.ready ? 'Klipper is not ready.' : p.printing ? 'Not while a print runs or is paused.' : p.moving ? 'The printer is still moving. Wait until it stands still.' : '';
    if (t) box.appendChild(el('p', 'cw-why', t));
  }
  function wizIntro(box, p) {
    box.appendChild(el('p', '', 'Measures the XY offset of every tool against T' + INDX.ref() + '. It homes and levels first, says when the camera goes on the bed and when it comes off, and saves each tool once its check passes. The nozzle tips must be clean and well lit.'));
    if (W.note) box.appendChild(el('p', 'cw-note', W.note));
    wizWhyOff(box, p);
    var known = INDX.sv().cam_pos_x != null;
    box.appendChild(wizRow(wizBtn('start', 'Start step by step', 'primary', function () { wizStart('full'); }, wizOff(p)),
      known ? wizBtn('moved', 'Camera moved', '', function () { wizStart('moved'); }, wizOff(p)) : null));
    if (known) box.appendChild(el('p', 'hint', 'Camera moved: finds T' + INDX.ref() + '\'s new spot over the camera. The tool offsets stay.'));
  }
  function wizResume(box, p, cur) {
    box.appendChild(el('p', '', 'You stopped at step ' + cur + ' of 8, ' + CW.steps(W.rec.mode)[cur - 1].mark + (W.rec.mode === 'moved' ? ' (camera moved).' : '.')));
    if (CW.elsewhere(W.rec, SID, Date.now())) box.appendChild(el('p', 'cw-err', 'Another page or device used these steps less than a minute ago. Go on from one at a time.'));
    wizWhyOff(box, p);
    box.appendChild(wizRow(wizBtn('goon', 'Go on', 'primary', wizGoOn, !mr.connected || busy), wizBtn('over', 'Start over', '', function () { wizStart(W.rec.mode); }, wizOff(p)), wizBtn('drop', 'Close it', '', function () { wizOver(''); }, busy || !mr.connected)));
  }
  function wizStep(box, p, cur, left) {
    var ref = 'T' + INDX.ref(), off = wizOff(p), rec = W.rec;
    box.appendChild(el('h3', 'cw-now', 'Step ' + cur + ' of 8: ' + CW.steps(rec.mode)[cur - 1].mark));
    var b = el('div', 'cw-do');
    box.appendChild(b);
    if (W.hold) wizHold(b, left);
    else {
      [null, wizD1, wizD2, wizD3, wizD4, wizD5, wizD6, wizD7, wizD8][cur](b, p, off, ref);
      if (W.err) { var e = el('p', 'cw-err', W.err); e.setAttribute('role', 'alert'); b.appendChild(e); }
      if (W.note) b.appendChild(el('p', 'cw-note', W.note));
      wizWhyOff(b, p);
      if (INDX.headUncertain() && p.ready) b.appendChild(el('p', 'cw-err', 'INDX is not sure what is on the head. Look at the head and the docks, put it right on the Tools tab, then go on here.'));
    }
    var det = el('details', 'cw-all'), ol = el('ol', 'cw-steps');
    det.open = W.allOpen === true;
    det.addEventListener('toggle', function () { W.allOpen = det.open; });
    det.appendChild(el('summary', '', 'All steps'));
    CW.steps(rec.mode).forEach(function (s, i) {
      var st = i + 1 < cur ? 'ok' : i + 1 === cur ? 'todo' : 'info', li = el('li', i + 1 === cur ? 'is-next' : '');
      li.append(el('span', 'state ' + st, i + 1 < cur ? '✓ Done' : i + 1 === cur ? '→ Now' : 'Later'), el('span', 'step-name', (i + 1) + '. ' + s.mark));
      ol.appendChild(li);
    });
    det.appendChild(ol);
    box.appendChild(det);
    box.appendChild(wizRow(busy ? wizBtn('stop', 'Stop', 'stop', function () { cancel = true; wizSay('Stopping after this step.'); }) : null,
      wizBtn('close', 'Stop here for now', '', function () { W.on = false; W.err = ''; wizDraw(true); }, busy)));
  }
  function wizHold(b, left) {
    b.appendChild(el('p', 'cw-err', 'Klipper was held up for a while, and the machine\'s clocks need time to settle before anything moves. The last command was refused and moved nothing, and nothing is sent again by itself.'));
    b.appendChild(el('p', 'cw-count', left ? 'Ready in ' + Math.floor(left / 60) + ' min ' + ('0' + left % 60).slice(-2) + ' s.' : 'Ready.'));
    b.appendChild(el('p', 'hint', 'The printer says: ' + W.hold.text));
    b.appendChild(wizRow(wizBtn('holdgo', 'Go on', 'primary', function () { W.hold = null; W.note = 'This step starts again from its beginning.'; wizDraw(true); }, left > 0 || busy),
      wizBtn('restart', 'Restart the firmware', '', wizRestart, busy || !mr.connected)));
  }
  function wizD1(b, p, off, ref) {
    var lv = W.rec.nolevel ? '' : ' and level';
    if (p.homed && (p.level || W.rec.nolevel)) {
      b.appendChild(el('p', '', 'The printer is homed and level already. The head moves up and out of the way, so there is room to put the camera on the bed.'));
      b.appendChild(wizRow(wizBtn('home', 'Make room for the camera', 'primary', wizHome, off)));
      return;
    }
    b.appendChild(el('p', '', 'Take the camera off the bed if it is there. The printer then homes' + (lv ? ' and levels the gantry' : '') + ' with ' + ref + ', low over the bed, and lifts the head out of the way.'));
    b.appendChild(wizRow(wizBtn('home', 'The camera is off: home' + lv, 'primary', wizHome, off)));
  }
  function wizD2(b, p, off) {
    var sv = INDX.sv(), th = INDX.state.toolhead || {}, tp = INDX.macro('TOOL_POSITIONS'), mid = function (i) { var a = th.axis_minimum || [], b = th.axis_maximum || [], k = 'xy'.charAt(i), lo = Array.isArray(a) ? a[i] : a[k], hi = Array.isArray(b) ? b[i] : b[k]; return (+lo + +hi) / 2; };
    var cfg = INDX.macro('_INDX_CFG_HOME').s || {}, lv = cfg.quad_gantry_level || cfg.z_tilt_ng || cfg.z_tilt || {};
    b.appendChild(el('p', '', 'Put the camera on the bed, lens up, where the nozzle can reach it. Leave the head where it is.'));
    if (sv.cam_pos_x != null) b.appendChild(el('p', '', 'It stood at about X' + Math.round(sv.cam_pos_x) + ' Y' + Math.round(sv.cam_pos_y) + ' last time.'));
    var l = CW.placeList({ clearY: typeof tp.clearance_y === 'number' ? tp.clearance_y : null, dir: +tp.dock_dir, homeX: +tp.probe_x >= 0 ? +tp.probe_x : mid(0), homeY: +tp.probe_y >= 0 ? +tp.probe_y : mid(1), points: lv.points });
    if (l.length) {
      b.appendChild(el('p', 'cw-not', 'Keep it away from these places:'));
      var ul = el('ul', 'cw-places');
      l.forEach(function (t) { ul.appendChild(el('li', '', t)); });
      b.appendChild(ul);
    }
    b.appendChild(wizRow(wizBtn('on', 'The camera is on the bed', 'primary', wizCamOn, off)));
  }
  function wizD3(b, p, off, ref) {
    if (p.finding) {
      b.appendChild(el('p', '', 'Answer the dialogs: you move ' + ref + ' over the camera by hand. The steps go on here once it is back over the camera.'));
      b.appendChild(wizRow(wizBtn('findstop', 'Stop the find', '', function () { wizJob(function () { return run('_INDX_XY_LOCATE_STOP'); }, { still: true }); }, busy || !p.ready)));
      return;
    }
    var known = INDX.sv().cam_pos_x != null;
    // the height of the trip comes from the camera that was saved: a taller
    // one would be hit on its side, so it is asked before the first trip and
    // only here, where every run passes once [EL-CAL-032]
    if (known) {
      b.appendChild(el('p', 'cw-ask', 'Is this the same camera as last time?'));
      b.appendChild(el('p', '', 'The same one: ' + ref + ' goes over the place where it stood, as high as that camera needs, and stops above it. INDX does not lower it by itself.' + (W.rec.mode === 'moved' ? ' From there you can move it up to 12 mm sideways.' : '')));
      b.appendChild(el('p', '', 'Another one may be taller, and the nozzle would hit its side. If it is another one, if you are not sure' + (W.rec.mode === 'moved' ? ', or if it stands farther away' : '') + ': move ' + ref + ' over it by hand. Dialogs lead through it.'));
    }
    else b.appendChild(el('p', '', 'The first time you move ' + ref + ' over the camera by hand. Dialogs lead through it: set Z above the camera, then X and Y switch off and you slide the head.'));
    b.appendChild(wizRow(known ? wizBtn('reach', 'The same camera: take ' + ref + ' there', 'primary', wizReach, off || INDX.headUncertain()) : null,
      wizBtn('find', known ? 'Another one, or not sure: by hand' : 'Move ' + ref + ' over the camera', known ? '' : 'primary', wizFind, off || INDX.headUncertain())));
  }
  function wizZRow(b, p, off) {
    var s = W.z, sv = INDX.sv(), low = CW.zStep(p.z || 0, 0, sv).low;
    b.appendChild(el('p', 'cw-z', 'Z ' + (p.z == null ? '?' : p.z.toFixed(2)) + ' mm' + (sv.cam_pos_z != null ? ', in focus at Z ' + (+sv.cam_pos_z).toFixed(1) + ' last time' : '')));
    if (low) b.appendChild(el('p', 'cw-low', 'Lower than the height where the nozzle clears the camera: watch the gap.'));
    b.appendChild(wizRow(wizBtn('down', 'Down ' + s + ' mm', 'manual', function () { wizZ(-W.z); }, off), wizBtn('up', 'Up ' + s + ' mm', 'manual', function () { wizZ(W.z); }, off),
      wizBtn('zstep', 'Step ' + (s === 1 ? '0.2' : '1') + ' mm instead', '', function () { W.z = W.z === 1 ? 0.2 : 1; wizDraw(true); }, busy)));
  }
  function wizD4(b, p, off, ref) {
    b.appendChild(el('p', '', 'Lower ' + ref + ' until its tip shows in the camera image. INDX cannot feel the camera: watch the gap. One press is one step.'));
    wizZRow(b, p, off);
    if (!W.seen) {
      b.appendChild(el('p', '', 'Is ' + ref + ' not right above the lens? Move it sideways. It goes up for that and stays up. X + is to the right, Y + is to the back.'));
      var g = W.side;
      b.appendChild(wizRow(wizBtn('xm', 'X − ' + g, 'manual', function () { wizSide(-W.side, 0); }, off), wizBtn('xp', 'X + ' + g, 'manual', function () { wizSide(W.side, 0); }, off),
        wizBtn('ym', 'Y − ' + g, 'manual', function () { wizSide(0, -W.side); }, off), wizBtn('yp', 'Y + ' + g, 'manual', function () { wizSide(0, W.side); }, off),
        wizBtn('side', 'Step ' + (g === 1 ? '3' : '1') + ' mm instead', '', function () { W.side = W.side === 1 ? 3 : 1; wizDraw(true); }, busy),
        wizBtn('find', 'Move ' + ref + ' by hand', '', wizFind, off || INDX.headUncertain())));
    }
    b.appendChild(el('p', 'cw-seen', W.seen ? 'INDX finds a nozzle in the image.' : 'INDX does not find the nozzle in the image yet.'));
    b.appendChild(el('p', 'hint', 'Then it finds the sharpest height by itself. For that the nozzle goes up to 0.5 mm lower than it is now.'));
    b.appendChild(wizRow(wizBtn('focus', 'The tip is visible: focus', W.seen ? 'primary' : 'auto', wizFocus, off)));
  }
  function wizD5(b, p, off, ref) {
    if (W.low) b.appendChild(el('p', '', 'The image is sharpest at the lower end of the sweep. It may be sharper lower down: look at the gap first.'));
    else b.appendChild(el('p', '', 'Finds the sharpest height from Z ' + (p.z == null ? '?' : p.z.toFixed(2)) + ', then centers ' + ref + ' and saves the camera position. The nozzle goes up to 0.5 mm lower than it is now.'));
    b.appendChild(wizRow(wizBtn('focus', W.low ? 'There is a gap: sweep 0.5 mm lower' : 'Focus', 'primary', wizFocus, off), W.low ? wizBtn('center', 'It is sharp: center ' + ref, '', function () { wizJob(function () { wizPut({ step: 6, focusZ: machinePos().z }); return wizCenterJob(); }); }, off) : null));
    wizZRow(b, p, off);
  }
  function wizD6(b, p, off, ref) {
    b.appendChild(el('p', '', 'Centers ' + ref + ' in the image, measures how long one mm is in it, and saves this spot as the camera position.'));
    b.appendChild(wizRow(wizBtn('center', 'Center ' + ref + ' and save', 'primary', function () { wizJob(wizCenterJob); }, off)));
  }
  // the new camera position is saved: one tool can be checked against it
  var checkT = null;
  function wizD7moved(b, p, off) {
    var rec = W.rec, n = INDX.macro('TOOL_POSITIONS').tool_count || 0, list = [];
    for (var i = 0; i < n; i++) if (i !== INDX.ref()) list.push(i);
    b.appendChild(el('p', '', 'The new camera position is saved and the tool offsets stay: each is a difference from T' + INDX.ref() + ' at the same camera. To be sure, measure one tool again. Nothing is saved by that.'));
    if (list.length) {
      var sel = el('select'), lab = el('label', '', 'Tool ');
      sel.setAttribute('data-k', 'which');
      list.forEach(function (t) { var o = el('option', '', 'T' + t); o.value = t; sel.appendChild(o); });
      if (list.indexOf(checkT) < 0) checkT = list[0];
      sel.value = checkT;
      sel.disabled = !!busy;
      sel.addEventListener('change', function () { checkT = +sel.value; });
      lab.appendChild(sel);
      b.appendChild(wizRow(lab, wizBtn('check', 'Check this tool', 'auto', function () { wizCheckOne(checkT); }, off || INDX.headUncertain())));
    }
    Object.keys(rec.tools).map(Number).forEach(function (t) {
      var x = rec.tools[t];
      if (x.state === 'aside') { b.appendChild(el('p', 'cw-bad', 'T' + t + ' was not measured: ' + String(x.why || '').replace(/\.$/, '') + '.')); return; }
      if (!x.off) return;
      b.appendChild(el('p', 'cw-cmp', 'T' + t + ': measured ' + xyText(x.off) + ', saved ' + (x.was ? xyText(x.was) + ', difference ' + xyText({ x: x.off.x - x.was.x, y: x.off.y - x.was.y }) : 'none') + ' mm.' + (x.state === 'saved' ? ' The measured offset is saved now.' : '')));
      if (x.state === 'checked' && Math.abs(x.off.x) <= 3 && Math.abs(x.off.y) <= 3) b.appendChild(wizRow(wizBtn('save' + t, 'Save this offset for T' + t, '', function () { wizSaveMeasured(t); }, off)));
    });
    b.appendChild(wizRow(wizBtn('rowsdone', 'Done', 'primary', function () { wizJob(wizRowsDone, { still: true }); }, off)));
  }
  function wizD7(b, p, off) {
    if (W.rec.mode === 'moved') { wizD7moved(b, p, off); return; }
    var rec = W.rec, open = CW.openTools(rec), wait = CW.waiting(rec), unsure = INDX.headUncertain();
    var all = Object.keys(rec.tools).map(Number).sort(function (x, y) { return x - y; });
    if (W.hand >= 0) {
      var h = W.hand;
      b.appendChild(el('p', '', 'T' + h + ' is over the camera. Move it with the orange arrows on the image until the nozzle sits on the cross, then save it.'));
      b.appendChild(wizRow(wizBtn('hsave', 'Save the T' + h + ' offset', 'primary', function () { wizHandSave(h); }, off), wizBtn('hfind', 'Find the nozzle and center it', 'auto', function () { wizJob(centreNozzle); }, off), wizBtn('hleave', 'Leave T' + h + ' as it was', '', function () { wizLeaveTool(h); }, off)));
      wizZRow(b, p, off);
    } else if (open.length) {
      b.appendChild(el('p', '', 'INDX picks up each tool in turn, measures it over the camera and reads T' + INDX.ref() + ' again in between. Each tool is saved when its reading holds.'));
      b.appendChild(wizRow(wizBtn('tools', open.length > 1 ? 'Measure ' + open.length + ' tools' : 'Measure T' + open[0], 'primary', function () { wizTools(CW.openTools(W.rec)); }, off || unsure)));
    } else if (wait.length) b.appendChild(el('p', '', wait.length > 1 ? 'These tools need you, one at a time.' : 'One tool needs you.'));
    else {
      b.appendChild(el('p', '', all.length ? 'Every tool is done.' : 'There is no other tool to measure.'));
      b.appendChild(wizRow(wizBtn('rowsdone', 'Go on', 'primary', function () { wizJob(wizRowsDone, { still: true }); }, off)));
    }
    var ul = el('ul', 'cw-tools');
    all.forEach(function (t) {
      var x = rec.tools[t], li = el('li'), bad = x.state === 'aside' || x.state === 'check', why = String(x.why || '').replace(/\.$/, '');
      var say = x.state === 'saved' ? 'saved, ' + xyText(x.off) + ' mm' + (x.was ? ' (was ' + xyText(x.was) + ')' : '')
        : x.state === 'left' ? 'left, its old offset stays' : x.state === 'open' ? 'not measured yet' : 'not saved: ' + why + (x.off ? ' (' + xyText(x.off) + ' mm)' : '');
      li.append(el('strong', '', 'T' + t + ': '), el('span', bad ? 'cw-bad' : '', say + '.'));
      if (bad && W.hand !== t) li.appendChild(wizRow(
        wizBtn('again' + t, 'Try T' + t + ' again', 'auto', function () { wizTools([t]); }, off || unsure), wizBtn('hand' + t, 'By hand', 'manual', function () { wizHand(t); }, off || unsure),
        x.off && Math.abs(x.off.x) <= 3 && Math.abs(x.off.y) <= 3 ? wizBtn('any' + t, 'Save it anyway', '', function () { wizSaveMeasured(t); }, off) : null,
        wizBtn('leave' + t, 'Leave it', '', function () { wizLeaveTool(t); }, off)));
      ul.appendChild(li);
    });
    b.appendChild(ul);
  }
  function wizD8(b, p, off) {
    if (p.atCam) {
      b.appendChild(el('p', '', 'The head is still over the camera.'));
      b.appendChild(wizRow(wizBtn('away', 'Take the head away', 'primary', wizLeave, off)));
      return;
    }
    b.appendChild(el('p', '', 'Take the camera off the bed. INDX keeps it noted as on the bed until you say so, and stops whatever would come down on it.'));
    b.appendChild(wizRow(wizBtn('off', 'The camera is off the bed', 'primary', wizCamOff, busy || !p.ready)));
  }
  // A find that ended with the camera saved still has one dialog to come (the
  // list of tools): the steps take it for a few seconds. One that was stopped
  // has none. By hand ends with the tool away from the camera, whatever took it
  var wasFinding = false;
  INDX.onStatus(function () {
    var f = finding();
    if (wasFinding && !f) W.findEnd = refFresh() ? Date.now() : 0;
    wasFinding = f;
    if (W.hand >= 0 && !busy && (!atCam() || activeTool() !== W.hand)) W.hand = -1;
  });
  INDX.onStatus(function () {
    if (busy || (INDX.state.idle_timeout || {}).state !== 'Printing') idleAt = Date.now();
    wizDraw();
  });
  mr.on('state', function () { if (!mr.connected) idleAt = 0; wizDraw(); });
  function wizLoad() {
    return mr.dbGet('cam_wizard').then(function (r) {
      if (W.rec) return;
      W.rec = CW.readRecord(r);
      wizDraw(true);
    });
  }
  try { if (localStorage.getItem('indx.setlevel') === 'expert') $('cam-single').open = true; } catch (e) { /* storage blocked */ }

  // ---------- start ----------
  function init() {
    wizLoad();
    mr.dbGet('camera').then(function (v) {
      if (v && typeof v === 'object') Object.keys(v).forEach(function (k) { cam[k] = v[k]; });
      // the zoom is kept, the view opens centered on the crosshair [EL-UI-010]
      if (cam.crop) { cam.crop.u = 0.5; cam.crop.v = 0.5; }
      syncControls();
      if (calCheck().ok) orientDisplay();
      return loadCameras();
    }).then(function () { if (!src.img && !src.bmp) startSource(); });
  }
  var started = false;
  mr.on('state', function (s) { if (s === 'open' && !started) { started = true; init(); } });
  syncControls();
  wizDraw(true);
})();
