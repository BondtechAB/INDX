// [EL-TC-156] A tool on the head that INDX holds without proof (saved
// variable tool_unverified, set by a race mode pickup and by the stops that
// keep a tool recorded "may be on the head"): G28 Z, and a tool change or
// park with Z not homed, refuse until it is proven. The proof that does not
// drift is the push of its filament; with its lock short of the release that
// push cannot run, and a person's look is the proof: INDX_CONFIRM_TOOL. The
// Head: by hand card offers it as a button, and the status line and the
// card say the tool is not confirmed before any refusal. Read from the saved
// variables the page already has (no new polling).
(function (root) {
  'use strict';
  var LABEL = 'Confirm the tool on the head';

  // v: the saved variables. Returns { show, tool } and the texts.
  function view(v) {
    v = v || {};
    var act = v.active_tool == null ? -1 : +v.active_tool;
    var show = act >= 0 && +v.tool_unverified === 1;
    if (!show) return { show: false, tool: act, status: '', head: '' };
    var t = 'T' + act;
    return {
      show: true, tool: act,
      cmd: 'INDX_CONFIRM_TOOL TOOL=' + act,
      // the status line, after "T<n> on the head"
      status: t + ' on the head, not confirmed.',
      // the card's state line, after what is on the head
      head: t + ' is not confirmed since a stop or a race mode pickup: G28 and a tool change before homing stop until it is. Look at it, then ' + LABEL + '.',
      // the button's line under its label
      sub: 'I have looked: ' + t + ' sits fully and firmly on the head. INDX trusts it once, for the next G28 or tool change. Nothing moves.',
      // the dialog (title at most 28 characters)
      dialog: {
        title: 'Confirm ' + t + ' on the Head?',
        text: 'Only after you have looked: ' + t + ' sits fully and firmly on the head and does not move when you touch it. INDX then trusts it once, for the next G28 or tool change: its load cell reading alone is no proof, and its filament cannot always be pushed to prove it. Nothing moves. If ' + t + ' hangs or moves, take it off instead (A tool is on the head and I want it off).',
        ok: 'It sits firmly: confirm'
      }
    };
  }

  // [EL-HOM-049] The other way round: no tool recorded, and G28 (or a
  // tool change before homing) refuses because the load cell, counted from
  // its drifting calibration zero, reads like a tool held. A person's look
  // answers that one seat check: INDX_CONFIRM_EMPTY, which stores nothing.
  // Offered whenever no tool is recorded (the macro refuses otherwise); it
  // asks in a dialog first.
  var LABEL_EMPTY = 'The head is empty but INDX sees a tool';
  function viewEmpty(v) {
    v = v || {};
    var act = v.active_tool == null ? -1 : +v.active_tool;
    if (!(act < 0)) return { show: false };
    return {
      show: true,
      cmd: 'INDX_CONFIRM_EMPTY',
      sub: 'G28 says a tool is held, and I have looked: nothing is on the head. INDX trusts that once, for the next G28 or tool change within 10 minutes. Nothing moves, nothing is stored.',
      dialog: {
        title: 'Is the Head Empty?',
        text: 'Only after you have looked: no tool is on the head. The load cell zero drifts with temperature, so an empty head can read like a tool held. INDX then trusts the empty head once, for the next G28 or tool change within 10 minutes, and stores nothing. If a tool is on the head, use I put a tool on the head by hand instead: an occupied head driven into a dock crashes.',
        ok: 'The head is empty: confirm'
      }
    };
  }

  var api = { LABEL: LABEL, LABEL_EMPTY: LABEL_EMPTY, view: view, viewEmpty: viewEmpty };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.IndxHeadConfirm = api;
})(typeof self !== 'undefined' ? self : this);
