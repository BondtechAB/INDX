/* INDX Suite interface, Settings: print preflight, phone notifications, the weekly
 * health check, the toolhead firmware, backup and restore, and updates.
 */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var INDX = window.INDX, mr = INDX.mr;
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function api(method, path, body) {
    return fetch(mr.httpBase() + path, { method: method, headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).then(function (j) { return j.result; });
  }
  function ago(t) { var d = (Date.now() / 1000 - t) / 86400; return d < 1 ? 'today' : Math.round(d) + ' day' + (Math.round(d) === 1 ? '' : 's') + ' ago'; }

  // ---- preflight ----
  var pfBusy = false;
  document.querySelectorAll('input[name="pf-mode"]').forEach(function (r) {
    r.addEventListener('change', function () {
      if (!r.checked) return;
      pfBusy = true;
      // INDX_PRINT_CHECK (macros only) follows the same saved setting
      var cmd = (INDX.state || {}).indx_preflight ? 'INDX_PREFLIGHT_MODE MODE=' + r.value + ' SAVE=1' : "SAVE_VARIABLE VARIABLE=indx_preflight_mode VALUE='\"" + r.value + "\"'";
      INDX.run(cmd).then(function () { pfBusy = false; }, function () { pfBusy = false; });
    });
  });
  INDX.confirmClick($('pf-skip'), function () { INDX.run((INDX.state || {}).indx_preflight ? 'INDX_PREFLIGHT_SKIP' : 'INDX_PRINT_CHECK SKIP=1'); });
  function preflight(state) {
    var p = state.indx_preflight;
    $('pf-card').hidden = false;
    if (!p) {
      // macros only: INDX_PRINT_CHECK from what the slicer passes
      var mode = String(INDX.sv().indx_preflight_mode || 'stop'), skip = +((INDX.macro('INDX_PRINT_CHECK') || {}).skip || 0);
      document.querySelectorAll('input[name="pf-mode"]').forEach(function (r) { if (!pfBusy) r.checked = r.value === mode; });
      if (!$('pf-last').querySelector('.full-note')) {
        $('pf-last').textContent = 'Without the full install, INDX_PRINT_CHECK compares the tools with the materials and nozzle sizes the slicer passes to INDX_PRINT_START (Print tab).';
        $('pf-last').appendChild(INDX.fullNote(null, 'The preflight reads the file itself (materials, nozzle size, grams per tool, abrasive filament, colors) and checks the Spoolman spools have enough filament left.', 'Print Preflight with the Full Install'));
      }
      $('pf-skip').textContent = skip ? 'The next print is let through' : 'Let the next print through once';
      $('pf-skip').disabled = !!skip;
      return;
    }
    document.querySelectorAll('input[name="pf-mode"]').forEach(function (r) { if (!pfBusy) r.checked = r.value === p.mode; });
    var l = p.last || {};
    $('pf-last').textContent = !l.file ? 'No print checked yet.' :
      'Last check: ' + l.file + ', ' + ago(l.at) + ': ' + ((l.issues || []).length ? (l.stopped ? 'stopped. ' : '') + l.issues.map(function (i) { return i.text; }).join('; ') + '.' : 'it fitted the tools.');
    $('pf-skip').textContent = p.skip ? 'The next print is let through' : 'Let the next print through once';
    $('pf-skip').disabled = !!p.skip;
  }

  // ---- notification channels ----
  var chanSig = '';
  function channels() {
    // again when the INDX modules appear (the state arrives after connecting)
    var key = String(!!(INDX.state || {}).indx_preflight);
    if (!mr.connected || chanSig === key || !(INDX.state || {}).webhooks) return;
    chanSig = key;
    Promise.all([
      api('GET', '/printer/gcode/help').catch(function () { return {}; }),
      api('GET', '/server/config').catch(function () { return {}; })
    ]).then(function (r) {
      var mrk = !!(r[0] && r[0].MR_NOTIFY), full = !!(INDX.state || {}).indx_preflight;
      var cfg = (r[1] && r[1].config) || {};
      var nots = Object.keys(cfg).filter(function (k) { return /^notifier /.test(k); });
      var ul = $('nt-list');
      ul.textContent = '';
      [['The bell in this interface', true, full ? 'always' : 'always (what the interface sees; messages from the macros go to the display and Mobileraker)'],
       ['Mobileraker (phone app)', mrk, mrk ? 'found' : 'not installed (the Mobileraker companion adds it)'],
       ['Moonraker notifier (Telegram, Discord, ntfy, e-mail…)', full && nots.length > 0, !full ? 'with the full install' : nots.length ? nots.length + ' configured: ' + nots.map(function (k) { return k.slice(9); }).join(', ') + '. Add remote_action to its events to get INDX messages.' : 'none configured ([notifier name] in moonraker.conf with events: remote_action)']
      ].forEach(function (c) {
        var li = el('li', c[1] ? 'nt-on' : 'nt-off');
        li.append(el('strong', null, c[0] + ': '), document.createTextNode(c[2]));
        ul.appendChild(li);
      });
      var old = ul.parentNode.querySelector('.nt-full');
      if (old) old.remove();
      if (!full) ul.after(Object.assign(INDX.fullNote(null, 'Sends INDX messages (clog findings, failed tool changes, a held print start, nozzle checks, wear) to the bell here and through Moonraker\'s notifier to Telegram, Discord, ntfy or e-mail.', 'Phone notifications'), { className: 'full-note nt-full' }));
    });
  }
  $('nt-test').addEventListener('click', function () { INDX.run('INDX_NOTIFY LEVEL=info TITLE="Test" MSG="A test notification from the INDX Suite interface"'); });

  // ---- health check: every N tool changes, print hours or days, whichever
  // comes first. Starting points; shared logs will show where they meet. ----
  var HC = { tc: 50000, h: 500, d: 30 };
  // Tool changes and print hours come from INDX_HEALTH (macros: the same
  // counts on the LCD, KlipperScreen and the console); days only this interface
  // can count (Moonraker keeps the date).
  function hobj(x) { if (typeof x === 'string') { try { return JSON.parse(x.replace(/'/g, '"')); } catch (e) { return null; } } return x || null; }
  function hcEvery() {
    var u = INDX.ui ? INDX.ui() : {}, e = u.health_every || {}, m = INDX.macro('INDX_HEALTH') || {};
    return { tc: m.every_tc != null ? +m.every_tc : HC.tc, h: m.every_h != null ? +m.every_h : HC.h, d: e.d == null ? HC.d : +e.d };
  }
  function hcDone() { var u = INDX.ui ? INDX.ui() : {}; return !!(hobj(INDX.sv().indx_health) || u.health_at); }
  function hcSince() {
    var v = INDX.sv(), u = INDX.ui ? INDX.ui() : {}, h = hobj(v.indx_health), s = { tc: null, h: null, d: null };
    var tc = +(v.toolchange_count || 0), ps = +(v.indx_print_s || 0);
    if (h) {
      s.tc = tc >= +h.tc ? tc - h.tc : tc;           // a counter set back to 0 since: count from 0
      s.h = (ps >= +h.ps ? ps - h.ps : ps) / 3600;
    }
    if (u.health_at) s.d = (Date.now() / 1000 - u.health_at) / 86400;
    return s;
  }
  function fmt(n) { return Math.round(n).toLocaleString('sv-SE'); }
  [['hc-tc', 'every_tc'], ['hc-hours', 'every_h']].forEach(function (x) {
    $(x[0]).addEventListener('change', function () {
      INDX.run('INDX_SETTING MACRO=INDX_HEALTH VAR=' + x[1] + ' VALUE=' + Math.max(0, parseInt($(x[0]).value, 10) || 0)).then(health, health);
    });
  });
  $('hc-days').addEventListener('change', function () {
    var u = INDX.ui(), e = u.health_every || {};
    e.d = Math.max(0, parseInt($('hc-days').value, 10) || 0);
    u.health_every = e; INDX.uiSave(); health();
  });
  $('hc-done').addEventListener('click', function () {
    var u = INDX.ui(), s = hcSince(), e = hcEvery(), why = INDX.healthDue();
    // into the support log (full install): how far each counter had come
    if ((INDX.state || {}).indx_clog) {
      INDX.run('INDX_SUPPORT_LOG HEALTH=1 SINCE_TC=' + (s.tc == null ? -1 : Math.round(s.tc)) + ' SINCE_H=' + (s.h == null ? -1 : s.h.toFixed(1)) +
        ' SINCE_D=' + (s.d == null ? -1 : s.d.toFixed(1)) + ' EVERY_TC=' + e.tc + ' EVERY_H=' + e.h + ' EVERY_D=' + e.d + ' DUE=' + (why ? why.by : 'none')).catch(function () {});
    }
    INDX.run('INDX_HEALTH DONE=1').catch(function () {});
    u.health_at = Math.round(Date.now() / 1000);
    INDX.uiSave(); health();
  });
  function health() {
    var u = INDX.ui ? INDX.ui() : {}, e = hcEvery(), s = hcSince();
    if (document.activeElement !== $('hc-tc')) $('hc-tc').value = e.tc;
    if (document.activeElement !== $('hc-hours')) $('hc-hours').value = e.h;
    if (document.activeElement !== $('hc-days')) $('hc-days').value = e.d;
    if (!hcDone()) { $('hc-last').textContent = 'Not done yet: run the checks, then Mark as done to start counting.'; return; }
    var left = [];
    if (e.tc && s.tc != null) left.push(fmt(Math.max(0, e.tc - s.tc)) + ' tool changes');
    if (e.h && s.h != null) left.push(fmt(Math.max(0, e.h - s.h)) + ' print hours');
    if (e.d && s.d != null) left.push(fmt(Math.max(0, e.d - s.d)) + ' days');
    var due = INDX.healthDue();
    $('hc-last').textContent = (u.health_at ? 'Last done ' + ago(u.health_at) + '. ' : 'Marked done on the printer. ') + (due ? 'Due now: ' + due.text + '.'
      : left.length ? 'Next in ' + (left.length > 1 ? left.slice(0, -1).join(', ') + ' or ' + left[left.length - 1] : left[0]) + ', whichever comes first.' : 'No reminder set.');
  }
  // for the dash: {text, due, soon (within 10 % of a limit)}
  INDX.healthNext = function () {
    var u = INDX.ui ? INDX.ui() : {}, e = hcEvery(), s = hcSince(), due = INDX.healthDue();
    if (due) return { text: due.by === 'new' ? 'health check not done yet' : 'health check due: ' + due.text, due: true, soon: true };
    if (!hcDone()) return null;
    var c = [];
    if (e.tc && s.tc != null) c.push([(e.tc - s.tc) / e.tc, fmt(Math.max(0, e.tc - s.tc)) + ' tool changes']);
    if (e.h && s.h != null) c.push([(e.h - s.h) / e.h, fmt(Math.max(0, e.h - s.h)) + ' print hours']);
    if (e.d && s.d != null) c.push([(e.d - s.d) / e.d, fmt(Math.max(0, e.d - s.d)) + ' days']);
    if (!c.length) return null;
    c.sort(function (a, b) { return a[0] - b[0]; });
    return { text: 'health check in ' + c[0][1], due: false, soon: c[0][0] <= 0.1 };
  };
  // null, or {by: 'tc'|'h'|'d'|'new', text}
  INDX.healthDue = function () {
    var u = INDX.ui ? INDX.ui() : {}, e = hcEvery();
    if (!e.tc && !e.h && !e.d) return null;
    if (!hcDone()) return { by: 'new', text: 'not done yet' };
    var s = hcSince();
    if (e.tc && s.tc != null && s.tc >= e.tc) return { by: 'tc', text: fmt(s.tc) + ' tool changes since the last one' };
    if (e.h && s.h != null && s.h >= e.h) return { by: 'h', text: fmt(s.h) + ' print hours since the last one' };
    if (e.d && s.d != null && s.d >= e.d) return { by: 'd', text: 'last done ' + fmt(s.d) + ' days ago' };
    return null;
  };

  // ---- toolhead firmware (Moonraker component indx) ----
  var fw = null, fwPoll = null, fwMissing = false;
  INDX.firmware = function () { return fw; };
  // [EL-API-009] the check makes Klipper work (the component reads the
  // toolboard's serial from the config once per Klipper start): never while
  // the printer moves; a due check goes when it next stands still
  var fwWait = window.IndxStatusGate.waiter(false);
  function fwCheck() {
    if (!mr.connected) return;
    if (!fwWait.ask(INDX.state)) return;
    api('GET', '/server/indx/flash/check').then(function (r) { fw = r; fwMissing = false; fwShow(); }, function () { fw = null; fwMissing = true; fwShow(); });
  }
  function fwShow() {
    var card = $('fw-card');
    // without the Moonraker component: say the feature exists; with it, the
    // card shows only where flashing works on this machine
    if (fwMissing) {
      card.hidden = false;
      $('fw-go').hidden = true;
      if (!$('fw-text').querySelector('.full-note')) INDX.fullNote($('fw-text'), 'Updates the toolboard firmware from this interface: it builds it from the printer’s own Klipper, so the two always match, and flashes it over USB.', 'Toolhead firmware');
      return;
    }
    $('fw-go').hidden = false;
    card.hidden = !(fw && fw.available);
    if (!fw || !fw.available) return;
    $('fw-text').textContent = 'Toolboard firmware ' + (fw.toolboard_version || 'unknown') + '; Klipper on this printer ' + (fw.host_version || 'unknown') + '. ' +
      (fw.match ? 'They match.' : 'They differ: building the firmware from this Klipper makes them match.');
  }
  INDX.confirmClick($('fw-go'), function () {
    $('fw-log').hidden = false; $('fw-log').textContent = 'Starting…';
    api('POST', '/server/indx/flash/start').then(function () {
      clearInterval(fwPoll);
      fwPoll = setInterval(function () {
        api('GET', '/server/indx/flash/status').then(function (s) {
          $('fw-state').textContent = { checking: 'Checking…', building: 'Building the firmware…', flashing: 'Flashing: Klipper is stopped…', restarting: 'Starting Klipper…', done: 'Done.', failed: 'Failed: ' + s.error, idle: '' }[s.state] || s.state;
          $('fw-log').textContent = (s.log || []).slice(-60).join('\n');
          $('fw-log').scrollTop = $('fw-log').scrollHeight;
          if (s.state === 'done' || s.state === 'failed') { clearInterval(fwPoll); setTimeout(fwCheck, 3000); }
        }, function () { /* Moonraker busy while Klipper restarts */ });
      }, 1500);
    }, function (e) { $('fw-log').textContent = 'Could not start: ' + e.message; });
  });

  // ---- backup and restore ----
  var KEEP = /^(t\d+_(offset_[xyz]|dock_[xy]|dock_y_meas|nozzle|cht|lock_g|pass_g|lock_clamp_g|seat_g|confirm_g|close_peak_g|seat_weak|abrasive|material|temp|color|name|spool|fil_density|fil_hc|fil_meas)|fil_measured|indx_cal|indx_src|indx_setup_rev|indx_settings|indx_tools_db|indx_archive|ref_tool|lc_trigger_offset|global_z_offset|cam_pos_[xyz]|cam_clear_z|indx_clearance|indx_soak\w*|indx_homing_check|indx_probe_check|indx_clog_mode|indx_preflight_mode)$/;
  $('bk-save').addEventListener('click', function () {
    var sv = INDX.sv(), out = {}, ok = 0;
    Object.keys(sv).forEach(function (k) { if (KEEP.test(k)) { out[k] = sv[k]; ok++; } });
    var data = { indx_backup: 1, made: new Date().toISOString(), host: location.host, tool_count: (INDX.macro('TOOL_POSITIONS') || {}).tool_count, ui: INDX.ui ? INDX.ui() : {}, variables: out };
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 1)], { type: 'application/json' }));
    a.download = 'indx-backup-' + new Date().toISOString().slice(0, 10) + '.json';
    document.body.appendChild(a); a.click(); a.remove();
    $('bk-msg').textContent = ok + ' values saved to ' + a.download + '.';
  });
  // a restore writes docks, offsets and settings under a running print: locked
  // while one runs or is paused (app.js greys the controls out, data-plock)
  INDX.onStatus(function () { $('bk-lock').hidden = !INDX.lock().printing; });
  var pending = null;
  $('bk-file').addEventListener('change', function () {
    var f = $('bk-file').files[0];
    if (!f) return;
    f.text().then(function (t) {
      var d = JSON.parse(t);
      if (!d.indx_backup || !d.variables) throw new Error('not an INDX backup');
      var keys = Object.keys(d.variables).filter(function (k) { return KEEP.test(k); });
      var lib = $('bk-lib').checked;
      if (lib) keys = keys.filter(function (k) { return k === 'indx_tools_db' || k === 'indx_archive'; });
      pending = { d: d, keys: keys };
      $('bk-msg').textContent = 'Backup of ' + (d.made || '?').slice(0, 10) + ' from ' + (d.host || '?') + ': ' + keys.length + (lib ? ' (the tool library and archive only)' : ' values') + '. Restore writes them; offsets restored on another printer must be checked.';
      $('bk-restore').hidden = false;
      $('bk-restore').dataset.confirmTitle = 'Restore ' + keys.length + (lib ? ' tool library values' : ' values') + '?';
      $('bk-restore').dataset.confirmText = 'This overwrites what the printer has saved now (' + (lib ? 'the tool library' : 'offsets, docks, the reference, calibration, the tool library and settings') + ') with the backup of ' + (d.made || '?').slice(0, 10) + ' from ' + (d.host || '?') + '. It cannot be undone from here: download a backup of the current state first if you may want it back. Offsets restored on another printer must be checked.';
      $('bk-restore').dataset.confirmOk = 'Restore';
    }).catch(function (e) { $('bk-msg').textContent = 'Cannot read it: ' + e.message; pending = null; $('bk-restore').hidden = true; });
  });
  INDX.confirmClick($('bk-restore'), function () {
    if (!pending) return;
    var cmds = pending.keys.map(function (k) {
      var v = pending.d.variables[k];
      var lit = typeof v === 'string' ? "'" + JSON.stringify(v) + "'" : JSON.stringify(v).replace(/true/g, 'True').replace(/false/g, 'False').replace(/null/g, 'None');
      return 'SAVE_VARIABLE VARIABLE=' + k + ' VALUE=' + (typeof v === 'string' ? lit : '"' + lit.replace(/"/g, "'") + '"');
    });
    INDX.run(cmds.join('\n')).then(function () {
      // also restore printer-relevant ui fields (health schedule, nozzle photos)
      if (pending.d.ui && INDX.ui && INDX.uiSave) {
        var pui = INDX.ui(), src = pending.d.ui;
        ['health_every', 'health_at', 'photos'].forEach(function (k) {
          if (src[k] != null) pui[k] = src[k];
        });
        INDX.uiSave();
      }
      $('bk-msg').textContent = 'Restored ' + cmds.length + ' values. RESTART Klipper so every macro reads them.';
      $('bk-restore').hidden = true;
      pending = null;
    });
  });

  // ---- INDX updates: Moonraker's update manager for the checkout, and the
  // links install.sh makes (Moonraker component indx) ----
  $('up-snippet').textContent = 'git clone -b suite-beta https://github.com/BondtechAB/INDX.git ~/INDX-Suite\n~/INDX-Suite/install.sh';
  $('up-copy').addEventListener('click', function () {
    var t = $('up-snippet').textContent;
    (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function () { $('up-msg').textContent = 'Copied.'; }, function () {
      var r = document.createRange(); r.selectNodeContents($('up-snippet')); var s = getSelection(); s.removeAllRanges(); s.addRange(r); $('up-msg').textContent = 'Selected: copy it.';
    });
  });
  var upDone = false, upInfo = null, upPoll = null;
  // the last answers drawn, and the check for updates (js/upcheck.js)
  var upVi = null, upSt = null, upHave = false;
  var up = { phase: 'idle', at: null, error: '', gen: 0, timer: null, wait: null };
  var UC = window.IndxUpCheck;
  INDX.indxUpdate = function () { return upInfo; };
  // an HTTP call to Moonraker that keeps its status and error message
  function apiErr(method, path) {
    return fetch(mr.httpBase() + path, { method: method }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (r.ok) return j.result;
        var e = new Error((j && j.error && (j.error.message || j.error)) || 'HTTP ' + r.status);
        e.status = r.status;
        throw e;
      });
    });
  }
  // The page reads the state Moonraker has (no refresh): once, after the
  // connection. force: a real check for updates.
  function updates(force) {
    if (force) { checkUpdates(); return; }
    if (upDone || !mr.connected) return;
    upDone = true;
    Promise.all([
      api('GET', '/machine/update/status').catch(function () { return null; }),
      api('GET', '/server/indx/update/status').catch(function () { return null; })
    ]).then(function (r) {
      upSt = r[1];
      // Moonraker is refreshing (its own check, or an update): wait for it
      if (r[0] && r[0].busy && up.phase !== 'checking') { upHave = true; upVi = vi0(r[0]); waitRefreshed(++up.gen, true); return; }
      if (up.phase !== 'checking') upVi = vi0(r[0]);
      upHave = true;
      drawUpdates();
    }, function () { upDone = false; });
  }
  function vi0(r) { return (r && r.version_info && r.version_info.indx) || null; }
  // A check for updates: Moonraker refreshes INDX's repository (a git fetch),
  // and the card says it is checking until that has finished
  function checkUpdates() {
    if (up.phase === 'checking' || !mr.connected) return;
    var gen = ++up.gen;
    up.phase = 'checking'; up.error = '';
    $('up-msg').textContent = '';
    drawUpdates();
    clearTimeout(up.timer);
    up.timer = setTimeout(function () { upFinish(gen, null, 'timeout'); }, UC.TIMEOUT * 1000);
    api('GET', '/server/indx/update/status').then(function (s) { upSt = s; }, function () {});
    apiErr('POST', '/machine/update/refresh?name=indx').then(function (r) {
      if (r && r.busy) waitRefreshed(gen); else upFinish(gen, r);
    }, function (e) {
      var next = UC.onError(e.status, e.message);
      if (next === 'old') api('GET', '/machine/update/status?refresh=true').then(function (r) { upFinish(gen, r); }, function (e2) { upFinish(gen, null, e2.message); });
      else if (next === 'busy') waitRefreshed(gen);
      else upFinish(gen, null, e.message);
    });
  }
  // Moonraker's update manager is busy: done when it says it refreshed, or
  // when its status is no longer busy (asked every 3 s)
  function waitRefreshed(gen, quiet) {
    if (quiet) { up.phase = 'checking'; drawUpdates(); clearTimeout(up.timer); up.timer = setTimeout(function () { upFinish(gen, null, 'timeout'); }, UC.TIMEOUT * 1000); }
    clearInterval(up.wait);
    up.wait = setInterval(function () {
      if (gen !== up.gen) { clearInterval(up.wait); return; }
      api('GET', '/machine/update/status').then(function (r) { if (r && !r.busy) upFinish(gen, r); }, function () { /* Moonraker restarting: ask again */ });
    }, 3000);
  }
  function upFinish(gen, r, err) {
    if (gen !== up.gen || up.phase !== 'checking') return;
    clearTimeout(up.timer); clearInterval(up.wait);
    if (err || !r) { up.phase = 'failed'; up.error = err || ''; }
    else { up.phase = 'done'; up.at = Date.now(); upVi = vi0(r); upHave = true; }
    drawUpdates();
  }
  // Moonraker says a refresh finished (this check's, or its own)
  mr.on('notify_update_refreshed', function (p) {
    var r = p && p[0];
    if (!r || !r.version_info) return;
    if (up.phase === 'checking') { upFinish(up.gen, r); return; }
    upVi = vi0(r); upHave = true;
    drawUpdates();
  });
  // "checked just now" grows older while the card shows
  setInterval(function () { if (up.phase === 'done' && !$('up-state').closest('[hidden]')) drawUpdates(); }, 30000);
  function drawUpdates() {
    var vi = upVi, st = upSt, checking = up.phase === 'checking';
    var b = $('up-refresh');
    b.disabled = checking;
    if (checking) b.setAttribute('aria-busy', 'true'); else b.removeAttribute('aria-busy');
    b.textContent = checking ? 'Checking…' : 'Check for updates';
    if (!upHave && !checking) return;
    upInfo = vi ? { version: vi.version, remote: vi.remote_version, behind: (vi.commits_behind || []).length, commits: vi.commits_behind || [] } : null;
    var printing = /printing|paused/.test(((INDX.state.print_stats || {}).state) || '');
    // nothing to update while it checks: the list waits for the answer
    $('up-go').hidden = checking || !(vi && upInfo.behind > 0);
    $('up-go').disabled = printing;
    $('up-setup').hidden = !(st && st.git && !st.update_manager);
    $('up-snippet-wrap').hidden = !(st && !st.git) && !(!st && !vi);
    var mig = st && st.indx_cfg;
    $('up-repair').hidden = !(st && (st.missing > 0 || (mig && mig.changed)));
    var ul = $('up-commits');
    ul.textContent = '';
    ul.hidden = checking || !(upInfo && upInfo.behind);
    (upInfo ? upInfo.commits : []).slice(0, 12).forEach(function (c) {
      ul.appendChild(el('li', null, (c.subject || c.message || '').split('\n')[0]));
    });
    $('up-state').textContent = vi || checking || up.phase === 'failed' ? UC.stateText({ version: vi && vi.version, remote: vi && vi.remote_version, behind: upInfo ? upInfo.behind : 0,
      phase: up.phase, checkedAt: up.at, now: Date.now(), error: up.error, printing: printing })
      : st && st.git ? 'INDX here is a git checkout (' + (st.branch || '?') + ', ' + (st.commit || '?') + ') but not in Moonraker\'s update manager yet.'
      : st ? 'INDX here (' + st.repo + ') is a copy, not a git checkout, so it cannot update itself.'
      : '';
    if (!vi && !st && !checking && up.phase !== 'failed') { if (!$('up-state').querySelector('.full-note')) INDX.fullNote($('up-state'), 'INDX updates itself from this interface: the changes waiting, one press to update, and new files linked into place. Without it, Mainsail or Fluidd update INDX when it is in Moonraker\'s update manager.', 'INDX updates'); }
    $('up-links').textContent = st ? (st.missing ? st.missing + ' INDX file' + (st.missing === 1 ? ' is' : 's are') + ' not linked into place: ' + st.links.filter(function (l) { return !l.ok; }).map(function (l) { return l.file; }).join(', ') + '.' : 'Every INDX file is linked into place.') +
      (mig && mig.changed ? ' Your indx.cfg lacks settings this version has' + (mig.report && mig.report.defaults && mig.report.defaults.length ? ', or keeps an earlier default this version changed (' + mig.report.defaults.map(function (d) { return d.split(':')[0]; }).join(', ') + ')' : '') + ': Repair rewrites it as the new template with your values in it, after a dated backup next to it.' : '') +
      (mig && !mig.ok ? ' Your indx.cfg could not be brought up to date: ' + mig.message : '') : '';
  }
  $('up-refresh').addEventListener('click', function () { updates(true); });
  INDX.confirmClick($('up-setup'), function () {
    api('POST', '/server/indx/update/setup').then(function (r) { $('up-msg').textContent = r.added ? 'Added to moonraker.conf; Moonraker restarts.' : 'Already set up.'; setTimeout(function () { updates(true); }, 8000); },
      function (e) { $('up-msg').textContent = 'Could not set it up: ' + e.message; });
  });
  INDX.confirmClick($('up-repair'), function () {
    api('POST', '/server/indx/update/repair').then(function (r) { $('up-msg').textContent = 'Repaired: ' + (r.changed || []).map(function (c) { return c.file + (c.error ? ' (' + c.error + ')' : ''); }).join(', ') + '.'; setTimeout(function () { updates(true); }, 6000); });
  });
  INDX.confirmClick($('up-go'), function () {
    $('up-msg').textContent = 'Updating INDX: Klipper and Moonraker restart…';
    var start = api('POST', '/machine/update/upgrade?name=indx').catch(function () { return api('POST', '/machine/update/client?name=indx'); });
    start.then(function () {
      // after the update: link any new file (a new module or macro file), then check again
      clearInterval(upPoll);
      upPoll = setInterval(function () {
        api('GET', '/machine/update/status').then(function (r) {
          if (r && !r.busy) {
            clearInterval(upPoll);
            api('POST', '/server/indx/update/repair').catch(function () {}).then(function () {
              $('up-msg').textContent = 'INDX updated. Reload the page for the new version.';
              updates(true);
            });
          }
        }, function () { /* Moonraker restarting */ });
      }, 3000);
    }, function (e) { $('up-msg').textContent = 'The update did not start: ' + e.message; });
  });

  setInterval(function () { updates(true); }, 6 * 3600 * 1000);
  function lcrFull(state) {
    var box = $('lcr-full');
    if (state.indx_clog) { box.textContent = ''; return; }
    if (!box.querySelector('.full-note')) INDX.fullNote(box, 'Applies the refined calibration with one press. Without it, the result says which line to set in printer.cfg.');
  }
  INDX.onStatus(function (state) { lcrFull(state); preflight(state); channels(); health(); updates(); if (fw === null && mr.connected && !fwCheck.started) { fwCheck.started = true; fwCheck(); } else if (fwWait.release(state)) fwCheck(); });
  setInterval(fwCheck, 10 * 60 * 1000);
})();
