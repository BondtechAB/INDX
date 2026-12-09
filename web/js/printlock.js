// What the interface locks while a print runs or is paused [EL-SET-061]. The macros
// refuse the same changes; the interface is the friendly side: the control is
// greyed out with one short reason, and a save leaves a locked change out.
//
// No DOM in this file: app.js, settings.js, tooledit.js, use.js and
// stepedit.js ask it, the tests run it in Node (test/printlock.test.js).
(function (root) {
  'use strict';

  var REASON = 'Locked while a print runs: change it after the print.';
  // a material set to empty is refused only while printing; a paused print allows it
  var REASON_EMPTY = 'Locked while a print runs: pause the print first, or record it empty after the print.';

  // The setting keys ("MACRO.var") the macros refuse in a print. The one
  // place the interface reads them: the status of _INDX_SETTINGS, variable
  // locked_in_print. When the status does not have it (older macros) this
  // list stands in.
  var FALLBACK_KEYS = ['TOOL_POSITIONS.dock_dir', 'TOOL_POSITIONS.tool_clearance_depth', 'TOOL_POSITIONS.no_heat_tools', 'TOOL_POSITIONS.single_tool', '_INDX_HOME_AXIS.order'];
  var KEYS_OBJECT = 'gcode_macro _INDX_SETTINGS', KEYS_VAR = 'locked_in_print';

  // The commands the macros refuse in a print. The one place the interface reads
  // them: the status of _INDX_SETTINGS, variables locked_cmds (refused while
  // printing or paused) and locked_cmds_printing (refused only while printing,
  // an unload is allowed in a pause). When the status does not have them
  // (older macros) these lists stand in.
  var FALLBACK_CMDS = ['INDX_CAL_Z', 'INDX_CAL_TRIGGER', 'INDX_CAL_HEATER', 'INDX_CAM_GOTO'];
  var FALLBACK_CMDS_PRINTING = ['INDX_UNLOAD'];
  var CMDS_VAR = 'locked_cmds', CMDS_PRINTING_VAR = 'locked_cmds_printing';

  // Fields of a tool or of the Setup tab that are locked in a print whatever
  // the settings list says: dock position, the clearance line, a material
  // set to empty (only while printing, see fieldLocked). 'heated' (the kind)
  // follows the key TOOL_POSITIONS.no_heat_tools.
  var ALWAYS = { dock: 1, clearance: 1, empty: 1 };
  var KIND_KEY = 'TOOL_POSITIONS.no_heat_tools';

  // a list the status carries (array or one string), else the fallback
  function listOf(state, name, fallback) {
    var o = (state || {})[KEYS_OBJECT], v = o && o[name];
    if (Array.isArray(v)) return v.map(String);
    if (typeof v === 'string' && v.trim()) return v.split(/[\s,]+/).filter(Boolean);
    return fallback.slice();
  }
  function keysOf(state) { return listOf(state, KEYS_VAR, FALLBACK_KEYS); }
  function upper(a) { return a.map(function (c) { return c.toUpperCase(); }); }
  // the lock as the interface reads it from one status:
  // { printing, state, keys, cmds, cmdsPrinting, mode }
  function of(state) {
    state = state || {};
    var ps = (state.print_stats || {}).state || '';
    var tv = state['gcode_macro _TOOLCHANGE_VARS'] || {};
    return {
      printing: /^(printing|paused)$/.test(ps), state: ps, keys: keysOf(state),
      cmds: upper(listOf(state, CMDS_VAR, FALLBACK_CMDS)), cmdsPrinting: upper(listOf(state, CMDS_PRINTING_VAR, FALLBACK_CMDS_PRINTING)),
      mode: String(tv.mode == null ? '' : tv.mode).toLowerCase()
    };
  }
  function keyLocked(lock, key) { return !!(lock && lock.printing && lock.keys.indexOf(key) >= 0); }
  // a named field: dock, clearance, empty, heated
  function fieldLocked(lock, name) {
    if (!lock || !lock.printing) return false;
    if (name === 'heated') return keyLocked(lock, KIND_KEY);
    // a material set to empty is refused only while printing: a paused print allows it
    if (name === 'empty') return lock.state !== 'paused';
    return !!ALWAYS[name];
  }
  // the first word of each line of a script. lock (from of) carries the two
  // lists and the print state: a command of locked_cmds_printing is refused
  // only while printing; without a lock everything counts as locked, with the
  // fallback lists.
  function cmdLocked(cmd, lock) {
    var paused = !!lock && lock.state === 'paused';
    var both = (lock && lock.cmds) || upper(FALLBACK_CMDS), printing = (lock && lock.cmdsPrinting) || upper(FALLBACK_CMDS_PRINTING);
    return String(cmd || '').split('\n').some(function (l) {
      var w = l.trim().split(/\s+/)[0].toUpperCase();
      if (!w) return false;
      if (both.indexOf(w) >= 0) return true;
      return !paused && printing.indexOf(w) >= 0;
    });
  }
  // the reason for a locked field: the one for a material set to empty names the way out
  function reasonFor(name) { return name === 'empty' ? REASON_EMPTY : REASON; }
  // The speed mode buttons: Race never; Stealth only when it is the mode
  // already; Normal and Sport when the mode is not stealth. Returns the
  // reason, or '' when the button stays open.
  function speedWhy(lock, mode) {
    if (!lock || !lock.printing) return '';
    var cur = lock.mode;
    if (mode === 'race') return 'Locked while a print runs: Race switches the safety checks off.';
    if (mode === 'stealth') return cur === 'stealth' ? '' : 'Locked while a print runs: Stealth changes the motor mode.';
    if (mode === 'normal' || mode === 'sport') return cur === 'stealth' ? 'Locked while a print runs: leaving Stealth changes the motor mode.' : '';
    return '';
  }

  // A save while locked: the changes whose key is locked are held back (not
  // sent, still marked as not saved), the others go. keyOf(item) is the item's
  // "MACRO.var". Returns { send, held }.
  function partition(lock, items, keyOf) {
    var send = [], held = [];
    (items || []).forEach(function (it) { (keyLocked(lock, keyOf(it)) ? held : send).push(it); });
    return { send: send, held: held };
  }
  // the one line a save says when it held changes back
  function heldNote(n) {
    return n + ' change' + (n === 1 ? ' is' : 's are') + ' locked while a print runs and not saved: change ' + (n === 1 ? 'it' : 'them') + ' after the print.';
  }

  var api = { partition: partition, heldNote: heldNote, REASON: REASON, REASON_EMPTY: REASON_EMPTY, reasonFor: reasonFor, FALLBACK_KEYS: FALLBACK_KEYS, FALLBACK_CMDS: FALLBACK_CMDS, FALLBACK_CMDS_PRINTING: FALLBACK_CMDS_PRINTING, of: of, keysOf: keysOf, keyLocked: keyLocked, fieldLocked: fieldLocked, cmdLocked: cmdLocked, speedWhy: speedWhy };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.IndxPrintLock = api;
})(typeof self !== 'undefined' ? self : this);
