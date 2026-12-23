/* INDX Suite interface: connection, setup status, dialogs, console, settings.
 * Plain JavaScript, no build step. Talks only to Moonraker.
 */
(function () {
  'use strict';

  var $ = function (id) { return document.getElementById(id); };

  // ---- per-viewer conveniences (browser storage may be blocked) ----
  function load(key, dflt) {
    try { var v = localStorage.getItem('indx.' + key); return v == null ? dflt : v; } catch (e) { return dflt; }
  }
  function store(key, v) { try { localStorage.setItem('indx.' + key, v); } catch (e) { /* ignore */ } }

  var params = new URLSearchParams(location.search);
  var base = params.get('moonraker') || load('moonraker', '');

  // ---- theme ----
  function applyTheme(t) {
    document.documentElement.setAttribute('data-theme', t);
    var r = document.querySelector('input[name="theme"][value="' + t + '"]');
    if (r) r.checked = true;
  }
  applyTheme(load('theme', 'dark'));
  document.querySelectorAll('input[name="theme"]').forEach(function (r) {
    r.addEventListener('change', function () { if (r.checked) { applyTheme(r.value); store('theme', r.value); } });
  });

  // ---- tabs (WAI-ARIA tabs pattern) ----
  // [EL-UI-017] The top row holds Tools, Setup, Print, Help and More. More is
  // not a panel: it opens a second row with Camera, Console and Settings. The
  // main tabs only: Settings has its own tablist (js/settab.js). Every other
  // script switches tabs by clicking a tab id, so all seven ids stay.
  var rowMain = Array.prototype.slice.call(document.querySelectorAll('#tabs-main [role="tab"]'));
  var rowMore = Array.prototype.slice.call(document.querySelectorAll('#tabs-more [role="tab"]'));
  var moreBtn = $('tab-more'), moreRow = $('tabs-more');
  // the tabs that own a panel (More does not)
  var tabs = rowMain.filter(function (t) { return t !== moreBtn; }).concat(rowMore);
  function setMore(open) {
    moreRow.hidden = !open;
    moreBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
  }
  function selectTab(tab, focus) {
    var inMore = rowMore.indexOf(tab) >= 0;
    tabs.forEach(function (t) {
      var on = t === tab;
      t.setAttribute('aria-selected', on ? 'true' : 'false');
      $(t.getAttribute('aria-controls')).hidden = !on;
    });
    // More is the current top-level tab while one of its three is shown, and
    // its row stays open then; choosing a top-row tab closes the row
    moreBtn.setAttribute('aria-selected', inMore ? 'true' : 'false');
    setMore(inMore);
    // one tab stop per row: the current tab, else the first
    rowMain.forEach(function (t) {
      t.tabIndex = (inMore ? t === moreBtn : t === tab) ? 0 : -1;
    });
    rowMore.forEach(function (t) { t.tabIndex = (inMore ? t === tab : t === rowMore[0]) ? 0 : -1; });
    if (focus) tab.focus();
    store('tab', tab.id);
    document.dispatchEvent(new CustomEvent('indx-tab', { detail: tab.id }));
  }
  // arrow keys move within one row; a tab selects as it gets focus, More only
  // takes focus (Enter or Space opens it)
  function wireRow(row) {
    row.forEach(function (t, i) {
      t.addEventListener('keydown', function (e) {
        var k = e.key, j = null;
        if (k === 'ArrowRight') j = (i + 1) % row.length;
        else if (k === 'ArrowLeft') j = (i - 1 + row.length) % row.length;
        else if (k === 'Home') j = 0;
        else if (k === 'End') j = row.length - 1;
        if (j == null) return;
        e.preventDefault();
        if (row[j] === moreBtn) moreBtn.focus(); else selectTab(row[j], true);
      });
    });
  }
  tabs.forEach(function (t) { t.addEventListener('click', function () { selectTab(t, false); }); });
  wireRow(rowMain); wireRow(rowMore);
  // More opens or closes the second row; it stays open while one of its tabs
  // is the current one
  moreBtn.addEventListener('click', function () {
    if (!moreRow.hidden && moreBtn.getAttribute('aria-selected') === 'true') return;
    setMore(moreRow.hidden);
  });
  // a dot on More when Camera, Console or Settings carries one (js/notify.js
  // sets those)
  function syncMoreBadge() {
    var any = rowMore.some(function (t) { var b = t.querySelector('.tab-badge'); return b && !b.hidden; });
    var mb = moreBtn.querySelector('.tab-badge');
    if (!mb) { mb = document.createElement('span'); mb.className = 'tab-badge'; mb.setAttribute('role', 'img'); moreBtn.appendChild(mb); }
    mb.hidden = !any;
    mb.setAttribute('aria-label', any ? 'Something needs attention under More' : '');
  }
  new MutationObserver(syncMoreBadge).observe(moreRow, { subtree: true, childList: true, attributes: true, attributeFilter: ['hidden'] });
  syncMoreBadge();
  var lastTab = $(load('tab', 'tab-indx'));
  selectTab(lastTab && tabs.indexOf(lastTab) >= 0 ? lastTab : $('tab-indx'), false);

  // ---- show commands ----
  // [EL-UI-017] Off by default: the G-code under dialog buttons and in the busy
  // line stays out of sight (the Console shows it all the time). A class on
  // <html> hides the command text in CSS, so a switch applies at once.
  var showCmds = load('showcmds', '0') === '1';
  function applyShowCmds(on) {
    showCmds = on;
    document.documentElement.classList.toggle('hide-cmds', !on);
    $('show-cmds').checked = on;
  }
  applyShowCmds(showCmds);
  $('show-cmds').addEventListener('change', function () { applyShowCmds(this.checked); store('showcmds', this.checked ? '1' : '0'); });
  // the busy line names what runs: the command when commands are shown, else
  // the pressed button's label (empty when it is not known)
  function busyWhat(cmd, label) { return showCmds ? cmd : (label || ''); }

  // ---- state ----
  var state = {};
  // Moonraker sends, per printer object, the fields that changed, each with
  // its whole new value. So merge per object and replace field values: a
  // deeper merge would keep keys a macro removed from a dict variable.
  function merge(dst, src) {
    Object.keys(src).forEach(function (obj) {
      var v = src[obj];
      if (v && typeof v === 'object' && !Array.isArray(v)) {
        if (!dst[obj] || typeof dst[obj] !== 'object') dst[obj] = {};
        Object.keys(v).forEach(function (f) { dst[obj][f] = v[f]; });
      } else dst[obj] = v;
    });
  }
  function sv() { return (state.save_variables && state.save_variables.variables) || {}; }
  function macro(name) { return state['gcode_macro ' + name] || {}; }
  // [EL-SET-095] A single tool, no dock (TOOL_POSITIONS single_tool): the
  // setup tables carry their own wording for it (label_single, needs_single,
  // moves_single, hand_single), put in place of the usual one here, so every
  // reader of the tables shows it
  function singleTool() { var v = macro('TOOL_POSITIONS').single_tool; return v === true || v === 1 || v === 'True' || v === 'true'; }
  function worded(list) {
    if (!singleTool()) return list || [];
    return (list || []).map(function (d) {
      var o = Object.assign({}, d);
      ['label', 'needs', 'moves', 'hand'].forEach(function (k) { if (d[k + '_single'] !== undefined) o[k] = d[k + '_single']; });
      return o;
    });
  }
  // the routines a single tool leaves out of the setup: not listed
  var SINGLE_OUT = { docks: 1, clearance: 1, test: 1, latch: 1, lock: 1, z: 1, xy: 1, xyfind: 1 };

  var mr = new window.Moonraker(base);
  var listeners = [];
  var INDX = window.INDX = {
    mr: mr, state: state, sv: sv, macro: macro,
    single: singleTool,
    stepDefs: function () { return worded(macro('_INDX_STEPS').steps); },
    groupDefs: function () { return worded(macro('_INDX_STEP_GROUPS').groups); },
    // the reference tool: Z homes on it, every offset is relative to it
    ref: function () { var r = parseInt(sv().ref_tool, 10); return isNaN(r) ? 0 : r; },
    onStatus: function (fn) { listeners.push(fn); },
    // what a print locks (js/printlock.js): the lock as the last status says it
    lock: function () { return window.IndxPrintLock.of(state); },
    lockSync: function () { lockSync(); },
    run: run, say: say, alert: showAlert, busy: setBusy, confirmClick: function (b, a, o) { confirmClick(b, a, o); }, confirmDialog: function (t, x, o) { return confirmDialog(t, x, o); },
    // interface settings kept in Moonraker (the same on every device)
    ui: function () { return ui; },
    uiSave: function () { if (mr.connected) mr.dbSet('ui', ui).catch(function () {}); },
    cfg: {},
    live: window.IndxLive.track(),   // the head's live position, for the machine map (js/livepos.js)
    homing: window.IndxHoming.track(),   // which axis is being homed, for the homing drawing (js/homing.js)
    extRot: window.IndxExtRot.track(),   // the drive gear's angle, for the status line's check mark (js/extrot.js)
    extensions: [],   // printer.indx_api.extensions, read at each connection
    seatGrams: function () { return seatGrams(); },
    headUncertain: function () { return headUncertain(); },
    lcText: function () { return ($('lc-word').textContent + ' ' + $('lc-why').textContent).trim(); },
    fullNote: function (el, what, more) { return fullNote(el, what, more); },
    lcShort: function () { return $('lc-rating').getAttribute('data-rated') === '0' ? 'Load cell: not rated yet.' : ($('lc-word').textContent + ' ' + $('lc-why').textContent).trim(); }
  };

  // ---- live regions ----
  function setBusy(text) { $('busy').textContent = text || ''; }
  // Klipper wraps a macro's own error in its plumbing ("Error evaluating
  // 'gcode_macro X:gcode': klippy.gcode.CommandError: ..."): show the message only
  function cleanError(text) {
    return String(text || '').replace(/Error evaluating '[^']*':\s*/g, '').replace(/klippy\.gcode\.CommandError:\s*/g, '').replace(/^\{'error': '?|'?\}$/g, '').trim();
  }
  function showAlert(text) { $('alert').textContent = cleanError(text); }
  function say(text, cls) { logLine(text, cls); }

  // A button that asks before it acts: the first press turns it into
  // "Click again to confirm" for a few seconds
  // A feature that needs the full INDX install (its Klipper modules or the
  // Moonraker component): say what it does and that the full install adds
  // it, so people know it exists. el: the element to fill (or null to get
  // the node); what: what the feature does.
  var INSTALL_URL = 'https://github.com/BondtechAB/INDX/tree/suite-beta#full-install-recommended-or-indx-macros';   // the suite-beta branch until INDX Suite is on main
  // more: a subject. The sentence then opens from a More information button
  // (js/moreinfo.js) next to the badge and the link [EL-UI-035].
  function fullNote(el, what, more) {
    var d = document.createElement('div');
    d.className = 'full-note';
    var b = document.createElement('span'); b.className = 'full-badge'; b.textContent = 'Full install';
    var a = document.createElement('a'); a.href = INSTALL_URL; a.target = '_blank'; a.rel = 'noopener'; a.textContent = 'How to get it ↗';
    if (more && window.INDX && window.INDX.moreButton) d.append(b, document.createTextNode(' '), window.INDX.moreButton({ title: more, text: what, id: 'more-full-' + more.replace(/[^a-z0-9]/gi, '') }), document.createTextNode(' '), a);
    else d.append(b, document.createTextNode(' ' + what + ' '), a);
    if (el) { el.textContent = ''; el.appendChild(d); }
    return d;
  }

  // The second step: click again within 4 s. A second click sooner than
  // 0.45 s is ignored, so a double tap on a phone does not confirm by
  // accident. With opts.dialog ({title, text, ok}), or data-confirm-title /
  // -text / -ok on the button, it asks in a dialog that says what will
  // happen instead (the heaviest actions).
  function confirmClick(btn, action, opts) {
    var label = btn.textContent, timer = null, armed = 0;
    btn.addEventListener('click', function () {
      var ds = btn.dataset || {};
      if ((opts && opts.dialog) || ds.confirmTitle) {
        var d = opts && opts.dialog ? (typeof opts.dialog === 'function' ? opts.dialog() : opts.dialog) : { title: ds.confirmTitle, text: ds.confirmText || '', ok: ds.confirmOk };
        if (!d) { action(); return; }
        confirmDialog(d.title, d.text, d.ok).then(function (ok) { if (ok) action(); });
        return;
      }
      if (!btn.classList.contains('confirming')) {
        btn.classList.add('confirming');
        btn.textContent = 'Click again to confirm';
        armed = Date.now();
        timer = setTimeout(function () { btn.classList.remove('confirming'); btn.textContent = label; }, 4000);
        return;
      }
      if (Date.now() - armed < 450) return;
      clearTimeout(timer);
      btn.classList.remove('confirming');
      btn.textContent = label;
      action();
    });
  }
  function confirmDialog(title, text, ok) {
    var dlg = $('confirm-dlg');
    $('confirm-title').textContent = title;
    $('confirm-text').textContent = text;
    $('confirm-ok').textContent = ok || 'Yes, go ahead';
    return new Promise(function (resolve) {
      function done(v) { $('confirm-ok').onclick = $('confirm-cancel').onclick = null; dlg.onclose = null; if (dlg.open) dlg.close(); resolve(v); }
      $('confirm-ok').onclick = function () { done(true); };
      $('confirm-cancel').onclick = function () { done(false); };
      dlg.onclose = function () { done(false); };
      dlg.showModal();
      $('confirm-cancel').focus();
    });
  }
  // INDX is not sure what is on the head: after a shutdown seen by this
  // page, or when the load cell disagrees with the recorded tool
  var crashSeen = false;
  function headUncertain() {
    var lc = $('lc-rating');
    return crashSeen || !!(lc && /\bstop\b/.test(lc.className));
  }

  // Purchase links: each can be hidden with its x, kept in Moonraker (ui)
  // so it stays hidden on every device; Settings, Look shows them again
  var ui = { hidden_links: [] };
  function applyLinks() {
    document.querySelectorAll('[data-link]').forEach(function (e) {
      var off = ui.hidden_links.indexOf(e.getAttribute('data-link')) >= 0;
      e.classList.toggle('link-off', off);
    });
    $('links-show').hidden = !ui.hidden_links.length;
  }
  document.querySelectorAll('.buy-hide').forEach(function (b) {
    b.addEventListener('click', function () {
      var id = b.closest('[data-link]').getAttribute('data-link');
      if (ui.hidden_links.indexOf(id) < 0) ui.hidden_links.push(id);
      applyLinks();
      if (mr.connected) mr.dbSet('ui', ui).catch(function () {});
    });
  });
  $('links-show').addEventListener('click', function () {
    ui.hidden_links = [];
    applyLinks();
    if (mr.connected) mr.dbSet('ui', ui).catch(function () {});
  });

  // ---- running commands ----
  var running = 0;
  function run(cmd, opts) {
    opts = opts || {};
    var what = busyWhat(cmd, opts.label);   // [EL-UI-017]
    // a command the macros refuse in a print (the lists of js/printlock.js):
    // nothing is sent, and it says why [EL-SET-061]
    var plk = window.IndxPrintLock.of(state);
    if (plk.printing && window.IndxPrintLock.cmdLocked(cmd, plk)) {
      showAlert(window.IndxPrintLock.REASON);
      var le = new Error(window.IndxPrintLock.REASON);
      le.notSent = true;
      return opts.rethrow ? Promise.reject(le) : Promise.resolve();
    }
    // No connection: nothing is sent and nothing is held for later (see
    // setOffline). Said as what it is, not as a stop or an error.
    if (!mr.connected) {
      setBusy('Not sent, no connection to the printer' + (what ? ': ' + what : '') + '. Reconnecting…');
      logLine('Not sent (no connection to the printer): ' + cmd, 'l-off');
      var ne = new Error('Not sent: no connection to the printer');
      ne.offline = ne.notSent = true;
      return opts.rethrow ? Promise.reject(ne) : Promise.resolve();
    }
    running++;
    showAlert('');   // a new command: the last error is history (still in the console)
    setBusy(what ? 'Running: ' + what : 'Working…');
    logLine('> ' + cmd, 'l-cmd');
    return mr.gcode(cmd).then(function (r) {
      running--;
      setBusy(running ? $('busy').textContent : what ? 'Done: ' + what : 'Done.');
      if (opts.refresh !== false) refreshStatus();
      return r;
    }, function (e) {
      running--;
      // the connection dropped while it ran: the printer carries on
      if (e.offline) {
        setBusy('Connection lost' + (what ? ' while running: ' + what : '') + '. The printer carries on; reconnecting…');
        if (opts.rethrow) throw e;
        return;
      }
      setBusy(what ? 'Stopped: ' + what : 'Stopped.');
      showAlert(e.message);
      if (opts.refresh !== false) refreshStatus();
      if (opts.rethrow) throw e;
    });
  }

  // INDX_STATUS QUIET=1 works out _INDX_STATE for the interface: merged, one at a
  // time, only after init_done (INIT_STATE runs it once after a restart).
  // FORCE (Refresh) skips the init_done wait. [EL-UI-001]
  // Never while the printer moves or runs commands: held until it stands
  // still, then sent (js/statusgate.js). [EL-PY-025]
  var statusTimer = null, statusBusy = false, statusAgain = false;
  var statusGate = window.IndxStatusGate.gate();
  function refreshStatus(force) {
    if (!mr.connected) return;
    if (statusBusy) { statusAgain = true; return; }
    clearTimeout(statusTimer);
    statusTimer = setTimeout(function () {
      statusTimer = null;
      var d = statusGate.check(state, force), wait = 'Refresh: waits until the printer stands still.';
      if (d === 'hold' && force) setBusy(wait);
      if (d !== 'send') return;
      if ($('busy').textContent === wait) setBusy('');
      statusBusy = true;
      mr.gcode('INDX_STATUS QUIET=1').catch(function () { /* older macros or Klipper busy */ }).then(function () {
        statusBusy = false;
        if (statusAgain) { statusAgain = false; refreshStatus(); }
      });
    }, 300);
  }
  // Klipper gone: the last ready state and init_done are stale until the
  // subscription after the restart brings new ones
  function klippyGone(ks) {
    state.webhooks = state.webhooks || {};
    state.webhooks.state = ks;
    if (state['gcode_macro _TOOLCHANGE_VARS']) state['gcode_macro _TOOLCHANGE_VARS'].init_done = 0;
    renderStatusLine();   // the label: red after a shutdown, orange while Klipper is stopped
  }

  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('button[data-cmd]');
    if (!b || b.disabled) return;
    // [EL-UI-017] the button's own words, for the busy line when commands are hidden
    var lab = b.cloneNode(true);
    Array.prototype.forEach.call(lab.querySelectorAll('.cmdtext, .tab-badge'), function (n) { n.remove(); });
    var runOpts = { label: lab.textContent.replace(/\s+/g, ' ').trim() };
    if (!mr.connected) { run(b.getAttribute('data-cmd'), runOpts); return; }   // says it is not sent
    var cmd = b.getAttribute('data-cmd');
    // homing after a crash: look at the machine first
    if (/^G28\b/.test(cmd) && headUncertain()) {
      confirmDialog('Home all axes?', 'INDX is not sure what is on the head (Klipper stopped, or the load cell disagrees with the recorded tool). Look at the machine first: is a tool on the head, seated straight, nothing bent or in the way? If the head does not match, fix that on the Help tab before homing.', 'It is clear: home').then(function (ok) {
        if (ok) { crashSeen = false; run(cmd, runOpts); }
      });
      return;
    }
    run(cmd, runOpts);
  });
  $('refresh-btn').addEventListener('click', function () { refreshStatus(true); });
  // [EL-UI-042] the sticky top (header, status line, open panels): its height
  // as --top-h, the page's scroll padding, so a jump to a card stops under it
  (function () {
    var top = $('top-sticky');
    if (!top || !window.ResizeObserver) return;
    new ResizeObserver(function () { document.documentElement.style.setProperty('--top-h', top.offsetHeight + 'px'); }).observe(top);
  })();
  // [EL-UI-018] the head routines by hand live on the first tab: show it and
  // go to the card (just the tab switch while the card is not there)
  $('head-by-hand-btn').addEventListener('click', function () {
    selectTab($('tab-indx'), false);
    var card = $('head-hand');
    if (!card) return;
    var fold = card.querySelector(':scope > h2 > button.fold');
    if (fold && fold.getAttribute('aria-expanded') === 'false') fold.click();
    if (INDX.reveal) INDX.reveal(card);
    card.scrollIntoView({ block: 'start' });
  });
  $('next-btn').addEventListener('click', function () {
    // the guide from here: a passing result is saved and the next step
    // follows by itself, until a hand, a choice or a failed check
    var cmd = macro('_INDX_STATE').next_cmd;
    if (cmd) run('_INDX_GUIDE_RUN');
  });

  // ---- connection ----
  var SUBSCRIBE = {
    toolhead: ['position', 'homed_axes', 'axis_minimum', 'axis_maximum', 'max_velocity', 'max_accel'],
    gcode_move: ['homing_origin', 'gcode_position', 'position'],
    save_variables: null,
    print_stats: ['state', 'print_duration'],
    virtual_sdcard: ['progress'],
    extruder: ['temperature', 'target', 'power'],
    heater_bed: ['temperature', 'target', 'power'],
    'gcode_macro _INDX_SEAT_CHECK': ['force_g', 'ok'],
    'gcode_macro INDX_CYCLE_TOOLS': ['left', 'round', 'rounds'],
    'gcode_macro INDX_CLEAN_ALL': ['active', 'state', 'tools', 'idx', 'tool', 'temp'],
    webhooks: ['state', 'state_message'],
    load_cell_probe: ['force_g', 'is_calibrated', 'tare_counts', 'counts_per_gram'],
    'gcode_macro _INDX_STATE': null,
    'gcode_macro _INDX_STEPS': null,
    'gcode_macro _INDX_STEP_GROUPS': null,
    'gcode_macro _INDX_PENDING': null,
    'gcode_macro _TOOLCHANGE_VARS': ['toolhead_state', 'mode', 'init_done', 'applied_print_z'],
    'gcode_macro TOOL_POSITIONS': null,
    'gcode_macro INDX_UNLOAD': ['unload_length', 'unload_speed', 'purge'],
    // the settings and commands the macros refuse in a print (js/printlock.js reads them)
    'gcode_macro _INDX_SETTINGS': ['locked_in_print', 'locked_cmds', 'locked_cmds_printing'],
    'gcode_macro INDX_CAL_HOMING': ['samples'],
    'gcode_macro LOAD_FILAMENT': ['filament_presets'],
    'gcode_macro _INDX_FIL_USE': ['use', 'picks'],
    'gcode_macro _INDX_TOOLS': ['abrasive_limit', 'spool_sync', 'spool_macro', 'names'],
    'gcode_macro _INDX_MACHINE': ['part_cooling'],
    'gcode_macro _INDX_FEEDBACK': ['enabled'],
    'gcode_macro _INDX_FUN': ['enabled'],
    'gcode_macro _INDX_HEAT_WATCH': ['enabled', 'max_deviation', 'hold_s', 'include_bed'],
    'gcode_macro INDX_HEALTH': ['every_tc', 'every_h'],
    'gcode_macro INDX_PRINT_CHECK': ['skip'],
    'gcode_macro _CAL_GOTO_CAMPOS': ['at_cam', 'z_floor', 'lane_y'],
    'gcode_macro _LOADCELL_TRUE': null,
    'gcode_macro _INDX_LC_STORE': ['empty_g', 'seated_g', 'now_g'],
    'gcode_macro _INDX_CAM_POWER': ['value'],
    'gcode_macro PRIME_GRID': ['held', 'held_tool', 'held_why'],
    'gcode_macro TOOL_Z_MEASURE': ['last_tool', 'last_dev', 'last_ok', 'last_n'],
    'gcode_macro _PRIME_FLOW_CHECK': ['ok', 'fed', 'peak', 'n'],
    'gcode_macro _PRIME_SETTINGS': ['lane_rows', 'prime_tune', 'tune_octave', 'dated_tunes'],
    'gcode_macro _INDX_PRINT_DEFAULTS': ['cfg'],
    // the Y axis for the docks (INDX_STATUS works it out): the [stepper_y]
    // values under the clearance step [EL-SET-054]
    'gcode_macro _INDX_Y_AXIS': ['plan'],
    // Printing while Klipper runs commands: tells after a reconnect whether
    // a routine whose answer was lost still runs
    idle_timeout: ['state'],
    // whether the gantry is level: the camera steps (js/camwiz.js)
    quad_gantry_level: ['applied'], z_tilt: ['applied'], z_tilt_ng: ['applied']
  };

  // A macro variable another script of the interface shows: watched with the next
  // subscription, and at once when the interface is subscribed already. The
  // Settings tab reads every setting back from its macro's variables; one
  // that was not in the list above stayed empty (a choice, a number) or Off
  // (a switch) whatever was saved, so a saved change looked like none.
  // [EL-UI-031]
  var subscribed = false, watchTimer = null;
  INDX.watch = function (macro, v) {
    var k = 'gcode_macro ' + macro;
    if (SUBSCRIBE[k] === null) return;
    if (!SUBSCRIBE[k]) SUBSCRIBE[k] = [];
    if (SUBSCRIBE[k].indexOf(v) >= 0) return;
    SUBSCRIBE[k].push(v);
    if (subscribed && !watchTimer) watchTimer = setTimeout(function () {
      watchTimer = null;
      mr.subscribe(SUBSCRIBE).then(function (r) { merge(state, r.status || {}); render(); }, function () {});
    }, 0);
  };

  // The connection label in the top bar: words and dot colour from one answer
  // (js/connstate.js), green only once Klipper reports ready. Set again with
  // every status line (renderStatusLine) and every Klipper and connection event.
  var wsState = 'closed';
  function connShow() {
    var c = $('conn'), r = window.IndxConnState.of(wsState, (state.webhooks && state.webhooks.state) || '', everOpen);
    if (c.getAttribute('data-level') !== r.level) c.setAttribute('data-level', r.level);
    if (c.textContent !== r.text) c.textContent = r.text;
  }
  mr.on('state', function (s) {
    var c = $('conn');
    wsState = s;
    c.setAttribute('data-state', s);
    // Klipper's last state is not known without the connection: the
    // subscription after the reconnect brings it, until then not green
    if (s !== 'open' && state.webhooks) state.webhooks.state = '';
    setOffline(s !== 'open');
    renderStatusLine();
    if (s === 'open') {
      c.title = mr.httpBase();
      showAlert('');
      var first = !everOpen;
      if (everOpen) replayMissed();
      everOpen = true;
      // Every temperature sensor the printer has (the INDX board's too)
      mr.call('printer.objects.list').then(function (r) {
        var api = false;
        (r.objects || []).forEach(function (o) {
          if (/^(temperature_sensor|temperature_fan) /.test(o)) SUBSCRIBE[o] = ['temperature'];
          if (o === 'indx_clog') SUBSCRIBE[o] = ['mode', 'findings', 'tools', 'log', 'wear', 'soak', 'tap', 'feedback'];
          if (o === 'indx_preflight') SUBSCRIBE[o] = null;
          if (o === 'indx_remap') SUBSCRIBE[o] = ['plan'];
          if (o === 'indx_data') SUBSCRIBE[o] = ['bundle', 'report'];
          // where the head is right now and how fast it moves, for the map [EL-UI-021]
          // and, in the same reports, the extruder's commanded position and speed:
          // the status line's check mark turns with it (js/extrot.js)
          if (o === 'motion_report') SUBSCRIBE[o] = ['live_position', 'live_velocity', 'live_extruder_velocity'];
          if (o === 'indx_api') api = true;
        });
        // The registered extensions and the settings they declare (config,
        // read once per connection): the Settings tab gets a tab for each
        // that has settings, and their macro variables are watched
        INDX.extensions = [];
        if (api) return mr.query({ indx_api: ['extensions'] }).then(function (q) {
          var ex = (q.status && q.status.indx_api && q.status.indx_api.extensions) || [];
          INDX.extensions = ex;
          ex.forEach(function (e) {
            (e.settings || []).forEach(function (st) {
              var k = 'gcode_macro ' + st.macro;
              if (SUBSCRIBE[k] === null) return;
              if (!SUBSCRIBE[k]) SUBSCRIBE[k] = [];
              if (SUBSCRIBE[k].indexOf(st.var) < 0) SUBSCRIBE[k].push(st.var);
            });
          });
        }, function () {});
      }, function () {}).then(function () { return mr.subscribe(SUBSCRIBE); }).then(function (r) {
        subscribed = true;
        merge(state, r.status || {});
        liveSample(r.status, r.eventtime);
        render();
        refreshStatus();
        // after the state: a restored dialog draws with it (the mapping's colors)
        if (first) restorePrompt();
        // [EL-API-009] after the state: the config read needs idle_timeout
        readConfig();
      }, function (e) { showAlert('Cannot read the printer state: ' + e.message + '. Is Klipper running?'); });
      mr.dbGet('ui').then(function (v) {
        if (v && Array.isArray(v.hidden_links)) ui.hidden_links = v.hidden_links;
        if (v && v.dismissed && typeof v.dismissed === 'object') ui.dismissed = v.dismissed;
        if (v && v.ui_link) ui.ui_link = v.ui_link;
        applyLinks();
        findUi();
      }, function () {});
    } else if (s === 'connecting') {
      c.title = mr.httpBase();
    } else {
      if (everOpen && !missed.anchor) missed.anchor = missed.last.slice();
      render();   // the step buttons off while there is no connection
    }
  });
  mr.on('error', function (m) { var c = $('conn'); c.setAttribute('data-level', 'stop'); c.textContent = m; });
  // [EL-UI-021] Every report of the head's live position goes to the track
  // the machine map draws from, with Klipper's time of the report
  function liveSample(changed, eventtime) {
    var m = state.motion_report;
    extSample(changed, eventtime);
    if (!changed || !changed.motion_report || !m || !m.live_position || eventtime == null) return;
    INDX.live.limit(+(state.toolhead || {}).max_velocity || 0, +(state.toolhead || {}).max_accel || 0);
    // a blank report (0, 0, 0) is left out, or stands for the commanded
    // position when nothing is known yet (js/livepos.js, pick)
    var th = state.toolhead || {};
    var at = window.IndxLive.pick(m.live_position, th.position, !!INDX.live.newest());
    if (!at) return;
    INDX.live.push(eventtime, at, m.live_velocity, performance.now() / 1000);
    // [EL-UI-024] the same reports say which axis is being homed
    INDX.homing.feed(eventtime, at, m.live_velocity, { min: th.axis_minimum, max: th.axis_maximum }, th.homed_axes);
    if (INDX.homeViz && INDX.homing.state().active) INDX.homeViz.kick();
  }
  mr.on('notify_status_update', function (p) {
    merge(state, p[0] || {}); liveSample(p[0], p[1]);
    if (p[1] != null) INDX.homing.tick(p[1], (state.toolhead || {}).homed_axes);
    render();
    // a status request held while the printer moved: now it stands still
    var rel = statusGate.release(state);
    if (rel) refreshStatus(rel.force);
    // [EL-API-009] the config read held the same way
    if (cfgWait.release(state)) readFullConfig();
  });
  mr.on('notify_klippy_ready', function () {
    // Klipper reports ready: the label goes back to Connected, green
    state.webhooks = state.webhooks || {};
    state.webhooks.state = 'ready';
    renderStatusLine();
    // No refreshStatus here: INIT_STATE runs INDX_STATUS a few seconds after
    // the restart, and the subscription brings its result
    // [EL-API-009] the config read after the state is in (idle_timeout)
    mr.subscribe(SUBSCRIBE).then(function (r) { INDX.live.reset(); INDX.homing.reset(); merge(state, r.status || {}); liveSample(r.status, r.eventtime); render(); readConfig(); });
  });

  // What the interface reads from printer.cfg: the empty-head calibration the
  // seat checks count from, and INDX.cfg (js/cfgread.js says what is in it).
  // [EL-API-009] Read once per Klipper start, after the state is in: INDX's
  // small copy (_INDX_CFG) at once, the whole config only once the printer
  // stands still (Klipper serialises all of it on its main thread; on a slow
  // host that starved a probe's steps). A due read waits, never dropped.
  var lcCfg = null, cfgGen = 0, cfgFull = false;
  var cfgWait = window.IndxStatusGate.waiter(true);
  function cfgApply(got) {
    lcCfg = got.lc;
    INDX.cfg = got.cfg;
    INDX.extRot.ratio(window.IndxExtRot.degPerMm(INDX.cfg.extruderTurn));
    // the scanner: INDX's own answer (scanner.js, d.scanner of _INDX_CFG) [EL-SET-056]
    INDX.cfg.scanner = INDX.scanner ? INDX.scanner() : undefined;
    if (INDX.scannerShow) INDX.scannerShow();
    render();
  }
  function readConfig() {
    var gen = ++cfgGen;
    cfgFull = false;
    mr.query({ 'gcode_macro _INDX_CFG': ['s', 'r'] }).then(function (q) {
      var c = (q.status && q.status['gcode_macro _INDX_CFG']) || {};
      var got = window.IndxCfgRead.fromCopy(c.s, c.r);
      if (got && gen === cfgGen && !cfgFull) cfgApply(got);
    }, function () {});
    readFullConfig();
  }
  function readFullConfig() {
    if (!cfgWait.ask(state)) return;
    var gen = cfgGen;
    mr.query({ configfile: ['settings'] }).then(function (r) {
      var s = r.status && r.status.configfile && r.status.configfile.settings;
      if (gen !== cfgGen) return;
      cfgFull = true;
      cfgApply(window.IndxCfgRead.fromSettings(s));
    }, function () { /* Klipper gone: read again when it is ready */ });
  }

  // Load cell grams against the empty-head calibration, the same arithmetic
  // as the INDX seat checks (_INDX_SEAT_G); null when there is no reading
  function seatGrams() {
    var lc = state.load_cell_probe;
    if (!lc || !lc.is_calibrated || lc.force_g == null || !lcCfg || lcCfg.reference_tare_counts == null || !(lc.counts_per_gram > 0)) return null;
    var ref = lcCfg.reference_tare_counts;
    if (Array.isArray(ref)) ref = ref.reduce(function (a, b) { return a + b; }, 0);
    var inv = lcCfg.sensor_orientation === 'inverted' ? -1 : 1;
    return +lc.force_g + inv * (+lc.tare_counts - +ref) / +lc.counts_per_gram;
  }

  // good / ok / check, from the ranges in indx.cfg (TOOL_POSITIONS)
  function seatRating(g, tool) {
    var tp = macro('TOOL_POSITIONS'), a = Math.abs(g);
    var min = +tp.home_min_force_g || 590, rmin = +tp.seat_ref_min_g || 1185, rmax = +tp.seat_ref_max_g || 1775;
    var max = +tp.seat_max_g || 3000, emax = +tp.empty_ref_max_g || 150;
    if (tool) {
      if (a >= rmin && a <= rmax) return ['ok', 'Good', 'the tool is seated as usual.'];
      if (a >= min && a <= max) return ['redo', 'OK', 'seated, but outside the usual ' + rmin + ' to ' + rmax + ' g.'];
      if (a < min) return ['stop', 'Check', 'reads like an empty head. Is the tool really on?'];
      return ['stop', 'Check', 'pressed much harder than a seated tool (hard lock, a blob or a crash on the nozzle).'];
    }
    if (a < emax) return ['ok', 'Good', 'the head reads empty.'];
    if (a < min) return ['redo', 'OK', 'empty, but not near zero.'];
    return ['stop', 'Check', 'reads like a tool on the head, but none is recorded.'];
  }
  mr.on('notify_klippy_shutdown', function () { klippyGone('shutdown'); crashSeen = true; showAlert('Klipper shut down. Fix the cause, then run FIRMWARE_RESTART from the console.'); if (prog && prog.state !== 'error') progError('Klipper shut down. Fix the cause, then run FIRMWARE_RESTART from the console.'); });
  mr.on('notify_klippy_disconnected', function () { klippyGone('disconnected'); if (prog && prog.state !== 'error' && prog.state !== 'done') progError('Klipper stopped. See the Console tab.'); });
  mr.on('notify_gcode_response', function (p) {
    (p || []).forEach(function (m) {
      // held while the missed lines are fetched, so they keep their order
      if (missed.held) missed.held.push(m); else response(m);
    });
  });
  function response(m) {
    missed.last.push(m);
    if (missed.last.length > 3) missed.last.shift();
    gcodeLine(m);
  }

  // ---- a phone that sleeps: offline state, reconnect, missed lines ----
  // While there is no connection every button that sends something is off:
  // a press is never held and sent later (a late move can meet hands).
  var everOpen = false;
  // the last responses seen, the ones seen when the connection dropped,
  // the live ones held back while the missed ones are fetched
  var missed = { last: [], anchor: null, held: null };
  function setOffline(off) {
    document.documentElement.classList.toggle('offline', off);
    renderStatusLine();
    $('offline').hidden = !off || !everOpen;
    $('prompt-offline').hidden = !off;
    document.querySelectorAll('#prompt .pbtn, #prog-retry').forEach(function (b) { b.disabled = off; });
  }
  // What the printer said while the interface was away, from Moonraker's gcode
  // store: a dialog a macro showed meanwhile (the slide, a question) comes
  // up now, and the console and the progress view catch up. Only the lines
  // after the last ones this interface saw.
  function replayMissed() {
    var anchor = missed.anchor;
    missed.anchor = null;
    if (!anchor || !anchor.length || missed.held) return;
    missed.held = [];
    function flush() { var h = missed.held || []; missed.held = null; h.forEach(response); }
    mr.call('server.gcode_store', { count: 300 }).then(function (r) {
      var msgs = ((r && r.gcode_store) || []).filter(function (e) { return e.type === 'response'; }).map(function (e) { return e.message; });
      var at = -1;
      for (var i = msgs.length - anchor.length; i >= 0 && at < 0; i--) {
        if (anchor.every(function (m, j) { return msgs[i + j] === m; })) at = i + anchor.length;
      }
      var gap = at < 0 ? [] : msgs.slice(at);
      // the store can already hold lines that came in live since
      var h = missed.held || [];
      if (h.length) { var k = gap.indexOf(h[0]); if (k >= 0) gap = gap.slice(0, k); }
      if (at < 0) logLine('(Lines from while the interface was not connected are not shown here: too many.)', 'l-off');
      else if (gap.length) logLine('(While the interface was not connected:)', 'l-off');
      gap.forEach(response);
      flush();
    }, flush);
  }
  // A printer dialog that opened before the interface loaded (Mainsail shows it from
  // the console history): the last one shown and not closed since is opened
  // here too, from its prompt_begin to its prompt_show
  function restorePrompt() {
    mr.call('server.gcode_store', { count: 300 }).then(function (r) {
      var lines = [];
      ((r && r.gcode_store) || []).forEach(function (e) { if (e.type === 'response') String(e.message).split('\n').forEach(function (l) { lines.push(l); }); });
      var begin = -1, show = -1;
      lines.forEach(function (l, i) {
        if (/^\/\/ action:prompt_begin/.test(l)) { begin = i; show = -1; }
        else if (/^\/\/ action:prompt_show/.test(l) && begin >= 0) show = i;
        else if (/^\/\/ action:prompt_end/.test(l)) { begin = -1; show = -1; }
      });
      if (begin < 0 || show < 0 || prompt || promptUp) return;
      lines.slice(begin, show + 1).forEach(function (l) { if (/^\/\/ action:prompt_/.test(l)) gcodeLine(l); });
    }, function () {});
  }
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState !== 'visible') return;
    // the socket may have died while hidden without a close event
    mr.check(4000);
    wakeSync();
  });
  window.addEventListener('online', function () { mr.reconnectNow(); });
  window.addEventListener('pageshow', function (e) { if (e.persisted) mr.check(4000); });

  // Keep the screen on while a setup dialog or its progress view is open
  // (a phone in the hand at the printer). The browser drops the lock when
  // the interface is hidden: asked for again when it is visible. Refused or not
  // supported: nothing happens.
  var wake = null, wakeAsking = false;
  function wakeSync() {
    var want = $('prompt').open && document.visibilityState === 'visible';
    if (want && !wake && !wakeAsking && navigator.wakeLock && navigator.wakeLock.request) {
      wakeAsking = true;
      navigator.wakeLock.request('screen').then(function (l) {
        wakeAsking = false;
        wake = l;
        l.addEventListener('release', function () { if (wake === l) wake = null; });
        // closed while it was being asked for
        if (!$('prompt').open) { wake = null; l.release().catch(function () {}); }
      }, function () { wakeAsking = false; });
    } else if (!want && wake) {
      var l = wake; wake = null;
      l.release().catch(function () {});
    }
  }
  $('prompt').addEventListener('close', wakeSync);
  // closed: the camera view goes back to the Camera tab (the close event
  // comes a moment later: a prompt that replaced the closed one is open again)
  $('prompt').addEventListener('close', function () {
    if ($('prompt').open) return;
    camUp = false;
    if (INDX.camDialog) INDX.camDialog.hide(true);
  });

  // ---- rendering ----
  var STATE_WORDS = {
    ok: ['✓', 'Done'], todo: ['›', 'To do'], redo: ['↻', 'Redo'],
    stop: ['!', 'Stop'], warn: ['!', 'Warning'], 'new': ['●', 'New'], info: ['i', 'Info']
  };
  function stateSpan(s) {
    var w = STATE_WORDS[s] || ['?', s];
    var span = document.createElement('span');
    span.className = 'state ' + s;
    span.textContent = w[0] + ' ' + w[1];
    return span;
  }

  // [EL-UI-017] The one status line above the tabs, on every tab. One short
  // sentence from what the interface already knows, the most urgent first: no
  // connection, Klipper not ready, a print, a step that runs, else the head.
  // The dot carries a symbol as well as a color, and the sentence says the
  // same. It moves nothing on the printer.
  var statusKey = '';
  function renderStatusLine() {
    connShow();
    var level = 'ok', text, help = false;
    var klippy = (state.webhooks && state.webhooks.state) || 'unknown';
    var ps = state.print_stats && state.print_stats.state;
    var step = stepName() || (prog && (prog.state === 'pending' || prog.state === 'running' || prog.state === 'ending') ? (prog.step || prog.label) : '');
    if (!mr.connected) {
      level = 'warn';
      text = everOpen ? 'Reconnecting to the printer.' : 'Not connected.';
    } else if (klippy !== 'ready') {
      level = 'warn';
      if (klippy === 'unknown') text = 'Connected. Waiting for Klipper.';
      else { text = 'Klipper is ' + klippy + '.'; help = true; }
    } else if (ps === 'printing' || ps === 'paused') {
      level = 'warn';
      text = ps === 'printing' ? 'Printing: tool buttons are off.' : 'Print paused: tool buttons are off.';
    } else if (step) {
      level = 'warn';
      text = 'Running: ' + step + '.';
    } else {
      var act = sv().active_tool;
      var ax = state.toolhead && state.toolhead.homed_axes ? String(state.toolhead.homed_axes).toLowerCase() : '';
      // [EL-TC-156] a tool held without proof says so before G28 or a tool
      // change stops on it (js/headconfirm.js)
      var hc = window.IndxHeadConfirm ? IndxHeadConfirm.view(sv()) : { show: false };
      if (hc.show) level = 'warn';
      text = 'Connected. ' + (/x/.test(ax) && /y/.test(ax) && /z/.test(ax) ? 'Homed. ' : 'Not homed. ') + (hc.show ? hc.status : (act != null && act >= 0 ? 'T' + act + ' on the head.' : 'Head empty.'));
    }
    var key = level + '|' + text + '|' + help;
    if (key === statusKey) return;   // no new announcement for the same words
    statusKey = key;
    $('status-line').setAttribute('data-level', level);
    $('status-dot').textContent = level === 'ok' ? '✓' : '!';
    $('status-text').textContent = text;
    $('status-help').hidden = !help;
    statusLevel = level;
    markSpin();
  }

  // The green check mark turns like the filament drive gear, live
  // (js/extrot.js): its angle follows the commanded extruder position Klipper
  // already reports in motion_report (no other query, nothing more for the
  // host to do), drawn every frame with its own eased speed. Frames run only
  // while it turns; the warning mark and reduced motion keep it upright.
  var statusLevel = 'warn', markRaf = 0;
  var markReduce = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  function extSample(changed, eventtime) {
    var c = changed && changed.motion_report, m = state.motion_report;
    if (!c || !m || !m.live_position || (c.live_position == null && c.live_extruder_velocity == null)) return;
    var p = m.live_position;
    // a blank report (Klipper has no move to read it from) is no position
    if (+p[0] === 0 && +p[1] === 0 && +p[2] === 0 && !+p[3]) return;
    INDX.extRot.push(performance.now() / 1000, p[3], m.live_extruder_velocity, eventtime);
    markSpin();
  }
  function markSpin() {
    var dot = $('status-dot');
    if (statusLevel !== 'ok' || markReduce || !window.requestAnimationFrame) {
      if (markRaf) { cancelAnimationFrame(markRaf); markRaf = 0; }
      if (dot.style.transform) dot.style.transform = '';
      return;
    }
    if (!markRaf) markRaf = requestAnimationFrame(markFrame);
  }
  function markFrame(ts) {
    markRaf = 0;
    if (statusLevel !== 'ok') return;
    var f = INDX.extRot.frame(ts / 1000);
    $('status-dot').style.transform = 'rotate(' + (f.deg % 360).toFixed(1) + 'deg)';
    if (f.moving) markRaf = requestAnimationFrame(markFrame);
  }
  $('status-help').addEventListener('click', function () { $('tab-help').click(); });

  // ---- the print lock [EL-SET-061] ----
  // While a print runs or is paused, the controls js/printlock.js names are
  // greyed out with one short reason as their title. A control asks for it
  // with data-plock: dock | clearance | heated | empty (a tool's material set
  // to empty: only when that tool has a material, data-ptool or data-ptool-sel
  // names the tool) | always | cmd:NAME | key:MACRO.var. Every status update
  // sets and clears them again, so a print that starts or ends while the interface
  // is open locks and unlocks without a reload. A control that was disabled
  // for another reason is left alone.
  function lockSet(el, why) {
    var on = el.getAttribute('data-plocked') === '1';
    if (why) {
      if (!on) {
        if (el.disabled) return;
        el.setAttribute('data-plocked', '1');
        el.setAttribute('data-ptitle', el.getAttribute('title') || '');
        el.disabled = true;
      }
      if (el.getAttribute('title') !== why) el.setAttribute('title', why);
    } else if (on) {
      el.disabled = false;
      var t = el.getAttribute('data-ptitle');
      if (t) el.setAttribute('title', t); else el.removeAttribute('title');
      el.removeAttribute('data-plocked');
      el.removeAttribute('data-ptitle');
    }
  }
  function lockWhy(L, el) {
    var PL = window.IndxPrintLock, k = el.getAttribute('data-plock') || '';
    if (!L.printing) return '';
    if (k === 'always') return PL.REASON;
    if (k.indexOf('cmd:') === 0) return PL.cmdLocked(k.slice(4), L) ? PL.REASON : '';
    if (k.indexOf('key:') === 0) return PL.keyLocked(L, k.slice(4)) ? PL.REASON : '';
    if (k === 'empty') {
      var t = el.getAttribute('data-ptool'), sel = el.getAttribute('data-ptool-sel');
      if (sel && $(sel)) t = $(sel).value;
      // refused only while printing: a paused print may record a tool empty
      if (L.state === 'paused') return '';
      return t != null && t !== '' && sv()['t' + t + '_material'] ? PL.reasonFor('empty') : '';
    }
    return PL.fieldLocked(L, k) ? PL.REASON : '';
  }
  function lockSync() {
    var PL = window.IndxPrintLock, L = PL.of(state);
    document.querySelectorAll('button[data-cmd]').forEach(function (b) {
      lockSet(b, L.printing && PL.cmdLocked(b.getAttribute('data-cmd'), L) ? PL.REASON : '');
    });
    document.querySelectorAll('#u-mode [data-mode]').forEach(function (b) { lockSet(b, PL.speedWhy(L, b.getAttribute('data-mode'))); });
    document.querySelectorAll('[data-plock]').forEach(function (el) { lockSet(el, lockWhy(L, el)); });
  }

  function render() {
    renderStatusLine();
    var st = macro('_INDX_STATE');
    var steps = INDX.stepDefs();
    var klippy = (state.webhooks && state.webhooks.state) || 'unknown';
    var ready = mr.connected && klippy === 'ready';

    // [EL-UI-018] the first card of the Setup tab: where the setup stands, the
    // next action with what it needs, one button. A fresh install (nothing
    // done, nothing running) shows the checklist instead.
    var tot = ready ? (+st.total || 0) : 0, dn = ready ? (+st.done || 0) : 0;
    var problem = '';
    if (!mr.connected && everOpen) problem = 'No connection to the printer. Reconnecting…';
    else if (!ready) problem = klippy === 'unknown' ? 'Waiting for the printer.' : 'Klipper: ' + klippy + '. ' + ((state.webhooks && state.webhooks.state_message) || '');
    else if (!st.total) problem = 'No INDX setup status yet. Is indx_setup.cfg included?';
    var fresh = !problem && !!st.next && dn === 0 && !st.running && st.next !== 'resume' && st.next !== 'pending';
    var progress;
    if (problem) progress = problem;
    else if (fresh) progress = freshTime(st.times);
    else if (!st.next) progress = 'All ' + st.total + ' setup steps done.';
    else if (+st.next_group_n) progress = 'Step ' + st.next_group_n + ' of ' + st.total;
    else progress = st.done + ' of ' + st.total + ' steps done';
    setText('progress', progress);
    $('next-intro').hidden = !fresh;
    // [EL-SET-095] the checklist of a single tool, and the way to the other
    // kind of setup while nothing is done yet
    var one1 = singleTool(), chk = $('setup-check'), kindBtn = $('setup-kind-btn');
    // no dock to park in: At a Glance offers the way off by hand (it asks first)
    var gpark = $('glance-park');
    if (gpark && gpark.getAttribute('data-single') !== (one1 ? '1' : '0')) {
      gpark.setAttribute('data-single', one1 ? '1' : '0');
      gpark.textContent = one1 ? 'Take the tool off by hand' : 'Park the tool';
      gpark.setAttribute('data-cmd', one1 ? 'INDX_RELEASE_TOOL_BY_HAND' : 'PARK_TOOL');
    }
    if (chk && chk.children.length >= 4) {
      chk.children[1].textContent = one1 ? 'The tool is at hand, with no filament in it.' : 'Every tool sits in its dock, with no filament in it.';
      chk.children[3].textContent = one1 ? 'Filament is within reach, for the last step.' : 'Filament for each tool is within reach, for the last step.';
    }
    if (kindBtn) {
      var canSingle = one1 || +(macro('TOOL_POSITIONS').tool_count || 0) < 2;
      $('setup-kind').hidden = !canSingle;
      setText('setup-kind-text', one1 ? 'Set up as a single tool, with no dock.' : 'One tool and no dock?');
      kindBtn.textContent = one1 ? 'This printer has docks' : 'Set up a single tool';
      kindBtn.setAttribute('data-cmd', one1 ? 'INDX_SINGLE_TOOL ON=0' : 'INDX_SINGLE_TOOL');
      kindBtn.disabled = !ready;
    }
    $('next-run').hidden = fresh;
    var m = $('meter');
    m.setAttribute('aria-valuemax', tot); m.setAttribute('aria-valuenow', dn);
    m.setAttribute('aria-valuetext', dn + ' of ' + tot + ' steps done');
    m.firstChild.style.width = (tot ? Math.round(100 * dn / tot) : 0) + '%';
    var step = st.next ? (st.next_group_text || st.next_text) : '';
    setText('next-title', problem ? '' : step);
    // why it is asked for (a step to redo, or after the setup was complete) [EL-SET-099]
    setText('next-text', problem || !st.next ? '' : [st.next_group_text && st.next_group_text !== st.next_text ? 'Next inside it: ' + st.next_text + '.' : '', st.next_why ? 'Why: ' + st.next_why.replace(/\.$/, '') + '.' : ''].join(' ').trim());
    var need = !problem && st.next ? needText(timeRow(st.times, st.next_group)) : '';
    setText('next-need', need);
    $('next-need').hidden = !need;
    // the command stays in Details
    setText('next-cmd', st.next_cmd ? 'Command: ' + st.next_cmd : '');
    setText('setup-time', ready ? setupTime(st.times) : '');
    $('next-btn').disabled = !(ready && st.next_cmd);
    $('next-btn').textContent = fresh ? 'Start the setup' : (st.next ? 'Start: ' + st.next_text : 'Start the next step');
    // [EL-UI-042] the next step's prerequisite boxes, when it has them
    prereqReady = ready;
    var npr = $('next-prereq'), nkey = !problem && window.IndxPrereq && IndxPrereq.gated(st.next) ? st.next : '';
    if (npr && npr.getAttribute('data-key') !== nkey) {
      npr.setAttribute('data-key', nkey);
      npr.textContent = '';
      if (nkey) npr.appendChild(prereqBox(nkey, 'npr-' + nkey));
      npr.hidden = !nkey;
    }

    // Lists are rebuilt only when their data changes: position updates
    // arrive many times a second while the head moves.
    var sig = JSON.stringify([st.steps, st.rows, st.groups, st.times, st.next, st.next_cmd, steps.length, ready, singleTool(), st.hand_ok, st.running]);
    if (sig !== lastSig) { lastSig = sig; renderSteps(st, steps, ready); }

    // head
    var v = sv();
    var act = v.active_tool != null ? v.active_tool : -1;
    // The Head: by hand card's state line: what is on the head, the latch,
    // and whether the printer is homed [EL-UI-019]
    // closed at rest: the latch at rest closed it with the head empty (_INDX_IDLE_LATCH)
    var hLatch = macro('_TOOLCHANGE_VARS').toolhead_state === 0 ? (act < 0 && +v.latch_rest ? 'closed at rest (the next pickup opens it at the dock first)' : 'locked') : 'open';
    var hHomed = state.toolhead && state.toolhead.homed_axes ? state.toolhead.homed_axes.toUpperCase() : '';
    var hConf = window.IndxHeadConfirm ? IndxHeadConfirm.view(v) : { show: false };
    setText('head-text', (act >= 0 ? 'T' + act + ' on the head' : 'No tool on the head') + ', latch ' + hLatch + '. ' + (hHomed ? 'Homed: ' + hHomed + '.' : 'Not homed.') + (hConf.show ? ' ' + hConf.head : ''));
    // Rated against the empty-head reading the last pickup took at the dock,
    // not the calibration's, which drifts [EL-UI-006]
    var g = seatGrams(), lcEl = $('lc-rating'), e0 = +(macro('_INDX_LC_STORE').empty_g || 0);
    if (g == null) {
      lcEl.className = 'lc-rating none';
      setText('lc-word', 'Load cell');
      setText('lc-why', 'no reading (not calibrated yet).');
      lcEl.setAttribute('data-rated', '1');
      setText('lc-debug', '');
    } else if (!e0) {
      lcEl.className = 'lc-rating none';
      setText('lc-word', 'Load cell:');
      setText('lc-why', 'rated after the next tool change (it needs an empty-head reading from a pickup).');
      lcEl.setAttribute('data-rated', '0');
      setText('lc-debug', 'Load cell: ' + Math.round(g) + ' g against the calibration (' + Math.round(state.load_cell_probe.force_g) + ' g since the last tare).');
    } else {
      var rt = seatRating(g - e0, act >= 0);
      lcEl.className = 'lc-rating ' + rt[0];
      setText('lc-word', ({ ok: '✓', redo: '~', stop: '!' })[rt[0]] + ' Load cell ' + rt[1] + ':');
      setText('lc-why', rt[2]);
      lcEl.setAttribute('data-rated', '1');
      setText('lc-debug', 'Load cell: ' + Math.round(g - e0) + ' g against the last empty-head reading (' + Math.round(g) + ' g against the calibration, ' + Math.round(state.load_cell_probe.force_g) + ' g since the last tare).');
    }

    // first layer
    var trim = (+v.global_z_offset || 0) - (+v.zero_z_shift || 0);
    // this print's own Z offset (INDX_PRINT_START Z_ADJUST=): in the live
    // offset for this print only, never saved. Shown while a print runs or
    // is paused: after an error end it is still recorded until INDX next
    // applies a Z offset, and it belongs to no print then [EL-TC-171]
    var pss = state.print_stats && state.print_stats.state;
    var ppz = (pss === 'printing' || pss === 'paused') ? (+macro('_TOOLCHANGE_VARS').applied_print_z || 0) : 0;
    setText('trim-text', 'Saved trim ' + sgn(trim) + ' mm (+ is higher). Print start re-zero ' + (+v.zero_z_shift || 0).toFixed(3) + ' mm.'
      + (ppz ? ' This print only: Z_ADJUST ' + sgn(ppz) + ' mm on top, not saved.' : ''));
    var pt = macro('_INDX_PENDING').trim;
    var tp = $('trim-pending');
    if (pt == null) { tp.hidden = true; }
    else {
      tp.hidden = false;
      setText('trim-pending-text', 'Not saved yet: trim ' + sgn(+pt) + ' mm (' + sgn(+pt - trim) + ' from the saved value).');
    }

    progStatus();
    listeners.forEach(function (fn) { try { fn(state); } catch (e) { console.error(e); } });
    lockSync();
    prereqGate();
  }

  // Only touch the DOM when the text really changes
  function setText(id, t) { var e = $(id); if (e.textContent !== t) e.textContent = t; }

  // How long the setup takes (_INDX_STATE.times, from the min table of
  // _INDX_STEP_GROUPS, the one INDX_SETUP's first dialog reads; estimates
  // until the walk-through timings replace them), in minutes
  function r5(x, up) { return (up ? Math.ceil(x / 5) : Math.floor(x / 5)) * 5; }
  function minSpan(lo, hi) { lo = Math.floor(lo); hi = Math.ceil(hi); return lo === hi ? lo + ' min' : lo + ' to ' + hi + ' min'; }
  // the time per extra tool, from the 4 and 10 tool totals (an estimate
  // until setups have been timed) [EL-SET-001]
  function perTool(t) { return 'Each tool more adds about ' + Math.floor((t['10'][0] - t['4'][0]) / 6) + ' to ' + Math.ceil((t['10'][1] - t['4'][1]) / 6) + ' min.'; }
  function setupTime(tm) {
    if (!tm || !tm.total || !tm.total.n) return '';
    var t = tm.total;
    // before the docks step has counted the tools: the 4 and 10 tool examples
    if (tm.known === 0) return 'Time, estimated, by the number of tools (the docks step counts them): for 4 tools about ' + r5(t['4'][0]) + ' to ' + r5(t['4'][1], 1) + ' min in all, of which about ' + r5(t['4'][2]) + ' to ' + r5(t['4'][3], 1) + ' min at the printer; the rest runs by itself. ' + perTool(t) + ' The step times are for 4 tools. These times are estimates until setups have been timed.';
    return 'Time, estimated: about ' + r5(t.n[0]) + ' to ' + r5(t.n[1], 1) + ' min in all on this printer (' + tm.n + (tm.n === 1 ? ' tool' : ' tools') + '), of which about ' + r5(t.n[2]) + ' to ' + r5(t.n[3], 1) + ' min at the printer; the rest runs by itself. ' + perTool(t) + ' These times are estimates until setups have been timed.';
  }
  // [EL-UI-018] What a step needs, from its row of _INDX_STATE.times
  // ([key, lo, hi, at_lo, at_hi] minutes): the part at the printer and the
  // part that runs by itself, each as "about N min" (5 min steps from 10 up)
  function about(lo, hi) {
    var m = (lo + hi) / 2;
    m = m >= 10 ? Math.round(m / 5) * 5 : Math.max(1, Math.round(m));
    return 'about ' + m + ' min';
  }
  function timeRow(tm, key) {
    return ((tm && tm.steps) || []).concat((tm && tm.opt) || []).filter(function (r) { return r[0] === key; })[0] || null;
  }
  function needText(row) {
    if (!row) return '';
    var hands = row.length > 4 && row[4] > 0;
    var byLo = row[1] - (hands ? row[3] : 0), byHi = row[2] - (hands ? row[4] : 0);
    var parts = [];
    if (hands) parts.push('Hands at the printer, ' + about(row[3], row[4]));
    if (byHi >= 1) parts.push((hands ? 'then it runs' : 'Runs') + ' by itself, ' + about(byLo, byHi));
    return parts.join(', ');
  }
  function stepLine(row) {
    if (!row) return '';
    return (row.length > 4 && row[4] > 0 ? 'Hands, ' : 'No hands, ') + about(row[1], row[2]);
  }
  // how long the whole setup takes and how often the person is needed, for
  // a fresh install
  function freshTime(tm) {
    if (!tm || !tm.total) return 'The setup takes a while. Most of it runs by itself.';
    var t = tm.known === 0 || !tm.total.n ? tm.total['4'] : tm.total.n;
    if (!t) return 'The setup takes a while. Most of it runs by itself.';
    return 'The setup takes about ' + r5(t[0]) + ' to ' + r5(t[1], 1) + ' min, ' + r5(t[2]) + ' to ' + r5(t[3], 1) + ' min of it at the printer, in ' + (tm.single ? 'two' : 'two or three') + ' visits. The rest runs by itself.' + (tm.known === 0 ? ' That is for four tools; each tool more adds some.' : '');
  }
  // what a finished step did, in a few words, from what INDX saved
  function doneNote(key) {
    var v = sv(), n = +(macro('TOOL_POSITIONS').tool_count || 0), c = 0, t;
    switch (key) {
      case 'answer': return 'Answered';
      case 'slide_ref': return singleTool() ? 'Load cell calibrated, the tool is on the head' : 'Load cell calibrated, dock measured';
      case 'home': return 'Homed and checked';
      case 'slides': return n > 1 ? (n - 1) + (n === 2 ? ' other dock' : ' other docks') + ' measured' : 'Docks measured';
      case 'plan': return 'Chosen: part cooling' + (n > 1 ? ', XY method' : '') + ', filament';
      case 'calibrate': return n > 1 ? 'All ' + n + ' tools tested and calibrated' : (singleTool() ? 'Calibrated and cleaned' : 'Tool tested and cleaned');
      case 'xy': return 'XY offsets set';
      case 'filament':
        for (t = 0; t < n; t++) if (v['t' + t + '_material']) c++;
        return c ? 'Filament in ' + c + (c === 1 ? ' tool' : ' tools') : 'Filament recorded';
      case 'soak':
        c = Object.keys((v.indx_cal || {}).soak || {}).length;
        return c ? 'Measured for ' + c + (c === 1 ? ' bed temperature' : ' bed temperatures') : 'Done';
      case 'pause': return 'Answered';
      default: return 'Done';
    }
  }

  // [EL-UI-042] The prerequisite boxes of the test, the heater model and the
  // hot clean (js/prereq.js): { key: [bool] }, this page load only. A step's
  // boxes show on its row and, while it is the next step, on the next card;
  // both are the same ticks.
  var prereqTicks = {}, prereqReady = false;
  function prereqBox(key, idp) {
    var fs = document.createElement('fieldset');
    fs.className = 'step-prereq';
    fs.appendChild(Object.assign(document.createElement('legend'), { textContent: 'Before you start, check:' }));
    IndxPrereq.items(key).forEach(function (txt, i) {
      var lab = document.createElement('label'), cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.id = idp + '-' + i;
      cb.setAttribute('data-prereq-key', key);
      cb.setAttribute('data-prereq-i', String(i));
      cb.checked = !!(prereqTicks[key] || [])[i];
      cb.addEventListener('change', function () {
        IndxPrereq.tick(prereqTicks, key, i, cb.checked);
        document.querySelectorAll('input[data-prereq-key="' + key + '"][data-prereq-i="' + i + '"]').forEach(function (o) { o.checked = cb.checked; });
        prereqGate();
        lockSync();
      });
      lab.append(cb, document.createTextNode(' ' + txt));
      fs.appendChild(lab);
    });
    return fs;
  }
  // the gated start buttons follow the ticks; a print lock (data-plocked)
  // keeps its own hold
  function prereqGate() {
    if (!window.IndxPrereq) return;
    document.querySelectorAll('button[data-prereq]').forEach(function (b) {
      if (b.getAttribute('data-plocked') === '1') return;
      b.disabled = !IndxPrereq.canStart(b.getAttribute('data-prereq'), prereqReady, prereqTicks);
    });
    var st = macro('_INDX_STATE'), nb = $('next-btn');
    if (nb.getAttribute('data-plocked') !== '1') nb.disabled = !(prereqReady && st.next_cmd && IndxPrereq.allTicked(st.next, prereqTicks));
  }

  var lastSig = '';
  // a step the person opened or closed: kept across redraws; without one the
  // step that holds the next action is open
  var userOpen = {};
  function renderSteps(st, steps, ready) {
    var map = {};
    (st.steps || []).forEach(function (p) { map[p[0]] = p[1]; });
    var ol = $('steps');
    var fa = document.activeElement;
    var focused = fa && fa.getAttribute && fa.getAttribute('data-step');
    var focusedGroup = fa && fa.getAttribute && fa.getAttribute('data-group');
    ol.textContent = '';
    // the steps as the user sees them (_INDX_STEP_GROUPS, one per
    // intervention): a row each, its routines of _INDX_STEPS under it on a
    // tap; a routine outside every step (an older macro set) is listed at the end
    var groups = st.groups || [], gdefs = INDX.groupDefs(), placed = {};
    // a single tool: the dock and tool change routines are not part of the
    // setup, in a step or after the steps [EL-SET-095]
    var single1 = singleTool();
    if (single1) Object.keys(SINGLE_OUT).forEach(function (k) { placed[k] = 1; });
    groups.forEach(function (g, i) {
      var gd = gdefs.filter(function (d) { return d.key === g[0]; })[0] || { routines: [] };
      var row = timeRow(st.times, g[0]);
      var isNext = g[0] === st.next_group;
      var open = g[0] in userOpen ? userOpen[g[0]] : isNext;
      var li = document.createElement('li');
      li.className = 'step-item st-' + g[1] + (isNext ? ' is-next' : '');
      var head = document.createElement('button');
      head.type = 'button';
      head.className = 'step-head';
      head.setAttribute('data-group', g[0]);
      head.setAttribute('aria-expanded', open ? 'true' : 'false');
      head.setAttribute('aria-controls', 'step-body-' + g[0]);
      var mark = document.createElement('span');
      mark.className = 'st-mark';
      mark.setAttribute('aria-hidden', 'true');
      mark.textContent = g[1] === 'todo' || g[1] === 'new' ? String(i + 1) : (STATE_WORDS[g[1]] || ['?'])[0];
      var word = document.createElement('span');
      word.className = 'sr-only';
      word.textContent = (STATE_WORDS[g[1]] || ['', g[1]])[1] + ': ';
      var main = document.createElement('span');
      main.className = 'step-main';
      var title = document.createElement('span');
      title.className = 'step-title';
      title.textContent = g[2];
      var sub = document.createElement('span');
      sub.className = 'step-sub';
      sub.textContent = g[1] === 'ok' ? doneNote(g[0]) : (g[1] === 'stop' ? 'Stopped. ' : g[1] === 'redo' ? 'To do again. ' : '') + stepLine(row);
      main.append(title, sub);
      var chev = document.createElement('span');
      chev.className = 'chev';
      chev.setAttribute('aria-hidden', 'true');
      head.append(mark, word, main, chev);
      var body = document.createElement('div');
      body.className = 'step-body';
      body.id = 'step-body-' + g[0];
      body.hidden = !open;
      if (gd.hand) body.appendChild(Object.assign(document.createElement('p'), { className: 'hint step-hand', textContent: gd.hand.replace(/\bT0\b/g, 'T' + INDX.ref()) + '.' }));
      var ul = document.createElement('ul');
      ul.className = 'step-routines';
      gd.routines.forEach(function (k) {
        var s = steps.filter(function (x) { return x.key === k; })[0];
        if (single1 && SINGLE_OUT[k]) return;
        if (s) { placed[k] = 1; ul.appendChild(routineLi(s)); }
      });
      body.appendChild(ul);
      head.addEventListener('click', function () {
        var now = head.getAttribute('aria-expanded') !== 'true';
        userOpen[g[0]] = now;
        head.setAttribute('aria-expanded', now ? 'true' : 'false');
        body.hidden = !now;
      });
      li.append(head, body);
      ol.appendChild(li);
    });
    var rest = steps.filter(function (s) { return !placed[s.key]; });
    if (rest.length) {
      var rli = document.createElement('li'), rul = document.createElement('ul');
      rul.className = 'step-routines';
      rest.forEach(function (s) { rul.appendChild(routineLi(s)); });
      rli.className = 'step-item';
      rli.appendChild(rul);
      ol.appendChild(rli);
    }
    function routineLi(s) {
      var li = document.createElement('li');
      var sstate = map[s.key] || 'todo';
      li.className = 'step-routine' + (s.key === st.next ? ' is-next' : '');
      li.appendChild(stateSpan(sstate));
      var name = document.createElement('span');
      name.className = 'step-name';
      name.textContent = s.label;
      if (window.INDXStepEdit && INDXStepEdit.manual(s.key)) name.appendChild(Object.assign(document.createElement('span'), { className: 'src-flag src-manual', textContent: 'Manual' }));
      else if (window.INDXStepEdit && INDXStepEdit.hand && INDXStepEdit.hand(s.key)) name.appendChild(Object.assign(document.createElement('span'), { className: 'src-flag src-manual', textContent: 'Marked by hand' }));
      li.appendChild(name);
      // [EL-SET-067] offsets set outside INDX's calibration: the XY or Z step
      // marked done by hand, only while it is to do or redo and every value
      // it needs is saved (_INDX_STATE hand_ok); the command asks first.
      // [EL-SET-074] the hot clean too, when the tools are clean already
      var mark = null;
      if (window.IndxPrereq && IndxPrereq.markShown(s.key, sstate, st)) {
        var mtext = s.key === 'clean' ? 'Tools already clean: mark done' : 'Offsets already set: mark done';
        mark = document.createElement('button');
        mark.type = 'button';
        mark.className = 'step-mark';
        mark.textContent = mtext;
        mark.setAttribute('aria-label', mtext + ': ' + s.label);
        mark.setAttribute('data-step', s.key + '-mark');
        mark.setAttribute('data-cmd', 'INDX_SETUP_MARK_DONE STEP=' + s.key);
        // off while a setup step runs: the macro refuses a mark then [EL-SET-074]
        mark.disabled = !IndxPrereq.markEnabled(ready, st);
      }
      if (s.key === 'xy' && !(INDX.cfg && INDX.cfg.xySensor)) {
        // without an XY probe the offsets come from the camera, a print test
        // or by hand: the values are typed in under "Type values in by hand",
        // no run button
        li.appendChild(Object.assign(document.createElement('span'), { className: 'hint step-norun', textContent: 'Values: type them in by hand, below' }));
        if (mark) li.appendChild(mark);
        return li;
      }
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.textContent = sstate === 'ok' ? 'Run again' : 'Start';
      btn.setAttribute('aria-label', (sstate === 'ok' ? 'Run again: ' : 'Start: ') + s.label);
      if (s.key === st.next) btn.className = 'primary';
      btn.setAttribute('data-step', s.key);
      btn.setAttribute('data-cmd', s.key === 'xy' ? 'INDX_CAL_XY_SENSOR' : (s.key === st.next && st.next_cmd ? st.next_cmd : s.cmd));
      btn.disabled = !ready;
      li.appendChild(btn);
      // [EL-UI-042] the test, the heater model and the hot clean start only
      // once their prerequisites are ticked (this page load only)
      if (window.IndxPrereq && IndxPrereq.gated(s.key)) {
        btn.setAttribute('data-prereq', s.key);
        btn.disabled = !IndxPrereq.canStart(s.key, ready, prereqTicks);
        li.appendChild(prereqBox(s.key, 'pr-' + s.key));
      }
      if (mark) li.appendChild(mark);
      if (s.key === 'clearance') { var yl = yAxisLine(macro('_INDX_Y_AXIS').plan); if (yl) li.appendChild(Object.assign(document.createElement('p'), { className: 'hint step-yaxis', textContent: yl })); }
      return li;
    }
    if (focused) { var f = ol.querySelector('[data-step="' + focused + '"]'); if (f) f.focus(); }
    else if (focusedGroup) { var fg = ol.querySelector('[data-group="' + focusedGroup + '"]'); if (fg) fg.focus(); }

    // the value editors (stepedit.js) live in one fold at the bottom: each is
    // built once and only moved when it is not already there, so typing and
    // the open state survive a redraw
    var eds = $('value-editors');
    if (window.INDXStepEdit && eds) {
      INDXStepEdit.keys().forEach(function (k) {
        var el = INDXStepEdit.get(k), wrap = edWraps[k];
        if (!el) { if (wrap && wrap.parentNode) wrap.parentNode.removeChild(wrap); return; }
        if (!wrap) {
          wrap = edWraps[k] = document.createElement('div');
          wrap.className = 'edit-group';
          wrap.appendChild(Object.assign(document.createElement('h3'), { textContent: ((steps.filter(function (x) { return x.key === k; })[0] || {}).label) || k }));
        }
        if (el.parentNode !== wrap) wrap.appendChild(el);
        if (wrap.parentNode !== eds) eds.appendChild(wrap);
      });
    }

    var rows = $('rows');
    rows.textContent = '';
    (st.rows || []).forEach(function (r) {
      var li = document.createElement('li');
      li.appendChild(stateSpan(r[0]));
      li.appendChild(document.createTextNode(' ' + r[1]));
      rows.appendChild(li);
    });
  }
  var edWraps = {};

  // the [stepper_y] values the clearance step asks for (_INDX_Y_AXIS plan,
  // worked out by INDX_STATUS), or the docks to measure again after a shift;
  // '' when nothing is to change [EL-SET-054]
  // The restart itself marks the docks measured before a [stepper_y] change
  // (_INDX_Y_FRAME_CHECK): this line arms nothing [EL-SET-088]. With a shift
  // the guide's dialog gives the rest of printer.cfg in machine Y too
  // [EL-SET-090]: the line points there; docks too far apart in Y give no
  // numbers [EL-SET-089].
  function yAxisLine(p) {
    if (!p || (p.state !== 'change' && p.state !== 'redo' && p.state !== 'spread')) return '';
    if (p.state === 'redo') return 'Measure again after the Y axis change: T' + (p.stale || []).join(', T') + '. INDX_CLEARANCE_GUIDE shows the order.';
    if (p.state === 'spread') {
      var odd = p.odd || [];
      return 'The saved dock Y values lie ' + (+p.spread).toFixed(2) + ' mm apart, so a dock was measured wrong: measure ' + (odd.length === 1 ? 'T' + odd[0] + "'s dock" : 'the docks of T' + odd.join(' and T')) + ' again. No [stepper_y] numbers until then.';
    }
    if (!p.new || !p.now) return '';
    var f = function (v) { v = Math.abs(+v) < 0.0005 ? 0 : +v; return String(+v.toFixed(3)); };
    var names = ['position_endstop', 'position_min', 'position_max'], parts = [];
    for (var k = p.has_end ? 0 : 1; k < 3; k++) {
      parts.push(names[k] + ' ' + f(p.new[k]) + (f(p.new[k]) !== f(p.now[k]) ? ' (now ' + f(p.now[k]) + ')' : ''));
    }
    var more = p.s ? ' INDX_CLEARANCE_GUIDE gives the mesh, Z home and levelling values in machine Y for the same restart.' : '';
    return '[stepper_y]' + (p.full ? '' : ', from the docks measured so far') + ': ' + parts.join(', ') + '.' + more + ' After the restart INDX marks the docks measured before the change by itself; the guide says what to measure again.';
  }


  function fmt(x) { return x == null ? 'not set' : (+x).toFixed(3); }
  function sgn(x) { return (x >= 0 ? '+' : '−') + Math.abs(x).toFixed(3); }

  // ---- console and dialogs from gcode responses ----
  var prompt = null;
  // a printer dialog is on screen, waiting for the user (its buttons shown)
  var promptUp = false;
  function gcodeLine(raw) {
    String(raw).split('\n').forEach(function (line) {
      var m = /^\/\/ action:(prompt_[a-z_]+)\s?(.*)$/.exec(line);
      if (m) { promptAction(m[1], m[2]); return; }
      // the latch wave picture's move announcements (not console lines)
      var an = /^\/\/ indx_anim latch_wave\s?(.*)$/.exec(line);
      if (an) { lwAnim(an[1]); return; }
      var cls = '';
      if (/^!!/.test(line) || /INDX !/.test(line)) {
        cls = 'l-err';
        showAlert(line.replace(/^(!!|echo:)\s*/, ''));
        INDX.lastError = { text: line.replace(/^(!!|echo:|\/\/)\s*/, ''), at: Date.now() };   // the Help tab matches it
      }
      else if (/INDX (ok|>)/.test(line)) cls = 'l-indx';
      logLine(line, cls);
      progLine(line);
    });
  }

  function promptAction(kind, arg) {
    if (kind === 'prompt_begin') prompt = { title: arg, texts: [], buttons: [], groups: [], footer: [], group: null };
    else if (!prompt && kind !== 'prompt_end') return;
    else if (kind === 'prompt_text') prompt.texts.push(arg);
    else if (kind === 'prompt_button_group_start') { prompt.group = []; prompt.groups.push(prompt.group); }
    else if (kind === 'prompt_button_group_end') prompt.group = null;
    else if (kind === 'prompt_button') (prompt.group || prompt.buttons).push(arg);
    else if (kind === 'prompt_footer_button') prompt.footer.push(arg);
    else if (kind === 'prompt_show') showPrompt(prompt);
    // A routine closes its dialog as it starts: while it runs the dialog
    // stays open as its progress view instead
    // (the camera dialog's own automatic run holds it open the same way)
    else if (kind === 'prompt_end') { prompt = null; promptUp = false; if (!progActive() && !camHold()) closePrompt(); }
  }

  // The camera XY dialogs (INDX_CAL_XY_CAMERA, INDX_CAM_NUDGE), known by the
  // camera commands their buttons run, show the camera inside (js/camera.js).
  // 'focus': INDX_XY_LOCATE WHAT=cam's Z dialog (its Sharp button,
  // _INDX_XY_LOCATE_FOCUSED): the view only, its own Z buttons stay.
  function camKind(p) {
    var all = p.buttons.concat(p.footer);
    p.groups.forEach(function (g) { all = all.concat(g); });
    var cmds = all.map(function (s) { return s.split('|')[1] || ''; });
    if (cmds.some(function (c) { return /^INDX_CAM_NUDGE( |$)/.test(c); })) return 'nudge';
    if (cmds.some(function (c) { return /^INDX_CAM_(GOTO|SET_REF|SAVE_TOOL)( |$)/.test(c); })) return 'pick';
    if (cmds.some(function (c) { return /^(_INDX_DO CMD=)?_INDX_XY_LOCATE_FOCUSED([ ~]|$)/.test(c); })) return 'focus';
    return '';
  }
  // The tool mapping grid: per slicer tool, the file's filament → the tool
  // that prints it, each with its color swatch, and the fit as a badge
  function mapGrid(rows) {
    var g = document.createElement('div'); g.className = 'map-grid'; g.setAttribute('role', 'table');
    function cell(cls, kids) { var c = document.createElement('div'); c.className = cls; c.setAttribute('role', 'cell'); kids.forEach(function (k) { if (k) c.appendChild(k); }); return c; }
    function sw(col) {
      var e = document.createElement('span'); e.className = 'swatch' + (/^[0-9a-f]{6}$/i.test(col || '') ? '' : ' none');
      if (!/none/.test(e.className)) e.style.background = '#' + col;
      e.setAttribute('aria-hidden', 'true'); return e;
    }
    function two(a, b) { var d = document.createElement('span'); d.className = 'two'; var x = document.createElement('span'); x.textContent = a; var y = document.createElement('small'); y.textContent = b; d.appendChild(x); d.appendChild(y); return d; }
    ['File needs', '', 'Printed with', ''].forEach(function (h) { var c = document.createElement('div'); c.className = 'map-h'; c.setAttribute('role', 'columnheader'); c.textContent = h; g.appendChild(c); });
    rows.forEach(function (r) {
      var row = document.createElement('div'); row.className = 'map-row'; row.setAttribute('role', 'row');
      row.appendChild(cell('map-want', [sw(r.col), two(r.want, 'slicer T' + r.slicer)]));
      var ar = document.createElement('span'); ar.textContent = '→'; ar.setAttribute('aria-label', 'printed with');
      row.appendChild(cell('map-arrow', [ar]));
      row.appendChild(cell('map-tool', r.tool >= 0 ? [sw(r.tcol), two(r.name, r.has)] : [two('No tool', r.note || '')]));
      var b = document.createElement('span'); b.className = 'map-badge ' + (r.kind || ''); b.textContent = r.badge.charAt(0).toUpperCase() + r.badge.slice(1);
      row.appendChild(cell('map-fit', [b]));
      if (r.note && r.tool >= 0) { var n = document.createElement('div'); n.className = 'map-note'; n.setAttribute('role', 'cell'); n.textContent = r.note; row.appendChild(n); }
      g.appendChild(row);
    });
    return g;
  }
  function camHold() { return !!(INDX.camDialog && INDX.camDialog.hold()); }
  var camUp = false;

  function makeButton(spec) {
    var p = spec.split('|');
    var label = p[0], cmd = p.length > 1 && p[1] ? p[1] : p[0], color = p[2] || 'secondary';
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'pbtn ' + color + (color === 'primary' ? ' primary' : '');
    // A dialog's tick box ("[ ] Remember my choice", "[x] ..."; action:prompt
    // has none): shown as a checkbox. Its command flips it and draws the
    // dialog again [EL-HOM-039]
    var tick = /^\[( |x)\] (.*)$/.exec(label);
    if (tick) {
      b.setAttribute('role', 'checkbox');
      b.setAttribute('aria-checked', tick[1] === 'x' ? 'true' : 'false');
      label = (tick[1] === 'x' ? '☑ ' : '☐ ') + tick[2];
    }
    var l = document.createElement('span');
    l.textContent = label;
    b.appendChild(l);
    // Show the command a button runs, as the user would type it: the
    // _INDX_DO wrapper unwrapped, inner helpers (Close and the like) hidden
    var shown = /^_INDX_DO CMD=/.test(cmd) ? cmd.replace(/^_INDX_DO CMD=/, '').replace(/~/g, ' ') : cmd;
    if (shown.charAt(0) !== '_') {
      var c = document.createElement('span');
      c.className = 'cmdtext';
      c.textContent = shown;
      b.appendChild(c);
    }
    b.disabled = !mr.connected;
    b.addEventListener('click', function () {
      if (!mr.connected) return;   // off while offline (setOffline)
      // Close and Cancel buttons (inner helpers such as _INDX_PROMPT_END)
      // close at once; anything else keeps the dialog as its progress view
      if (/^_INDX_PROMPT_END\b/.test(cmd)) { progReset(); closePrompt(); run(cmd, { label: label }); return; }
      progStart(label, cmd);
    });
    return b;
  }

  function showPrompt(p) {
    var d = $('prompt');
    // the camera steps on the Camera tab do what this dialog asks: no dialog
    // over them [EL-UI-051]
    var ck = INDX.camDialog ? camKind(p) : '';
    if (ck && INDX.camDialog.take && INDX.camDialog.take(ck)) { progReset(); closePrompt(); return; }
    // a routine that ran from here hands over to this prompt (an error
    // stays on top of it, so it is never lost)
    var errText = prog && prog.state === 'error' ? $('prog-err').textContent : '';
    progReset();
    progView(false);
    promptUp = true;
    $('prompt-title').textContent = p.title || 'INDX';
    var body = $('prompt-body');
    body.textContent = '';
    if (errText) { var ee = document.createElement('p'); ee.className = 'prog-err'; ee.setAttribute('role', 'alert'); ee.textContent = errText; body.appendChild(ee); }
    // per tool lines ("T0: ...", from LINES=) form one list
    var list = null, mapDone = false;
    p.texts.forEach(function (t) {
      // tool mapping lines ("White PLA (slicer T0) → T1 ..."): one grid from
      // indx_remap's plan rows, what the file needs → the tool that prints it,
      // swatches and a badge; the lines themselves only when the rows are missing
      if (/\(slicer T\d+\) → /.test(t)) {
        var rows = ((state.indx_remap || {}).plan || {}).rows;
        if (rows && rows.length) {
          if (!mapDone) { body.appendChild(mapGrid(rows)); mapDone = true; }
          list = null;
          return;
        }
        if (!list) { list = document.createElement('ul'); list.className = 'prompt-list'; body.appendChild(list); }
        var rli = document.createElement('li'); rli.textContent = t; list.appendChild(rli);
        return;
      }
      if (/^T\d+: /.test(t)) {
        if (!list) { list = document.createElement('ul'); list.className = 'prompt-list'; body.appendChild(list); }
        var li = document.createElement('li'); li.textContent = t;
        if (/, changed$/.test(t)) li.className = 'changed';
        list.appendChild(li);
        return;
      }
      list = null;
      var e = document.createElement('p'); e.textContent = t; body.appendChild(e);
    });
    // Hardware check 1: the latch wave drawn as it should look [EL-UI-002]
    if (/latch direction/i.test(p.title || '')) body.insertBefore(latchWave(), body.children[1] || null);
    // a camera dialog: the view, the automatic run and a jog pad replace
    // the macro's rows of nudge buttons (Mainsail and KlipperScreen keep them)
    camUp = !!ck;
    $('prompt-cam').hidden = !ck;
    if (ck) INDX.camDialog.show($('prompt-cam'), ck);
    else if (INDX.camDialog) INDX.camDialog.hide(false);
    var gbox = $('prompt-groups');
    gbox.textContent = '';
    p.groups.forEach(function (g) {
      if (ck === 'nudge' && g.every(function (s) { return /^INDX_CAM_NUDGE( |$)/.test(s.split('|')[1] || ''); })) return;
      var row = document.createElement('div');
      row.className = 'prompt-group';
      row.setAttribute('role', 'group');
      g.forEach(function (s) { row.appendChild(makeButton(s)); });
      gbox.appendChild(row);
    });
    var bb = $('prompt-buttons');
    bb.textContent = '';
    p.buttons.forEach(function (s) { bb.appendChild(makeButton(s)); });
    var ff = $('prompt-footer');
    ff.textContent = '';
    p.footer.forEach(function (s) { ff.appendChild(makeButton(s)); });
    if (!d.open) {
      if (typeof d.showModal === 'function') d.showModal(); else d.setAttribute('open', '');
    }
    wakeSync();
    var areas = [gbox, bb, ff];
    var first = null;
    areas.forEach(function (a) { if (!first) first = a.querySelector('button.primary'); });
    areas.forEach(function (a) { if (!first) first = a.querySelector('button'); });
    if (first) first.focus();
  }

  // The latch wave of hardware check 1 (_INDX_HW_WAVE): the pin seen from the
  // front, its angle at the open stop and degrees per mm forward. It follows
  // "// indx_anim latch_wave" announcements, else loops the macro's steps. [EL-UI-002]
  var LW_DEG_PER_MM = 4.0, LW_OPEN_DEG = -52;
  // a queued move starts after Klipper's scheduling lead and the latch
  // current change: the picture waits that long
  var LW_LAG_S = 0.28;
  var lw = null;
  function latchWave() {
    var ns = 'http://www.w3.org/2000/svg';
    var fig = document.createElement('figure');
    fig.className = 'latch-wave';
    var svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 200 160');
    svg.setAttribute('aria-hidden', 'true');
    function el(name, attrs, parent) {
      var n = document.createElementNS(ns, name);
      Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
      (parent || svg).appendChild(n);
      return n;
    }
    // the pin's range: open stop to past the release (13.4 mm)
    el('path', { d: 'M 119.9 49.9 A 94 94 0 0 1 156.0 126.6', 'class': 'lw-range' });
    el('text', { x: 117, y: 40, 'class': 'lw-label' }).textContent = 'open';
    el('text', { x: 152, y: 141, 'class': 'lw-label' }).textContent = 'closed';
    var arm = el('g', { 'class': 'lw-arm' });
    el('circle', { cx: 62, cy: 124, r: 30, 'class': 'lw-body' }, arm);
    el('rect', { x: 62, y: 118, width: 84, height: 12, rx: 6, 'class': 'lw-pin' }, arm);
    el('circle', { cx: 62, cy: 124, r: 5, 'class': 'lw-pivot' });
    fig.appendChild(svg);
    var cap = document.createElement('figcaption');
    var steps = [];
    ['short step clockwise', 'short step clockwise', 'longer step back, counter-clockwise'].forEach(function (t, i) {
      var sp = document.createElement('span');
      sp.className = 'lw-step';
      sp.textContent = (i + 1) + '. ' + t;
      cap.appendChild(sp);
      steps.push(sp);
    });
    var note = document.createElement('span');
    note.className = 'lw-note';
    note.textContent = 'Seen from the front. The picture moves with the latch while it runs.';
    cap.appendChild(note);
    fig.appendChild(cap);
    lw = { fig: fig, arm: arm, steps: steps, note: note, live: false, timer: null, idle: null };
    lwSet(0, 0, -1);
    lwDemoSoon(1500);
    return fig;
  }
  function lwSet(mm, dur, step, lag) {
    if (!lw) return;
    lag = lag || 0;
    lw.arm.style.transition = dur > 0 ? 'transform ' + dur + 's ease-in-out ' + lag + 's' : 'none';
    lw.arm.style.transform = 'rotate(' + (LW_OPEN_DEG + LW_DEG_PER_MM * mm).toFixed(2) + 'deg)';
    clearTimeout(lw.stepT);
    lw.stepT = setTimeout(function () { if (lw) lw.steps.forEach(function (sp, i) { sp.classList.toggle('on', i === step); }); }, lag * 1000);
  }
  // the loop with the macro's timing: 2 mm, 0.3 s, 2 mm, 0.3 s, 4 mm back, 0.7 s
  function lwDemo() {
    if (!lw || lw.live || !lw.fig.isConnected) return;
    var seq = [[2, 0, 0.3], [4, 1, 0.3], [0, 2, 0.7]], k = 0;
    lw.note.textContent = 'Seen from the front. The latch is not moving now; the picture repeats its steps.';
    (function next() {
      if (!lw || lw.live || !lw.fig.isConnected) return;
      var s = seq[k % 3], dur = (s[1] === 2 ? 4 : 2) / 25 + 0.1;
      lwSet(s[0], dur, s[1]);
      k++;
      lw.timer = setTimeout(next, (dur + s[2]) * 1000);
    })();
  }
  function lwDemoSoon(ms) {
    if (!lw) return;
    clearTimeout(lw.idle);
    lw.idle = setTimeout(function () { if (lw) { lw.live = false; lwDemo(); } }, ms);
  }
  function lwAnim(arg) {
    if (!lw || !lw.fig.isConnected) return;
    clearTimeout(lw.timer);
    lw.live = true;
    lw.note.textContent = 'Seen from the front. Moving with the latch now.';
    var m = /pos=([\d.]+)/.exec(arg), d = /dur=([\d.]+)/.exec(arg);
    var dur = d ? +d[1] : 0.2;
    if (/^end\b/.test(arg)) { lwDemoSoon(1200); return; }
    if (/^home\b/.test(arg)) { lw.note.textContent = 'Seen from the front. The latch goes back to its open stop first.'; lwSet(0, dur, -1, LW_LAG_S); lwDemoSoon(15000); return; }
    if (m) {
      var mm = +m[1];
      lwSet(mm, dur, mm >= 3.5 ? 1 : mm >= 1 ? 0 : 2, LW_LAG_S);
    }
    lwDemoSoon(5000);
  }

  function closePrompt() {
    promptUp = false;
    var d = $('prompt');
    if (d.open) { if (typeof d.close === 'function') d.close(); else d.removeAttribute('open'); }
    wakeSync();
  }
  function openPrompt() {
    var d = $('prompt');
    if (!d.open) { if (typeof d.showModal === 'function') d.showModal(); else d.setAttribute('open', ''); }
    wakeSync();
  }

  // ---- progress: a routine keeps its dialog open while it runs ----
  // Start: a dialog button (progStart), or the macros marking a long step
  // (_INDX_RUNNING STEP=, save_variables indx_cal.running) while the interface
  // watches. End: the command has returned and the step is cleared (STEP=
  // none). Error: the command fails (action_raise_error), a "!!" line, or
  // Klipper leaves ready. The next prompt the macro shows takes over the
  // same dialog; without one a Done view stays until Close.
  var prog = null, progTimer = null, lastRunning = null;
  var PROG_LINES = 6;
  function progActive() { return !!prog && (prog.state === 'pending' || prog.state === 'running' || prog.state === 'ending' || prog.state === 'error' || prog.state === 'done'); }
  function progView(on) {
    ['prompt-body', 'prompt-groups', 'prompt-buttons', 'prompt-footer'].forEach(function (id) { $(id).hidden = on; });
    $('prompt-cam').hidden = on || !camUp;
    $('prog').hidden = !on;
    $('prompt').setAttribute('aria-describedby', on ? 'prog-now' : 'prompt-body');
  }
  function progReset() {
    clearInterval(progTimer); progTimer = null;
    clearTimeout(prog && prog.wait);
    prog = null;
  }
  function stepName() { var c = sv().indx_cal; return c && typeof c === 'object' && c.running ? String(c.running) : ''; }
  function mmss(ms) { var s = Math.max(0, Math.round(ms / 1000)); return Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2); }
  function progDraw() {
    if (!prog) return;
    var st = prog.state, name = prog.step || prog.label;
    setText('prompt-title', st === 'error' ? 'Stopped: ' + name : st === 'done' ? (prog.lost ? 'Ended: ' : 'Done: ') + name : name);
    // prog.lost: the connection dropped while it ran; the printer carried on
    var PT = window.IndxProgText;
    setText('prog-now', st === 'error' ? PT.errorNow(prog.lines.length)
      : st === 'done' ? (prog.lost ? 'It is no longer running. The connection dropped while it ran: the Setup tab and the Console tab show how it ended.' : 'Finished.')
      : prog.lost && !mr.connected ? 'Connection to the printer lost. The printer carries on by itself; the interface reconnects and follows it again.'
      : st === 'ending' ? 'Finishing…' : prog.lines.length ? 'Running. The latest steps are below.' : 'Starting…');
    setText('prog-log-h', st === 'error' || st === 'done' ? 'What it did' : 'What it is doing');
    // what the step list says while it is empty: no longer waiting once the
    // routine has ended (js/progtext.js) [EL-UI-050]
    $('prog-log').setAttribute('data-empty', PT.emptyLog(st, prog.lost));
    var bar = $('prog-bar');
    bar.hidden = st === 'error' || st === 'done';
    // a real count from the macro ("tool 2 of 4"), never a made-up percentage
    if (prog.count) { bar.max = prog.count[1]; bar.value = prog.count[0]; bar.setAttribute('aria-valuetext', prog.count[0] + ' of ' + prog.count[1]); }
    else { bar.removeAttribute('value'); bar.removeAttribute('aria-valuetext'); }
    var live = st !== 'done' && st !== 'error';
    setText('prog-time', (live ? 'Running for ' : 'Took ') + mmss((prog.ended || Date.now()) - prog.started) + (prog.count ? ', ' + prog.count[0] + ' of ' + prog.count[1] : '') + (live && prog.left ? ', ' + prog.left : '') + '.');
    $('prog-retry').hidden = st !== 'error' || !prog.cmd;
    $('prog-retry').textContent = 'Try again: ' + prog.label;
    $('prog-close').textContent = st === 'error' || st === 'done' ? 'Close' : 'Hide';
    $('prog-stops').hidden = st === 'error' || st === 'done';
    $('prog').className = 'prog prog-' + st;
  }
  function progShow(focus) {
    progView(true);
    progDraw();
    if (prog.hidden) return;
    openPrompt();
    // the step name first, never the stop buttons
    if (focus) { var t = $('prompt-title'); t.tabIndex = -1; t.focus(); }
  }
  function progStart(label, cmd) {
    progReset();
    promptUp = false;
    // a step still marked from an earlier run that stopped (an error leaves
    // it set) does not hold this one open
    prog = { state: 'pending', label: label, cmd: cmd, step: '', stale: stepName(), lines: [], count: null, started: Date.now(), cmdDone: !cmd, sawStep: false, hidden: false };
    $('prog-log').textContent = '';
    $('prog-err').textContent = '';
    progShow(true);
    progTimer = setInterval(progDraw, 1000);
    if (!cmd) return;
    var me = prog;
    run(cmd, { rethrow: true, label: label }).then(function () {
      if (prog !== me) return;
      me.cmdDone = true;
      progCheck();
    }, function (e) {
      if (prog !== me) return;
      me.cmdDone = true;
      // the connection, not the printer: no answer will come, the
      // reconnect tells whether it still runs (progCheck)
      if (e.offline) { me.lost = true; progDraw(); return; }
      progError(e.message);
    });
  }
  function progLine(line) {
    if (!prog || prog.state === 'done') return;
    if (/^!!/.test(line)) { progError(line.replace(/^!!\s*/, '')); return; }
    if (!/INDX (>|ok|!)/.test(line) || /action:prompt/.test(line)) return;
    var text = line.replace(/^(echo:|\/\/)\s*/, '');
    var m = /\b(\d+) of (\d+)\b/.exec(text);
    if (m && +m[1] <= +m[2] && +m[2] <= 1000) prog.count = [+m[1], +m[2]];
    // _INDX_PROGRESS says the time left with its count
    var tl = /\b(about \d+ min left|under a minute left)\b/.exec(text);
    prog.left = tl ? tl[1] : (m ? '' : prog.left);
    prog.lines.push(text);
    var ol = $('prog-log');
    var li = document.createElement('li');
    li.textContent = text;
    if (/INDX !/.test(text)) li.className = 'l-err';
    ol.appendChild(li);
    while (ol.childNodes.length > PROG_LINES) ol.removeChild(ol.firstChild);
    if (prog.state === 'pending') prog.state = 'running';
    progDraw();
  }
  function progError(text) {
    if (!prog || prog.state === 'error') return;   // the first error is the cause
    prog.state = 'error';
    prog.ended = Date.now();
    clearTimeout(prog.wait);
    $('prog-err').textContent = '! ' + cleanError(text);
    prog.hidden = false;   // never close silently on an error
    progShow(false);
    $('prog-close').focus();
  }
  // the routine has ended when its command returned and no step is marked
  function progCheck() {
    if (!prog || prog.state === 'error' || prog.state === 'done' || prog.state === 'ending') return;
    var s = stepName();
    if (!prog.cmdDone || (s && s !== prog.stale)) return;
    // after a lost connection: ended only once connected again and Klipper
    // no longer runs commands (idle_timeout leaves Printing)
    if (prog.lost && (!mr.connected || ((state.idle_timeout || {}).state === 'Printing'))) { progDraw(); return; }
    var quick = !prog.sawStep && !prog.lines.length && !prog.lost && Date.now() - prog.started < 1500;
    prog.state = 'ending';
    progDraw();
    var me = prog;
    // a prompt the macro shows next takes over (showPrompt); else Done
    me.wait = setTimeout(function () {
      if (prog !== me) return;
      if (quick || me.hidden) { progReset(); closePrompt(); progView(false); return; }
      me.state = 'done';
      me.ended = Date.now();
      progShow(false);
      $('prog-close').focus();
    }, quick ? 400 : 1500);
  }
  // called on every status update
  function progStatus() {
    var name = stepName(), ks = (state.webhooks && state.webhooks.state) || '';
    if (lastRunning === null) { if (state.save_variables) lastRunning = name; return; }   // a step already marked when the interface loaded is not watched
    // a step that waits for the user keeps its dialog: a later step marker
    // does not cover it with the progress view [EL-UI-003]
    if (name && name !== lastRunning && promptUp && !prog) { lastRunning = name; return; }
    if (name && name !== lastRunning) {
      if (!prog || prog.state === 'done' || prog.state === 'error') {
        // started elsewhere (a Setup button, the console, the display)
        progStart(name, null);
        prog.cmdDone = true;
      }
      prog.step = name; prog.sawStep = true; prog.stale = '';
      if (prog.state === 'pending' || prog.state === 'ending') prog.state = 'running';
      clearTimeout(prog.wait);
      progDraw();
    }
    lastRunning = name;
    if (prog && prog.state !== 'error' && prog.state !== 'done' && ks && ks !== 'ready') progError('Klipper ' + ks + ': ' + ((state.webhooks && state.webhooks.state_message) || 'see the Console tab.'));
    else if (prog && !name) progCheck();
  }
  $('prog-close').addEventListener('click', function () {
    if (!prog || prog.state === 'error' || prog.state === 'done') { progReset(); progView(false); closePrompt(); return; }
    prog.hidden = true;   // keeps running; an error or the next prompt shows again
    closePrompt();
  });
  $('prompt').addEventListener('cancel', function () { if (prog && (prog.state === 'error' || prog.state === 'done')) progReset(); else if (prog) prog.hidden = true; });
  $('prog-retry').addEventListener('click', function () { if (prog && prog.cmd) progStart(prog.label, prog.cmd); });
  $('prog-console').addEventListener('click', function () {
    if (prog && (prog.state === 'error' || prog.state === 'done')) progReset(); else if (prog) prog.hidden = true;
    closePrompt();
    $('tab-console').click();
    $('cmd').focus();
  });
  $('prog-indx-stop').addEventListener('click', function () { mr.gcode('INDX_STOP').catch(function (e) { showAlert(e.message); }); });
  // M112 through Moonraker: it acts at once, not after the running macro
  $('prog-estop').addEventListener('click', function () {
    mr.call('printer.emergency_stop').catch(function (e) { showAlert('Emergency stop failed: ' + e.message + '. Switch the printer off.'); });
  });

  var LOG_MAX = 500;
  function logLine(text, cls) {
    var log = $('log');
    var atEnd = log.scrollTop + log.clientHeight >= log.scrollHeight - 8;
    var div = document.createElement('div');
    if (cls) div.className = cls;
    div.textContent = text;
    log.appendChild(div);
    while (log.childNodes.length > LOG_MAX) log.removeChild(log.firstChild);
    if (atEnd) log.scrollTop = log.scrollHeight;
  }
  $('log-clear').addEventListener('click', function () { $('log').textContent = ''; });

  var history = [], hpos = 0;
  $('cmd-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var c = $('cmd').value.trim();
    if (!c) return;
    history.push(c); hpos = history.length;
    $('cmd').value = '';
    run(c);
  });
  $('cmd').addEventListener('keydown', function (e) {
    if (e.key === 'ArrowUp' && hpos > 0) { hpos--; this.value = history[hpos]; e.preventDefault(); }
    else if (e.key === 'ArrowDown' && hpos < history.length) { hpos++; this.value = history[hpos] || ''; e.preventDefault(); }
  });

  // ---- the printer's own interface: a button in the header ----
  // Mainsail, Fluidd or OctoPrint at the printer's address (its page title
  // says which), else the web client Moonraker updates; Settings can set it.
  var UIS = { mainsail: 'Mainsail', fluidd: 'Fluidd', octoprint: 'OctoPrint' };
  function uiName(s) {
    var m = /mainsail|fluidd|octoprint/i.exec(s || '');
    return m ? UIS[m[0].toLowerCase()] : null;
  }
  // The interface's own logo, read from the interface the printer serves
  // (nothing of theirs ships with INDX): on a narrow screen the button shows
  // it in place of the name [EL-UI-017]. The first file that loads as an
  // image is used; with none the button shows its arrow.
  var UI_LOGOS = {
    Mainsail: ['img/logo.svg', 'img/icons/favicon-32x32.png'],
    Fluidd: ['logo_fluidd.svg', 'img/icons/favicon-32x32.png']
  };
  function uiLogo(url, label) {
    var a = $('ui-link'), im = $('ui-link-logo'), list = (UI_LOGOS[label] || []).slice(), root;
    a.classList.remove('has-logo'); im.hidden = true;
    try { root = new URL(url, location.href); } catch (e) { return; }
    if (!/\/$/.test(root.pathname)) root.pathname += '/';
    function next() {
      if (!list.length) { im.removeAttribute('src'); return; }
      im.src = new URL(list.shift(), root).href;
    }
    im.onload = function () { im.hidden = false; a.classList.add('has-logo'); };
    im.onerror = next;
    next();
  }
  function uiLink(url, label) {
    var a = $('ui-link');
    a.hidden = !url;
    if (!url) return;
    a.href = url;
    $('ui-link-name').textContent = label;
    uiLogo(url, label);
    // The printer's own Mainsail or Fluidd opens in this tab (Mainsail has an
    // INDX entry in its sidebar to come back); an interface on another host
    // (set in Settings) opens in a new one.
    var same = true;
    try { same = new URL(url, location.href).host === location.host; } catch (e) { same = true; }
    if (same) a.removeAttribute('target'); else a.target = '_blank';
    a.setAttribute('aria-label', 'Open ' + label + (same ? '' : ' (new tab)'));
  }
  function findUi() {
    var own = ui.ui_link;
    $('ui-url').value = own && own.url ? own.url : '';
    if (own && own.url) { uiLink(own.url, own.label || uiName(own.url) || 'Printer'); return; }
    // the printer's address without Moonraker's port
    var root = mr.httpBase().replace(/:7125$/, '') + '/';
    fetch(root, { cache: 'no-store' }).then(function (r) { return r.text(); }).then(function (html) {
      var t = /<title>([^<]*)<\/title>/i.exec(html);
      var n = t && uiName(t[1]);
      if (n) uiLink(root, n); else throw new Error('no title');
    }).catch(function () {
      mr.call('machine.update.status').then(function (r) {
        var info = (r && r.version_info) || {}, n = null;
        Object.keys(info).forEach(function (k) { if (!n && (info[k].configured_type || info[k].type) === 'web') n = uiName(k); });
        uiLink(n ? root : null, n);
      }, function () { uiLink(null); });
    });
  }

  // ---- settings ----
  $('mr-url').value = base;
  $('settings-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var v = $('mr-url').value.trim();
    store('moonraker', v);
    var u = $('ui-url').value.trim();
    if (u && !/^https?:\/\//i.test(u)) u = 'http://' + u;
    ui.ui_link = u ? { url: u, label: uiName(u) || 'Printer' } : null;
    if (mr.connected) mr.dbSet('ui', ui).catch(function () {});
    mr.close();
    mr.base = v.replace(/\/+$/, '');
    setTimeout(function () { mr.connect(); }, 100);
  });

  mr.connect();
})();
