/* INDX Suite interface, Print tab: everything the slicer needs, in one place.
 * Edit slicer advice here only: web/js/slicer.js renders it and fills in
 * this printer's values (m, see slicer.js) where they matter.
 *
 * Sources: the INDX macros (PRINT_TOOLCHANGE, M104 / M109, PRIME_GRID,
 * INDX_PRINT_CHECK, T0..Tn, CHANGE_TOOL, INDX_PRINT_START / INDX_PRINT_END)
 * and the README (Print start). Customer text: plain short sentences,
 * no em dashes, say nozzle or tool.
 *
 * Each setting: where (the path in the slicer), set (what to set; a
 * function of m when it depends on the printer), why (one line).
 */
(function () {
  'use strict';

  // "a,b,c" for tools 0..n-1
  function each(n, f) { var o = []; for (var i = 0; i < n; i++) o.push(f(i)); return o.join(','); }
  function each0(n, f) { var o = []; for (var i = 0; i < n; i++) o.push(f(i)); return o.join(''); }

  function bedText(m) {
    if (!m.bed) return 'The size of your bed. Connect to the printer to see it here.';
    var t = m.bed.w + ' x ' + m.bed.h + ' mm, origin ' + m.bed.ox + ', ' + m.bed.oy + '.';
    return t + (m.bed.fromCfg ? ' From prime_bed_size in indx.cfg.' : ' From the X and Y axis limits (Y from 0: the docks sit in front of it).');
  }
  function heightText(m) { return m.bed && m.bed.z ? m.bed.z + ' mm (the Z axis limit).' : 'The Z axis limit of your printer.'; }
  function laneText(m) {
    if (!m.live) return 'Keep the edge where INDX purges free of parts (front right by default).';
    if (!m.primeOn) return 'The INDX purge lane is off on this printer (prime_enabled: False). Use the wipe tower or a slicer purge line instead.';
    return 'Keep the ' + m.corner.replace('_', ' ') + ' edge free of parts: INDX purges there at print start. The console says how many mm at each print start.';
  }
  function towerSet(m) { return m.bucket ? 'Off: this printer has a purge station.' : (m.live ? 'On.' : 'On, unless your printer has a purge station (such as the prime bucket).'); }
  function countText(m) { return m.n + (m.live ? '' : ' (connect to read your tool count)') + ': one per dock, T0 to T' + (m.n - 1) + '.'; }

  var SHARED_WHY = {
    count: 'Each tool is one extruder in the slicer. The slicer sends T0, T1 and so on, and INDX changes to that dock.',
    semm: 'INDX is a tool changer: every tool has its own nozzle. This option is for one nozzle fed with several filaments.',
    flavor: 'INDX runs on Klipper (or Kalico).',
    offset: 'INDX applies each tool\'s measured offset when it picks the tool up. An offset in the slicer would be added on top.',
    nozzle: 'Must match the nozzle in each tool. The print check stops a print made for another nozzle size.',
    toolRetract: 'About 0.8 mm, as Prusa\'s own INDX profile. The slicer retracts the old tool by this before the change and deretracts the returning tool by it at its first print move, so it stays short: a long deretract over the print starts the tool starved, then with a blob. INDX retracts a parked tool further, up to its park retraction (Settings, Machine, Docks and tool change, 5 mm by default), so it does not ooze in its dock, and refills that extra before the tool prints again: at a purge station into the purge, otherwise on the way back. The same value for every way of printing: purge station, wipe tower, or neither.',
    wipe: 'Wipes the nozzle while it retracts, so a parked tool leaves less behind.',
    tower: function (m) { return (m.bucket ? 'This printer has a purge station (PRIME_BUCKET): each returning tool is primed and wiped there, so a tower only costs time and filament.' : 'Most printers have no purge station. Above the first layer a returning tool primes on the tower; without it the first ooze lands on the part.') + ' This is the only setting that changes with the way you print: the filament and printer settings stay the same. The tool change G-code tells INDX whether the tower is on (TOWER).'; },
    purge: 'With the tower on, keep the purge small. Each tool has its own nozzle, so there is no color to flush. The tower only primes the returning tool.',
    ooze: 'A parked INDX tool is not heated: there is one heater, on the head. Standby temperatures do nothing.',
    bedarea: 'INDX primes, cleans and checks every tool on that edge before the print starts.',
    bed: 'INDX lays out its purge lane from the same bed size.',
    height: 'The slicer warns when a part is too tall.',
    sequence: 'By object is not supported with more than one tool. Its tool changes travel to the docks at the height of the object being printed, past objects already finished, which the head can hit. The slicer\'s list of the tools in use can also leave out tools, so a tool may miss the bed prime and the print check.',
    wallOrder: 'After a tool change the slicer deretracts the tool at its first point. With the outer wall printed first that point is on the outer wall, where a blob shows; printed last, it is an inner wall and the blob stays inside. INDX already refills the tool over its infill before that (Settings, Machine, Docks and tool change).'
  };

  var FILAMENT_WHY = {
    type: 'Must match the material recorded for that tool on the Tools tab. The print check compares them (PETG matches PETG-CF).',
    temp: 'INDX heats each tool at pickup to the temperature the slicer passes. Keep the tool record on the Tools tab the same.',
    dia: 'The diameter the slicer expects. Measure your filament if prints come out over or under filled.',
    flow: 'Tune it per filament. Too much flow gives rough top layers and strings.'
  };

  var S = {
    prusa: {
      name: 'PrusaSlicer',
      note: 'Switch PrusaSlicer to Expert mode (top right) to see every setting below. Settings marked per extruder are on each Extruder page.',
      noteShort: 'Switch PrusaSlicer to Expert mode (top right) to see every setting below.',
      // where the three G-code blocks go
      where: {
        start: 'Printer settings, Custom G-code, Start G-code',
        toolchange: 'Printer settings, Custom G-code, Tool change G-code',
        end: 'Printer settings, Custom G-code, End G-code'
      },
      start: function (m) {
        return [
          'INDX_PRINT_START BED={first_layer_bed_temperature[initial_tool]} EXTRUDER={first_layer_temperature[initial_tool]} TOOL=[initial_tool]' +
            ' TOOLS=' + each0(m.n, function (i) { return '{if is_extruder_used[' + i + ']}' + i + ',{endif}'; }) +
            ' TEMPS=' + each(m.n, function (i) { return '{first_layer_temperature[' + i + ']}'; }) +
            ' MATERIALS=' + each(m.n, function (i) { return '{filament_type[' + i + ']}'; }) +
            ' NOZZLES=' + each(m.n, function (i) { return '{nozzle_diameter[' + i + ']}'; }) +
            ' FLOWS=' + each(m.n, function (i) { return '{extrusion_multiplier[' + i + ']}'; })
        ].join('\n');
      },
      toolchange: function () {
        // The first line sets what PrusaSlicer deretracts the incoming tool by
        // at its first print move (e_retracted, as Prusa's own INDX profile),
        // so it always deretracts there; DERETRACT tells INDX the same value.
        return '{if layer_num >= 0 and not wipe_tower}{if is_nil(filament_retract_length_toolchange[next_extruder])}{e_retracted[next_extruder] = retract_length_toolchange[next_extruder]}{else}{e_retracted[next_extruder] = filament_retract_length_toolchange[next_extruder]}{endif}{endif}\n' +
          'PRINT_TOOLCHANGE NEXT=[next_extruder] TEMP={if layer_num == 0}{first_layer_temperature[next_extruder]}{else}{temperature[next_extruder]}{endif} TOWER={if wipe_tower}1{else}0{endif} RETRACT={if is_nil(filament_retract_length_toolchange[next_extruder])}{retract_length_toolchange[next_extruder]}{else}{filament_retract_length_toolchange[next_extruder]}{endif} PREV_RETRACT={if previous_extruder < 0}0{elsif is_nil(filament_retract_length_toolchange[max(previous_extruder, 0)])}{retract_length_toolchange[max(previous_extruder, 0)]}{else}{filament_retract_length_toolchange[max(previous_extruder, 0)]}{endif} LAYER=[layer_num] MAXVOL={filament_max_volumetric_speed[next_extruder]} FLEX={if filament_type[next_extruder] == "FLEX" or filament_type[next_extruder] == "TPU"}1{else}0{endif}{if layer_num >= 0 and not wipe_tower} DERETRACT={e_retracted[next_extruder]}{endif}\nT[next_extruder]';
      },
      end: function () {
        return 'INDX_PRINT_END RETRACT={if is_nil(filament_retract_length_toolchange[current_extruder])}{retract_length_toolchange[current_extruder]}{else}{filament_retract_length_toolchange[current_extruder]}{endif} RETRACTED={if is_nil(filament_retract_length[current_extruder])}{retract_length[current_extruder]}{else}{filament_retract_length[current_extruder]}{endif}';
      },
      printer: [
        { important: true, where: 'Printer settings, Custom G-code, Start G-Code options, Emit temperature commands automatically (Expert mode)', set: 'Off.', why: 'INDX heats the bed and each tool itself. Left on, PrusaSlicer heats the bed and every tool before INDX_PRINT_START, so the print check runs after heating and a cold bed looks already soaked.' },
        { where: 'Printer settings, General, Capabilities, Extruders', set: countText, why: SHARED_WHY.count },
        { where: 'Printer settings, General, Capabilities, Single Extruder Multi Material', set: 'Off.', why: SHARED_WHY.semm },
        { where: 'Printer settings, General, Firmware, G-code flavor', set: 'Klipper.', why: SHARED_WHY.flavor },
        { where: 'Printer settings, General, Bed shape', set: bedText, why: SHARED_WHY.bed },
        { where: 'Printer settings, General, Max print height', set: heightText, why: SHARED_WHY.height },
        { where: 'Printer settings, Extruder 1 to n, Extruder offset', set: '0 and 0 for every extruder.', why: SHARED_WHY.offset },
        { where: 'Printer settings, Extruder 1 to n, Nozzle diameter', set: 'The nozzle size of that tool (see Filament and tools below).', why: SHARED_WHY.nozzle },
        { where: 'Printer settings, Extruder 1 to n, Retraction when tool is disabled, Length', set: '0.8 mm.', why: SHARED_WHY.toolRetract },
        { where: 'Printer settings, Extruder 1 to n, Retraction, Wipe while retracting', set: 'On.', why: SHARED_WHY.wipe }
      ],
      print: [
        { where: 'Print settings, Multiple Extruders, Wipe tower, Enable', set: towerSet, why: SHARED_WHY.tower },
        { where: 'Plater, Purging volumes (button under the filament list)', set: 'Small values.', why: SHARED_WHY.purge },
        { where: 'Print settings, Multiple Extruders, Ooze prevention, Enable', set: 'Off.', why: SHARED_WHY.ooze },
        { where: 'Plater, part placement', set: laneText, why: SHARED_WHY.bedarea },
        { where: 'Print settings, Layers and perimeters, Advanced, External perimeters first', set: 'Off.', why: SHARED_WHY.wallOrder },
        { important: true, where: 'Print settings, Output options, Sequential printing, Complete individual objects', set: 'Off (print by layer).', why: SHARED_WHY.sequence }
      ],
      filament: [
        { where: 'Filament settings, Filament, Filament type', why: FILAMENT_WHY.type },
        { where: 'Filament settings, Filament, Temperature (first layer and other layers)', why: FILAMENT_WHY.temp },
        { where: 'Filament settings, Filament, Diameter', why: FILAMENT_WHY.dia },
        { where: 'Filament settings, Filament, Extrusion multiplier', why: FILAMENT_WHY.flow },
        { where: 'Filament settings, Filament Overrides, Retraction when tool is disabled', why: 'Optional. The tool change and end G-code read this override when it is set.' }
      ]
    },

    orca: {
      name: 'OrcaSlicer',
      untested: true,
      note: 'Turn on Advanced in each settings tab to see every setting below. Settings marked per extruder are on each Extruder page of the printer settings.',
      noteShort: 'Turn on Advanced in each settings tab to see every setting below.',
      where: {
        start: 'Printer settings, Machine G-code, Machine start G-code',
        toolchange: 'Printer settings, Machine G-code, Change filament G-code',
        end: 'Printer settings, Machine G-code, Machine end G-code'
      },
      start: function (m) {
        return [
          'INDX_PRINT_START BED=[bed_temperature_initial_layer_single] EXTRUDER={nozzle_temperature_initial_layer[initial_tool]} TOOL=[initial_tool]' +
            ' TOOLS=' + each0(m.n, function (i) { return '{if is_extruder_used[' + i + ']}' + i + ',{endif}'; }) +
            ' TEMPS=' + each(m.n, function (i) { return '{nozzle_temperature_initial_layer[' + i + ']}'; }) +
            ' MATERIALS=' + each(m.n, function (i) { return '{filament_type[' + i + ']}'; }) +
            ' NOZZLES=' + each(m.n, function (i) { return '{nozzle_diameter[' + i + ']}'; }) +
            ' FLOWS=' + each(m.n, function (i) { return '{filament_flow_ratio[' + i + ']}'; })
        ].join('\n');
      },
      toolchange: function () {
        return 'PRINT_TOOLCHANGE NEXT=[next_extruder] TEMP={if layer_num == 0}{nozzle_temperature_initial_layer[next_extruder]}{else}{nozzle_temperature[next_extruder]}{endif} TOWER={if enable_prime_tower}1{else}0{endif} RETRACT={retract_length_toolchange[next_extruder]} PREV_RETRACT={if previous_extruder < 0}0{else}{retract_length_toolchange[max(previous_extruder, 0)]}{endif} LAYER=[layer_num] MAXVOL={filament_max_volumetric_speed[next_extruder]} FLEX={if filament_type[next_extruder] == "FLEX" or filament_type[next_extruder] == "TPU"}1{else}0{endif}\nT[next_extruder]';
      },
      end: function () {
        return 'INDX_PRINT_END RETRACT={retract_length_toolchange[current_extruder]} RETRACTED={retraction_length[current_extruder]}';
      },
      printer: [
        { where: 'Printer settings, Multimaterial, Extruders (Advanced on)', set: countText, why: SHARED_WHY.count },
        { where: 'Printer settings, Multimaterial, Single extruder multi-material', set: 'Off.', why: SHARED_WHY.semm },
        { where: 'Printer settings, Basic information, G-code flavor', set: 'Klipper.', why: 'With Klipper, OrcaSlicer heats nothing before the start G-code: INDX_PRINT_START does all the heating.' },
        { where: 'Printer settings, Basic information, Printable space', set: bedText, why: SHARED_WHY.bed },
        { where: 'Printer settings, Basic information, Printable height', set: heightText, why: SHARED_WHY.height },
        { where: 'Printer settings, Extruder 1 to n, Extruder offset', set: '0 and 0 for every extruder.', why: SHARED_WHY.offset },
        { where: 'Printer settings, Extruder 1 to n, Nozzle diameter', set: 'The nozzle size of that tool (see Filament and tools below).', why: SHARED_WHY.nozzle },
        { where: 'Printer settings, Extruder 1 to n, Retraction when switching material, Length', set: '0.8 mm. Set it here, not as a filament override: the G-code above reads this value.', why: SHARED_WHY.toolRetract },
        { where: 'Printer settings, Extruder 1 to n, Retraction, Wipe while retracting', set: 'On.', why: SHARED_WHY.wipe }
      ],
      print: [
        { where: 'Process, Multimaterial, Prime tower, Enable', set: towerSet, why: SHARED_WHY.tower },
        { where: 'Prepare, Flushing volumes (button next to the filaments)', set: 'Small values.', why: SHARED_WHY.purge },
        { where: 'Process, Multimaterial, Ooze prevention', set: 'Off.', why: SHARED_WHY.ooze },
        { where: 'Printer settings, Basic information, Printable space, Bed exclude area', set: laneText, why: SHARED_WHY.bedarea },
        { where: 'Process, Quality (or Advanced), Arc fitting', set: 'Off, or add [gcode_arcs] to printer.cfg.', why: 'OrcaSlicer lifts the nozzle before the tool change G-code. With arc fitting on, that lift is a spiral of G2/G3 moves, which Klipper only runs with [gcode_arcs].' },
        { where: 'Process, Quality, Walls and surfaces, Wall ordering', set: 'Inner/Outer.', why: SHARED_WHY.wallOrder },
        { important: true, where: 'Process, Others, Special mode, Print sequence', set: 'By layer.', why: SHARED_WHY.sequence }
      ],
      filament: [
        { where: 'Filament settings, Filament, Type', why: FILAMENT_WHY.type },
        { where: 'Filament settings, Filament, Nozzle temperature (initial layer and other layers)', why: FILAMENT_WHY.temp },
        { where: 'Filament settings, Filament, Diameter', why: FILAMENT_WHY.dia },
        { where: 'Filament settings, Filament, Flow ratio', why: FILAMENT_WHY.flow }
      ]
    }
  };

  window.INDX_SLICER = {
    order: ['prusa', 'orca'],
    slicers: S,
    // What the G-code blocks do, the same for every slicer
    blocks: {
      start: 'Calls INDX_PRINT_START with the bed temperature, the first tool (TOOL), every tool the print uses (TOOLS), their temperatures (TEMPS), their materials and nozzle sizes (MATERIALS, NOZZLES) for the print check, and their flow ratios (FLOWS) for the support log.\n\nThe slicer heats nothing before it (PrusaSlicer: the temperature setting under Printer settings; OrcaSlicer: the Klipper G-code flavor). INDX heats the bed to the print temperature and never lowers it. A bed already at that temperature counts as soaked, so a heat soak you did yourself is kept.\n\nINDX picks up the first tool itself, so a one-tool print needs nothing more. What INDX_PRINT_START does on this printer (leveling, mesh, soak) is set in Print start above.',
      toolchange: 'PRINT_TOOLCHANGE parks the tool, picks up the next one and heats it. On the first layer it primes each tool once in its own purge slot.\n\nRETRACT and PREV_RETRACT are the two tools\' tool change retraction, so INDX refills each tool by what it was really retracted. MAXVOL and FLEX are the incoming filament\'s max volumetric speed and whether it is flexible: a purge station purges at that speed.\n\nIn PrusaSlicer the first line makes the slicer deretract the incoming tool at its first print move after every change, also at its first use in the print, and DERETRACT tells INDX that amount: the tool reaches the print a short retraction from full instead of being refilled on the way (not with the wipe tower on). OrcaSlicer does not have a G-code line that lets the slicer handle the deretract, so there is no DERETRACT parameter in the OrcaSlicer tool change G-code. INDX refills the tool by PREV_RETRACT before the first print move.\n\nTOWER says whether the wipe tower is on: with it on, the tower primes the returning tool and INDX adds no park retraction; with it off, INDX retracts the parked tool up to its park retraction and refills it before it prints again.\n\nThe T line must stay last: without a line that starts with the next T, the slicer adds its own T command after this G-code. By then the tool is already on the head, so it changes nothing. A one-tool print never calls this G-code.',
      end: 'INDX_PRINT_END tops up the last tool\'s retraction to its tool change retraction and records it, so the next print start refills it exactly. Then it turns the heaters off and moves the head to the edge of the bed away from the docks. Whether it parks the tool is set in Print start above.'
    },
    // The short text of each block's explanation (what stays in the interface); the
    // full text above opens from a More information button (js/moreinfo.js) [EL-UI-035]
    blocksShort: {
      start: 'Calls INDX_PRINT_START with the bed temperature, the first tool (TOOL), every tool the print uses (TOOLS), their temperatures (TEMPS). The slicer heats nothing before it.',
      toolchange: 'PRINT_TOOLCHANGE parks the tool, picks up the next one and heats it. The T line must stay last: without a line that starts with the next T, the slicer adds its own T command after this G-code.',
      end: 'INDX_PRINT_END tops up the last tool\'s retraction to its tool change retraction and records it, so the next print start refills it exactly.'
    },
    // INDX_PRINT_START parameters a user may add by hand
    extras: [
      ['SOAK=<minutes>', 'How long the bed soaks at temperature before homing, for this print. Without it INDX uses the Print start setting. SOAK=0 only when the bed is already soaked.', ''],
      ['LEVEL=<choice>, MESH=<choice>', 'Another leveling or mesh choice for this print (the same choices as in Print start).'],
      ['PRIME=0', 'No INDX purge for this print (use your own). INDX then also skips the per-tool Z check.'],
      ['GRID_CORNER=<corner>', 'Purge in another corner for this print: front_left, front_right, back_left or back_right.'],
      // a per-material or per-plate Z offset, never saved [EL-TC-171]
      ['Z_ADJUST=<mm>', 'A Z offset for this print only, for every tool, + is higher (-0.5 to +0.5). For a material or a plate, for example Z_ADJUST={if filament_type[initial_tool]=="PETG"}0.03{else}0{endif}. Never saved, and never applied in another print. Do not use SET_GCODE_OFFSET Z_ADJUST= in the start G-code: INDX takes that for a babystep and saves it, so the next print adds it again.', 'A Z offset for this print only (a material or a plate), for every tool, never saved.']
    ],
    // The macros the blocks call; slicer.js checks each on the printer
    macros: [
      ['INDX_PRINT_START', 'Part of the INDX macros. Set it up in Print start above. Have a PRINT_START of your own? Call INDX_PRINT_START from it with the same parameters.', 'Part of the INDX macros.'],
      ['INDX_PRINT_END', 'Part of the INDX macros. A PRINT_END of your own can call it the same way.'],
      ['PRINT_TOOLCHANGE', 'Part of the INDX macros.']
    ],
    // shown at the top when this slicer is picked and its G-code has not
    // been sliced and printed on an INDX printer yet
    untested: 'Not yet tested on a printer. The OrcaSlicer G-code here is checked against OrcaSlicer 2.4.2, but it has not been sliced and printed on an INDX printer yet. If slicing fails or a print does something unexpected, please tell us on the Bondtech Discord.',
    // When the printer is not connected
    fallbackTools: 4,
    fallbackMaterials: ['PLA', 'PETG', 'ABS', 'ASA', 'PA', 'PC', 'TPU']
  };
})();
