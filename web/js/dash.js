/* INDX Suite interface: At a glance, the top of the Tools tab. One line per question,
 * each taking its color from the same rules as the notifications and
 * opening the place where it is dealt with. Printer, Head and Calibration
 * always show; Attention, Setup, Upkeep and System only when they have
 * something to say, so a healthy idle printer shows three lines.
 */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var INDX = window.INDX;
  var camAt = null;                     // when the nozzle camera was calibrated

  function sv() { return INDX.sv() || {}; }
  function obj(x) { if (typeof x === 'string') { try { return JSON.parse(x.replace(/'/g, '"')); } catch (e) { return null; } } return x; }
  function plural(n, w) { return n + ' ' + w + (n === 1 ? '' : 's'); }
  function hm(s) { s = Math.max(0, Math.round(s / 60)); return s >= 60 ? Math.floor(s / 60) + ' h ' + (s % 60) + ' min' : s + ' min'; }
  function days(at) { var d = (Date.now() - at) / 86400000; return d < 1 ? 'today' : Math.round(d) + ' day' + (Math.round(d) === 1 ? '' : 's') + ' ago'; }
  function go(tab, id) {
    return function () {
      $(tab).click();
      var e = id && $(id);
      if (e && INDX.reveal) INDX.reveal(e);
      if (e) e.scrollIntoView({ block: 'start' }); else window.scrollTo(0, 0);
    };
  }

  // [EL-UI-019] The Head row opens the Head: by hand card. A folded card is
  // opened first, so the scroll lands on its rows and not on a headline.
  function goHead() {
    $('tab-indx').click();
    var e = $('head-hand');
    if (!e) return;
    var fb = e.classList.contains('folded') ? e.querySelector(':scope > h2 > button.fold') : null;
    if (fb) fb.click();
    e.scrollIntoView({ block: 'start' });
  }

  // [key, label, text, level (ok|warn|stop|info), action]
  function lines(state) {
    var v = sv(), out = [];
    var wh = state.webhooks || {}, ps = state.print_stats || {}, st = ps.state || '';
    var act = +(v.active_tool != null ? v.active_tool : -1);

    // printer
    if (wh.state && wh.state !== 'ready') {
      out.push(['printer', 'Printer', 'Klipper ' + wh.state + ': ' + ((wh.state_message || '').split('\n')[0] || 'see the Help tab'), 'stop', go('tab-help')]);
    } else if (st === 'printing' || st === 'paused') {
      var p = +((state.virtual_sdcard || {}).progress || 0), dur = +ps.print_duration || 0;
      var left = p > 0.02 ? dur / p - dur : null;
      out.push(['printer', 'Printer', (st === 'paused' ? 'Paused at ' : 'Printing ') + Math.round(p * 100) + ' %' + (act >= 0 ? ' · T' + act + ' on the head' : '') +
        (left != null && st === 'printing' ? ' · ' + hm(left) + ' left' : ''), st === 'paused' ? 'warn' : 'ok', st === 'paused' ? go('tab-help', 'help-paused') : null]);
    } else {
      var homed = ((state.toolhead || {}).homed_axes || '').toUpperCase();
      out.push(['printer', 'Printer', 'Ready' + (st === 'complete' ? ', last print finished' : st === 'cancelled' ? ', last print cancelled' : st === 'error' ? ', last print stopped with an error' : '') +
        ' · ' + (homed === 'XYZ' ? 'homed' : homed ? 'homed ' + homed : 'not homed'), st === 'error' ? 'warn' : 'ok', null]);
    }

    // head
    var lc = $('lc-rating'), rated = lc && lc.getAttribute('data-rated') !== '0';
    var lv = lc && /\bstop\b/.test(lc.className) ? 'stop' : lc && /\bredo\b/.test(lc.className) ? 'warn' : 'ok';
    var ex = state.extruder || {};
    var nm = act >= 0 ? (v['t' + act + '_name'] ? ' ' + v['t' + act + '_name'] : '') : '';
    var seat = act >= 0 ? (rated && lc ? (lv === 'ok' ? 'seated ✓' : lv === 'warn' ? 'seat: check' : 'seat: wrong') : 'seat not rated yet') : '';
    out.push(['head', 'Head', (act >= 0 ? 'T' + act + nm + ' ' + seat : 'Empty') +
      (ex.temperature != null ? ' · nozzle ' + Math.round(ex.temperature) + ' °C' + (ex.target > 0 ? ' → ' + Math.round(ex.target) : '') : ''), lv, goHead]);

    // attention: the notifications no other line covers (setup steps, the
    // health check, nozzle checks, wear, updates and firmware have their own)
    var OWN = /^(step|health|abrasive|wear|indxup|fw):/;
    var ns = (INDX.notices ? INDX.notices() : []).filter(function (n) { return !OWN.test(String(n.id)); });
    if (ns.length) {
      var stop = ns.filter(function (n) { return n.level === 'stop'; }).length, warn = ns.filter(function (n) { return n.level === 'warn'; }).length;
      var parts = [];
      if (stop) parts.push(stop + ' to fix now');
      if (warn) parts.push(warn + ' to check');
      if (ns.length - stop - warn) parts.push((ns.length - stop - warn) + ' for information');
      out.push(['attention', 'Attention', parts.join(', ') + ': ' + ns[0].title, stop ? 'stop' : warn ? 'warn' : 'info', function () { $('bell').click(); }]);
    }

    // setup
    var s = INDX.macro('_INDX_STATE');
    if (+s.total && +s.done < +s.total) {
      out.push(['setup', 'Setup', s.done + ' of ' + s.total + ' steps' + (s.next_text ? ' · next: ' + s.next_text : ''), 'info', go('tab-setup')]);
    }

    // calibration: how old the offsets are, and the last checks
    var cal = v.indx_cal || {}, tc = +(v.toolchange_count || 0), cparts = [], clv = 'ok';
    // the reference tool has no offsets to measure: an old saved mark for it is ignored
    var refT = INDX.ref(), notRef = function (t) { return +t !== refT; };
    var rz = (cal.redo_z || []).filter(notRef), rxy = (cal.redo_xy || []).filter(notRef);
    var redo = rz.concat(rxy.filter(function (t) { return rz.indexOf(t) < 0; }));
    if (redo.length) { cparts.push('measure again: ' + redo.map(function (t) { return 'T' + t; }).join(', ')); clv = 'warn'; }
    if (cal.z_tc != null) cparts.push('Z ' + (tc - cal.z_tc <= 0 ? 'just measured' : plural(tc - cal.z_tc, 'tool change') + ' ago'));
    var chk = (cal.check_z || []).concat(cal.check_xy || []);
    if (chk.length) { cparts.push('check: ' + chk.filter(function (t, i) { return chk.indexOf(t) === i; }).map(function (t) { return 'T' + t; }).join(', ')); if (clv === 'ok') clv = 'info'; }
    if (camAt) cparts.push('camera ' + days(camAt));
    var pc = obj(v.indx_probe_check);
    if (pc) { cparts.push('probe ' + (+pc.range).toFixed(3) + ' mm'); if (pc.verdict === 'bad') clv = 'stop'; }
    else { cparts.push('probe not checked'); if (clv === 'ok') clv = 'info'; }
    out.push(['cal', 'Calibration', cparts.join(' · '), clv, go('tab-setup', 'rows')]);

    // upkeep: only when something comes due
    var up = [], ulv = 'info';
    var hn = INDX.healthNext ? INDX.healthNext() : null;
    if (hn && (hn.due || hn.soon)) { up.push(hn.text); if (hn.due) ulv = 'warn'; }
    var db = v.indx_tools_db || {}, live = INDX.macro('_INDX_FIL_USE').use || {}, lim = +INDX.macro('_INDX_TOOLS').abrasive_limit || 1000;
    var n = +INDX.macro('TOOL_POSITIONS').tool_count || 0, worst = null;
    for (var t = 0; t < n; t++) {
      var rec = db[v['t' + t + '_name']] || {}, ab = (+rec.ab || 0) + (+((live[String(t)] || [0, 0])[1]) || 0);
      if (ab > 0 && (!worst || ab > worst[1])) worst = [t, ab];
    }
    if (worst && worst[1] >= lim * 0.5) { up.push('T' + worst[0] + ' nozzle check at ' + (worst[1] / 1000).toFixed(2) + ' of ' + (lim / 1000).toFixed(2) + ' kg'); if (worst[1] >= lim) ulv = 'warn'; }
    var wear = (state.indx_clog || {}).wear || [];
    if (wear.length) { up.push('wear on ' + wear.map(function (w) { return w.name; }).filter(function (x, i, a) { return a.indexOf(x) === i; }).join(', ')); ulv = 'warn'; }
    if (up.length) out.push(['upkeep', 'Upkeep', up.join(' · '), ulv, go('tab-settings', 'hc-h')]);

    // system: only when something needs doing
    var sys = [];
    var iu = INDX.indxUpdate ? INDX.indxUpdate() : null;
    if (iu && iu.behind > 0) sys.push('INDX update available (' + plural(iu.behind, 'change') + ')');
    var fw = INDX.firmware ? INDX.firmware() : null;
    if (fw && fw.available && fw.toolboard_version && fw.host_version && !fw.match) sys.push('toolhead firmware differs from Klipper');
    if (sys.length) out.push(['system', 'System', sys.join(' · '), 'info', go('tab-settings', 'up-h')]);
    return out;
  }

  var sig = '';
  function render(state) {
    var ls = lines(state);
    var s = JSON.stringify(ls.map(function (l) { return [l[0], l[2], l[3]]; }));
    if (s === sig) return;
    sig = s;
    var box = $('dash');
    box.textContent = '';
    ls.forEach(function (l) {
      var row = document.createElement(l[4] ? 'button' : 'div');
      row.className = 'dash-row dash-' + l[3];
      if (l[4]) { row.type = 'button'; row.addEventListener('click', l[4]); }
      var dot = document.createElement('span'); dot.className = 'dash-dot'; dot.setAttribute('aria-hidden', 'true');
      var lab = document.createElement('span'); lab.className = 'dash-label'; lab.textContent = l[1];
      var txt = document.createElement('span'); txt.className = 'dash-text'; txt.textContent = l[2];
      row.append(dot, lab, txt);
      if (l[4]) { var ar = document.createElement('span'); ar.className = 'dash-go'; ar.setAttribute('aria-hidden', 'true'); ar.textContent = '›'; row.appendChild(ar); }
      box.appendChild(row);
    });
  }

  // The print start bed soak (indx_clog's soak status): minutes left and a
  // Skip soak button. The skip goes to Moonraker (/server/indx/soak/skip),
  // which reaches Klippy without waiting for the running print start macro.
  var soakAsked = false, soakErr = '';
  function soakText(s) {
    if (!s || !s.active || !INDX.mr.connected) return '';
    if (soakErr) return soakErr;
    if (s.skip || soakAsked) return 'Skipping the bed soak. The print start goes on in a few seconds.';
    var m = Math.ceil((+s.left || 0) / 60);
    return 'Soaking the bed: ' + (m > 1 ? m + ' min left' : 'less than a minute left') + '.';
  }
  function soak(state) {
    var s = (state.indx_clog || {}).soak;
    if (!s || !s.active) { soakAsked = false; soakErr = ''; }
    var t = soakText(s), txt = $('soak-text'), btn = $('soak-skip');
    if (txt.textContent !== t) txt.textContent = t;
    var show = !!t && !s.skip && !soakAsked;
    if (!show && btn === document.activeElement) txt.focus();
    btn.hidden = !show;
  }
  $('soak-skip').addEventListener('click', function () {
    var btn = this;
    btn.disabled = true;
    soakErr = '';
    INDX.mr.call('server.indx.soak.skip').then(function () {
      soakAsked = true;
    }, function (e) {
      soakErr = 'Could not skip the soak: ' + String(e.message || e) + '. Update INDX (Settings, System) and try again.';
    }).then(function () { btn.disabled = false; soak(INDX.state); });
  });

  INDX.onStatus(function (state) {
    soak(state);
    if (camAt === null && INDX.mr && INDX.mr.connected) {
      camAt = 0;
      INDX.mr.dbGet('camera').then(function (c) { var at = c && c.cal && c.cal.at; camAt = at ? Date.parse(at) : 0; sig = ''; render(INDX.state); }, function () {});
    }
    render(state);
  });
})();
