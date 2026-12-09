// When the interface sends INDX_STATUS QUIET=1 [EL-PY-025]. The status is worked
// out by macros in Klipper's main thread, and on a slow host a long render
// while the head moves starves the moves: the MCU stops with "Timer too
// close". The interface asked for it right as a job ended, while the job's last
// move still ran. So the interface holds the request while the printer moves or
// runs commands: Klipper's idle_timeout reads Printing from the first queued
// move until the moves are done (and half a second more) and no command
// runs. A held request goes when that changes, a Refresh click too; it is
// never dropped. Klipper not ready, or INDX not started yet (INIT_STATE works
// the status out itself then): not sent, as before.
//
// No DOM in this file: app.js asks it, the tests run it in Node
// (test/statusgate.test.js).
(function (root) {
  'use strict';

  // 'send', 'hold' (the printer moves or runs commands) or 'skip'
  function decide(state, force) {
    state = state || {};
    var ks = (state.webhooks && state.webhooks.state) || '';
    if (ks !== 'ready') return 'skip';
    var tv = state['gcode_macro _TOOLCHANGE_VARS'] || {};
    if (!force && tv.init_done === 0) return 'skip';
    var it = state.idle_timeout;
    if (it && it.state === 'Printing') return 'hold';
    return 'send';
  }

  function gate() {
    var held = false, heldForce = false;
    return {
      // asked when the request would go: 'send', 'hold' (kept, a Refresh
      // click stays one) or 'skip'
      check: function (state, force) {
        var d = decide(state, force);
        if (d === 'hold') { held = true; heldForce = heldForce || !!force; }
        else if (d === 'send') { held = false; heldForce = false; }
        return d;
      },
      // asked at every status update: the held request to send now
      // ({force}), or null while it waits
      release: function (state) {
        if (!held || decide(state, heldForce) !== 'send') return null;
        var f = heldForce;
        held = false; heldForce = false;
        return { force: f };
      },
      held: function () { return held; }
    };
  }

  // [EL-API-009] The same idea for the interface's other requests that make
  // Klipper work on its main thread: the config read (Klipper serialises the
  // whole printer.cfg, more than a MB on a big one) and the firmware check
  // (the Moonraker component reads the toolboard's serial from the config).
  // A due request waits while Klipper is ready and moving or running
  // commands, and goes once the printer stands still; never dropped.
  // needReady: the request needs Klipper ready (the config read waits for it
  // and for the first state, idle_timeout included); without it the request
  // goes while Klipper is not ready, since then nothing moves (the firmware
  // check, which matters most when Klipper halted on a firmware mismatch).
  function still(state, needReady) {
    state = state || {};
    var ready = ((state.webhooks && state.webhooks.state) || '') === 'ready';
    if (!ready) return !needReady;
    var it = state.idle_timeout;
    if (!it) return !needReady;
    return it.state !== 'Printing';
  }
  function waiter(needReady) {
    var due = false;
    return {
      // asked when the request would go: true to send it now, false while
      // it is kept
      ask: function (state) { due = !still(state, needReady); return !due; },
      // asked at every status update: true when the kept request goes now
      release: function (state) {
        if (!due || !still(state, needReady)) return false;
        due = false;
        return true;
      },
      due: function () { return due; }
    };
  }

  var api = { decide: decide, gate: gate, still: still, waiter: waiter };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.IndxStatusGate = api;
})(typeof self !== 'undefined' ? self : this);
