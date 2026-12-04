/* INDX page: notifications. Everything that needs the user's attention, in
 * one list behind the bell in the header, each with the action that deals
 * with it. The tab where that action lives carries a count. A notification
 * goes away by itself when its cause is gone; the ones that are only news
 * (a clog finding, a nozzle due for a check) can be dismissed, which is kept
 * in Moonraker so it holds on every device.
 */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var INDX = window.INDX;
  var TABS = ['tab-indx', 'tab-setup', 'tab-camera', 'tab-help', 'tab-console', 'tab-settings'];

  // T<n> and the tool's name; the name once only when it is not T<n> itself
  function name(v, t) { var n = String(v['t' + t + '_name'] || '').trim(); return 'T' + t + (n && n.toUpperCase() !== 'T' + t ? ' ' + n : ''); }
  function kg(g) { return g >= 1000 ? (g / 1000).toFixed(2) + ' kg' : Math.round(g) + ' g'; }
  function ago(at) {
    var s = Math.max(0, Date.now() / 1000 - at);
    return s < 90 ? 'just now' : s < 5400 ? Math.round(s / 60) + ' min ago' : s < 129600 ? Math.round(s / 3600) + ' h ago' : Math.round(s / 86400) + ' days ago';
  }

  // n: {id, level (stop|warn|info), tab, title, text, actions: [{label, cmd}
  //     | {label, go: [tab, fn]}], dismiss}
  function collect(state) {
    var v = INDX.sv(), out = [];
    var k = (state.webhooks || {}).state;
    if (k && k !== 'ready' && k !== 'startup') {
      var km = ((state.webhooks || {}).state_message || k).trim();
      out.push({ id: 'klippy', level: 'stop', tab: 'tab-help', title: 'Klipper has stopped', text: km,
        actions: [{ label: 'Open Help', go: ['tab-help', function () { INDX.help && INDX.help.show((INDX.help.match(km) || 'klipper')); }] }] });
    }
    // clog watch findings: the module keeps the last print's (cleared when
    // the next print starts), one per tool in a print with n the times, and
    // one per tool for the print start's priming (prime). The id is the
    // entry's first finding's time, which stays as n grows: an entry
    // dismissed stays dismissed for that print however many more times the
    // tool shows the sign (the print's end says the count in the console);
    // the next print's first finding is a new entry and shows.
    var clog = state.indx_clog || {};
    (clog.findings || []).forEach(function (f) {
      var why = String(f.why || ''), i = why.indexOf(': '), kind = i > 0 ? why.slice(0, i) : why;
      var n = +f.n || 1, where = f.prime ? 'in the print start\'s priming' : 'in the print';
      out.push({ id: 'clog:' + f.at, level: 'warn', tab: 'tab-help', dismiss: true,
        title: name(v, f.tool) + ' shows a sign of ' + kind + (f.prime ? ' ' + where : ''),
        text: (i > 0 && kind === 'skipping' ? why.slice(i + 2) + ', ' : '') + (f.peak_g ? 'peak ' + Math.round(f.peak_g) + ' g, ' : '') + ago(f.at) + (f.job ? ' (' + f.job + ')' : '') + '.' +
          (n > 1 ? ' ' + n + ' times ' + where + ', highest peak ' + Math.round(+f.max_g || +f.peak_g || 0) + ' g.' : '') +
          ' If little or nothing comes out of that nozzle: What to do.',
        actions: [{ label: 'What to do', go: ['tab-help', function () { INDX.help && INDX.help.show('clog', f.tool); }] }] });
    });
    // a measured result waiting for Save
    var pend = v.indx_pending;
    if (pend && typeof pend === 'object' && Object.keys(pend).length) {
      out.push({ id: 'pending', level: 'warn', tab: 'tab-setup', title: 'A measured result waits for Save', text: 'Save keeps it; the old values are shown next to the new ones on Setup.',
        actions: [{ label: 'Save it', cmd: 'INDX_SAVE_PENDING' }, { label: 'Look first', go: ['tab-setup'] }] });
    }
    // the last seat check failed
    var sc = INDX.macro('_INDX_SEAT_CHECK'), act = +(v.active_tool != null ? v.active_tool : -1);
    if (act >= 0 && sc.ok != null && !+sc.ok && sc.force_g != null) {
      out.push({ id: 'seat:' + act + ':' + Math.round(sc.force_g), level: 'warn', tab: 'tab-help', dismiss: true, title: 'Seat check failed on ' + name(v, act),
        text: 'The load cell read ' + Math.round(sc.force_g) + ' g after the pickup.', actions: [{ label: 'What to do', go: ['tab-help', function () { INDX.help && INDX.help.show('pickup', act); }] }] });
    }
    // unfinished setup steps (what the user does, _INDX_STEP_GROUPS), the
    // next one first: one notification per step, so the Setup tab's count
    // is the number of steps left, its open routines named in the text
    var st = INDX.macro('_INDX_STATE'), defs = INDX.macro('_INDX_STEPS').steps || [], stat = {};
    (st.steps || []).forEach(function (p) { stat[p[0]] = p[1]; });
    var isOpen = function (k) { return /^(todo|redo|stop|new)$/.test(stat[k] || ''); };
    var gdefs = INDX.macro('_INDX_STEP_GROUPS').groups || [], groups = st.groups || [];
    if (groups.length) {
      var og = groups.map(function (g, i) { return { key: g[0], state: g[1], label: g[2], n: i + 1 }; })
        .filter(function (g) { return /^(todo|redo|stop|new)$/.test(g.state); });
      og.sort(function (a, b) { return (b.key === st.next_group) - (a.key === st.next_group); });
      og.forEach(function (g) {
        var gd = gdefs.filter(function (d) { return d.key === g.key; })[0] || { routines: [] };
        var rs = gd.routines.map(function (k) { return defs.filter(function (d) { return d.key === k; })[0]; }).filter(function (d) { return d && isOpen(d.key); });
        var next = g.key === st.next_group, s = g.state;
        var nd = rs.filter(function (d) { return d.key === st.next; })[0];
        var cmd = next && st.next_cmd ? '_INDX_GUIDE_RUN' : (rs[0] ? (rs[0].key === 'xy' ? 'INDX_CAL_XY' : rs[0].cmd) : 'INDX_SETUP');
        // [EL-UI-042] a step with prerequisites to tick (js/prereq.js) starts
        // from the Setup tab only, where its boxes are
        var gk = next && st.next_cmd ? st.next : (rs[0] ? rs[0].key : '');
        var ticks = window.IndxPrereq && IndxPrereq.gated(gk);
        out.push({ id: 'step:' + g.key + ':' + s + ':' + rs.length, level: s === 'stop' ? 'stop' : s === 'redo' ? 'warn' : 'info', tab: 'tab-setup',
          title: (next ? 'Next: step ' : s === 'redo' ? 'Measure again: step ' : s === 'stop' ? 'Blocked: step ' : 'To do: step ') + g.n + ', ' + g.label,
          text: (nd ? 'Next inside it: ' + nd.label + '. ' : '') + (rs.length ? 'Open: ' + rs.map(function (d) { return d.label; }).join(', ') + '.' : '') + (gd.hand ? ' ' + gd.hand + '.' : '') + (ticks ? ' Tick its checks on the Setup tab, then start it there.' : ''),
          actions: ticks ? [{ label: 'Open Setup', go: ['tab-setup'] }] : [{ label: next ? 'Start it' : 'Run it', cmd: cmd }, { label: 'Open Setup', go: ['tab-setup'] }] });
      });
    } else {
      // an older macro set without steps: one per routine
      var open = defs.filter(function (d) { return isOpen(d.key); });
      open.sort(function (a, b) { return (b.key === st.next) - (a.key === st.next); });
      open.forEach(function (d) {
        var s = stat[d.key], next = d.key === st.next;
        var cmd = next && st.next_cmd ? '_INDX_GUIDE_RUN' : d.key === 'xy' ? 'INDX_CAL_XY' : d.cmd;
        var ticks = window.IndxPrereq && IndxPrereq.gated(d.key);   // [EL-UI-042] started from the Setup tab
        out.push({ id: 'step:' + d.key + ':' + s, level: s === 'stop' ? 'stop' : s === 'redo' ? 'warn' : 'info', tab: 'tab-setup',
          title: (next ? 'Next setup step: ' : s === 'redo' ? 'Measure again: ' : s === 'stop' ? 'Blocked: ' : 'Setup step to do: ') + d.label,
          text: [d.needs ? 'Needs: ' + d.needs + '.' : '', d.moves ? 'Moves: ' + d.moves + '.' : '', d.time ? 'About ' + d.time + '.' : '', ticks ? 'Tick its checks on the Setup tab, then start it there.' : ''].filter(Boolean).join(' '),
          actions: ticks ? [{ label: 'Open Setup', go: ['tab-setup'] }] : [{ label: next ? 'Start it' : 'Run it', cmd: cmd }, { label: 'Open Setup', go: ['tab-setup'] }] });
      });
    }
    // offsets that came back with a stored tool: a light check
    var cal = v.indx_cal || {}, cz = cal.check_z || [], cxy = cal.check_xy || [], chk = cz.concat(cxy.filter(function (t) { return cz.indexOf(t) < 0; })).sort();
    if (chk.length) {
      out.push({ id: 'check:' + chk.join(','), level: 'info', tab: 'tab-setup', dismiss: true, title: 'Offsets restored from storage',
        text: chk.map(function (t) { return t === INDX.ref() ? name(v, t) + ' (reference)' : name(v, t); }).join(', ') + ': the offsets came back with the tool. A quick check is recommended (camera, a test print, or Z on the Tools tab).',
        actions: [{ label: 'Open Setup', go: ['tab-setup'] }] });
    }
    // the print preflight
    var pf = (state.indx_preflight || {}).last || {};
    if (pf.file && (pf.issues || []).some(function (i) { return i.level !== 'info'; })) {
      var hard = pf.issues.filter(function (i) { return i.level === 'hard'; });
      out.push({ id: 'pf:' + pf.at, level: hard.length ? 'stop' : 'warn', tab: 'tab-indx', dismiss: true,
        title: (pf.stopped ? 'Preflight stopped ' : 'Preflight: ') + pf.file,
        text: pf.issues.filter(function (i) { return i.level !== 'info'; }).map(function (i) { return i.text; }).join('; ') + '.',
        actions: (pf.stopped ? [{ label: 'Let it through once', cmd: 'INDX_PREFLIGHT_SKIP', confirm: true }] : []).concat([{ label: 'Open the tools', go: ['tab-indx'] },
          { label: 'What to do', go: ['tab-help', function () { INDX.help && INDX.help.show('preflight'); }] }]) });
    }
    // notices from the macros (INDX_NOTIFY), the preflight's own included
    ((state.indx_preflight || {}).notices || []).forEach(function (n2) {
      if (/^Preflight/.test(n2.title)) return;
      out.push({ id: 'note:' + n2.at, level: n2.level === 'stop' ? 'stop' : n2.level === 'warn' ? 'warn' : 'info', tab: 'tab-help', dismiss: true,
        title: n2.title, text: n2.msg, actions: [{ label: 'Open Help', go: ['tab-help', function () { var sy = INDX.help && INDX.help.match(n2.title + ' ' + n2.msg); if (sy) INDX.help.show(sy); }] }] });
    });
    // wear trends per tool
    ((state.indx_clog || {}).wear || []).forEach(function (w) {
      out.push({ id: 'wear:' + w.at, level: 'warn', tab: 'tab-help', dismiss: true, title: name(v, w.tool) + ': wear', text: w.why + '.',
        actions: [{ label: 'Check the dock slowly', cmd: 'INDX_CAL_DOCK_CHECK TOOL=' + w.tool }, { label: 'Open Help', go: ['tab-help', function () { INDX.help && INDX.help.show('pickup', w.tool); }] }] });
    });
    // the part cooling is not set (the support log records it). The setup's
    // hardware step asks for it and has its own notification above while it
    // is open; this one only when that step does not cover it
    var pc = INDX.macro('_INDX_MACHINE').part_cooling;
    if (pc === 'not_set' && !/^(todo|redo|stop|new)$/.test(stat.hw || '')) {
      out.push({ id: 'cooling', level: 'info', tab: 'tab-settings', dismiss: true, title: 'Which part cooling does the printer have?',
        text: 'Set it once in Settings, Machine, Part cooling fan. The support log records it with every print, so cooling can be compared with print results.',
        actions: [{ label: 'Open Settings', go: ['tab-settings', function () { var c = document.getElementById('set-printer-h'); if (c) { if (INDX.reveal) INDX.reveal(c); c.scrollIntoView(); } }] }] });
    }
    // the health check
    var hd = INDX.healthDue ? INDX.healthDue() : null;
    if (hd) {
      out.push({ id: 'health:' + Math.floor(Date.now() / 86400000), level: 'info', tab: 'tab-settings', dismiss: true, title: 'Health check due',
        text: hd.text.charAt(0).toUpperCase() + hd.text.slice(1) + ': the machine checks and one cycle of every tool show drift before it spoils a print. Then Mark as done in Settings.',
        actions: [{ label: 'Machine checks', cmd: 'INDX_MACHINE_CHECKS' }, { label: 'Cycle every tool once', cmd: 'INDX_CYCLE_TOOLS ROUNDS=1' }, { label: 'Open Settings', go: ['tab-settings', function () { var c = document.getElementById('hc-h'); if (c) { if (INDX.reveal) INDX.reveal(c); c.scrollIntoView(); } }] }] });
    }
    // toolhead firmware older than Klipper
    var fwi = INDX.firmware ? INDX.firmware() : null;
    if (fwi && fwi.available && fwi.toolboard_version && fwi.host_version && !fwi.match) {
      out.push({ id: 'fw:' + fwi.host_version + ':' + fwi.toolboard_version, level: 'info', tab: 'tab-settings', dismiss: true, title: 'Toolhead firmware update',
        text: 'The toolboard runs ' + fwi.toolboard_version + ', Klipper is ' + fwi.host_version + '. Building it from this Klipper makes them match.',
        actions: [{ label: 'Open Settings', go: ['tab-settings', function () { var c = document.getElementById('fw-card'); if (c) { if (INDX.reveal) INDX.reveal(c); c.scrollIntoView(); } }] }] });
    }
    // an INDX update is available
    var iu = INDX.indxUpdate ? INDX.indxUpdate() : null;
    if (iu && iu.behind > 0) {
      out.push({ id: 'indxup:' + iu.remote, level: 'info', tab: 'tab-settings', dismiss: true, title: 'INDX update available',
        text: iu.behind + ' change' + (iu.behind === 1 ? '' : 's') + ' to ' + (iu.remote || 'the latest') + ': ' + iu.commits.slice(0, 3).map(function (c) { return (c.subject || '').split('\n')[0]; }).join('; ') + (iu.behind > 3 ? '…' : '.'),
        actions: [{ label: 'Open Settings', go: ['tab-settings', function () { var c = document.getElementById('up-h'); if (c) { if (INDX.reveal) INDX.reveal(c); c.scrollIntoView(); } }] }] });
    }
    // nozzles due for a check after abrasive filament
    var db = v.indx_tools_db || {}, live = (INDX.macro('_INDX_FIL_USE').use) || {};
    var lim = +INDX.macro('_INDX_TOOLS').abrasive_limit || 1000, n = +INDX.macro('TOOL_POSITIONS').tool_count || 0;
    for (var t = 0; t < n; t++) {
      var rec = db[v['t' + t + '_name']] || {}, ab = (+rec.ab || 0) + (+((live[String(t)] || [0, 0])[1]) || 0);
      if (ab >= lim) out.push({ id: 'abrasive:' + v['t' + t + '_name'] + ':' + Math.floor(ab / lim), level: 'warn', tab: 'tab-indx', dismiss: true,
        title: name(v, t) + ': nozzle due for a check', text: kg(ab) + ' of abrasive filament since the last inspection. Look for a worn, wider or scored nozzle tip.',
        actions: [{ label: 'What to look for', go: ['tab-help', (function (tt) { return function () { INDX.help && INDX.help.show('abrasive', tt); }; })(t)] },
                  { label: 'Nozzle inspected', cmd: 'INDX_TOOL_INSPECTED TOOL=' + t, confirm: true },
                  { label: 'Photograph it', go: ['tab-camera', (function (tt) { return function () { INDX.run('INDX_CAM_GOTO TOOL=' + tt + ' HOME=1'); }; })(t)] }] });
    }
    var gone = (INDX.ui && INDX.ui().dismissed) || {};
    return out.filter(function (x) { return !(x.dismiss && gone[x.id]); });
  }

  var sig = '', open = false;
  var last = [];
  INDX.notices = function () { return last; };      // the dash counts them
  function render(state) {
    var list = collect(state);
    last = list;
    var st = INDX.macro('_INDX_STATE'), stepsLeft = (st.groups || []).length ? Math.max(0, (+st.total || 0) - (+st.done || 0)) : null;
    var s = JSON.stringify(list.map(function (x) { return [x.id, x.title, x.text]; })) + open + stepsLeft;
    if (s === sig) return;
    sig = s;
    var bell = $('bell'), count = $('bell-count');
    count.textContent = list.length ? String(list.length) : '';
    count.hidden = !list.length;
    bell.classList.toggle('has', list.length > 0);
    bell.classList.toggle('stop', list.some(function (x) { return x.level === 'stop'; }));
    bell.setAttribute('aria-label', list.length ? list.length + ' notification' + (list.length === 1 ? '' : 's') : 'No notifications');
    // a dot on each tab that has something (the count is in its label for
    // screen readers; the bell lists them). Setup: the steps left, the
    // same number INDX_SETUP says (_INDX_STATE total - done, one step per
    // intervention); a result waiting for Save and the offset check stay in
    // the bell only. An older macro set without steps counts its notices.
    TABS.forEach(function (id) {
      var tab = $(id);
      if (!tab) return;
      var c = id === 'tab-setup' && stepsLeft != null ? stepsLeft : list.filter(function (x) { return x.tab === id; }).length, b = tab.querySelector('.tab-badge');
      if (!b) { b = document.createElement('span'); b.className = 'tab-badge'; tab.appendChild(b); }
      b.hidden = !c;
      b.setAttribute('role', 'img');
      b.setAttribute('aria-label', !c ? '' : id === 'tab-setup' && stepsLeft != null ? c + ' setup step' + (c === 1 ? '' : 's') + ' left' : c + ' notification' + (c === 1 ? '' : 's'));
    });
    var box = $('notify-list');
    box.textContent = '';
    if (!list.length) box.appendChild(Object.assign(document.createElement('p'), { className: 'hint', textContent: 'Nothing needs your attention.' }));
    list.forEach(function (x) {
      var li = document.createElement('article');
      li.className = 'note note-' + x.level;
      var h = document.createElement('h3');
      h.appendChild(Object.assign(document.createElement('span'), { className: 'note-mark', textContent: x.level === 'stop' ? '!' : x.level === 'warn' ? '!' : 'i', 'aria-hidden': 'true' }));
      h.appendChild(document.createTextNode(x.title));
      li.appendChild(h);
      li.appendChild(Object.assign(document.createElement('p'), { textContent: x.text }));
      var row = document.createElement('div');
      row.className = 'row';
      x.actions.forEach(function (a, i) {
        var b = document.createElement('button');
        b.type = 'button'; b.textContent = a.label;
        if (i === 0) b.className = 'primary';
        if (a.cmd && a.confirm) INDX.confirmClick(b, function () { INDX.run(a.cmd); });
        else if (a.cmd) b.setAttribute('data-cmd', a.cmd);
        else b.addEventListener('click', function () { show(false); $(a.go[0]).click(); window.scrollTo(0, 0); if (a.go[1]) a.go[1](); });
        row.appendChild(b);
      });
      if (x.dismiss) {
        var d = document.createElement('button');
        d.type = 'button'; d.textContent = 'Dismiss';
        d.addEventListener('click', function () { dismiss([x.id]); });
        row.appendChild(d);
      }
      li.appendChild(row);
      box.appendChild(li);
    });
    var da = $('notify-dismiss-all');
    da.hidden = !list.some(function (x) { return x.dismiss; });
    da.onclick = function () { dismiss(list.filter(function (x) { return x.dismiss; }).map(function (x) { return x.id; })); };
  }

  function dismiss(ids) {
    if (!INDX.ui) return;
    var ui = INDX.ui(), d = ui.dismissed || (ui.dismissed = {}), now = Math.round(Date.now() / 1000);
    ids.forEach(function (id) { d[id] = now; });
    // forget dismissals older than 60 days
    Object.keys(d).forEach(function (k) { if (now - d[k] > 5184000) delete d[k]; });
    INDX.uiSave();
    sig = '';
    render(INDX.state);
  }

  function show(on) {
    open = on;
    $('notify-panel').hidden = !on;
    $('bell').setAttribute('aria-expanded', on ? 'true' : 'false');
    if (on) $('notify-panel').focus();
  }
  $('bell').addEventListener('click', function () { show(!open); });
  $('notify-close').addEventListener('click', function () { show(false); $('bell').focus(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && open) { show(false); $('bell').focus(); } });
  INDX.onStatus(render);
})();
