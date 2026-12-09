/* INDX Suite interface, Setup tab: the prerequisites a person ticks before three setup
 * steps can start here [EL-UI-042]: the tool change test, the heater model
 * and the hot clean. Each list comes from the step's needs (and what it
 * moves) in _INDX_STEPS. The ticks live in this interface only and are gone on
 * the next load: nothing is saved, nothing is sent. The console, the dialogs
 * and KlipperScreen are not gated. No DOM here: app.js draws the boxes, the
 * tests run this in Node (test/prereq.test.js).
 */
(function (root) {
  'use strict';

  var LIST = {
    test: ['Every tool is empty: no filament in it.', 'The bed is clear.'],
    heater: ['The tool it heats is empty: no filament in it.', 'Nothing touches the nozzle: it heats in the air over a spare purge lane slot, which is clear.'],
    clean: ['Every tool is empty: no filament in it (a tool with filament is left out).', 'The purge lane and the Z homing spot are clear.']
  };

  function gated(key) { return Object.prototype.hasOwnProperty.call(LIST, key); }
  function items(key) { return gated(key) ? LIST[key].slice() : []; }
  // every box of the step ticked; a step without a list needs none
  function allTicked(key, ticks) {
    if (!gated(key)) return true;
    var t = (ticks && ticks[key]) || [];
    for (var i = 0; i < LIST[key].length; i++) if (!t[i]) return false;
    return true;
  }
  // the step's start button: the printer ready and every box ticked
  function canStart(key, ready, ticks) { return !!ready && allTicked(key, ticks); }
  // one box ticked or cleared (ticks: { key: [bool] }, kept by the interface)
  function tick(ticks, key, i, on) {
    if (!gated(key) || i < 0 || i >= LIST[key].length) return ticks;
    var t = ticks[key] || (ticks[key] = []);
    t[i] = !!on;
    return ticks;
  }

  // A step's "mark done" button (INDX_SETUP_MARK_DONE, the XY and Z offsets
  // and the hot clean): shown while the step is to do or redo and the macros
  // offer it (_INDX_STATE hand_ok); pressable only with the printer ready and
  // no setup step running (_INDX_STATE running), as the macro refuses a mark
  // then: its hand-over to the guide would cut off a chain [EL-SET-074]
  var MARKS = ['xy', 'z', 'clean'];
  function markShown(key, state, st) {
    return MARKS.indexOf(key) >= 0 && (state === 'todo' || state === 'redo') && ((st && st.hand_ok) || []).indexOf(key) >= 0;
  }
  function markEnabled(ready, st) { return !!ready && !(st && st.running); }

  var api = { gated: gated, items: items, allTicked: allTicked, canStart: canStart, tick: tick, markShown: markShown, markEnabled: markEnabled, keys: function () { return Object.keys(LIST); } };
  if (typeof module !== 'undefined' && module.exports) { module.exports = api; return; }
  root.IndxPrereq = api;
})(typeof self !== 'undefined' ? self : this);
