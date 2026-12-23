// What the interface reads from printer.cfg [EL-API-009]. The whole config
// (configfile.settings) is costly: Klipper serialises all of it on its main
// thread, more than a MB on a big printer.cfg, and on a slow host that
// starved a load cell probe's steps ("Timer too close"). So the interface reads
// INDX's own small copy first (gcode_macro _INDX_CFG, filled by
// _INDX_CFG_LOAD at each start: cheap to ask for), and the whole config only
// once the printer stands still (js/statusgate.js, waiter). What the copy
// does not hold stays unknown until then: the macro defaults (the Settings
// tab), the temperature sensor types, the XY sensor's place and the levelling
// and mesh sections.
//
// No DOM in this file: app.js asks it, the tests run it in Node
// (test/cfgread.test.js).
(function (root) {
  'use strict';

  function keys(o) { return Object.keys(o || {}); }
  function stations(s) {
    return keys(s).filter(function (k) { return /^indx_station /.test(k); }).map(function (k) { return k.slice(13); });
  }
  function endstops(s) {
    return { x: String((s.stepper_x && s.stepper_x.endstop_pin) || ''), y: String((s.stepper_y && s.stepper_y.endstop_pin) || '') };
  }
  // the extruder's rotation_distance (js/extrot.js): the status line's check
  // mark makes one turn per rotation_distance mm, like the drive gear
  function extruderTurn(s) {
    var e = s.extruder;
    return e && e.rotation_distance != null ? { rotation_distance: +e.rotation_distance, gear_ratio: e.gear_ratio != null ? e.gear_ratio : null } : null;
  }
  function diameter(s) {
    return s.extruder && s.extruder.filament_diameter != null ? +s.extruder.filament_diameter : null;
  }

  // From configfile.settings: {lc, cfg} with everything the interface uses
  function fromSettings(s) {
    s = s || {};
    // sensor types (to tell a real temperature from a virtual one)
    var types = {};
    keys(s).forEach(function (k) {
      if (/^(temperature_sensor|temperature_fan) /.test(k)) types[k] = String(s[k].sensor_type || '');
    });
    // indx.cfg defaults of the macro variables (the Settings tab shows them)
    var macros = {};
    keys(s).forEach(function (k) { if (/^gcode_macro /.test(k)) macros[k] = s[k]; });
    return {
      lc: s.load_cell_probe || null,
      cfg: {
        full: true,
        macros: macros,
        // registered stations ([indx_station <name>]): the Park cooling station choice
        stations: stations(s),
        sensorTypes: types,
        xySensor: s.indx_tool_align && s.indx_tool_align.sensor_x != null ? { x: +s.indx_tool_align.sensor_x, y: +s.indx_tool_align.sensor_y } : null,
        // the X/Y endstop pins (switch or sensorless)
        endstops: endstops(s),
        // the Print tab: the filament diameter Klipper expects
        filamentDiameter: diameter(s),
        extruderTurn: extruderTurn(s),
        // the Print start card: which leveling and mesh sections printer.cfg has
        // the probes with a measured twist map in printer.cfg [EL-CAL-034]
        twistMaps: keys(s).filter(function (k) { return /^axis_twist_compensation /.test(k) && s[k] && (s[k].points || []).length; }).map(function (k) { return k.slice(24); }),
        sections: { quad_gantry_level: !!s.quad_gantry_level, z_tilt: !!s.z_tilt, bed_mesh: !!s.bed_mesh, scanner_z_seek: !!s.scanner_z_seek }
      }
    };
  }

  // From INDX's copy (its s and r): the same shape, what the copy holds
  // filled, the rest unknown; null while the copy is not loaded yet
  function fromCopy(s, r) {
    if (!s || typeof s !== 'object' || !keys(s).length) return null;
    return {
      lc: s.load_cell_probe || null,
      cfg: {
        full: false,
        macros: null,
        stations: stations(s),
        sensorTypes: {},
        xySensor: null,
        // the copy writes a pin without its space; the interface only looks for
        // virtual_endstop in it
        endstops: endstops(s),
        filamentDiameter: diameter(s),
        extruderTurn: extruderTurn(s),
        sections: null
      }
    };
  }

  var api = { fromSettings: fromSettings, fromCopy: fromCopy };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.IndxCfgRead = api;
})(typeof self !== 'undefined' ? self : this);
