/* INDX Suite interface: printer settings on the Settings tab.
 * Each setting is changed with INDX_SETTING (the macro checks type and
 * range, saves it at once and keeps it across restarts in variables.cfg);
 * indx.cfg stays the default, and Reset goes back to it. Values that Setup
 * calibrates are shown, not edited here. Each row says when a change takes
 * effect (ap, below). While a print runs, the settings the macros refuse are
 * locked here (js/printlock.js). The card is 11 groups that fold, with an
 * index, a filter and "Show only changed" (js/setlogic.js has the logic).
 */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var INDX = window.INDX;

  // ap: when a change takes effect, one word per row, so it is changed in one
  // place (the table below). A row without ap says nothing: where it is read
  // is not known well enough to say.
  var AP = {
    now: 'at once',
    tc: 'from the next tool change',
    print: 'from the next print',
    end: 'at the print’s end',
    homing: 'from the next homing',
    unload: 'at the next unload',
    noprint: 'only outside a print'
  };
  function apText(ap, group) { return AP[ap] ? (group ? 'Every change here applies ' : 'Applies ') + AP[ap] + '.' : ''; }

  // type: num | int | bool | choice | word | tools | ro (shown, not edited)
  // x: 1 = Expert level (tuning, calibration limits, diagnostics, hooks);
  // without it the setting shows in Basic too. A group whose items are all
  // Expert is Expert as a whole. Groups run from everyday to set-once
  // hardware; in a group the Basic rows come first. dep: { m, v [, is | not] }
  // = the row matters only while that row is on (or is, or is not, a value):
  // it is dimmed with the reason as text, never hidden. subs: a sub-heading
  // before the row it names. links: cards on other sections. [EL-UI-036]
  var SETTINGS = [
    { group: 'Purge lane and print start', note: 'Where INDX primes the tools at print start, and cleans and Z-checks them. The last row is for the print start mesh choice "The scanner" (Print tab, Print start).', items: [
      { m: 'TOOL_POSITIONS', v: 'prime_enabled', t: 'bool', label: 'Prime and clean tools in the purge lane', help: 'Off: no purge lane. INDX skips the prime, the cleaning and the Z check of each tool. Use your own purge then.', ap: 'print' },
      { m: 'TOOL_POSITIONS', v: 'prime_corner', t: 'choice', opts: ['front_right', 'front_left', 'back_right', 'back_left'], label: 'Purge lane corner', help: 'Where on the bed the purge slots start. Front right keeps the lane away from the tool pickups.', short: 'Where on the bed the purge slots start.', ap: 'print', dep: { m: 'TOOL_POSITIONS', v: 'prime_enabled' } },
      { m: '_PRIME_SETTINGS', v: 'bed_z_check', t: 'bool', label: 'Clean and Z check every tool at print start', help: 'Off (the default): only the reference tool is cleaned and Z-checked on the bed, and Z is re-zeroed with it. Without a purge station, when the reference tool is not in the print, the print\'s first tool takes its place. The other tools are only primed: one tap for plastic on the tip or an old line in their slot, then the prime line, with no tip clean and no Z check, so a tool whose saved Z offset is off prints its first layer off by that much. With a ready purge station that takes the first layer tool changes, the other tools prime in the station at their first pickup instead. On: every tool is primed, cleaned and Z-checked on the bed, which takes longer, with or without a purge station.', short: 'Off (the default): only the reference tool is cleaned and Z-checked on the bed, and Z is re-zeroed with it. The other tools are only primed: one tap for plastic on the tip or an old line in their slot, then the prime line, with no tip clean and no Z check, so a tool whose saved Z offset is off prints its first layer off by that much. On: every tool is primed, cleaned and Z-checked on the bed, which takes longer, with or without a purge station.', ap: 'print', dep: { m: 'TOOL_POSITIONS', v: 'prime_enabled' } },
      { m: '_INDX_SCAN_MESH', v: 'mesh_reuse', t: 'bool', label: 'Reuse a scanner mesh saved at the same bed temperature', help: 'On: the print start loads the last scan made at the same bed temperature (within 2 C) instead of scanning, until the twist map, the mesh area or the scanner calibration changes. Off: a new scan at every print start. Scan again on the Print start card, or INDX_SCANNER_MESH, makes a new one at any time.', short: 'On: the print start loads the last scan made at the same bed temperature instead of scanning.', ap: 'print' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'prime_margin_enabled', t: 'bool', label: 'Keep a margin from the bed edge', help: 'Moves the lane inward by the margin below. It takes more of the bed: only when taps at the very edge read wrong.', short: 'Moves the lane inward by the margin below.', ap: 'print', dep: { m: 'TOOL_POSITIONS', v: 'prime_enabled' } },
      { x: 1, m: 'TOOL_POSITIONS', v: 'prime_margin', t: 'num', min: 0, max: 50, step: 1, unit: 'mm', label: 'Margin from the bed edge', ap: 'print', dep: { m: 'TOOL_POSITIONS', v: 'prime_margin_enabled' } },
      { x: 1, m: '_PRIME_SETTINGS', v: 'lane_rows', t: 'int', min: 0, max: 12, step: 1, unit: 'rows', label: 'Rows of slots in the purge lane', help: '0: as many rows as all your tools plus their spares need (as many spares as tools, at least two). More rows: more room for extra cleans in one print, and more of the bed edge taken.', short: '0: as many rows as all your tools plus their spares need (as many spares as tools, at least two).', ap: 'print', dep: { m: 'TOOL_POSITIONS', v: 'prime_enabled' } },
      { x: 1, m: '_PRIME_SETTINGS', v: 'z_check_limit', t: 'num', min: 0.03, max: 0.5, step: 0.01, unit: 'mm', label: 'Cold sensor Z check limit', help: 'A tool whose height on the inductive XY sensor, against the reference tool, differs from the one CAL_Z recorded by more than this stops the print before it heats.', ap: 'tc' }
    ] },
    { group: 'Park cooling', note: 'On by default. The part fan blows on a parked tool so it stops oozing while it sits in its dock: less heat creep, ooze and filament coming loose. By default a short blast at full fan, whatever the filament; the temperature target mode cools each tool to a temperature from its material instead. In the dock: after the tool is released, before the head moves away. At a station (an ooze stopper, part of a prime bucket): with the tool still on the head, before it goes to its dock. Every tool change gets longer by the blast (or the wait) plus about a second. Also in race mode; not without a part cooling fan, and never for a dock with an ooze stopper (ticked in the Tool library), whatever is set here.', noteShort: 'On by default. The part fan blows on a parked tool so it stops oozing while it sits in its dock. Every tool change gets longer by the blast (or the wait) plus about a second. Also in race mode; not without a part cooling fan, and never for a dock with an ooze stopper (ticked in the Tool library), whatever is set here.', subs: [{ at: '_INDX_PARK_COOL.where', text: 'Where the tool cools' }], items: [
      { m: '_INDX_PARK_COOL', v: 'enabled', t: 'bool', label: 'Cool a tool when it is parked', help: 'The part fan goes back to its speed before the park and settles before the head moves on, so the park check reads as without park cooling.', ap: 'tc' },
      { m: '_INDX_PARK_COOL', v: 'fan_pct', t: 'int', min: 10, max: 100, step: 5, unit: '%', label: 'Fan speed while it cools', help: 'How fast the part fan runs on the parked tool: 100 is full fan. Never slower than the fan was running before the park. A lower speed cools less in a blast, and takes longer to reach a temperature target (up to the longest wait).', short: 'How fast the part fan runs on the parked tool: 100 is full fan.', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { m: '_INDX_PARK_COOL', v: 'blast_s', t: 'num', min: 1, max: 60, step: 0.5, unit: 's', when: { v: 'mode', is: 'blast' }, label: 'Blast time', help: 'How long the part fan blows on the parked tool, counted from when the blast starts (below).', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { x: 1, m: '_INDX_PARK_COOL', v: 'mode', t: 'choice', opts: ['blast', 'target'], names: { blast: 'A blast for a set time', target: 'Down to a temperature target' }, label: 'Cooling method', help: 'A blast: the fan at the speed above (full by default) for the time below, whatever the filament; after that the nozzle has stopped oozing. A temperature target: the fan until the nozzle is down to a temperature from its material (Tg) or the chamber, up to the longest wait.', short: '', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { x: 1, m: '_INDX_PARK_COOL', v: 'blast_start', t: 'choice', opts: ['heater_off', 'dock'], names: { heater_off: 'When the heater turns off', dock: 'In the dock (or at the station)' }, when: { v: 'mode', is: 'blast' }, label: 'Blast starts', help: 'When the heater turns off (the default): the fan goes to full speed at the start of the park, on the way to the dock, and the dock waits only what is left of the blast time, if anything. In the dock: the fan goes to full speed on arrival at the dock, so the unlock dance runs under it, and the dock waits what is left before the peel (at a station: the whole blast there).', short: '', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { x: 1, m: '_INDX_PARK_COOL', v: 'fraction', when: { v: 'mode', is: 'target' }, t: 'num', min: 0.2, max: 0.9, step: 0.05, label: 'Share of the heat above the chamber to take off', help: 'Target = chamber + (1 - share) x (print temperature - chamber). 0.6: PETG at 240 C in a 35 C chamber cools to 117 C.', short: 'Target = chamber + (1 - share) x (print temperature - chamber).', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { x: 1, m: '_INDX_PARK_COOL', v: 'tg_above', when: { v: 'mode', is: 'target' }, t: 'num', min: 0, max: 1, step: 0.05, unit: 'x Tg', label: 'Above the glass transition', help: 'A tool with a known material (PLA, PETG, ABS, ASA, PA, PC and more) is cooled to its glass transition plus this share of it: 0.2 cools PETG (Tg 80 C) to 96 C. An unknown material is cooled by the share of the heat above the chamber.', short: 'A tool with a known material is cooled to its glass transition plus this share of it.', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { x: 1, m: '_INDX_PARK_COOL', v: 'max_s', when: { v: 'mode', is: 'target' }, t: 'num', min: 3, max: 120, step: 1, unit: 's', label: 'Longest wait', help: 'The park goes on when it is up, whatever the temperature, and says so.', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { x: 1, m: '_INDX_PARK_COOL', v: 'chamber', when: { v: 'mode', is: 'target' }, t: 'num', min: 0, max: 90, step: 1, unit: 'C', label: 'Chamber temperature', help: 'Used when no chamber sensor is named below. Set it for a heated or warm chamber.', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { x: 1, m: '_INDX_PARK_COOL', v: 'sensor', when: { v: 'mode', is: 'target' }, t: 'word', label: 'Chamber sensor', help: 'The name of a [temperature_sensor] or [heater_generic] that reads the chamber, for example chamber. Empty: the chamber temperature above.', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { x: 1, m: '_INDX_PARK_COOL', v: 'min_above', when: { v: 'mode', is: 'target' }, t: 'num', min: 10, max: 100, step: 1, unit: 'C', label: 'Never cooler than the chamber plus', help: 'The fan cannot take the nozzle much below the chamber, and the last degrees take longest.', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { x: 1, m: '_INDX_PARK_COOL', v: 'settle_ms', t: 'num', min: 0, max: 5000, step: 100, unit: 'ms', label: 'Settle before the head moves on', help: 'After the fan returns to its speed before the park, so the park check reads under the same conditions as without park cooling.', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { x: 1, m: '_INDX_PARK_COOL', v: 'where', t: 'choice', opts: ['dock', 'station'], names: { dock: 'In the dock, after the release', station: 'At a station, before the dock' }, label: 'Cooling place', help: 'The station sits behind the clearance line on the dock side, like the docks, at least 36 mm in X from every dock; the way in is a dock approach, never over the print. Otherwise the tool is cooled in its dock and the console says why. Nothing is extruded there.', short: '', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { x: 1, m: '_INDX_PARK_COOL', v: 'station', t: 'choice', opts: stationOpts, names: { auto: 'The first ready station, else the spot below', spot: 'The spot below (Cooling spot X, Y, Z)' }, when: { v: 'where', is: 'station' }, label: 'Cooling station', help: 'A registered station (a prime bucket, an ooze stopper) cools at its own cooling point along its own safe path, or, when it has none, on the clearance line in front of it. It must be switched on and calibrated; otherwise the tool is cooled in its dock and the console says why.', short: '', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { x: 1, m: '_INDX_PARK_COOL', v: 'station_x', t: 'num', min: -1000, max: 2000, step: 0.1, unit: 'mm', when: { v: 'where', is: 'station' }, label: 'Cooling spot X', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { x: 1, m: '_INDX_PARK_COOL', v: 'station_y', t: 'num', min: -1000, max: 2000, step: 0.1, unit: 'mm', when: { v: 'where', is: 'station' }, label: 'Cooling spot Y', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } },
      { x: 1, m: '_INDX_PARK_COOL', v: 'station_z', t: 'num', min: -1, max: 100, step: 0.1, unit: 'mm', when: { v: 'where', is: 'station' }, label: 'Cooling spot Z', help: 'Used when Cooling station is the spot (or auto with no ready station). The nozzle height at the station, with the tool on the head. -1: no spot set. A spot per tool: INDX_SET_PARK_STATION TOOL=n X= Y= Z= (or HERE=1).', short: 'The nozzle height at the station, with the tool on the head. -1: no spot set.', ap: 'tc', dep: { m: '_INDX_PARK_COOL', v: 'enabled' } }
    ] },
    { group: 'Part cooling fan', note: 'INDX cannot detect it. The support log records it with every print, so print results can be compared across cooling types.', noteShort: 'INDX cannot detect it.', items: [
      { m: '_INDX_MACHINE', v: 'part_cooling', t: 'choice', opts: ['not_set', 'indx_radial', 'indx_cpap', 'other_cpap', 'other_fan', 'none'],
        names: { not_set: 'Not set', indx_radial: 'Bondtech INDX Radial Part Cooling', indx_cpap: 'Bondtech INDX CPAP Part Cooling', other_cpap: 'Another CPAP or remote blower', other_fan: 'Another fan on the head', none: 'No part cooling fan' },
        label: 'Part cooling on the head', help: 'After a change, calibrate the heater model again (Setup): more air on the nozzle changes how it heats. Without a part cooling fan INDX lets the nozzle cool by itself, so its cool-down waits take longer.', ap: 'tc' },
      { m: '_INDX_MACHINE', v: 'prime_without_fan', t: 'bool', label: 'Print start prime without a part fan', help: 'Only for No part cooling fan: the print start prime is off then. On, it primes, cleans and Z-checks every tool as usual, and after each cleaning blob the nozzle waits on the bed until it has cooled, so the print start takes several minutes longer.', ap: 'print', dep: { m: '_INDX_MACHINE', v: 'part_cooling', is: 'none' } },
      { x: 1, m: '_INDX_MACHINE', v: 'part_fan', t: 'word', label: 'Part fan name', help: 'Empty or fan: the [fan] section (M106). For a part fan set up as [fan_generic], its name (for example cpap): INDX then sets and reads that fan itself, also behind an M106 macro. The hardware checks ask when the config has a [fan_generic].', ap: 'tc', dep: { m: '_INDX_MACHINE', v: 'part_cooling', not: 'none' } }
    ] },
    { group: 'Docks and tool change', note: 'How the head works with the docks and around a tool change. Docks, tools and tools without heating are in the Tool Library above and on the Tools tab, Tools.', items: [
      { m: 'TOOL_POSITIONS', v: 'single_tool', t: 'bool', label: 'Single tool, no dock', help: 'For a printer with one tool and no dock: the tool goes on the head by hand and stays there. INDX then makes no tool change and drives to no dock. The setup leaves out the docks, the clearance line, the tool change test, latch homing, the lock force and the tool offsets. Only with one tool configured. Turning it off brings tool changes and the dock steps back; nothing measured is lost.', short: 'For a printer with one tool and no dock: the tool goes on the head by hand and stays there. INDX then makes no tool change and drives to no dock.', ap: 'tc' },
      { m: '_TC_INFILL', v: 'park_retract_mm', t: 'num', min: 0, max: 15, step: 0.5, unit: 'mm', label: 'Retraction of a parked tool', help: 'The total a tool is retracted by when a print parks it. INDX adds what the tool change retraction in the slicer leaves out, on the way up before the dock, so the slicer can keep a short retraction (about 0.8 mm) and a parked tool still does not ooze. 5 mm by default. Not with a wipe tower: the slicer handles the old tool there. A tool can have its own (Tool properties); INDX_REFILL_TUNE PARK= tries a value in a running print.', short: 'The total a tool is retracted by when a print parks it. 5 mm by default.', ap: 'tc' },
      { m: '_TC_INFILL', v: 'enabled', t: 'bool', label: 'After a tool change, wipe the nozzle over the infill', help: 'Above the first layer, INDX takes the incoming tool to its own first infill line on that layer (read ahead in the print file), wipes along the line there (pushing back the refill there) and then hands over. What oozes lands on infill that is printed over right after, not on the outer wall. Off: the refill happens on the way back and at the first point of the slicer. Without such a line (a tool with only walls on that layer) the change ends the plain way.', short: 'Off: the refill happens on the way back and at the first point of the slicer.', ap: 'tc' },
      { x: 1, m: '_TC_INFILL', v: 'clear_mm', t: 'num', min: 0.1, max: 2, step: 0.05, unit: 'mm', label: 'Nozzle height over the print for that wipe', help: 'Above the highest point printed so far at that spot. The nozzle never goes lower.', ap: 'tc', dep: { m: '_TC_INFILL', v: 'enabled' } },
      { x: 1, m: '_TC_INFILL', v: 'wipe_mm', t: 'num', min: 0, max: 20, step: 0.5, unit: 'mm', label: 'Wipe along the infill line', help: '0: no wipe. Cut to fit the line.', ap: 'tc', dep: { m: '_TC_INFILL', v: 'enabled' } },
      { x: 1, m: 'TOOL_POSITIONS', v: 'dock_dir', t: 'choice', opts: [-1, 1], names: { '-1': 'Front (low Y)', '1': 'Rear (high Y)' }, label: 'Side the docks are on', ap: 'tc' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'tool_clearance_depth', t: 'num', min: 10, max: 100, step: 0.5, unit: 'mm', label: 'Tool clearance depth', help: 'The distance from the dock furthest in Y+ to the clearance line (docks at the back: furthest in Y−). A stock INDX tool needs 25 mm. The default 26 keeps 1 mm in hand. A deeper tool needs more. Less than 25 only for tools you know are shorter. An automatic clearance line moves with it.', ap: 'tc' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'z_hop', t: 'num', min: 0, max: 5, step: 0.1, unit: 'mm', label: 'Z hop for tool changes', ap: 'tc' },
      { x: 1, m: '_TC_INFILL', v: 'refill_loss_mm3', t: 'num', min: 0, max: 20, step: 0.5, unit: 'mm³', label: 'Refill loss after a purge station', help: 'After a purge station visit INDX pushes back what the station retracted beyond what the slicer deretracts, plus this volume: a refill from a deep retraction does not fill the melt zone again completely. Each tool adds its own refill adjustment (Tool properties). Find it with a refill tower; INDX_REFILL_TUNE LOSS= sets it for a running print.', short: 'After a purge station visit INDX pushes back what the station retracted beyond what the slicer deretracts, plus this volume.', ap: 'tc' }
    ] },
    { group: 'Latch at rest', note: 'An open latch holds its spring stretched. With no tool on the head and the printer idle, INDX closes the latch where the head stands. Needs the full install; on INDX Macros it does nothing.', noteShort: 'With no tool on the head and the printer idle, INDX closes the latch where the head stands. Needs the full install; on INDX Macros it does nothing.', items: [
      { m: '_INDX_IDLE_LATCH', v: 'enabled', t: 'bool', label: 'Close the latch when the head is empty and the printer is idle', help: 'When a print ends or is cancelled with no tool on the head, before the idle timeout turns the motors off, and after the printer has stood idle for the time below. Never while a print runs or is paused. The first pickup after it opens the latch at the dock first, three to four seconds. Away from a dock the closed latch opens only with a magnet on the activation button (taking it open by hand, measuring a dock, the load cell and latch calibrations ask for it). Off: the latch stays open as it is.', short: 'The first pickup after it opens the latch at the dock first, three to four seconds. Away from a dock the closed latch opens only with a magnet on the activation button.', ap: 'now' },
      { x: 1, m: '_INDX_IDLE_LATCH', v: 'minutes', t: 'int', min: 1, max: 240, step: 1, unit: 'min', label: 'Idle time before it closes', help: 'Counted from the last move or command. Long enough that a pause between two setup steps does not close it. The close is a move: the idle timeout counts again from it.', short: 'Counted from the last move or command.', ap: 'now', dep: { m: '_INDX_IDLE_LATCH', v: 'enabled' } }
    ] },
    { group: 'Filament and spools', note: 'INDX counts the filament each tool uses and saves it when a print ends. A spool tracker can follow along. The last three rows are for unloading filament.', items: [
      { m: '_INDX_TOOLS', v: 'spool_sync', t: 'choice', opts: ['off', 'spoolman', 'macro'], names: { off: 'Off', spoolman: 'Spoolman, through Moonraker', macro: 'A spool tracker hook macro' }, label: 'Tell a spool tracker which spool is feeding', help: 'Spoolman needs [spoolman] in moonraker.conf. Moonraker then counts the filament against each tool\'s spool. A hook macro is called after every tool change (EVENT=active TOOL= SPOOL=) and when a print ends (EVENT=used TOOL= SPOOL= GRAMS= MM=). Set each tool\'s spool in its Tool properties on the Tools tab.', short: 'Spoolman needs [spoolman] in moonraker.conf.', ap: 'tc' },
      { x: 1, m: '_INDX_TOOLS', v: 'spool_macro', t: 'word', label: 'Spool tracker macro', help: 'The macro your spool tracker provides for INDX. Used only with the hook macro choice.', ap: 'tc', dep: { m: '_INDX_TOOLS', v: 'spool_sync', is: 'macro' } },
      { x: 1, m: '_INDX_TOOLS', v: 'abrasive_limit', t: 'int', min: 100, max: 10000, step: 100, unit: 'g', label: 'Abrasive filament before a nozzle check', help: 'The tool tile warns when a tool has fed this much abrasive filament since its last inspection.', ap: 'now' },
      { x: 1, m: 'INDX_UNLOAD', v: 'purge', t: 'num', min: 0, max: 50, step: 1, unit: 'mm', label: 'Extra push before tip forming', help: 'On top of the tip purge of the material in the filament presets. Normally 0: the unload pushes only what the latch guard needs, and forms the tip from the melt already in the nozzle.', short: 'On top of the tip purge of the material in the filament presets. Normally 0.', ap: 'unload' },
      { x: 1, m: 'INDX_UNLOAD', v: 'unload_length', t: 'num', min: 10, max: 300, step: 5, unit: 'mm', label: 'Pull back after the tip is formed', help: 'Far enough to take the filament out of the gears.', ap: 'unload' },
      { x: 1, m: 'INDX_UNLOAD', v: 'unload_speed', t: 'num', min: 2, max: 40, step: 1, unit: 'mm/s', label: 'Speed of that pull', help: 'The formed tip is solid by then; a moderate speed keeps it from catching in the heat break.', ap: 'unload' }
    ] },
    { group: 'Safety watches', note: 'A nozzle or bed heater that has reached its target and then falls or climbs away from it pauses the print through INDX\'s safe pause, before Klipper\'s own heater check (verify_heater) would shut Klipper down and need a firmware restart. One line in the console, a notification and the support log. Heating up, cooling down to a new target, tool changes and park cooling are left alone. The heater stays as the pause leaves it.', noteShort: 'A nozzle or bed heater that has reached its target and then falls or climbs away from it pauses the print through INDX\'s safe pause. The heater stays as the pause leaves it.', credit: 'Suggested by steviemcwonder (Discord).', links: { lead: 'Also on the Printing tab:', list: [{ text: 'Print Preflight', at: 'pf-h' }, { text: 'Clog Watch', at: 'set-clog-h' }] }, items: [
      { m: '_INDX_HEAT_WATCH', v: 'enabled', t: 'bool', label: 'Pause on a heater fault before Klipper shuts down', help: 'Off: only Klipper\'s heater check watches the heaters, and stops Klipper. Either way Klipper\'s own checks stay on.', ap: 'now' },
      { m: '_INDX_HEAT_WATCH', v: 'include_bed', t: 'bool', label: 'Watch the bed too', ap: 'now', dep: { m: '_INDX_HEAT_WATCH', v: 'enabled' } },
      { x: 1, m: '_INDX_HEAT_WATCH', v: 'max_deviation', t: 'num', min: 3, max: 100, step: 1, unit: 'C', label: 'Deviation that pauses', help: 'How far from its target a settled heater may read (with Kalico\'s MPC also from the model\'s temperature; a reading below the INDX heater\'s model has its own limit). A working heater stays within a few degrees; 30 C is a fault: a loose thermistor, a tool not coupling, a heater fault. When a fall would trip Klipper\'s check sooner, INDX pauses sooner.', short: 'How far from its target a settled heater may read.', ap: 'now', dep: { m: '_INDX_HEAT_WATCH', v: 'enabled' } },
      { x: 1, m: '_INDX_HEAT_WATCH', v: 'hold_s', t: 'num', min: 1, max: 30, step: 1, unit: 's', label: 'Time over the deviation', help: 'Seconds in a row. 3 lets one odd reading pass.', ap: 'now', dep: { m: '_INDX_HEAT_WATCH', v: 'enabled' } }
    ] },
    { group: 'Homing and Z', items: [
      { m: '_INDX_LEVEL', v: 'enabled', t: 'bool', label: 'Level the gantry before INDX works over the bed', help: 'G28 only homes. Outside a print, when the gantry is not levelled since the Z motors were last off, INDX runs QUAD_GANTRY_LEVEL or Z_TILT_ADJUST first, homes Z again and picks up the tool that was on the head, before its own work away from the Z homing spot: the hot clean, the loaded Z offsets, the part fan term, the scanner twist and mesh, CAL_Z away from the homing spot, the camera and a PRIME_LINE by hand. Off: INDX never levels by itself, and on a gantry that racked while the motors were off that work reads the bed up to 1 mm off.', short: 'G28 only homes. Off: INDX never levels by itself, and on a gantry that racked while the motors were off that work reads the bed up to 1 mm off.', ap: 'noprint' },
      { m: '_INDX_REF_CLEAN', v: 'enabled', t: 'bool', label: 'Clean the reference tool on the bed when INDX homes Z', help: 'With filament in the reference tool, the print start (on its last Z home before the mesh), INDX_REF_CLEAN and the INDX routines that need a clean Z home prime and clean it in its purge lane slot (PRIME_CLEAN) before the load cell homes Z, and loads of the reference tool purge there instead of at a purge station. A G28 you type only homes, and says when the tool was not clean. Off: every Z home probes with it as it is, and its loads purge at a station.', short: 'Off: every Z home probes with it as it is, and its loads purge at a station.', ap: 'homing' },
      { m: '_INDX_HOME_OWNER', v: 'allow_print', t: 'bool', label: 'Let a print start with a homing that is not INDX\'s', help: 'Only matters when your printer.cfg replaces INDX\'s [homing_override] (INDX says so at every start). Off (the default): a print start asks first, before anything heats, and you choose Proceed anyway or cancel. On: every print starts with that homing, and its G28 runs none of INDX\'s checks (the seat check, fetching the reference tool, the frozen tool handling). The fix is to use INDX\'s homing, not this setting. The dialog\'s Remember my choice turns it on.', short: 'Off (the default): a print start asks first. The fix is to use INDX\'s homing, not this setting.', ap: 'print' },
      { x: 1, m: '_INDX_TOOL_EXP', v: 'max_err_mm', t: 'num', min: 0.005, max: 0.05, step: 0.005, unit: 'mm', label: 'Largest error of a tool expansion profile', help: 'A tool expansion profile (INDX_CAL_TOOL_EXPANSION) corrects warm and hot taps (G28 with a warm clean tool, the print start prime and Z check, hot cleaning) only when what it gives between two temperatures is known to this much at 5.2 sigma and its closing cold taps land this close to it. Otherwise those taps run as without a profile.', short: '', ap: 'print' },
      { x: 1, m: '_INDX_TOOL_EXP', v: 'max_temp', t: 'num', min: 100, max: 285, step: 5, unit: 'C', label: 'Top temperature of the tool expansion calibration', help: 'INDX_CAL_TOOL_EXPANSION taps every empty tool up to this temperature, never above the heater max_temp less 15 C. A profile is used only inside the range it was measured over.', short: 'INDX_CAL_TOOL_EXPANSION taps every empty tool up to this temperature, never above the heater max_temp less 15 C.' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'probe_z_clearance', t: 'num', min: 2, max: 30, step: 0.5, unit: 'mm', label: 'Z clearance before homing and probing', ap: 'homing' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'home_travel_feedrate', t: 'int', min: 600, max: 30000, step: 100, unit: 'mm/min', label: 'Travel speed while homing', ap: 'homing' },
      { x: 1, m: '_INDX_HOME_AXIS', v: 'order', t: 'choice', opts: ['yx', 'xy'], names: { yx: 'Y first, then X (the default)', xy: 'X first, then Y' }, label: 'Homing order of X and Y', help: 'X first is only for a machine whose Y cannot home until X is at a known place (a cable or a part in the way), and it asks you: before the first home INDX cannot know where the head is, so G28 asks you to confirm the head is clear of the docks, and confirming with the head in the dock row sweeps it across the tools.', short: 'X first is only for a machine whose Y cannot home until X is at a known place, so G28 asks you to confirm the head is clear of the docks.', ap: 'homing' },
      { x: 1, m: '_INDX_HOME_AXIS', v: 'premove', t: 'bool', label: 'Move 30 mm off the stops before homing X and Y again', help: 'With X and Y known and the head out of the docks, G28 first moves the head at least 30 mm from the X and Y max stops; off, on a sensorless printer a home that starts at its stop can stall short of it and home in the wrong place.', short: 'Off: on a sensorless printer a home that starts at its stop can stall short of it.', ap: 'homing' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'home_z_feedrate', t: 'int', min: 60, max: 3000, step: 30, unit: 'mm/min', label: 'Z speed while homing', ap: 'homing' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'probe_x', t: 'num', min: -1, max: 1000, step: 0.5, unit: 'mm', label: 'Z homing spot X', help: '−1: the middle of the bed.', ap: 'homing' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'probe_y', t: 'num', min: -1, max: 1000, step: 0.5, unit: 'mm', label: 'Z homing spot Y', help: '−1: the middle of the bed.', ap: 'homing' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'probe_fuzz', t: 'num', min: 0, max: 10, step: 0.5, unit: 'mm', label: 'Z homing spot spread', help: 'Each tap lands a little to the side of the last, so the bed is not dented in one spot.', ap: 'homing' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'home_check_seat', t: 'bool', label: 'Check the tool is seated before Z homing', ap: 'homing' },
      { x: 1, m: 'INDX_CAL_HOMING', v: 'samples', t: 'int', min: 3, max: 30, step: 1, unit: 'touches', label: 'Endstop accuracy check: touches per axis' }
    ] },
    { group: 'Load cell', note: 'The seat check rates each pickup with these.', credit: 'The load cell probe comes from Klipper and Kalico (Settings, Credits).', subs: [{ at: 'TOOL_POSITIONS.seat_ref_min_g', text: 'Shown in the interface, not limits', note: 'Display only. These four set the load cell rating the interface and INDX_STATUS show. The checks use Least force that counts as a tool on the head and Least force that counts as a seated pickup.' }], items: [
      { x: 1, m: 'TOOL_POSITIONS', v: 'seat_floor_g', t: 'num', min: 250, max: 2000, step: 10, unit: 'g', label: 'Least force that counts as a seated pickup', help: 'A pickup stops when the larger of the seat after the lock and the hold after the peel reads under this, against an empty-head reading taken just before the pickup. 450 g: good pickups on the beta printers read 717 g and more, an empty head under about 150 g. A tool that stops under it needs its seat looked at (its pin, its latch spring, its dock).', short: 'A pickup stops when the larger of the seat after the lock and the hold after the peel reads under this, against an empty-head reading taken just before the pickup.', ap: 'tc' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'home_min_force_g', t: 'num', min: 100, max: 6000, step: 10, unit: 'g', label: 'Least force that counts as a tool on the head', ap: 'tc', dep: { m: 'TOOL_POSITIONS', v: 'home_check_seat' } },
      { x: 1, m: 'TOOL_POSITIONS', v: 'lc_stick_g', t: 'num', min: 0, max: 500, step: 5, unit: 'g', label: 'Load cell stick allowance', help: 'How far the load cell can stay shifted for many tool changes after a load. Added to the wear trends, the check that compares with a learned history. 140 g is the median 99th percentile shift measured at parks across printers. The seat check and the park check floor keep their own fixed 80 g. The support log records the real shift as stick_g.', short: 'How far the load cell can stay shifted for many tool changes after a load.', ap: 'tc' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'seat_ref_min_g', t: 'num', min: 100, max: 6000, step: 10, unit: 'g', label: 'Usual seated force, from', ap: 'now' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'seat_ref_max_g', t: 'num', min: 100, max: 6000, step: 10, unit: 'g', label: 'Usual seated force, to', ap: 'now' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'seat_max_g', t: 'num', min: 100, max: 8000, step: 10, unit: 'g', label: 'Most force that still counts as seated', ap: 'now' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'empty_ref_max_g', t: 'num', min: 10, max: 2000, step: 10, unit: 'g', label: 'Most force that still reads as an empty head', ap: 'now' }
    ] },
    { group: 'Console and extras', note: 'What a tool change writes to the console. Warnings, holds and stops always show; the support log keeps the details either way. Easter eggs are friendly lines in the console at the start and end of a print, never in an error or a warning, and need the full install. Settings, About has the Feedback card.', noteShort: 'What a tool change writes to the console. Warnings, holds and stops always show; the support log keeps the details either way.', items: [
      { m: '_INDX_CONSOLE', v: 'detail', t: 'bool', label: 'Detailed console', help: 'On: a line per purge station visit with its times and readings, and the move out from behind the clearance line. Off (the default): only what needs you.', short: 'Off (the default): only what needs you.', ap: 'now' },
      { m: '_INDX_FEEDBACK', v: 'enabled', t: 'bool', label: 'Ask how it went after prints and stops', help: 'Off: no questions by themselves. Feedback in Settings, About and INDX_FEEDBACK in the console still work.', short: 'Off: no questions by themselves.', ap: 'now' },
      { m: '_INDX_FUN', v: 'enabled', t: 'bool', label: 'Easter eggs', help: 'Off: none of these lines. The dated tunes of the prime line have their own setting (Console and extras).', short: 'Off: none of these lines.', ap: 'now' },
      { m: '_PRIME_SETTINGS', v: 'prime_tune', t: 'bool', label: 'Play a tune on the prime line', help: 'The prime line of each tool (the 12 mm flow check line) plays the first line of Du gamla, du fria on the XY motors: the same line, the same filament, about the same time. Off: the plain line. The taps, the blob, the coast and the wipe never change.', short: 'The prime line of each tool plays the first line of Du gamla, du fria on the XY motors.', ap: 'tc', dep: { m: 'TOOL_POSITIONS', v: 'prime_enabled' } },
      { m: '_PRIME_SETTINGS', v: 'dated_tunes', t: 'bool', label: 'Dated tunes', help: 'On some days the prime line plays the tune of the day instead: 6 June Du gamla, du fria (the whole first verse when the line is long enough), the week of Midsummer Eve Små grodorna, 13 December Sankta Lucia, the rest of December Nu är det jul igen. Traditional melodies. Off: always the usual phrase. Needs the full install.', short: 'On some days the prime line plays the tune of the day instead. Needs the full install.', ap: 'tc', dep: { m: '_PRIME_SETTINGS', v: 'prime_tune' } },
      { x: 1, m: '_PRIME_SETTINGS', v: 'tune_octave', t: 'choice', opts: ['auto', '-2', '-1', '0', '1', '2'], names: { auto: 'Auto (suits the line speed)', '-2': 'Two octaves down', '-1': 'One octave down', '0': 'As written', '1': 'One octave up', '2': 'Two octaves up' }, label: 'Tune octave', help: 'Each octave up doubles the note speeds on the line; the tempo follows, so the tune always fills the line. An octave whose fastest note would extrude more than 10 mm3/s is not played (the plain line runs instead).', short: 'Each octave up doubles the note speeds on the line; the tempo follows, so the tune always fills the line.', ap: 'tc', dep: { m: '_PRIME_SETTINGS', v: 'prime_tune' } }
    ] },
    { group: 'Hardware connections', note: 'The Z homing and load cell tare commands are shown here, not edited: change them in indx.cfg. The other camera settings are on the Camera tab.', items: [
      { x: 1, m: 'TOOL_POSITIONS', v: 'cam_power_device', t: 'word', label: 'Camera power device', help: 'The Moonraker [power] device that switches the nozzle camera. Empty: the camera is not switched.', ap: 'now' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'home_z_cmd', t: 'ro', label: 'Z homing command', help: 'A command: change it in indx.cfg, not here.' },
      { x: 1, m: 'TOOL_POSITIONS', v: 'lc_tare_cmd', t: 'ro', label: 'Load cell tare command', help: 'Empty: the INDX default. A command: change it in indx.cfg, not here.' }
    ] }
  ];
  // Every setting is read back from its macro's variables (current, below),
  // and a row can depend on another one (when): the interface has to watch each of
  // them, or the control stays empty whatever is saved. [EL-UI-031]
  SETTINGS.forEach(function (g) {
    g.items.forEach(function (it) {
      INDX.watch(it.m, it.v);
      if (it.when) INDX.watch(it.m, it.when.v);
    });
  });
  // the Park cooling station choice: auto, spot and every registered
  // [indx_station] (from the config, INDX.cfg.stations)
  function stationOpts() { return ['auto', 'spot'].concat((INDX.cfg && INDX.cfg.stations) || []); }
  function optsOf(it) { return typeof it.opts === 'function' ? it.opts() : it.opts; }
  // a choice whose options come from the config: (re)fill when they change,
  // keeping a saved value that is no longer offered
  function fillOpts(ctl, it, val) {
    var o = optsOf(it).map(String);
    if (val != null && val !== '' && o.indexOf(String(val)) < 0) o.push(String(val));
    var sig = o.join('|');
    if (ctl.dataset.opts === sig) return;
    ctl.dataset.opts = sig;
    ctl.textContent = '';
    o.forEach(function (v) { var op = document.createElement('option'); op.value = v; op.textContent = (it.names && it.names[v]) || v.replace(/_/g, ' '); ctl.appendChild(op); });
  }
  // A hint with a short text (short, or noteShort for a group): the short text
  // and a More information button that opens the full one (js/moreinfo.js).
  // Without a short text, or when it says all there is, the full text shows as
  // it is. A row is built once, so the button's id is stable; it hides with
  // its row.
  function withMore(p, short, full, subject, id) {
    if (INDX.moreHint) INDX.moreHint(p, short, full, subject, id); else p.textContent = full;
  }
  // the Expert tag: a word, so the level never rests on color alone
  function expertTag() { var s = document.createElement('span'); s.className = 'lvl-tag'; s.textContent = 'Expert'; return s; }

  function cfgDefault(m, v) {
    var s = (INDX.cfg && INDX.cfg.macros) || {};
    var sec = s['gcode_macro ' + m] || s['gcode_macro ' + m.toLowerCase()] || {};
    var raw = sec['variable_' + v];
    return raw == null ? null : String(raw).trim();
  }
  function current(it) { return INDX.macro(it.m)[it.v]; }
  function overridden(it) {
    var d = INDX.sv().indx_settings;
    return !!(d && typeof d === 'object' && (it.m + '.' + it.v) in d);
  }
  function show(it, val) {
    if (val == null) return '–';
    if (it.t === 'bool') return val === true || val === 'True' || val === 1 ? 'on' : 'off';
    if (it.t === 'tools') return Array.isArray(val) ? (val.length ? val.map(function (x) { return 'T' + x; }).join(', ') : 'none') : String(val);
    if (it.names) return it.names[String(val)] || String(val);
    return String(val).replace(/^"|"$/g, '') + (it.unit ? ' ' + it.unit : '');
  }

  var built = false, rows = [], groups = [];
  // ---- the overview of the Machine Settings card [EL-UI-036] ----
  // Groups fold (state kept in this browser only), an index jumps to a group,
  // a filter and "Show only changed" hide rows by class: rows are built once
  // and only synced, so typing and focus stay where they are. The pure parts
  // are in js/setlogic.js.
  var L = window.INDXSetLogic;
  var FOLD_KEY = 'indx.setgroups';
  var foldSaved = {};
  try { foldSaved = L.parseSaved(localStorage.getItem(FOLD_KEY)); } catch (e) { foldSaved = {}; }
  function foldStore() { try { localStorage.setItem(FOLD_KEY, JSON.stringify(foldSaved)); } catch (e) { /* private window */ } }
  var filt = { q: '', changed: false };
  var fStatus = null;
  function level() { var p = $('panel-settings'); return p && p.getAttribute('data-level') === 'expert' ? 'expert' : 'basic'; }
  function narrow() { try { return !!(window.matchMedia && window.matchMedia('(max-width: 600px)').matches); } catch (e) { return false; } }
  function smooth() { try { return window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'; } catch (e) { return 'auto'; } }
  function itemOf(m, v) {
    for (var i = 0; i < SETTINGS.length; i++) for (var j = 0; j < SETTINGS[i].items.length; j++) { var it = SETTINGS[i].items[j]; if (it.m === m && it.v === v) return it; }
    return null;
  }
  // open or folded as shown: a filter opens the groups it has hits in, without touching what is remembered
  function effOpen(grp) { return grp.fopen != null ? grp.fopen : grp.open; }
  function paint(grp) {
    var o = effOpen(grp);
    grp.body.hidden = !o;
    grp.btn.setAttribute('aria-expanded', o ? 'true' : 'false');
    grp.fs.classList.toggle('folded', !o);
  }
  function openGroup(grp) {
    if (effOpen(grp)) return;
    if (grp.fopen != null) { grp.fclosed = false; grp.fopen = true; } else grp.open = true;
    paint(grp);
  }
  // the group a control is in: for INDX.reveal (settab.js) and the save bar
  INDX.openSetGroup = function (el) {
    var fs = el && el.closest && el.closest('.set-group');
    groups.forEach(function (grp) { if (grp.fs === fs) openGroup(grp); });
  };
  function goGroup(grp) {
    openGroup(grp);
    grp.fs.scrollIntoView({ block: 'start', behavior: smooth() });
    try { grp.fs.focus({ preventScroll: true }); } catch (e) { grp.fs.focus(); }
  }
  // a link to a card on another settings section (the Printing tab)
  function gotoCard(at) {
    var h = $(at);
    if (!h) return;
    if (INDX.reveal) INDX.reveal(h);
    var card = h.closest('.card'), fb = h.querySelector('button.fold');
    if (fb && fb.getAttribute('aria-expanded') === 'false') fb.click();
    if (card && card.hidden) return;   // this printer does not offer that card
    h.scrollIntoView({ block: 'start', behavior: smooth() });
    var f = fb || h;
    if (!fb) h.tabIndex = -1;
    try { f.focus({ preventScroll: true }); } catch (e) { f.focus(); }
  }
  function setText(el, t) { if (el.textContent !== t) el.textContent = t; }
  // N changed (saved over indx.cfg) and N not saved, per group: text, never colour alone
  function updateCounts() {
    if (!groups.length) return;
    groups.forEach(function (grp) {
      var c = L.counts(rows.filter(function (r) { return r.gi === grp.gi; }));
      setText(grp.chg, c.changed ? c.changed + ' changed' : '');
      grp.chg.hidden = !c.changed;
      setText(grp.uns, c.unsaved ? c.unsaved + ' not saved' : '');
      grp.uns.hidden = !c.unsaved;
      var w = L.countWords(c);
      setText(grp.ncount, w.length ? ' (' + w.join(', ') + ')' : '');
    });
  }
  // the filter and "Show only changed": classes only, a row with an unsaved edit always stays
  function applyFilter() {
    if (!built) return;
    var res = L.evaluate(rows.map(function (r) { return { gi: r.gi, x: !!r.it.x, text: r.text, ov: r.ov, dirty: r.dirty, wh: r.r.hidden }; }), filt, level());
    rows.forEach(function (r, i) { var h = !res.show[i]; if (r.r.classList.contains('set-hide') !== h) r.r.classList.toggle('set-hide', h); });
    groups.forEach(function (grp) {
      var ok = !res.active || !!res.groupShown[grp.gi];
      grp.fs.classList.toggle('set-nomatch', !ok);
      grp.li.classList.toggle('set-nomatch', !ok);
      var was = grp.fopen;
      if (res.active && ok) grp.fopen = grp.fclosed ? false : true; else { grp.fopen = null; grp.fclosed = false; }
      if (was !== grp.fopen) paint(grp);
    });
    if (fStatus) setText(fStatus, L.statusText(res, filt, level()));
  }
  function buildTools(box) {
    var tools = document.createElement('div'); tools.className = 'set-tools';
    var nav = document.createElement('nav'); nav.className = 'set-index'; nav.setAttribute('aria-label', 'Settings groups');
    var lead = document.createElement('span'); lead.className = 'set-index-h'; lead.textContent = 'Jump to';
    var ul = document.createElement('ul'); ul.className = 'set-index-list';
    nav.appendChild(lead); nav.appendChild(ul);
    var fl = document.createElement('div'); fl.className = 'set-filter';
    var ql = document.createElement('label'); ql.htmlFor = 'set-q'; ql.textContent = 'Find a setting';
    var q = document.createElement('input'); q.type = 'search'; q.id = 'set-q'; q.autocomplete = 'off'; q.spellcheck = false;
    q.addEventListener('input', function () { filt.q = q.value; groups.forEach(function (g) { g.fclosed = false; }); applyFilter(); });
    q.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && q.value) { e.preventDefault(); e.stopPropagation(); q.value = ''; filt.q = ''; applyFilter(); }
    });
    var cl = document.createElement('label'); cl.className = 'set-chg';
    var cb = document.createElement('input'); cb.type = 'checkbox'; cb.id = 'set-chg';
    cb.addEventListener('change', function () { filt.changed = cb.checked; groups.forEach(function (g) { g.fclosed = false; }); applyFilter(); });
    cl.appendChild(cb); cl.append(' Show only changed');
    fStatus = document.createElement('p'); fStatus.className = 'hint set-fstatus'; fStatus.id = 'set-fstatus'; fStatus.setAttribute('role', 'status');
    var qw = document.createElement('div'); qw.className = 'set-qbox'; qw.appendChild(ql); qw.appendChild(q);
    fl.appendChild(qw); fl.appendChild(cl);
    tools.appendChild(nav); tools.appendChild(fl); tools.appendChild(fStatus);
    box.appendChild(tools);
    return ul;
  }
  function build() {
    var box = $('set-printer');
    if (!box || built || !INDX.macro('TOOL_POSITIONS').tool_count) return;
    built = true;
    box.textContent = '';
    var indexList = buildTools(box);
    var phone = narrow();
    SETTINGS.forEach(function (g, gi) {
      var gid = 'set-g-' + L.slug(g.group);
      var fs = document.createElement('fieldset');
      var allX = g.items.every(function (it) { return it.x; });
      fs.className = 'set-group' + (allX ? ' lvl-expert' : '');
      fs.id = gid; fs.tabIndex = -1;
      // the group's name is its accessible name; the counts are not part of it
      fs.setAttribute('aria-labelledby', gid + '-name');
      var lg = document.createElement('legend'); lg.className = 'set-gleg';
      var h3 = document.createElement('h3'); h3.className = 'set-gh';
      var btn = document.createElement('button'); btn.type = 'button'; btn.className = 'fold set-gbtn';
      btn.setAttribute('aria-controls', gid + '-body');
      var nameSp = document.createElement('span'); nameSp.id = gid + '-name'; nameSp.textContent = g.group;
      btn.appendChild(nameSp);
      if (allX) btn.append(' ', expertTag());
      var chg = document.createElement('span'); chg.className = 'set-badge'; chg.hidden = true;
      var uns = document.createElement('span'); uns.className = 'set-badge set-badge-uns'; uns.hidden = true;
      var mk = document.createElement('span'); mk.className = 'fold-mark'; mk.setAttribute('aria-hidden', 'true');
      btn.appendChild(chg); btn.appendChild(uns); btn.appendChild(mk);
      h3.appendChild(btn); lg.appendChild(h3); fs.appendChild(lg);
      var body = document.createElement('div'); body.className = 'set-gbody'; body.id = gid + '-body';
      fs.appendChild(body);
      // the index: a real link per group; Basic offers only groups with a Basic row
      var li = document.createElement('li'); if (allX) li.className = 'lvl-expert';
      var a = document.createElement('a'); a.href = '#' + gid; a.textContent = g.group;
      var ncount = document.createElement('span'); ncount.className = 'set-ncount';
      a.appendChild(ncount); li.appendChild(a); indexList.appendChild(li);
      var grp = { g: g, gi: gi, fs: fs, btn: btn, body: body, chg: chg, uns: uns, li: li, ncount: ncount, open: L.startOpen(gi, g.group, foldSaved, phone), fopen: null, fclosed: false };
      groups.push(grp);
      a.addEventListener('click', function (e) { e.preventDefault(); goGroup(grp); });
      btn.addEventListener('click', function () {
        var o = effOpen(grp);
        if (grp.fopen != null) { grp.fclosed = o; grp.fopen = !o; }
        else { grp.open = !o; foldSaved[L.slug(g.group)] = grp.open ? 1 : 0; foldStore(); }
        paint(grp);
      });
      paint(grp);
      if (g.note) {
        var n = document.createElement('p'); n.className = 'hint';
        withMore(n, g.noteShort, g.note, g.group, 'more-set-' + g.group.replace(/[^a-z0-9]/gi, ''));
        body.appendChild(n);
      }
      // links to cards on other sections (Print Preflight and Clog Watch on the Printing tab)
      if (g.links) {
        var lp = document.createElement('p'); lp.className = 'hint set-xlinks';
        lp.append(g.links.lead + ' ');
        g.links.list.forEach(function (l, i, all) {
          var k = document.createElement('a'); k.href = '#' + l.at; k.textContent = l.text;
          k.addEventListener('click', function (e) { e.preventDefault(); gotoCard(l.at); });
          lp.appendChild(k);
          lp.append(i < all.length - 2 ? ', ' : i === all.length - 2 ? ' and ' : '.');
        });
        body.appendChild(lp);
      }
      // one line for the group when every row of it takes effect the same way
      var aps = g.items.filter(function (it) { return it.t !== 'ro'; }).map(function (it) { return it.ap || ''; });
      var groupAp = aps.length > 1 && aps[0] && aps.every(function (a2) { return a2 === aps[0]; }) ? aps[0] : '';
      if (groupAp) { var gn = document.createElement('p'); gn.className = 'set-meta set-ap'; gn.textContent = apText(groupAp, true); body.appendChild(gn); }
      // a feature that comes from another project: a small credit line after the group
      var credit = null;
      if (g.credit) { credit = document.createElement('p'); credit.className = 'credit'; credit.textContent = g.credit; }
      // a sub-block: a small heading before the row it names, and the rows after it stay in its box
      var subAt = {};
      (g.subs || []).forEach(function (s) { subAt[s.at] = s; });
      var cont = body;
      g.items.forEach(function (it) {
        var id = 'set-' + it.m.replace(/[^a-z0-9]/gi, '') + '-' + it.v;
        var sub = subAt[keyOf(it)];
        if (sub) {
          cont = document.createElement('div'); cont.className = 'set-subblock';
          var sh = document.createElement('h4'); sh.className = 'set-sub-h'; sh.textContent = sub.text; cont.appendChild(sh);
          if (sub.note) { var sn = document.createElement('p'); sn.className = 'hint'; sn.textContent = sub.note; cont.appendChild(sn); }
          body.appendChild(cont);
        }
        var r = document.createElement('div'); r.className = 'set-row' + (it.x && !allX ? ' lvl-expert' : '');
        var lab = document.createElement('label'); lab.htmlFor = id; lab.textContent = it.label;
        if (it.x && !allX) lab.append(' ', expertTag());
        var ctl;
        if (it.t === 'ro') {
          ctl = document.createElement('output');
          ctl.className = 'mono';
        } else if (it.t === 'bool') {
          ctl = document.createElement('select');
          [['1', 'On'], ['0', 'Off']].forEach(function (o) { var op = document.createElement('option'); op.value = o[0]; op.textContent = o[1]; ctl.appendChild(op); });
        } else if (it.t === 'choice') {
          ctl = document.createElement('select');
          fillOpts(ctl, it, null);
        } else {
          ctl = document.createElement('input');
          if (it.t === 'num' || it.t === 'int') { ctl.type = 'number'; ctl.min = it.min; ctl.max = it.max; ctl.step = it.step || 'any'; ctl.inputMode = 'decimal'; }
          else { ctl.type = 'text'; ctl.spellcheck = false; ctl.autocomplete = 'off'; if (it.t === 'tools') ctl.placeholder = 'e.g. 3 or 2,3'; }
        }
        ctl.id = id;
        var unit = document.createElement('span'); unit.className = 'unit'; unit.textContent = it.unit && it.t !== 'bool' ? it.unit : '';
        var reset = document.createElement('button'); reset.type = 'button'; reset.textContent = 'Reset to indx.cfg';
        // one line under the control: where the value comes from, then when a
        // change applies (the group says that once when all rows are the same)
        var metaP = document.createElement('p'); metaP.className = 'set-meta set-line';
        var meta = document.createElement('span'); meta.className = 'set-src';
        metaP.appendChild(meta);
        if (it.ap && !groupAp && it.t !== 'ro') { var ap = document.createElement('span'); ap.className = 'set-when'; ap.textContent = apText(it.ap); metaP.appendChild(document.createTextNode(' ')); metaP.appendChild(ap); }
        // the first sentence stays, the rest opens from a More information button [EL-UI-035]
        var help = document.createElement('p'); help.className = 'hint';
        withMore(help, it.short, it.help || '', it.label, 'more-' + id);
        var ctlRow = document.createElement('div'); ctlRow.className = 'row nowrap set-ctl';
        ctlRow.appendChild(ctl); ctlRow.appendChild(unit); if (it.t !== 'ro') ctlRow.appendChild(reset);
        r.appendChild(lab); if (it.help) r.appendChild(help); r.appendChild(ctlRow); r.appendChild(metaP);
        // a row that matters only while another one is on: dimmed, with the reason as text, still editable
        var depP = null;
        if (it.dep) {
          depP = document.createElement('p'); depP.className = 'set-meta set-dep'; depP.id = 'dep-' + id; depP.hidden = true;
          depP.textContent = L.depReason(it.dep, itemOf(it.dep.m, it.dep.v));
          r.appendChild(depP);
        }
        // locked while a print runs: the control and its reset ask for the lock
        // (app.js greys them out), and the reason shows under the row
        var lockWhy = document.createElement('p'); lockWhy.className = 'set-meta set-lock'; lockWhy.hidden = true; lockWhy.textContent = window.IndxPrintLock.REASON;
        r.appendChild(lockWhy);
        ctl.setAttribute('data-plock', 'key:' + keyOf(it)); reset.setAttribute('data-plock', 'key:' + keyOf(it));
        cont.appendChild(r);
        var row = { it: it, ctl: ctl, reset: reset, meta: meta, lockWhy: lockWhy, depP: depP, dirty: false, ov: false, r: r, gi: gi, text: L.haystack(it) };
        rows.push(row);
        function mark() { row.dirty = true; r.classList.add('changed'); syncSave(); syncWhen(); syncDeps(); applyFilter(); }
        ctl.addEventListener('input', mark);
        ctl.addEventListener('change', mark);
        INDX.confirmClick(reset, function () {
          INDX.run('INDX_SETTING MACRO=' + it.m + ' VAR=' + it.v + ' RESET=1').then(function () { row.dirty = false; r.classList.remove('changed'); syncSave(); sync(); });
        });
      });
      if (credit) body.appendChild(credit);
      box.appendChild(fs);
    });
    var bar = document.createElement('div'); bar.className = 'row save-bar';
    saveBtn = document.createElement('button'); saveBtn.type = 'button'; saveBtn.className = 'primary'; saveBtn.textContent = 'Save';
    // Show opens the groups that hold an unsaved edit, so none stays folded over it
    INDX.unsaved.register('Printer settings', saveBtn, null, function () {
      groups.forEach(function (grp) { if (rows.some(function (r) { return r.gi === grp.gi && r.dirty; })) openGroup(grp); });
    });
    saveMsg = document.createElement('span'); saveMsg.className = 'hint';
    saveBtn.addEventListener('click', saveAll);
    var resetAll = document.createElement('button'); resetAll.type = 'button'; resetAll.textContent = 'Reset all to indx.cfg';
    resetAll.dataset.confirmTitle = 'Reset every printer setting?';
    resetAll.dataset.confirmText = 'Every setting changed in this interface goes back to what indx.cfg says. Your changes are not kept anywhere, so note any you want to set again. Measured offsets and calibration are not touched.';
    resetAll.dataset.confirmOk = 'Reset all';
    // it would reset the locked settings too
    resetAll.setAttribute('data-plock', 'always');
    INDX.confirmClick(resetAll, function () {
      INDX.run('INDX_SETTING RESET_ALL=1').then(function () { rows.forEach(function (r) { r.dirty = false; r.r.classList.remove('changed'); }); syncSave(); presetSig = ''; sync(); });
    });
    bar.appendChild(saveBtn); bar.appendChild(resetAll); bar.appendChild(saveMsg);
    box.appendChild(bar);
    // the Basic or Expert switch changes what the counts and the index offer
    try {
      var pn = $('panel-settings');
      if (pn && window.MutationObserver) new MutationObserver(function () { applyFilter(); }).observe(pn, { attributes: true, attributeFilter: ['data-level'] });
    } catch (e) { /* the status line then follows the next status update */ }
    syncSave();
  }
  // dep: { m, v [, is | not] }: a row that matters only while another row is on
  // (or is, or is not, a value). It stays shown and editable: dimmed, with the
  // reason as text. A class, not hidden (syncWhen) and not disabled (the print lock).
  function syncDeps() {
    rows.forEach(function (r) {
      var d = r.it.dep;
      if (!d) return;
      var src = rows.filter(function (o) { return o.it.m === d.m && o.it.v === d.v; })[0];
      var val = src ? String(src.ctl.value) : String(INDX.macro(d.m)[d.v]).replace(/^"|"$/g, '');
      var dim = !L.depMet(d, val);
      if (r.r.classList.contains('set-dim') !== dim) r.r.classList.toggle('set-dim', dim);
      r.depP.hidden = !dim;
      if (dim) r.ctl.setAttribute('aria-describedby', r.depP.id); else if (r.ctl.getAttribute('aria-describedby') === r.depP.id) r.ctl.removeAttribute('aria-describedby');
    });
  }
  // when: { v, is }: the row shows only while the setting v of the same
  // macro is is (the value in its control, so an unsaved choice counts)
  function syncWhen() {
    rows.forEach(function (r) {
      var w = r.it.when;
      if (!w) return;
      var src = rows.filter(function (o) { return o.it.m === r.it.m && o.it.v === w.v; })[0];
      var val = src ? String(src.ctl.value) : String(INDX.macro(r.it.m)[w.v]).replace(/^"|"$/g, '');
      r.r.hidden = val !== String(w.is);
    });
  }
  var saveBtn = null, saveMsg = null;
  function keyOf(it) { return it.m + '.' + it.v; }
  function syncSave() {
    if (!saveBtn) return;
    updateCounts();
    var dirty = rows.filter(function (r) { return r.dirty; }), k = dirty.length;
    var held = window.IndxPrintLock.partition(INDX.lock(), dirty, function (r) { return keyOf(r.it); }).held.length;
    saveBtn.disabled = !k;
    var t = k ? k + ' change' + (k === 1 ? '' : 's') + ' not saved yet.' + (held ? ' ' + window.IndxPrintLock.heldNote(held) : '') : '';
    if (saveMsg.textContent !== t) saveMsg.textContent = t;
  }
  // A locked change is not sent (the macro would refuse it, and a script
  // stops at its first refusal: the rows after it would be lost). The other
  // changes go; the locked ones stay marked as not saved, and the line says so.
  function saveAll() {
    var all = rows.filter(function (r) { return r.dirty; });
    if (!all.length) return;
    var part = window.IndxPrintLock.partition(INDX.lock(), all, function (r) { return keyOf(r.it); });
    var ch = part.send;
    if (!ch.length) { syncSave(); return; }
    var cmds = ch.map(function (r) {
      var val = r.ctl.value.trim();
      if (r.it.t === 'tools') val = val.replace(/\s+/g, '');
      return 'INDX_SETTING MACRO=' + r.it.m + ' VAR=' + r.it.v + ' VALUE=' + (val === '' ? '""' : val);
    });
    INDX.run(cmds.join('\n')).then(function () {
      ch.forEach(function (r) { r.dirty = false; r.r.classList.remove('changed'); });
      syncSave(); sync();
    });
  }
  function sync() {
    var lk = INDX.lock();
    syncSave();
    rows.forEach(function (r) {
      var it = r.it, val = current(it), ov = overridden(it), def = cfgDefault(it.m, it.v);
      r.lockWhy.hidden = !window.IndxPrintLock.keyLocked(lk, keyOf(it));
      r.ov = it.t !== 'ro' && ov;
      if (it.t === 'ro') {
        var t0 = val == null ? '–' : (String(val).replace(/^"|"$/g, '') || '(INDX default)');
        if (r.ctl.textContent !== t0) r.ctl.textContent = t0;
        if (r.meta.textContent) r.meta.textContent = '';
        return;
      }
      if (it.t === 'choice' && typeof it.opts === 'function' && !r.dirty) fillOpts(r.ctl, it, val == null ? null : String(val).replace(/^"|"$/g, ''));
      if (!r.dirty && document.activeElement !== r.ctl) {
        if (it.t === 'bool') r.ctl.value = (val === true || val === 'True' || val === 1) ? '1' : '0';
        else if (it.t === 'tools') r.ctl.value = Array.isArray(val) ? val.join(',') : '';
        else r.ctl.value = val == null ? '' : String(val).replace(/^"|"$/g, '');
      }
      r.reset.hidden = !ov;
      var t = ov ? 'Changed here. indx.cfg: ' + (def == null ? '–' : def.replace(/^"|"$/g, '') || '(empty)') : 'From indx.cfg.';
      if (r.meta.textContent !== t) r.meta.textContent = t;
    });
    syncWhen();
    syncDeps();
    updateCounts();
    applyFilter();
    presets();
  }

  // ---- filament presets: the materials Load offers ----
  var presetSig = '', presetRows = [];
  // A refused reset says why next to the button and leaves the card as it
  // was (changes being typed stay marked as not saved).
  INDX.confirmClick($('presets-reset'), function () {
    var msg = $('presets-msg'), t0 = Date.now();
    if (msg) msg.textContent = '';
    INDX.run('INDX_FILAMENT_PRESET RESET=1', { rethrow: true }).then(function () {
      presetRows.forEach(function (r) { r.dirty = false; }); presetSig = ''; presets();
    }, function (e) {
      if (msg) msg.textContent = L.presetResetFail(e, INDX.lastError, t0);
    });
  });
  INDX.unsaved.register('Filament presets', $('presets-save'), function () { return presetRows.some(function (r) { return r.dirty; }); });
  $('presets-save').addEventListener('click', function () {
    var ch = presetRows.filter(function (r) { return r.dirty && r.n.value.trim(); });
    if (!ch.length) return;
    var cmds = ch.map(function (r) {
      var name = r.n.value.trim().replace(/[" #]/g, '');
      return 'INDX_FILAMENT_PRESET NAME="' + name + '" TEMP=' + r.t.value + ' DENSITY=' + r.d.value + ' HC=' + r.h.value + ' SPEED=' + (r.s.value || 0) +
        (r.tp.value !== '' ? ' TIP_PURGE=' + r.tp.value : '') + (r.tr.value !== '' ? ' TIP_RAM=' + r.tr.value : '') + (r.ts.value !== '' ? ' TIP_SEP=' + r.ts.value : '') +
        (r.tv.value !== '' ? ' TIP_SPEED=' + r.tv.value : '') + (r.tc.value !== '' ? ' TIP_COOL=' + r.tc.value : '') +
        (r.cp.value !== '' ? ' CHANGE_PURGE=' + r.cp.value : '');
    });
    INDX.run(cmds.join('\n')).then(function () { presetRows.forEach(function (r) { r.dirty = false; }); presetSig = ''; presets(); });
  });
  function presets() {
    var box = $('set-presets');
    if (!box) return;
    var pre = INDX.macro('LOAD_FILAMENT').filament_presets || {};
    var sig = JSON.stringify(pre);
    if (sig === presetSig) return;
    presetSig = sig;
    var tb = box.querySelector('tbody');
    if (presetRows.some(function (r) { return r.dirty; })) return;   // keep what is being typed
    tb.textContent = '';
    presetRows = [];
    Object.keys(pre).concat(['']).forEach(function (name) {
      var p = pre[name] || {}, tr = document.createElement('tr');
      function cell(val, w, ph, num) {
        var td = document.createElement('td'), i = document.createElement('input');
        i.type = num ? 'number' : 'text'; i.value = val == null ? '' : val; i.placeholder = ph || '';
        if (num) { i.step = 'any'; i.inputMode = 'decimal'; }
        i.style.width = w; i.setAttribute('aria-label', ph + (name ? ' of ' + name : ' of the new preset'));
        td.appendChild(i); tr.appendChild(td); return i;
      }
      var n = cell(name, '6rem', 'Name (no spaces, " or #)'), t = cell(p.temp, '5rem', '°C', 1), d = cell(p.density, '5rem', 'g/cm³', 1), h = cell(p.hc, '5rem', 'J/g/K', 1), s = cell(p.speed || '', '4.5rem', 'mm/s', 1);
      // the tip forming (docs/tip-forming.md): purge mm, ramming cycles, separation pull mm and mm/s, final pull temperature
      var tp = cell(p.tip_purge, '4rem', 'Tip purge mm', 1), tr2 = cell(p.tip_ram, '4rem', 'Ramming cycles', 1), ts = cell(p.tip_sep, '4rem', 'Separation mm', 1),
        tv = cell(p.tip_speed, '4rem', 'Separation mm/s', 1), tc = cell(p.tip_cool, '4rem', 'Tip °C', 1);
      // the purge station's purge at a tool change, mm of filament
      var cp = cell(p.change_purge, '4rem', 'Change purge mm', 1);
      if (name) n.readOnly = true;
      var td = document.createElement('td');
      var pr = { name: name, n: n, t: t, d: d, h: h, s: s, tp: tp, tr: tr2, ts: ts, tv: tv, tc: tc, cp: cp, dirty: false };
      presetRows.push(pr);
      [n, t, d, h, s, tp, tr2, ts, tv, tc, cp].forEach(function (i) { i.addEventListener('input', function () { pr.dirty = true; tr.classList.add('changed'); }); });
      if (name) {
        var del = document.createElement('button'); del.type = 'button'; del.textContent = 'Delete';
        INDX.confirmClick(del, function () { INDX.run('INDX_FILAMENT_PRESET NAME="' + name.replace(/[" #]/g, '') + '" DELETE=1'); });
        td.appendChild(del);
      }
      tr.appendChild(td);
      tb.appendChild(tr);
    });
  }

  // Clog watch: off, notify, or notify and pause (opt-in). Saved on the
  // printer (variables.cfg indx_clog_mode) by INDX_CLOG MODE= SAVE=1.
  var clogBusy = false;
  document.querySelectorAll('input[name="clog-mode"]').forEach(function (r) {
    r.addEventListener('change', function () {
      if (!r.checked) return;
      clogBusy = true;
      INDX.run('INDX_CLOG MODE=' + r.value + ' SAVE=1').then(function () { clogBusy = false; }, function () { clogBusy = false; });
    });
  });
  function clog(state) {
    var c = state.indx_clog, has = !!c;
    document.querySelectorAll('input[name="clog-mode"]').forEach(function (r) {
      r.disabled = !has;
      if (has && !clogBusy) r.checked = r.value === c.mode;
    });
    if (has) $('clog-msg').textContent = c.mode === 'pause' ? 'Pausing is on: a print stops after the tool change that follows a finding, with the next tool on the head, ready to resume.' : '';
    else if (!$('clog-msg').querySelector('.full-note')) INDX.fullNote($('clog-msg'), 'The clog watch reads the load cell against the extruder all through a print and tells you when a tool skips or pushes far harder than usual, with wear trends for every dock.');
  }

  // The INDX log (indx_clog): always kept on the printer; sharing is opt-in
  var teleBusy = false;
  $('tele-on').addEventListener('change', function () {
    var on = $('tele-on').checked;
    teleBusy = true;
    (on ? INDX.confirmDialog('Share the support log with Bondtech?',
      'The log holds load cell forces, tool changes, setup steps, errors, and the INDX settings and calibration, with a random code instead of anything that identifies you. No file names, tool names, network settings or passwords. Bondtech uses shared logs to set better defaults, smooth out setup, tune tool changes and wear warnings, and fix common errors sooner. The beta uploads nothing. If a later version uploads logs automatically, it asks you to opt in again and to accept its privacy statement first; this setting does not count as that. You can turn it off any time.',
      'Share the log') : Promise.resolve(true)).then(function (ok) {
      if (!ok) { $('tele-on').checked = false; teleBusy = false; return; }
      INDX.run('INDX_SUPPORT_LOG SHARE=' + (on ? 1 : 0)).then(function () { teleBusy = false; }, function () { teleBusy = false; });
    });
  });
  INDX.confirmClick($('tele-del'), function () { INDX.run('INDX_SUPPORT_LOG CLEAR=1'); });
  function plural(n, w) { return n + ' ' + w + (n === 1 ? '' : 's'); }
  function tele(state) {
    var c = state.indx_clog, t = c && c.log;
    $('tele-on').disabled = !t;
    if (t && !teleBusy) $('tele-on').checked = !!t.share;
    var k = (t && t.counts) || {}, any = t && +t.bytes > 0;
    if (!t) { if (!$('tele-msg').querySelector('.full-note')) INDX.fullNote($('tele-msg'), 'The support log keeps every print, setup step, error and the machine health on the printer, ready to attach to a support ticket.'); }
    else $('tele-msg').textContent = !any ? 'Nothing in the log yet: it fills as the printer starts, prints and runs setup steps.'
      : plural(+k.print || 0, 'print') + ((+k.rollup || 0) ? ' (and ' + plural(+k.rollup, 'month') + ' summed)' : '') + ', ' + plural(+k.step || 0, 'setup step') + ', ' + plural(+k.event || 0, 'event') +
        '. ' + Math.max(1, Math.round(+t.bytes / 1024)) + ' kB of ' + Math.round((+t.max || 0) / 1024) + ' kB.' +
        // a long print's log is in parts until the printer is idle again: the download is the newest part
        ((t.parts && t.parts.length) ? ' A long print split it into ' + (t.parts.length + 1) + ' parts until the printer is idle: the download is the newest, a support bundle has them all.' : '') +
        // the copies of errors, stops and print starts a long print's rotation cannot drop (indx_log_kept.jsonl)
        (+t.kept > 0 ? ' ' + Math.max(1, Math.round(+t.kept / 1024)) + ' kB of copies of errors, stops and print starts are kept beside it (indx_log_kept.jsonl); a support bundle has them, Clear the log clears them.' : '');
    var dl = $('tele-dl');
    dl.hidden = !any;
    $('tele-del').hidden = !any;
    if (any) { dl.href = INDX.mr.httpBase() + '/server/files/logs/' + encodeURIComponent(t.file); dl.setAttribute('download', t.file); }
  }

  // Feedback (beta, indx_clog): the questions by hand, a note, and the
  // setting that asks after each print (_INDX_FEEDBACK.enabled). A note
  // goes as one gcode parameter: no quotes, backslashes, # ; or *
  var fbBusy = false;
  function noteText() { return $('fb-note').value.replace(/["\\#;*]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 300); }
  $('fb-open').addEventListener('click', function () { INDX.run('INDX_FEEDBACK'); });
  $('fb-send').addEventListener('click', function () {
    var t = noteText();
    if (!t) { $('fb-msg').textContent = 'Write a few words first.'; return; }
    $('fb-msg').textContent = '';
    INDX.run('INDX_FEEDBACK NOTE="' + t + '"', { rethrow: true }).then(function () {
      $('fb-note').value = '';
      $('fb-msg').textContent = 'Thanks, the note is in the support log.';
    }, function () {});
  });
  $('fb-on').addEventListener('change', function () {
    fbBusy = true;
    INDX.run('INDX_SETTING MACRO=_INDX_FEEDBACK VAR=enabled VALUE=' + ($('fb-on').checked ? 1 : 0)).then(function () { fbBusy = false; }, function () { fbBusy = false; });
  });
  function feedback(state) {
    var c = state.indx_clog, has = !!c, en = INDX.macro('_INDX_FEEDBACK').enabled;
    var printing = /^(printing|paused)$/.test((state.print_stats || {}).state || '');
    $('fb-send').disabled = !has;
    $('fb-on').disabled = !has || en == null;
    $('fb-open').disabled = !has || printing;
    $('fb-open').title = printing ? 'The questions open after the print. A note works now.' : '';
    if (!fbBusy) $('fb-on').checked = en === true || en === 'True' || en === 1;
    if (!has) {
      if (!$('fb-state').querySelector('.full-note')) INDX.fullNote($('fb-state'), 'After each print INDX asks a few one-click questions and keeps the answers in the support log, so your experience reaches Bondtech.');
      return;
    }
    var f = c.feedback || {};
    var t = f.ref && !f.answered && f.end !== 'general' ? 'Not answered yet: ' + f.text : '';
    if ($('fb-state').textContent !== t) $('fb-state').textContent = t;
  }

  // ---- extension settings: one Extensions tab, a card per extension ----
  // ([indx_extension] settings_macro, settings_tab, setting_<var>; the list
  // comes from printer.indx_api.extensions, app.js). Saved with INDX_SETTING
  // like the settings above, so they are kept in indx_settings and checked
  // against the extension's range on the printer.
  var extSig = null, extTabs = [], extTab = null, extSec = null;
  function extKind(st) {
    if (st.type === 'number') return 'num';
    if (st.type === 'int') return 'int';
    if (st.type === 'bool') return 'bool';
    if (st.type === 'percent') return 'pct';
    return 'choice';
  }
  function isOn(v) { return v === true || v === 'True' || v === 1 || v === '1'; }
  function extShow(it, v) {
    if (v == null) return '–';
    if (it.t === 'bool') return isOn(v) ? 'on' : 'off';
    if (it.t === 'pct') return Math.round(+v * 1000) / 10 + ' %';
    return String(v).replace(/^"|"$/g, '').replace(/_/g, ' ');
  }
  function extOverridden(it) {
    var d = INDX.sv().indx_settings;
    return !!(d && typeof d === 'object' && (it.m + '.' + it.v) in d);
  }
  function extRow(x, slug, card, st) {
    var it = { m: st.macro, v: st['var'], t: extKind(st), label: st.label, help: st.help, def: st['default'],
               min: st.min, max: st.max, opts: st.choices || [] };
    var id = 'set-ext-' + slug + '-' + it.v;
    var r = document.createElement('div'); r.className = 'set-row';
    var lab = document.createElement('label'); lab.htmlFor = id; lab.textContent = it.label;
    var ctl;
    if (it.t === 'bool') {
      ctl = document.createElement('select');
      [['1', 'On'], ['0', 'Off']].forEach(function (o) { var op = document.createElement('option'); op.value = o[0]; op.textContent = o[1]; ctl.appendChild(op); });
    } else if (it.t === 'choice') {
      ctl = document.createElement('select');
      it.opts.forEach(function (o) { var op = document.createElement('option'); op.value = String(o); op.textContent = String(o).replace(/_/g, ' '); ctl.appendChild(op); });
    } else {
      ctl = document.createElement('input'); ctl.type = 'number'; ctl.inputMode = 'decimal';
      ctl.min = it.min; ctl.max = it.max; ctl.step = it.t === 'int' ? 1 : 'any';
    }
    ctl.id = id;
    var unit = document.createElement('span'); unit.className = 'unit'; unit.textContent = it.t === 'pct' ? '%' : '';
    var reset = document.createElement('button'); reset.type = 'button'; reset.textContent = 'Reset to default';
    var meta = document.createElement('p'); meta.className = 'set-meta';
    var help = document.createElement('p'); help.className = 'hint'; help.textContent = it.help || '';
    var ctlRow = document.createElement('div'); ctlRow.className = 'row nowrap set-ctl';
    ctlRow.append(ctl, unit, reset);
    r.appendChild(lab); if (it.help) r.appendChild(help); r.appendChild(ctlRow); r.appendChild(meta);
    card.appendChild(r);
    var row = { it: it, ctl: ctl, reset: reset, meta: meta, dirty: false, r: r };
    x.rows.push(row);
    function mark() { row.dirty = true; r.classList.add('changed'); extSyncSave(x); }
    ctl.addEventListener('input', mark);
    ctl.addEventListener('change', mark);
    INDX.confirmClick(reset, function () {
      INDX.run('INDX_SETTING MACRO=' + it.m + ' VAR=' + it.v + ' RESET=1').then(function () { row.dirty = false; r.classList.remove('changed'); extSyncSave(x); extSync(); });
    });
  }
  function extBuild() {
    var ex = (INDX.extensions || []).filter(function (e) { return e.settings && e.settings.length; });
    var sig = JSON.stringify(ex.map(function (e) { return [e.name, e.version, e.settings_tab, e.settings_note, e.settings]; }));
    if (sig === extSig) return;
    var list = document.querySelector('#panel-settings .subtabs'), before = $('stab-page'), secBefore = $('sg-page');
    if (!list || !before || !secBefore) return;
    extSig = sig;
    if (extTab) { extTab.remove(); extSec.remove(); extTab = extSec = null; }
    extTabs = [];
    if (!ex.length) { if (INDX.setTabsChanged) INDX.setTabsChanged(); return; }
    // one tab for all of them, so many extensions do not crowd the tab row
    var tab = extTab = document.createElement('button');
    tab.type = 'button'; tab.setAttribute('role', 'tab'); tab.id = 'stab-ext';
    tab.setAttribute('aria-controls', 'sg-ext'); tab.setAttribute('aria-selected', 'false'); tab.tabIndex = -1;
    tab.textContent = 'Extensions';
    list.insertBefore(tab, before);
    var sec = extSec = document.createElement('div');
    sec.className = 'set-section'; sec.id = 'sg-ext'; sec.setAttribute('role', 'tabpanel'); sec.setAttribute('aria-labelledby', tab.id); sec.hidden = true;
    var h = document.createElement('h2'); h.className = 'set-group sr-only'; h.textContent = 'Extensions'; sec.appendChild(h);
    var note = document.createElement('p'); note.className = 'hint set-group-note';
    note.textContent = 'Settings of the installed INDX extensions, one card each: ' + ex.map(function (e) { return e.name + (e.version ? ' ' + e.version : ''); }).join(', ') + '.';
    sec.appendChild(note);
    secBefore.parentNode.insertBefore(sec, secBefore);
    ex.forEach(function (e) {
      var slug = String(e.name).replace(/[^a-z0-9_-]/gi, '');
      var label = e.settings_tab || e.name;
      var card = document.createElement('section'); card.className = 'card'; card.setAttribute('aria-labelledby', 'sg-ext-' + slug + '-h');
      var ch = document.createElement('h2'); ch.id = 'sg-ext-' + slug + '-h'; ch.textContent = label; card.appendChild(ch);
      var hint = document.createElement('p'); hint.className = 'hint';
      INDX.moreHint(hint, 'A change is saved at once and stays after a restart (variables.cfg). The extension reads it the next time it runs.',
        'A change is saved at once and stays after a restart (variables.cfg). The extension reads it the next time it runs. The extension’s config stays the default: Reset goes back to it. INDX checks each value against the range the extension gives before it uses it.', label, 'more-ext-' + slug);
      card.appendChild(hint);
      // settings_note: the extension's own line (where it comes from, its credits)
      if (e.settings_note) { var en = document.createElement('p'); en.className = 'hint ext-note'; en.textContent = String(e.settings_note); card.appendChild(en); }
      var x = { name: label, rows: [], save: null, msg: null };
      x.save = document.createElement('button'); x.save.type = 'button'; x.save.className = 'primary'; x.save.textContent = 'Save';
      x.msg = document.createElement('span'); x.msg.className = 'hint';
      e.settings.forEach(function (st) { extRow(x, slug, card, st); });
      var bar = document.createElement('div'); bar.className = 'row save-bar';
      x.save.addEventListener('click', function () { extSaveAll(x); });
      var resetAll = document.createElement('button'); resetAll.type = 'button'; resetAll.textContent = 'Reset all to default';
      resetAll.dataset.confirmTitle = 'Reset every ' + label + ' setting?';
      resetAll.dataset.confirmText = 'Every ' + label + ' setting changed in this interface goes back to the extension’s config. The other settings are not touched.';
      resetAll.dataset.confirmOk = 'Reset all';
      INDX.confirmClick(resetAll, function () {
        var cmds = x.rows.filter(function (r) { return extOverridden(r.it); }).map(function (r) { return 'INDX_SETTING MACRO=' + r.it.m + ' VAR=' + r.it.v + ' RESET=1'; });
        var done = function () { x.rows.forEach(function (r) { r.dirty = false; r.r.classList.remove('changed'); }); extSyncSave(x); extSync(); };
        if (cmds.length) INDX.run(cmds.join('\n')).then(done); else done();
      });
      bar.append(x.save, resetAll, x.msg);
      card.appendChild(bar);
      sec.appendChild(card);
      INDX.unsaved.register(label + ' settings', x.save);
      extTabs.push(x);
      extSyncSave(x);
    });
    var apiCredit = document.createElement('p'); apiCredit.className = 'credit';
    apiCredit.textContent = 'The INDX extension API took design input from the authors of AFC (thunderkeys) and DEMON_INDX (3DPrintDemon).';
    sec.appendChild(apiCredit);
    if (INDX.setTabsChanged) INDX.setTabsChanged();
  }
  function extSyncSave(x) {
    var k = x.rows.filter(function (r) { return r.dirty; }).length;
    x.save.disabled = !k;
    x.msg.textContent = k ? k + ' change' + (k === 1 ? '' : 's') + ' not saved yet.' : '';
  }
  function extSaveAll(x) {
    var ch = x.rows.filter(function (r) { return r.dirty; });
    if (!ch.length) return;
    var cmds = ch.map(function (r) {
      var val = r.ctl.value.trim();
      // a percent is shown as 0..100 and kept as 0..1
      if (r.it.t === 'pct' && val !== '') val = String(Math.round(parseFloat(val) * 10) / 1000);
      return 'INDX_SETTING MACRO=' + r.it.m + ' VAR=' + r.it.v + ' VALUE=' + (val === '' ? '""' : val);
    });
    INDX.run(cmds.join('\n')).then(function () {
      ch.forEach(function (r) { r.dirty = false; r.r.classList.remove('changed'); });
      extSyncSave(x); extSync();
    });
  }
  function extSync() {
    extTabs.forEach(function (x) {
      x.rows.forEach(function (r) {
        var it = r.it, val = INDX.macro(it.m)[it.v], ov = extOverridden(it);
        if (!r.dirty && document.activeElement !== r.ctl) {
          if (it.t === 'bool') r.ctl.value = isOn(val) ? '1' : '0';
          else if (it.t === 'pct') r.ctl.value = val == null ? '' : String(Math.round(+val * 1000) / 10);
          else r.ctl.value = val == null ? '' : String(val).replace(/^"|"$/g, '');
        }
        r.reset.hidden = !ov;
        var range = it.t === 'num' || it.t === 'int' || it.t === 'pct' ? ', range ' + it.min + ' to ' + it.max + (it.t === 'pct' ? ' %' : '') : '';
        var t = (ov ? 'Changed here. ' : '') + 'Default: ' + extShow(it, it.def) + range + '.';
        if (r.meta.textContent !== t) r.meta.textContent = t;
      });
    });
  }

  INDX.onStatus(function (state) { build(); sync(); extBuild(); extSync(); clog(state); tele(state); feedback(state); });
})();
