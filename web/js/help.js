/* INDX Suite interface: Help tab. Problems, each with its steps: what the
 * printer can do runs from a button (the macros ask first when they move or
 * heat), what needs hands is said plainly. The printer's state, its last
 * error and the notifications pick the likely problems. Steps that measure
 * show their result and point to the step that follows from it; questions
 * (did it open, do the pins line up) branch the same way.
 *
 * A session is one problem worked through: the steps run, ticked and
 * answered, and the one that fixed it. It is kept in this browser and, when
 * it ends (fixed, a support ticket, or left for another problem), written to
 * the support log (INDX_SUPPORT_LOG TROUBLE=1), so a ticket shows what was
 * tried and shared logs show which fixes work.
 */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var INDX = window.INDX;
  var KEY = 'indx.help.session';
  var SUPPORT_URL = 'https://www.bondtech.se/customer-service/';   // where tickets go
  var IDLE_H = 24;                                      // a session left this long is over
  var noPhoto = {};                                     // step photos that are not there (img/help/<name>.jpg)

  // ---- what an error message means, and where it leads ----
  var ERRORS = [
    { re: /not heating at expected rate|heater .* not heating|verify_heater/i, sym: 'heat', text: 'The heater safety check stopped Klipper: the nozzle did not heat the way the heater model expects. Usually a wrong filament record, a tool that sits crooked, or a heater model that needs calibrating again.' },
    { re: /ADC out of range|thermistor/i, sym: 'heat', text: 'The temperature reading went outside what is possible: a loose or broken thermistor wire or connector at the toolboard, or a tool that is not seated.' },
    { re: /Extrude below minimum temp|below minimum temp/i, sym: 'load', text: 'Klipper will not move the extruder while the nozzle is cold. Heat the tool first (the steps here heat it for you).' },
    { re: /Probe triggered prior to movement|No trigger on probe|after full movement|probe.*(failed|error)/i, sym: 'zhome', text: 'The load cell triggered at the wrong moment: before the move started (a reading already high, ooze or a tap on the tip) or not at all.' },
    { re: /load.?cell|load_cell/i, sym: 'zhome', text: 'The load cell reported a problem. Its reading drives homing, the seat check and the clog watch.' },
    { re: /Lost communication with MCU|Communication timeout|Unable to connect|mcu .*(shutdown|disconnect)|Timer too close|MCU .* error/i, sym: 'toolboard', text: 'Klipper lost contact with a board, or a board could not keep up. Usually a cable, power, or firmware built from another Klipper version; "Timer too close" means the computer running Klipper was too busy.' },
    { re: /head position off|clamp started .* mm of latch travel|XY lost steps\?|check tool and dock|check dock, then XY/i, sym: 'pickpos', text: 'The pickup position check stopped: the latch gripped the tool further along or shorter than it usually does at that dock. Either that tool and its dock, or the head is not where INDX thinks it is (X or Y lost steps).' },
    { re: /did not seat|seat check|Pickup failed|not seat/i, sym: 'pickup', text: 'A tool did not seat on the head after a pickup.' },
    { re: /not extruding|no extrusion force|clog/i, sym: 'clog', text: 'No extrusion force where there should be some: the nozzle is blocked, or there is no filament in the tool.' },
    { re: /Print start held|purge lane has no slots/i, sym: 'held', text: 'The print start stopped at one tool and waits for RESUME.' },
    { re: /preflight/i, sym: 'preflight', text: 'The preflight compared the file with the tools and stopped the print.' },
    { re: /latch/i, sym: 'stuck', text: 'The latch did not do what INDX asked of it.' },
    { re: /Move out of range|Must home/i, sym: 'head', text: 'Klipper refused a move: the position is not known (not homed, or lost after a stop) or an offset is far off.' },
    { re: /TMC .*(error|reports|uv_cp|ot|short|GSTAT)/i, sym: 'knock', text: 'A stepper driver reported a fault: overheating, a short, or under-voltage. After a crash, check the wiring of that motor.' },
    { re: /camera|nozzle not found|no nozzle/i, sym: 'camera', text: 'The nozzle camera could not find the nozzle.' }
  ];
  function matchError(text) {
    for (var i = 0; i < ERRORS.length; i++) if (ERRORS[i].re.test(text || '')) return ERRORS[i];
    return null;
  }

  // ---- results the guide reads after a step ran ----
  function sv() { return INDX.sv() || {}; }
  function obj(x) { if (typeof x === 'string') { try { return JSON.parse(x.replace(/'/g, '"')); } catch (e) { return null; } } return x; }
  var CHECKS = {
    // INDX_MACHINE_CHECKS: X/Y endstops and the probe
    machine: function () {
      var h = obj(sv().indx_homing_check), p = obj(sv().indx_probe_check);
      if (!h && !p) return null;
      var parts = [], bad = false;
      if (h) { parts.push('X/Y homing spread ' + (+h.worst).toFixed(3) + ' mm (' + h.verdict + ')'); bad = bad || h.verdict === 'bad'; }
      if (p) { parts.push('probe spread ' + (+p.range).toFixed(4) + ' mm over ' + p.n + ' taps, limit ' + p.limit + ' mm (' + p.verdict + ')'); bad = bad || p.verdict === 'bad'; }
      return { key: JSON.stringify([h, p]), ok: !bad, text: parts.join(', ') + '.' };
    },
    // TOOL_Z_MEASURE: the tool against its saved Z offset
    toolz: function (tool) {
      var m = INDX.macro('TOOL_Z_MEASURE');
      if (m.last_n == null || +m.last_tool !== tool) return null;
      var d = +m.last_dev, a = Math.abs(d);
      return { key: m.last_n + ':' + m.last_tool, ok: a <= 0.03, far: a > 0.15,
        text: 'T' + tool + ' touches ' + (d >= 0 ? '+' : '−') + a.toFixed(3) + ' mm from its saved Z offset: ' +
          (a <= 0.03 ? 'right where it should be.' : a <= 0.15 ? 'off by more than a first layer tolerates.' : 'far off, usually plastic on the tip or a tool in the wrong dock.') };
    },
    // PRIME_CLEAN's flow check
    flow: function () {
      var f = INDX.macro('_PRIME_FLOW_CHECK');
      if (f.n == null || !+f.n) return null;
      return { key: String(f.n), ok: !!+f.ok,
        text: +f.ok ? 'It flows' + (+f.fed > 0 ? ' after feeding ' + Math.round(+f.fed) + ' mm more (it was starved)' : '') + ', extrusion force ' + Math.round(+f.peak) + ' g.'
          : 'No extrusion force, even after feeding ' + Math.round(+f.fed) + ' mm more.' };
    }
  };

  var HELD = {
    seat: 'The tool did not seat. The pickup may have pulled it partly out of its dock: check its dock and the head, and leave the tool in its dock.',
    bed: 'Something is on the bed where the tool tapped. Remove it.',
    residue: 'Plastic is stuck to the nozzle: its height tap touched above the bed. Clean the nozzle.',
    flow: 'The tool is not extruding. Is filament loaded? Is the nozzle blocked (see Little or nothing comes out of the nozzle)?',
    dirty: 'The tool touches the bed off its saved Z offset even after an extra clean, and its taps disagree: plastic is probably stuck to the nozzle. Clean it.',
    offset: 'The tool touches the bed consistently off its saved Z offset. Look for plastic or damage on the nozzle. If tools were moved between docks, cancel and measure Z again.',
    slot: 'The purge lane had no slots laid out. Cancel the print and start it again.'
  };

  // A step: t title, d what to do (or a function of the state), cmd (the
  // printer does it; {t} is the tool picked, {ref} the reference tool),
  // moves, tab (open a tab), hand (no button), stop (asks twice), jump (to
  // another problem), link, after/afterLabel (a second button), pause
  // (allowed while a print is paused), img (a photo in img/help/).
  // Branching: fix (after it: is it fixed?), ask [question, yes, no],
  // check (a CHECKS reader) with ok / bad / far: a step index, 'fix' (ask
  // whether it is fixed) or 'sym:<id>'.
  var SYMPTOMS = [
    { id: 'clog', title: 'Little or nothing comes out of the nozzle', signs: 'Thin or missing lines, clicking at the extruder, a prime that leaves no blob, a clog watch finding.', keys: 'clog blocked under extrusion clicking skipping nozzle', steps: [
      { t: 'Check the filament path', hand: true, fix: true, d: 'Spool free to turn, not tangled, the tube seated at both ends. Filament with a flat, chewed spot has been ground by the gears: cut above it and load again.' },
      { t: 'Wet filament?', hand: true, fix: true, d: 'Popping or hissing at the nozzle and a rough, bubbly line mean damp filament: it flows unevenly and oozes. Dry it before you clean anything (drying temperatures: see Z homing fails or the load cell reads wrong).' },
      { t: 'Prime test in the purge lane', cmd: '_INDX_CHANGE_TOOL TOOL={t} HOME=all\nINDX_PRIME_TEST', check: 'flow', ok: 'fix', bad: 3, moves: 'Picks up the tool (homes all axes first if needed), heats it, primes over the purge lane', d: 'The flow check measures the extrusion force. A full blob and a clean line: the nozzle flows.' },
      { t: 'Hot cleaning', cmd: 'INDX_CLEAN_TOOL TOOL={t}', fix: true, moves: 'Picks up the tool, brings it to the cleaning spot and heats it to 170 °C', d: 'Clean the tip with a brass brush. A cleaning needle of the nozzle size pushed up from below breaks a small plug. Done turns the heater off.', after: 'INDX_CLEAN_DONE', afterLabel: 'Done: heater off' },
      { t: 'Cold pull', cmd: 'INDX_COLD_PULL TOOL={t}', fix: true, moves: 'Picks up the tool, heats it over its purge lane slot, cools it with the part fan, pulls the filament out', d: 'Fresh filament takes the dirt into a plug that comes out in one piece. Look at the tip, repeat until it comes out clean. PLA or nylon cleaning filament works best.' },
      { t: 'Still blocked: change the nozzle tool', hand: true, d: 'Put a new nozzle tool in the dock, then pick New tool in its Tool properties (Tools tab) so its offsets are measured again.', link: ['Buy nozzle tools at bondtech.se', 'https://www.bondtech.se/product-category/indx/'] }
    ] },
    { id: 'blob', title: 'A blob of plastic around the nozzle (blob of doom)', signs: 'Plastic built up around the nozzle and sock, often after a print came loose from the bed.', keys: 'blob doom plastic around nozzle sock covered encased', steps: [
      { t: 'Heater off, then look', hand: true, d: 'Stop the calibration, heater off (above), or turn the heater off in Mainsail or Fluidd. Do not pull at a hard blob: it can tear the wires or the sock.' },
      { t: 'Soften it and take it off', cmd: 'INDX_CLEAN_TOOL TOOL={t}', moves: 'Picks up the tool, brings it to the cleaning spot and heats it', d: 'Heat it until the plastic softens, then lift it off with tweezers or pliers. Careful, it is hot. Done turns the heater off.', after: 'INDX_CLEAN_DONE', afterLabel: 'Done: heater off' },
      { t: 'Replace the silicone sock', hand: true, d: 'A sock that has been in a blob is usually torn or caked with plastic. Fit a new one before printing again; spares are worth having, every INDX tool needs its sock.', link: ['Nozzle silicone socks at bondtech.se', 'https://www.bondtech.se/product/indx-nozzle-silicone-sock-5-pack/'] },
      { t: 'Check the wiring', hand: true, d: 'Power off, then look at the heater and thermistor wires and connectors near the nozzle for melted or pulled insulation.' },
      { t: 'Test every tool change', cmd: 'INDX_TEST_ALL_TOOLS', fix: true, moves: 'Picks up and parks every tool in turn', d: 'Proves the tool still seats in its dock and on the head. Keep the bed clear.' },
      { t: 'Calibrate the heater model again', cmd: 'INDX_CAL_HEATER', moves: 'Heats the nozzle, then Z0.2 over the bed', d: 'With a new sock the nozzle heats a little differently.' },
      { t: 'Why it happened', jump: 'zoff', d: 'Usually the print came loose and the nozzle kept extruding into it: first layer height and bed adhesion. See The first layer is too high or low on one tool.' }
    ] },
    { id: 'ooze', title: 'Oozing, strings or blobs at tool changes', signs: 'Strings between parts, blobs where a tool starts again, a messy wipe tower, a tool that drips in its dock, rough top layers.', keys: 'ooze string stringing blob drip wipe tower rough top surface over extrusion flow extrusion multiplier', steps: [
      { t: 'Dry the filament', hand: true, fix: true, d: 'The most common cause. Damp filament keeps foaming out of a hot nozzle and roughens the top layers. Popping, hissing or a rough, foamy surface are the signs. Dry it (PLA about 50 °C, PETG 65 °C, ABS and ASA 80 °C, PA 70 to 90 °C, for 4 to 8 hours) and print from a dry box.' },
      { t: 'Calibrate the extrusion multiplier', hand: true, fix: true, d: 'Too much flow pushes out more plastic than the lines hold: rough, ridged top layers and stringing. Damp filament looks the same, so dry it first. Print a flow calibration in the slicer (OrcaSlicer: Calibration, Flow rate) and set the extrusion multiplier for that filament (PrusaSlicer: Filament settings, Extrusion multiplier; OrcaSlicer: Flow ratio): lower it 2 % at a time until the top layer is smooth without gaps between lines.' },
      { t: 'Clean the tip', cmd: 'INDX_CLEAN_TOOL TOOL={t}', fix: true, moves: 'Picks up the tool, brings it to the cleaning spot and heats it', d: 'Old plastic on the outside of the nozzle collects strings and drops them on the print.', after: 'INDX_CLEAN_DONE', afterLabel: 'Done: heater off' },
      { t: 'Retract more when a tool is parked', hand: true, fix: true, d: 'Settings, Machine, Docks and tool change, Retraction of a parked tool (5 mm by default), or Retraction when parked in Tool properties for one tool; INDX_REFILL_TUNE PARK= tries a value in a running print. Raise it 1 mm at a time: enough stops the drip in the dock. INDX refills it before the tool prints again. Keep the tool change retraction in the slicer short (about 0.8 mm). With the wipe tower on, INDX adds none: the slicer handles the old tool there.' },
      { t: 'Keep the wipe tower on', hand: true, fix: true, d: 'Above the first layer a returning tool re-primes on the wipe tower (or a purge station such as the prime bucket). Without it the first ooze lands on the part.' },
      { t: 'Print a little cooler', hand: true, fix: true, d: '5 °C lower for that filament oozes noticeably less. Change it in the slicer and in Tool properties (Tools tab) so the records match.' }
    ] },
    { id: 'overhang', title: 'Poor overhangs or bridges', signs: 'Overhangs that droop or curl up, sagging bridges, rough undersides.', keys: 'overhang overhangs bridge bridges bridging droop curl sag underside cooling fan cpap', steps: [
      { t: 'Part cooling in the slicer', hand: true, fix: true, d: 'Fan at 100 % for overhangs and bridges, and a minimum layer time long enough for small layers to cool (PrusaSlicer: Filament settings, Cooling; OrcaSlicer: Filament, Cooling). PETG and ABS usually run less fan: raise it for overhangs and bridges only.' },
      { t: 'Slow down overhangs and bridges', hand: true, fix: true, d: 'Slower overhang and bridge speeds give the plastic time to set (PrusaSlicer: Print settings, Speed; OrcaSlicer: Speed, Overhang speed).' },
      { t: 'Print a little cooler', hand: true, fix: true, d: '5 to 10 °C lower sets faster. Change it in the slicer and in Tool properties (Tools tab) so the records match.' },
      { t: 'Dry the filament', hand: true, fix: true, d: 'Damp filament sags and strings more. Dry it (PLA about 50 °C, PETG 65 °C, ABS and ASA 80 °C, PA 70 to 90 °C, for 4 to 8 hours).' },
      { t: 'More cooling: a CPAP blower', hand: true, d: 'A remote CPAP blower moves far more air than a fan on the head and cools overhangs and bridges evenly from both sides, without adding weight to the head. The Bondtech INDX CPAP Part Cooling fits the INDX head (also sold as the ducts only).', link: ['Bondtech INDX CPAP Part Cooling at bondtech.se', 'https://www.bondtech.se/product/bondtech-indx-cpap-part-cooling/'] },
      { t: 'Set the part cooling in Settings', tab: 'tab-settings', at: 'set-printer-h', d: 'Settings, Machine, Part cooling fan: the support log records it with every print, so overhang results can be compared across cooling types.' },
      { t: 'After a cooling change: heater model', cmd: 'INDX_CAL_HEATER', fix: true, moves: 'Heats the nozzle, then Z0.2 over the bed', d: 'More air on the nozzle changes how it heats: calibrate the heater model again.' }
    ] },
    { id: 'head', all: true, title: 'The head does not match what INDX thinks', signs: 'After a crash, a stop, or a tool taken off or put on by hand: INDX shows the wrong tool, or none.', keys: 'crash wrong tool position lost reset release magnet activation button manual tool remove manual toolhead reset manual tool seat reset the extruder not confirmed without proof unverified race mode confirm cannot change tools', steps: [
      { t: 'Look before anything moves', hand: true, ask: ['Is a tool on the head?', 1, 5], d: 'Is a tool on the head, which one, and is it seated straight? Is anything bent or loose? Do not home or change tools until you know.' },
      // [EL-TC-156] a tool held without proof (a race mode pickup, a stop): G28
      // and a tool change before homing stop until a person confirms it
      { t: 'It sits firmly but INDX has not confirmed it: confirm it', cmd: 'INDX_CONFIRM_TOOL TOOL={t}', moves: 'Nothing', d: 'Pick the tool above first. After a race mode pickup or a stop INDX holds the tool on the head without proof, and G28 or a tool change before homing stops ("recorded on the head without proof"). Only when you have looked and it sits fully and firmly on the head: INDX then trusts it once, for the next G28 or tool change. The Head: by hand card on the Tools tab has the same as a button, Confirm the tool on the head.' },
      { t: 'A tool is on the head: mark it as seated', cmd: 'INDX_SEAT_TOOL_BY_HAND TOOL={t} LOCKED=1', moves: 'Nothing, unless you say it is loose (then the latch locks on it)', d: 'Pick the tool above first. It asks whether the tool is locked on: then it is only recorded; if it sits loose, the latch locks on it. Then go to Check the state.' },
      { t: 'Take the tool off by hand', cmd: 'INDX_RELEASE_TOOL_BY_HAND', moves: 'The latch opens: hold the tool', ask: ['Did the latch open?', 5, 4], d: 'For a tool that is stuck or sits crooked. Away from a dock, hold a magnet on the activation button first and keep it there. It asks again before the latch opens. Put the tool back in its dock by hand afterwards.' },
      { t: 'The latch will not open', jump: 'stuck', d: 'See The tool will not come off the head: check the magnet\'s place and orientation.' },
      { t: 'The head is empty: reset the head record', cmd: 'INDX_FORGET_TOOL', moves: 'Nothing', d: 'Records the head as empty and the latch as open. Only when the head really is empty.' },
      { t: 'Check the state', cmd: 'INDX_STATUS', moves: 'Nothing', fix: true, d: 'Shows the head, the latch and what is homed. Then home and carry on.' }
    ] },
    { id: 'stuck', all: true, title: 'The tool will not come off the head', signs: 'The latch stays locked when it should open, or the tool cannot be taken off by hand.', keys: 'stuck latch locked magnet release activation button take off by hand manual tool remove manual toolhead reset manual tool seat reset the extruder', steps: [
      { t: 'Look, do not force it', hand: true, d: 'Pulling a locked tool off can damage the latch. Check whether the latch is still locked and whether anything (a blob, a string) holds the tool.' },
      { t: 'Hold a magnet on the activation button', hand: true, art: 'magnet', d: 'Away from a dock the latch only opens while a magnet sits at the activation button, the spot on the head where a dock\'s magnet touches it. Use any magnet in the right orientation, or hold a pin of another tool against the button (the pins of a tool are magnets). Keep it there until the tool is off.' },
      { t: 'Take the tool off by hand', cmd: 'INDX_RELEASE_TOOL_BY_HAND', moves: 'The latch opens: hold the tool', ask: ['Did the latch open?', 5, 3], d: 'Asks first and shows the load cell reading. A hot nozzle is cooled to 70 °C first, then it asks again. Keep the magnet in place and hold the tool with your other hand: it comes off when the latch opens.' },
      { t: 'The latch did not open: check the magnet', hand: true, d: 'Check where the magnet sits and which way it faces. It must touch the activation button. Turn it over if it does nothing, or use the two magnets of another tool.' },
      { t: 'Take the tool off by hand again', cmd: 'INDX_RELEASE_TOOL_BY_HAND', moves: 'The latch opens: hold the tool', ask: ['Did it open?', 5, 'ticket'], d: 'Keep the magnet in place and the tool in your other hand until the latch has opened.' },
      { t: 'Record the head as empty', cmd: 'INDX_FORGET_TOOL', moves: 'Nothing', d: 'Once the tool is off. Put it back in its dock by hand, and check the state before homing.' },
      { t: 'Check the state', cmd: 'INDX_STATUS', moves: 'Nothing', fix: true, d: 'The head, the latch and what is homed.' }
    ] },
    { id: 'pickup', all: true, title: 'A pickup or park fails, or the seat check warns', signs: 'Seat check failed on a tool, a tool left behind in the dock, a knock at the dock, a wear warning.', keys: 'pickup park seat dock wear spring magnet', steps: [
      { t: 'Clean the dock and the tool', hand: true, fix: true, d: 'Filament strings, a blob on the nozzle or a crumb in the dock stop the tool from seating.' },
      { t: 'Check the silicone sock', hand: true, fix: true, d: 'A torn, loose or plastic-caked sock can catch in the dock or on the head and stop the tool seating. Replace a damaged one; it is worth keeping spares, every INDX tool needs its sock.', link: ['Nozzle silicone socks at bondtech.se', 'https://www.bondtech.se/product/indx-nozzle-silicone-sock-5-pack/'] },
      { t: 'Slow dock check', cmd: 'INDX_CAL_DOCK_CHECK TOOL={t}', moves: 'Drives slowly to the dock and stops 5 mm before it; you step in 1 mm at a time', ask: ['Do the pins line up?', 3, 2], d: 'You see whether the pins line up.' },
      { t: 'Measure the dock again', cmd: 'INDX_CAL_DOCK TOOL={t}', moves: 'Motors off, you slide the head into the dock by hand, then X and Y home', d: 'The new position waits for Save, with the old one next to it.' },
      { t: 'Does a dock push on its tool?', cmd: 'INDX_DOCK_CHECK', moves: 'Picks up every tool twice and compares its load cell reading in the dock with out of it, the latch at the same place for both', d: 'It shows per dock whether the dock pushes the tool up or pulls it down, and names a dock that stands far from the others (information only, it never stops). A dock with an ooze stopper pushes by design. For a named dock: loosen it, let it settle and tighten it again, then check again.' },
      { t: 'Test every tool change', cmd: 'INDX_TEST_ALL_TOOLS', fix: true, moves: 'Picks up and parks every tool in turn', d: 'Proves every dock. Keep the bed clear.' },
      { t: 'A wear warning: springs and magnets', hand: true, d: 'A lock force that gets weaker or harder over months points at the dock magnets or the latch spring. Compare with another dock, and contact support with the support log if one tool keeps drifting.' }
    ] },
    { id: 'pickpos', all: true, title: 'The head position stop after a pickup', signs: '"T<n>: head position off": the clamp started a number of mm off this dock\'s last pickups. The message says whether other tools read normal since X and Y were homed.', keys: 'head position off clamp started latch travel lost steps xy pickup position dock moved', steps: [
      { t: 'What the mm figures mean', hand: true, d: 'Each pickup records how far the latch travels before it grips the tool (for example "the clamp started at 6.70 mm of latch travel"). INDX keeps the last good pickups of every dock and compares: "-2.02 mm from where 30 earlier good pickups from this dock started it (8.72 mm)" means the grip came 2.02 mm sooner than this dock\'s usual 8.72 mm. The limit in brackets is how far a pickup may differ before it counts as off; more than 1.0 mm stops in any case. These are mm of latch travel, not mm of head movement.' },
      { t: 'Other tools read normal: look at the tool and its dock', hand: true, fix: true, d: 'When the message says the other tools read normal since X and Y were homed, the head is likely where INDX thinks it is: this tool sat differently in its dock, or the dock moved. Look for a crumb, a string or a sock caught in the dock, a loose dock, a tool that rocks on its pins. Some docks hold their tool in one of two positions and switch between them.' },
      { t: 'Another tool read off the same way: X or Y', hand: true, d: 'When two tools read off the same way since X and Y were homed, the head itself is off: something blocked or bumped it, or a belt or pulley slipped. Look at the head and the belts, then home X and Y (G28 X Y).' },
      { t: 'Back to printing', hand: true, d: 'In a print, INDX_RESUME waits until X and Y are homed again (G28 X Y), whatever the cause; it parks the tool and runs the tool change again, which heats it. On sensorless X and Y that home can shift the layers after the resume a little: if that matters, cancel the print instead.' },
      { t: 'The dock was moved on purpose?', cmd: 'INDX_CAL_DOCK TOOL={t}', moves: 'Motors off, you slide the head into the dock by hand, then X and Y home', d: 'Measure the dock again; its pickup history then starts again.' },
      { t: 'Pickup history of every dock', cmd: 'INDX_PICKUP_POS STATUS=1', moves: 'Nothing', fix: true, d: 'Shows per dock the usual clamp position, how many pickups and X/Y homes it learned from, and its limit.' }
    ] },
    { id: 'lockfast', all: true, title: 'Locks reach the travel limit or read frozen after a speed change', signs: 'After raising max_velocity, max_accel or the tool change speed mode: "the latch reached its travel limit before the lock force target", "the filament met its plug ... frozen" with empty tools, seats that read much higher than before.', keys: 'lock travel limit frozen plug seat higher speed acceleration accel max_velocity max_accel sport race fast', steps: [
      { t: 'Calibrate the lock force again', cmd: 'INDX_CAL_LOCK', fix: true, moves: 'Picks up every tool 3 times; out of the dock, after the peel, the latch closes fully', d: 'The lock force and seat weights are measured at the tool change speed and acceleration they ran at. INDX_STATUS says which they were and asks for this again after a raise. All tools empty, bed clear.' },
      { t: 'Refine the load cell', cmd: 'INDX_CAL_LOADCELL_REFINE', moves: 'Picks up every tool and reads its seat out of the dock', d: 'Only if the seat check keeps warning after the lock force calibration.' },
      { t: 'Does a dock push on its tool?', cmd: 'INDX_DOCK_CHECK', moves: 'Picks up every tool twice and compares its load cell reading in the dock with out of it, the latch at the same place for both', d: 'A dock far out of alignment also weakens the hold after the peel. The check names a dock that stands far from the others.' }
    ] },
    { id: 'knock', all: true, title: 'A knock or collision at a tool change, or layers shift after one', signs: 'A bang at the docks, a tool knocked loose, the print shifted sideways right after a tool change.', keys: 'collision crash knock hit shift layer shift belt race', steps: [
      { t: 'Race mode on? Back to normal', cmd: 'MODE_NORMAL', moves: 'Nothing', d: 'Race mode turns off the seat check, the park check and the latch homing, so a missed pickup or a tool left on the head is not noticed until something hits. Run normal tool changes while you look for the cause, and turn race mode on again only once tool changes run clean. With the full install, turning it on names the tools whose last checked pickups did not seat every time.' },
      { t: 'Look at what hit what', hand: true, d: 'A tool on the dock, the nozzle on the part, the head on a dock? Check that nothing is bent, every dock is tight and no tool is loose on its dock.' },
      { t: 'Machine checks', cmd: 'INDX_MACHINE_CHECKS', check: 'machine', ok: 3, bad: 2, moves: 'X and Y onto their endstops 10 times each, then 10 taps', d: 'Homing that drifts after a knock points at a slipping pulley or belt.' },
      { t: 'Belts and pulleys', hand: true, fix: true, d: 'Belts tight and even, the grub screws on the motor pulleys tight (one on the flat of the shaft). A pulley that slips shifts layers and moves the docks out of line.' },
      { t: 'Slow dock check for this tool', cmd: 'INDX_CAL_DOCK_CHECK TOOL={t}', moves: 'Drives slowly to the dock and stops 5 mm before it; you step in 1 mm at a time', ask: ['Do the pins line up?', 5, 4], d: 'You see whether the dock is still where INDX thinks.' },
      { t: 'Measure the dock again', cmd: 'INDX_CAL_DOCK TOOL={t}', moves: 'Motors off, you slide the head into the dock by hand, then X and Y home', d: 'The new position waits for Save.' },
      { t: 'Clearance in front of the docks', tab: 'tab-settings', at: 'set-printer-h', d: 'Settings, Machine, Docks and tool change, Tool clearance depth (an Expert setting): the clearance line keeps the head away from the docks while it travels. Too little and a tool clips its dock on the way out. Keep tall parts away from the dock row.' },
      { t: 'Test every tool change', cmd: 'INDX_TEST_ALL_TOOLS', fix: true, moves: 'Picks up and parks every tool in turn', d: 'Keep the bed clear.' }
    ] },
    { id: 'zhome', title: 'Z homing fails or the load cell reads wrong', signs: 'Homing stops early or presses hard, the load cell shows Check with a tool seated well.', keys: 'z home homing probe load cell trigger', steps: [
      { t: 'Dry the filament', hand: true, fix: true, d: 'Damp filament oozes: a drop or string on the tip at homing moves the contact and makes the load cell read high. Popping, hissing, steam or a rough, foamy surface are the signs. Dry the spool (PLA about 50 °C, PETG 65 °C, ABS and ASA 80 °C, PA 70 to 90 °C, for 4 to 8 hours) and keep it in a dry box while printing.' },
      { t: 'Clean the reference tool\'s tip', cmd: 'INDX_CLEAN_TOOL TOOL={ref}', fix: true, moves: 'Picks up the reference tool, brings it to the cleaning spot and heats it', d: 'Z homes on the reference tool\'s nozzle: a blob on the tip moves the contact.', after: 'INDX_CLEAN_DONE', afterLabel: 'Done: heater off' },
      { t: 'Probe and endstop accuracy', cmd: 'INDX_MACHINE_CHECKS', check: 'machine', ok: 4, bad: 3, moves: 'X and Y onto their endstops, then 10 taps with the reference tool', d: 'A good spread means the machine is tight and the load cell calibration is the next suspect.' },
      { t: 'Find what is loose', hand: true, fix: true, d: 'A probe spread over its limit points at something loose: the bed mounting, the head on the carriage, the tool seat. Tighten, then run the checks again.' },
      { t: 'Calibrate the load cell again', cmd: 'INDX_CAL_LOADCELL', fix: true, moves: 'X, Y and the latch home; an empty tool is picked from its dock, or on a first install you slide the head onto the reference tool (T0 unless changed) in its dock', d:'After a load cell or latch change, or when the readings drift far.' },
      { t: 'Refine the calibration with every tool', cmd: 'INDX_CAL_LOADCELL_REFINE', moves: 'Picks up every tool twice', d: 'With 3 or more tools, all empty: the mean seating force of all tools is a steadier reference than one tool. Asks before it applies anything.' },
      { t: 'Measure the trigger offset', cmd: 'INDX_CAL_TRIGGER', fix: true, moves: 'G28 Z, then taps at the Z homing spot', d: 'How far past first contact homing stops. Needs the reference tool clean and cold.' }
    ] },
    { id: 'zoff', title: 'The first layer is too high or low on one tool', signs: 'One tool squashes or barely touches while the others are fine.', keys: 'first layer z offset squash height', steps: [
      { t: 'Check that tool against its saved Z', cmd: '_INDX_CHANGE_TOOL TOOL={t} HOME=all\nTOOL_Z_MEASURE', check: 'toolz', ok: 3, bad: 2, far: 1, moves: 'Picks up the tool (homes all axes first if needed), taps the Z homing spot', d: 'Shows how far it is from its saved Z offset. Needs a clean tip.' },
      { t: 'Clean the tip, then check again', cmd: 'INDX_CLEAN_TOOL TOOL={t}', moves: 'Picks up the tool, brings it to the cleaning spot and heats it', d: 'Far off is nearly always plastic on the tip. Clean it, let it cool, and run the check above again.', after: 'INDX_CLEAN_DONE', afterLabel: 'Done: heater off' },
      { t: 'Measure every tool again', cmd: 'INDX_CAL_Z', fix: true, moves: 'Tool changes and taps', d: 'Asks whether the tools hold filament and picks the method. The results wait for Save.' },
      { t: 'Trim the first layer', tab: 'tab-indx', fix: true, d: 'The tool is where it should be: if every tool looks a little off, trim the first layer for all tools at once (First layer on the Tools tab).' }
    ] },
    { id: 'xy', title: 'Colors do not line up', signs: 'One color sits beside the others, the same way every print.', keys: 'xy offset alignment color misaligned', steps: [
      { t: 'Check homing accuracy', cmd: 'INDX_MACHINE_CHECKS', check: 'machine', ok: 2, bad: 1, moves: 'X and Y creep onto their endstops 10 times each, then 10 taps', d: 'XY offsets are only as good as homing. Sensorless homing is not checked: it can jump by a whole motor step.' },
      { t: 'Fix homing first', hand: true, d: 'A homing spread over 0.05 mm makes every offset wander: endstop switch loose, a belt or pulley slipping. Fix it and check again before measuring offsets.' },
      { t: 'Measure the XY offsets', cmd: 'INDX_CAL_XY', fix: true, moves: 'Depends on the method', d: 'Print and measure, the nozzle camera or by hand.' },
      { t: 'With the nozzle camera', tab: 'tab-camera', fix: true, d: 'Automatic or by hand on the Camera tab.' }
    ] },
    { id: 'extrude', title: 'One tool prints thin or thick lines', signs: 'Under- or over-extrusion on one tool while the others are fine.', keys: 'under extrusion over extrusion thin thick flow gaps', steps: [
      { t: 'Check the filament', hand: true, fix: true, d: 'The diameter the slicer expects, a spool that turns freely, no ground or flattened spot.' },
      { t: 'Prime test', cmd: '_INDX_CHANGE_TOOL TOOL={t} HOME=all\nINDX_PRIME_TEST', check: 'flow', ok: 2, bad: 'sym:clog', moves: 'Picks up the tool (homes all axes first if needed), heats it, primes over the purge lane', d: 'Measures whether the nozzle flows freely.' },
      { t: 'Check the filament record', tab: 'tab-indx', fix: true, d: 'Tool properties on the Tools tab: material and temperature as loaded. Too cold for the speed gives thin lines.' },
      { t: 'A worn or partly blocked nozzle', jump: 'clog', d: 'See Little or nothing comes out of the nozzle.' }
    ] },
    { id: 'heat', title: 'Heater errors, slow heating, or the temperature will not hold', signs: 'Heater safety stops, a tool that heats slowly or not at all, the temperature swings.', keys: 'heater temperature thermistor heat slow adc', steps: [
      { t: 'Check the filament record', tab: 'tab-indx', fix: true, d: 'The heater safety model uses the filament in the tool. Tool properties on the Tools tab: the material must match what is loaded.' },
      { t: 'Marked as a tool without heating?', tab: 'tab-indx', fix: true, d: 'A tool marked as a tool without heating is never heated. Tool properties on the Tools tab: Kind.' },
      { t: 'Check the tool is seated', hand: true, fix: true, d: 'The nozzle heats through the head: a tool that sits crooked heats badly. The load cell line on the tool on the head shows the seat.' },
      { t: 'Check the wiring', hand: true, fix: true, d: 'A reading that jumps, or stays at room temperature while heating, is the thermistor or its connector at the toolboard. Power off before you touch it.' },
      { t: 'Calibrate the heater model again', cmd: 'INDX_CAL_HEATER', fix: true, moves: 'Heats the nozzle, then Z0.2 over the bed', d: 'After a new nozzle tool or a head change.' }
    ] },
    { id: 'load', title: 'Filament will not load or unload', signs: 'It stops at the gears, or will not come out.', keys: 'load unload filament gears', steps: [
      { t: 'Unload', cmd: 'INDX_UNLOAD TOOL={t}', moves: 'Picks up the tool, heats it, forms the tip and pulls the filament out of the gears', d: 'Then pull it out by hand.' },
      { t: 'Cut a clean end', hand: true, d: 'A straight, sharp end without a bulb feeds past the gears.' },
      { t: 'Load', cmd: 'INDX_LOAD TOOL={t}', fix: true, moves: 'Picks up the tool, then heats it and feeds until the filament reaches the melt zone', d: 'Push the filament in until it stops at the gears, with the tool in its dock or when the dialog asks. Several tools at once: Load several tools on the Filament card.' },
      { t: 'Feeds but nothing comes out', jump: 'clog', d: 'See Little or nothing comes out of the nozzle.' }
    ] },
    { id: 'held', title: 'The print start held at a tool', signs: 'The print paused during its start with a message about one tool.', keys: 'print start held prime paused resume', steps: [
      { t: 'What it found', hand: true, d: function () { var g = INDX.macro('PRIME_GRID'); return +g.held ? 'T' + g.held_tool + ': ' + (HELD[g.held_why] || HELD.slot) : 'Nothing is held now. The message in the Console says which tool and why.'; } },
      { t: 'Deal with it by hand', hand: true, d: 'The tool is held warm (or off, for a seat problem) with the head raised. Careful: the nozzle may be hot.' },
      { t: 'Resume', cmd: 'RESUME', pause: true, fix: true, moves: 'The prime starts over from that tool in a free slot, then the print continues', d: 'When it is dealt with.' },
      { t: 'Or cancel the print', cmd: 'CANCEL_PRINT', stop: true, pause: true, moves: 'The print ends', d: 'If it needs more than a quick fix (measuring Z again, a new nozzle).' }
    ] },
    { id: 'preflight', all: true, title: 'The preflight stopped my print', signs: 'The print stopped at its first line with a preflight message.', keys: 'preflight stopped material nozzle spool wrong', steps: [
      { t: 'What it found', hand: true, d: function (state) { var p = (state.indx_preflight || {}).last || {}; var is = (p.issues || []).filter(function (i) { return i.level !== 'info'; }); return is.length ? is.map(function (i) { return i.text; }).join('; ') + '.' : 'No preflight result now. The notification and the Console say what it found.'; } },
      { t: 'Fix the tool records', tab: 'tab-indx', fix: true, d: 'Material, nozzle size, filament loaded and spool, in Tool properties on the Tools tab, to match the tools and the file. Then start the print again.' },
      { t: 'Or let it through once', cmd: 'INDX_PREFLIGHT_SKIP', moves: 'Nothing', fix: true, d: 'When you know the file is right for these tools. Then start the print again.' },
      { t: 'Warn instead of stopping', tab: 'tab-settings', at: 'pf-h', d: 'Settings, Printing, Print preflight: stop, warn or off.' }
    ] },
    { id: 'paused', title: 'Recover a paused print', signs: 'A print is paused: a clog finding, a failed tool change, or you paused it.', keys: 'paused pause resume recover', steps: [
      { t: 'Why it paused', hand: true, d: 'The header and the Console say why. Do not home or change tools while paused: the print needs its position.' },
      { t: 'Push filament through', cmd: 'M83\nG1 E10 F150', pause: true, moves: 'The extruder feeds 10 mm (the nozzle must be hot)', ask: ['Did it come out evenly?', 3, 2], d: 'Shows whether the tool on the head flows.' },
      { t: 'Clean the tip by hand', hand: true, d: 'Careful, it is hot. A brass brush on the outside; a cleaning needle from below for a small plug. Then push filament through again.' },
      { t: 'Clear the clog finding', cmd: 'INDX_CLOG ACK={t}', pause: true, moves: 'Nothing', d: 'Once the tool flows again, so the clog watch starts fresh.' },
      { t: 'Resume', cmd: 'RESUME', pause: true, fix: true, moves: 'The print continues from where it stopped', d: 'Watch the first lines.' },
      { t: 'Or cancel', cmd: 'CANCEL_PRINT', stop: true, pause: true, moves: 'The print ends', d: 'When the tool needs more than a quick fix.' }
    ] },
    { id: 'abrasive', title: 'A nozzle is due for a check after abrasive filament', signs: 'A notification after a set amount of carbon or glass filled filament through one tool.', keys: 'abrasive wear nozzle carbon glass inspection', steps: [
      { t: 'Look at the nozzle', cmd: 'INDX_CAM_GOTO TOOL={t} HOME=1', moves: 'Homes if needed, picks up the tool, moves it over the nozzle camera', d: 'A worn nozzle has a wider, rounded or scored opening and a shorter tip. Compare with a new one if you have it.' },
      { t: 'Signs in the prints', hand: true, d: 'Lines wider than set, softer details, more ooze than the same filament gave before.' },
      { t: 'Worn: change the nozzle tool', hand: true, d: 'Put a new nozzle tool in the dock, then pick New tool in its Tool properties (Tools tab).', link: ['Buy nozzle tools at bondtech.se', 'https://www.bondtech.se/product-category/indx/'] },
      { t: 'It looks fine: mark it inspected', cmd: 'INDX_TOOL_INSPECTED TOOL={t}', moves: 'Nothing', fix: true, d: 'Starts the count again.' }
    ] },
    { id: 'camera', title: 'The nozzle camera cannot find the nozzle', signs: 'Automatic XY fails, the nozzle is blurred, dark or not in the picture.', keys: 'camera nozzle xy focus picture', steps: [
      { t: 'Clean the tip', cmd: 'INDX_CLEAN_TOOL TOOL={t}', fix: true, moves: 'Picks up the tool, brings it to the cleaning spot and heats it', d: 'Plastic on the tip hides its edge.', after: 'INDX_CLEAN_DONE', afterLabel: 'Done: heater off' },
      { t: 'Go to the camera', cmd: 'INDX_CAM_GOTO TOOL={t} HOME=1', moves: 'Homes if needed, picks up the tool, moves it over the camera', d: 'Then look at the picture on the Camera tab.' },
      { t: 'Focus and light', tab: 'tab-camera', fix: true, d: 'Light on, the picture sharp: focus on the Camera tab.' },
      { t: 'Lens and glare', hand: true, fix: true, d: 'Wipe the camera window. Room light or sun on the camera can wash out the picture.' },
      { t: 'Mark it by hand', tab: 'tab-camera', fix: true, d: 'Mark the nozzle center by hand on the Camera tab.' }
    ] },
    { id: 'toolboard', all: true, notool: true, title: 'The toolboard disconnects, or Klipper loses a board', signs: 'Lost communication with an MCU, Timer too close, the board missing after a restart.', keys: 'mcu toolboard disconnect communication usb timer too close', steps: [
      { t: 'Read the message', hand: true, d: 'It names the board. Timer too close: the computer running Klipper was too busy (a webcam stream, a big upload): close other work and check its power supply.' },
      { t: 'Cables and power', hand: true, fix: true, d: 'The XT30 link cable to the head seated at both ends and undamaged, not pulled tight or rubbing in the cable chain. Between the link board and the host (the computer running Klipper): a good USB cable that meets the USB specification, properly shielded, not a thin charging cable, and no longer than it needs to be. Power off before you reseat anything.', link: ['INDX Link Cable XT30 at bondtech.se', 'https://www.bondtech.se/product/indx-cable-harness-short/'] },
      { t: 'Restart the firmware', cmd: 'FIRMWARE_RESTART', stop: true, fix: true, moves: 'Nothing; the motors lose their position', d: 'Connects to the boards again.' },
      { t: 'Firmware that matches Klipper', tab: 'tab-settings', at: 'fw-h', fix: true, d: 'Settings, System, Toolhead firmware: a toolboard built from another Klipper version can refuse to connect after an update.' }
    ] },
    { id: 'klipper', all: true, notool: true, title: 'Klipper has stopped', signs: 'Shutdown or error in the header, nothing responds.', keys: 'klipper shutdown error stopped', steps: [
      { t: 'Read the message', hand: true, d: function (state) { var m = ((state.webhooks || {}).state_message || '').trim(), e = matchError(m); return (m ? 'Klipper says: ' + m.split('\n')[0] + '. ' : 'The header and the Console say why. ') + (e ? e.text : '') + ' After a crash, look at the machine before anything moves.'; } },
      { t: 'Restart the firmware', cmd: 'FIRMWARE_RESTART', stop: true, fix: true, moves: 'Nothing; the motors lose their position', d: 'Clears a shutdown once the cause is fixed.' },
      { t: 'Check the head', jump: 'head', d: 'After the restart: does INDX know which tool is on the head?' }
    ] }
  ];
  // commands that heat, move or reset a count without asking on the printer:
  // their buttons get the interface's second step
  var NOASK = /INDX_CLEAN_TOOL|PRIME_CLEAN|INDX_PRIME_TEST|TOOL_Z_MEASURE|INDX_TOOL_INSPECTED|INDX_PREFLIGHT_SKIP|^M83/;
  var BY = {};
  SYMPTOMS.forEach(function (s) { BY[s.id] = s; });

  // ---- session: one problem worked through ----
  var ses = null;
  try { ses = JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) { ses = null; }
  function save() { try { localStorage.setItem(KEY, JSON.stringify(ses)); } catch (e) { /* private window */ } }
  function tried(s) { return (s.log || []).map(function (x) { return x[0] + x[1]; }).join(','); }
  function record(result) {
    if (!ses || !(ses.log || []).length) return;
    INDX.run('INDX_SUPPORT_LOG TROUBLE=1 SYM=' + ses.id + ' TOOL=' + (ses.tool == null ? -1 : ses.tool) + ' TRIED=' + (tried(ses) || 'none') +
      ' FIXED=' + (ses.fixed == null ? -1 : ses.fixed) + ' RESULT=' + result + ' MINUTES=' + Math.round((Date.now() - ses.start) / 60000)).catch(function () {});
  }
  function begin(id) {
    if (ses && ses.id === id && !ses.over) return ses;
    if (ses && !ses.over) record('open');
    ses = { id: id, tool: tool, start: Date.now(), last: Date.now(), log: [], done: {}, next: null, snap: {}, over: false, fixed: null };
    save();
    return ses;
  }
  function note(id, n, what) {
    var s = begin(id);
    s.log.push([n, what]);
    if (s.log.length > 60) s.log.shift();
    s.last = Date.now();
    s.tool = tool;
    save();
  }
  if (ses && !ses.over && Date.now() - (ses.last || 0) > IDLE_H * 3600000) { record('open'); ses = null; save(); }

  // where a branch leads
  function go(sym, target) {
    if (target == null) return;
    if (target === 'fix') { ses.ask = { n: ses.lastStep, fix: true }; }
    else if (target === 'ticket') { ses.next = null; $('help-ticket').scrollIntoView({ block: 'start' }); }
    else if (typeof target === 'string' && target.indexOf('sym:') === 0) { var to = target.slice(4); record('open'); ses.over = true; begin(to); open[to] = true; scrollTo = to; }
    else ses.next = +target;
    save();
  }
  function fixed(sym, n) {
    begin(sym);
    ses.fixed = n; ses.over = true; ses.log.push([n, 'y']);
    record('solved');
    save();
  }

  var tool = null, picked = false, open = {}, scrollTo = null;
  function allTools() { return Array.from({ length: +INDX.macro('TOOL_POSITIONS').tool_count || 1 }, function (_, i) { return i; }); }
  function noHeat(t) { return (INDX.macro('TOOL_POSITIONS').no_heat_tools || []).indexOf(t) >= 0; }

  // ---- what the printer says is likely wrong: {id: {why, tool}} ----
  function suggest(state) {
    var v = sv(), out = {}, k = (state.webhooks || {}).state;
    function add(id, why, t) { if (!out[id]) out[id] = { why: why, tool: t }; }
    if (k && k !== 'ready' && k !== 'startup') {
      var em = matchError((state.webhooks || {}).state_message || '');
      add('klipper', 'Klipper is ' + k);
      if (em) add(em.sym, 'From the Klipper message');
    }
    var le = INDX.lastError;
    if (le && Date.now() - le.at < 3600000) { var m = matchError(le.text); if (m) add(m.sym, 'From the last error'); }
    var g = INDX.macro('PRIME_GRID');
    if (+g.held) add('held', 'The print start is held at T' + g.held_tool, +g.held_tool);
    var ps = (state.print_stats || {}).state;
    if (ps === 'paused' && !+g.held) add('paused', 'A print is paused');
    var pf = (state.indx_preflight || {}).last || {};
    if (pf.stopped && Date.now() / 1000 - (pf.at || 0) < 6 * 3600) add('preflight', 'The preflight stopped ' + (pf.file || 'a print'));
    var clog = state.indx_clog || {};
    (clog.findings || []).slice().reverse().forEach(function (f) { if (Date.now() / 1000 - f.at < 6 * 3600) add('clog', 'Clog watch: T' + f.tool + ' ' + f.why, f.tool); });
    (clog.wear || []).forEach(function (w) { add('pickup', 'Wear on ' + w.name, w.tool); });
    var sc = INDX.macro('_INDX_SEAT_CHECK');
    if (sc.ok != null && !+sc.ok && sc.force_g != null) add('pickup', 'The last seat check failed', +v.active_tool);
    var lc = $('lc-rating');
    if (lc && /\bstop\b/.test(lc.className)) add('head', 'The load cell disagrees with the recorded head');
    var cal = v.indx_cal || {};
    // the reference tool has no offsets to measure: an old saved mark for it is ignored
    var refT = INDX.ref(), notRef = function (t) { return +t !== refT; };
    var rz = (cal.redo_z || []).filter(notRef), rxy = (cal.redo_xy || []).filter(notRef);
    if (rz.length) add('zoff', 'Z offsets marked for redo', rz[0]);
    if (rxy.length) add('xy', 'XY offsets marked for redo', rxy[0]);
    // nozzles due for a check after abrasive filament
    var db = v.indx_tools_db || {}, live = INDX.macro('_INDX_FIL_USE').use || {}, lim = +INDX.macro('_INDX_TOOLS').abrasive_limit || 1000;
    allTools().forEach(function (t) {
      var rec = db[v['t' + t + '_name']] || {}, ab = (+rec.ab || 0) + (+((live[String(t)] || [0, 0])[1]) || 0);
      if (ab >= lim) add('abrasive', 'T' + t + ' has had ' + Math.round(ab) + ' g of abrasive filament', t);
    });
    return out;
  }

  function cmdFor(s) { return s.cmd.replace(/\{t\}/g, tool).replace(/\{ref\}/g, INDX.ref()); }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function btn(label, fn, cls) { var b = el('button', cls, label); b.type = 'button'; b.addEventListener('click', fn); return b; }

  // ---- the search box: words or a pasted error ----
  var query = '';
  var STOP = /^(the|and|with|from|that|this|not|but|for|are|was|has|have|out|off|one|its|after|when|what|how|why|all|any|too|very|will|does|did|can|cannot|tool|tools|print|printer)$/;
  $('help-search').addEventListener('input', function () { query = this.value.trim(); sig = ''; render(INDX.state); });
  function matches(sy) {
    if (!query) return true;
    var e = matchError(query);
    if (e) return e.sym === sy.id;          // a known error message: only its problem
    var hay = (sy.title + ' ' + sy.signs + ' ' + (sy.keys || '')).toLowerCase();
    return query.toLowerCase().split(/[^a-z0-9åäö]+/).filter(function (w) { return w.length > 2 && !STOP.test(w); }).some(function (w) { return hay.indexOf(w) >= 0; });
  }

  // ---- the support ticket ----
  // what was tried in this session, as lines of text
  function triedLines() {
    var s = ses, sy = s && BY[s.id], lines = [];
    if (!sy) return lines;
    lines.push('Problem: ' + sy.title + (s.tool != null && !sy.notool ? ' (T' + s.tool + ')' : '') + '.');
    lines.push('Tried:');
    var WH = { r: 'ran it', t: 'done', y: 'answered yes', n: 'answered no', g: 'result good', b: 'result bad' };
    (s.log || []).forEach(function (x) { var st = sy.steps[x[0]]; if (st) lines.push('- ' + st.t + ': ' + (WH[x[1]] || x[1]) + (x[2] ? ' (' + x[2] + ')' : '')); });
    lines.push(s.fixed != null ? 'Fixed by: ' + sy.steps[s.fixed].t + '.' : 'Not fixed yet.');
    return lines;
  }
  function summary(state) {
    var v = sv(), lines = [];
    lines.push('INDX support ticket');
    lines.push('Printer: Klipper ' + ((state.webhooks || {}).state || '?') + ', ' + (+INDX.macro('TOOL_POSITIONS').tool_count || '?') + ' docks, tool on the head T' + (v.active_tool != null ? v.active_tool : '?') +
      ', ' + (v.toolchange_count || 0) + ' tool changes.');
    var up = INDX.indxUpdate ? INDX.indxUpdate() : null;
    if (up && up.version) lines.push('INDX ' + up.version + '.');
    var m = ((state.webhooks || {}).state_message || '').trim();
    if (m && (state.webhooks || {}).state !== 'ready') lines.push('Klipper message: ' + m.split('\n')[0]);
    if (INDX.lastError) lines.push('Last error: ' + INDX.lastError.text);
    var tl = triedLines();
    if (tl.length) lines = lines.concat([''], tl);
    lines.push('');
    lines.push('Attached: the support log (logs/indx_log.jsonl).');
    return lines.join('\n');
  }
  $('help-ticket-go').addEventListener('click', function () {
    var st = INDX.state;
    $('help-ticket-text').value = summary(st);
    $('help-ticket-out').hidden = false;
    if (ses && !ses.over) { record('ticket'); ses.over = true; save(); sig = ''; render(st); }
  });
  $('help-ticket-copy').addEventListener('click', function () {
    var t = $('help-ticket-text');
    (navigator.clipboard ? navigator.clipboard.writeText(t.value) : Promise.reject()).then(function () { $('help-ticket-msg').textContent = 'Copied.'; },
      function () { t.select(); $('help-ticket-msg').textContent = 'Selected: copy it with Ctrl+C.'; });
  });
  $('help-ticket-site').href = SUPPORT_URL;

  // ---- render ----
  var sig = '';
  function render(state) {
    var list = allTools(), sug = suggest(state);
    // the tool a suggested problem names, until a tool is picked here
    var st0 = Object.keys(sug).map(function (k) { return sug[k].tool; }).filter(function (t) { return t != null && list.indexOf(+t) >= 0; })[0];
    if (!picked && st0 != null) tool = +st0;
    if (tool == null || list.indexOf(tool) < 0) {
      var act = +(sv().active_tool);
      tool = list.indexOf(act) >= 0 ? act : list[0];
    }
    var ps = ((state.print_stats || {}).state) || '', printing = ps === 'printing', paused = ps === 'paused';
    var results = {};
    SYMPTOMS.forEach(function (sy) { sy.steps.forEach(function (st, n) { if (st.check) { var r = CHECKS[st.check](tool); results[sy.id + '.' + n] = r ? r.key : null; } }); });
    var dyn = SYMPTOMS.map(function (sy) { return sy.steps.map(function (st) { return typeof st.d === 'function' ? st.d(state) : ''; }).join('|'); }).join('/');
    var s = JSON.stringify([list, tool, sug, ps, ses, open, query, results, dyn, INDX.lastError && INDX.lastError.at]);
    if (s === sig) return;
    sig = s;

    // a measurement that came in since its step ran: follow its branch
    if (ses && !ses.over) {
      var sy0 = BY[ses.id];
      Object.keys(ses.snap || {}).forEach(function (n) {
        var st = sy0.steps[n], r = st && st.check ? CHECKS[st.check](ses.tool) : null;
        if (r && r.key !== ses.snap[n]) {
          delete ses.snap[n];
          ses.result = ses.result || {};
          ses.result[n] = r.text;
          ses.log.push([+n, r.ok ? 'g' : 'b', r.text.slice(0, 60)]);
          ses.lastStep = +n;
          go(ses.id, r.far && st.far != null ? st.far : r.ok ? st.ok : st.bad);
          save();
        }
      });
    }

    // the last error, explained
    var le = INDX.lastError, lm = le && Date.now() - le.at < 3600000 ? matchError(le.text) : null;
    $('help-error').hidden = !lm;
    if (lm) {
      var he = $('help-error');
      he.textContent = '';
      he.append(el('strong', null, 'Last error: '), document.createTextNode(le.text.slice(0, 200)), el('br'), document.createTextNode(lm.text + ' '));
      he.appendChild(btn('Open: ' + BY[lm.sym].title, function () { INDX.help.show(lm.sym); }, 'linkish'));
    }

    // tool picker: every tool; tools without heating are marked
    var tp = $('help-tools');
    tp.textContent = '';
    list.forEach(function (i) {
      var b = btn('T' + i + (sv()['t' + i + '_name'] ? ' ' + sv()['t' + i + '_name'] : '') + (noHeat(i) ? ' (no heating)' : ''), function () { tool = i; picked = true; sig = ''; render(INDX.state); });
      b.setAttribute('aria-pressed', i === tool ? 'true' : 'false');
      tp.appendChild(b);
    });
    $('help-printing').hidden = !printing && !paused;
    $('help-printing').textContent = paused ? 'The print is paused: only steps that keep its position can run (they have a button). See Recover a paused print.'
      : 'A print is running: steps that move or heat wait until it has finished.';

    // the session bar
    var bar = $('help-session');
    bar.textContent = '';
    bar.hidden = !ses;
    if (ses) {
      var ssy = BY[ses.id];
      if (!ssy) {
        // the saved session id is unknown (version update removed the symptom): discard it
        ses = null; save(); bar.hidden = true;
      } else {
        bar.appendChild(el('span', null, ses.over ? (ses.fixed != null ? 'Fixed: ' + ssy.title + ', by ' + ssy.steps[ses.fixed].t.toLowerCase() + '. Recorded in the support log.' : 'Ended: ' + ssy.title + '. Recorded in the support log.')
          : 'Working on: ' + ssy.title + (ssy.notool ? '' : ' (T' + ses.tool + ')') + ', ' + ses.log.length + ' step' + (ses.log.length === 1 ? '' : 's') + ' so far.'));
        if (!ses.over) bar.appendChild(btn('It is fixed', function () { fixed(ses.id, ses.lastStep != null ? ses.lastStep : 0); sig = ''; render(INDX.state); }));
        bar.appendChild(btn(ses.over ? 'Clear' : 'Start over', function () { if (!ses.over) record('open'); ses = null; save(); sig = ''; render(INDX.state); }));
      }
    }

    var box = $('help-list');
    box.textContent = '';
    var order = SYMPTOMS.filter(matches).sort(function (a, b) { return (sug[b.id] ? 1 : 0) - (sug[a.id] ? 1 : 0); });
    if (!order.length) box.appendChild(el('p', 'hint', 'Nothing matches. Try other words, or prepare a support ticket below.'));
    order.forEach(function (sy) {
      var mine = ses && ses.id === sy.id && !ses.over ? ses : null;
      var det = el('details', 'help-sym' + (sug[sy.id] ? ' suggested' : '') + (mine ? ' active' : ''));
      det.id = 'help-' + sy.id;
      det.open = open[sy.id] != null ? open[sy.id] : !!sug[sy.id] || !!mine || !!query;
      det.addEventListener('toggle', function () { open[sy.id] = det.open; });
      var sum = el('summary');
      sum.appendChild(el('span', 'help-title', sy.title));
      if (sug[sy.id]) sum.appendChild(el('span', 'help-why', sug[sy.id].why));
      det.appendChild(sum);
      det.appendChild(el('p', 'hint', sy.signs));
      var ol = el('ol', 'help-steps');
      sy.steps.forEach(function (st, n) {
        var li = el('li');
        if (mine && mine.done[n]) li.classList.add('done');
        if (mine && mine.next === n) li.classList.add('help-next');
        var head = el('div', 'help-step-head');
        var cb = el('input'); cb.type = 'checkbox'; cb.id = 'hs-' + sy.id + '-' + n; cb.checked = !!(mine && mine.done[n]);
        cb.addEventListener('change', function () {
          var s2 = begin(sy.id);
          if (cb.checked) { s2.done[n] = 1; note(sy.id, n, 't'); s2.lastStep = n; if (st.fix) s2.ask = { n: n, fix: true }; else if (s2.next === n) s2.next = null; }
          else delete s2.done[n];
          save(); sig = ''; render(INDX.state);
        });
        var lab = el('label', null, st.t); lab.htmlFor = cb.id;
        head.append(cb, lab);
        if (mine && mine.next === n) head.appendChild(el('span', 'help-who w-next', 'Next'));
        var who = st.cmd ? 'The printer does this' : st.hand ? 'By hand' : '';
        if (who) head.appendChild(el('span', 'help-who ' + (st.cmd ? 'w-printer' : 'w-hand'), who));
        li.appendChild(head);
        li.appendChild(el('p', null, typeof st.d === 'function' ? st.d(state) : st.d));
        // A step's photo. One that is not there yet is asked for once, not
        // at every redraw of the list: the step shows without it
        // A step's drawing (js/viz.js): where to put the magnet [EL-UI-023]
        if (st.art && window.IndxViz && window.IndxViz[st.art]) window.IndxViz[st.art](li.appendChild(el('div', 'help-art')));
        if (st.img && !noPhoto[st.img]) {
          var im = el('img', 'help-img'); im.src = 'img/help/' + st.img + '.jpg'; im.alt = st.t; im.loading = 'lazy';
          im.setAttribute('data-photo', st.img);
          im.addEventListener('error', function () { noPhoto[this.getAttribute('data-photo')] = true; this.remove(); });
          li.appendChild(im);
        }
        var heatTool = st.cmd && /\{t\}/.test(st.cmd) && noHeat(tool) && !sy.all;
        if (st.moves) li.appendChild(el('p', 'help-moves', 'Moves: ' + st.moves + (/\{t\}/.test(st.cmd || '') ? ' (T' + tool + ')' : '')));
        var row = el('div', 'row');
        if (st.cmd) {
          var label = 'Run' + (/\{t\}/.test(st.cmd) ? ' for T' + tool : '');
          var ran = function () {
            note(sy.id, n, 'r'); ses.lastStep = n;
            if (st.check) { var r0 = CHECKS[st.check](tool); ses.snap[n] = r0 ? r0.key : null; }
            if (ses.next === n) ses.next = null;
            if (st.ask) ses.ask = { n: n, q: st.ask };
            else if (st.fix && !st.check) ses.ask = { n: n, fix: true };
            save(); sig = ''; render(INDX.state);
          };
          var b;
          if (st.stop || st.confirm || NOASK.test(st.cmd)) { b = el('button', st.stop ? null : 'primary', label); b.type = 'button'; INDX.confirmClick(b, function () { INDX.run(cmdFor(st)); ran(); }); }
          else { b = el('button', 'primary', label); b.type = 'button'; b.setAttribute('data-cmd', cmdFor(st)); b.addEventListener('click', ran); }
          if ((printing && st.moves !== 'Nothing') || (paused && !st.pause && st.moves !== 'Nothing')) { b.disabled = true; b.title = paused ? 'Not while the print is paused' : 'Not during a print'; }
          if (heatTool) { b.disabled = true; b.title = 'T' + tool + ' has no heating'; }
          row.appendChild(b);
          if (st.after) { var ab = el('button', null, st.afterLabel); ab.type = 'button'; ab.setAttribute('data-cmd', st.after); row.appendChild(ab); }
        }
        if (st.tab) row.appendChild(btn('Open the ' + $(st.tab).textContent.trim() + ' tab', function () { note(sy.id, n, 'r'); if (st.fix) { ses.ask = { n: n, fix: true }; ses.lastStep = n; save(); } $(st.tab).click(); window.scrollTo(0, 0); var at = st.at && $(st.at); if (at) { if (INDX.reveal) INDX.reveal(at); at.scrollIntoView({ block: 'start' }); } }));
        if (st.hand && (st.ask || st.fix) && !(mine && mine.done[n])) row.appendChild(btn('Done', function () { cb.checked = true; cb.dispatchEvent(new Event('change')); if (st.ask) { ses.ask = { n: n, q: st.ask }; save(); sig = ''; render(INDX.state); } }));
        if (st.jump) row.appendChild(btn('Go there', function () { note(sy.id, n, 'r'); go(sy.id, 'sym:' + st.jump); sig = ''; render(INDX.state); }));
        if (st.link) { var a = el('a', 'shop-link', st.link[0]); a.href = st.link[1]; a.target = '_blank'; a.rel = 'noopener'; row.appendChild(a); }
        if (row.childNodes.length) li.appendChild(row);
        if (heatTool) li.appendChild(el('p', 'help-moves', 'T' + tool + ' is a tool without heating: pick a tool with heating for this step.'));

        // its result, and the question that follows it
        if (mine && mine.result && mine.result[n]) li.appendChild(el('p', 'help-result', mine.result[n]));
        if (mine && mine.snap && n in mine.snap) li.appendChild(el('p', 'help-moves', 'Waiting for the result…'));
        if (mine && mine.ask && mine.ask.n === n) {
          var q = mine.ask, qr = el('div', 'row help-ask');
          if (q.fix) {
            qr.appendChild(el('span', null, 'Is it fixed now?'));
            qr.appendChild(btn('Yes', function () { delete ses.ask; fixed(sy.id, n); sig = ''; render(INDX.state); }, 'primary'));
            qr.appendChild(btn('No', function () { delete ses.ask; ses.log.push([n, 'n']); var nx = n + 1; while (nx < sy.steps.length && sy.steps[nx].jump) nx++; ses.next = nx < sy.steps.length ? nx : null; save(); sig = ''; render(INDX.state); }));
          } else {
            qr.appendChild(el('span', null, q.q[0]));
            qr.appendChild(btn('Yes', function () { delete ses.ask; ses.log.push([n, 'y']); ses.lastStep = n; go(sy.id, q.q[1]); sig = ''; render(INDX.state); }, 'primary'));
            qr.appendChild(btn('No', function () { delete ses.ask; ses.log.push([n, 'n']); ses.lastStep = n; go(sy.id, q.q[2]); sig = ''; render(INDX.state); }));
          }
          li.appendChild(qr);
        }
        ol.appendChild(li);
      });
      det.appendChild(ol);
      box.appendChild(det);
    });
    if (scrollTo) { var t = $('help-' + scrollTo); scrollTo = null; if (t) t.scrollIntoView({ block: 'start' }); }
    else if (ses && !ses.over && ses.next != null) { var nx = document.querySelector('#help-' + ses.id + ' .help-next'); if (nx && nx.getBoundingClientRect().top > window.innerHeight) nx.scrollIntoView({ block: 'center' }); }
  }

  // From a notification or another tab: open that problem, with its tool picked
  INDX.help = {
    show: function (id, t) {
      if (!BY[id]) id = 'klipper';
      if (t != null && allTools().indexOf(+t) >= 0) { tool = +t; picked = true; }
      open[id] = true; query = ''; $('help-search').value = ''; sig = '';
      render(INDX.state);
      var e = $('help-' + id);
      if (e) e.scrollIntoView({ block: 'start' });
    },
    // the problem a message points to, or null
    match: function (text) { var e = matchError(text); return e ? e.sym : null; }
  };
  // The support log (indx_clog) through Moonraker's own file API (the logs
  // root): a copy for the tester to share as they like, nothing is uploaded
  function logDl(state) {
    var lg = (state.indx_clog || {}).log, any = !!(lg && +lg.bytes > 0), dl = $('help-log-dl');
    dl.hidden = !any;
    if (any) { dl.href = INDX.mr.httpBase() + '/server/files/logs/' + encodeURIComponent(lg.file); dl.setAttribute('download', lg.file); }
    if (!lg) { if (!$('help-log-msg').querySelector('.full-note')) INDX.fullNote($('help-log-msg'), 'The support log keeps every print, setup step, error and the machine health on the printer, ready to share.'); }
    else $('help-log-msg').textContent = any ? '' : 'Nothing in the support log yet: it fills as the printer starts, prints and runs setup steps.';
  }
  // The support bundle (indx_data, INDX_SUPPORT_BUNDLE): one zip in the logs
  // root, redacted on the printer; the newest one is offered for download.
  // The same buttons sit on the Help tab and in Settings, Support log
  function bundleUi(pre) {
    var go = $(pre + '-bundle-go');
    if (!go) return function () {};
    go.addEventListener('click', function () { INDX.run('INDX_SUPPORT_BUNDLE'); });
    return function (state) {
      var d = state.indx_data, b = d && d.bundle, dl = $(pre + '-bundle-dl'), msg = $(pre + '-bundle-msg');
      var printing = /^(printing|paused)$/.test((state.print_stats || {}).state || '');
      go.disabled = !d || printing || !!(b && b.busy);
      go.title = printing ? 'After the print: making it reads and packs several MB.' : '';
      dl.hidden = !(b && b.file && !b.busy);
      if (b && b.file) { dl.href = INDX.mr.httpBase() + '/server/files/logs/' + encodeURIComponent(b.file); dl.setAttribute('download', b.file); }
      var t = !d ? '' : b && b.busy ? 'Making the bundle...' : b && b.error ? 'Could not make it: ' + b.error : b && b.file ? b.file + ', ' + Math.max(1, Math.round(+b.bytes / 1024)) + ' kB' : '';
      if (!d) { if (!msg.querySelector('.full-note')) INDX.fullNote(msg, 'A support bundle packs the support log, the settings and the Klipper and Moonraker logs into one file, with network and personal values taken out.'); }
      else if (msg.textContent !== t) msg.textContent = t;
    };
  }
  var bundleHelp = bundleUi('help'), bundleSet = bundleUi('tele'), bundleTop = bundleUi('top');
  // The same from the header's button and the footer's link, on every tab:
  // a panel under the header, as the notifications open. INDX Macros has no
  // bundle module: the panel says what to send instead [EL-UI-040]
  var bpanel = $('bundle-panel'), bbtn = $('bundle-btn');
  function bundleShow(on, from) {
    if (!bpanel) return;
    bpanel.hidden = !on;
    bbtn.setAttribute('aria-expanded', on ? 'true' : 'false');
    if (on) {
      if (from === 'foot') window.scrollTo(0, 0);
      bpanel.focus();
    } else if (from) (from === 'foot' ? $('foot-bundle') : bbtn).focus();
  }
  if (bpanel) {
    bbtn.addEventListener('click', function () { bundleShow(bpanel.hidden, null); });
    $('foot-bundle').addEventListener('click', function () { bundleShow(true, 'foot'); });
    $('bundle-close').addEventListener('click', function () { bundleShow(false, 'top'); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !bpanel.hidden) bundleShow(false, 'top'); });
  }
  function bundleMacros(state) {
    var m = $('top-bundle-macros');
    // connected (Klipper's status is in) and no indx_data
    if (m) m.hidden = !!state.indx_data || !state.print_stats;
  }
  // ---- what the log shows [EL-DATA-016] ----
  // The support report's counts, made on the printer (INDX_SUPPORT_REPORT,
  // klipper_extras/indx_report.py) and read from logs/indx_report.json. The
  // page only draws them: every number was counted there. A count is no
  // cause: a row opens the problem its message points to, nothing more.
  var REP_AGAIN_MS = 10 * 60000;                        // the interface asks for a fresh count this often at most
  var REP_PASTE = 1900;                                 // characters: one chat message
  var REP_TRIED = 700;                                  // of them, what was tried here at most
  var REP_RETRY_MS = 60000;                             // after a read that failed, or a count the printer stopped
  var rep = null, repAt = 0, repTried = 0, repAsked = 0, repWant = true, repFail = 0, repNewer = false, repSig = '';
  // the printer's clock, as the copied report and a bundle's REPORT.md have it
  function repWhen(at) {
    if (at == null) return '?';
    var o = { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' };
    if (rep && rep.utc != null) { o.timeZone = 'UTC'; at += rep.utc; }
    return new Date(at * 1000).toLocaleString([], o);
  }
  function repLoad(file, at) {
    repTried = at;
    fetch(INDX.mr.httpBase() + '/server/files/logs/' + encodeURIComponent(file) + '?t=' + at, { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) { repFail = 0; repNewer = !(d && d.v === 1); rep = repNewer ? null : d; repAt = at; repSig = ''; repUi(INDX.state); },
        function () { repFail = Date.now(); repSig = ''; repUi(INDX.state); });
  }
  function repRow(r) {
    var li = el('li', 'help-rep-row'), head = el('div', 'help-rep-head');
    head.appendChild(el('span', 'help-rep-n', r.n + 'x'));
    head.appendChild(el('span', 'help-rep-when', r.n > 1 ? 'last ' + repWhen(r.last) + ', first ' + repWhen(r.first) : repWhen(r.last)));
    if (r.tools && r.tools.length) head.appendChild(el('span', 'help-who', (r.named ? 'names ' : 'on the head: ') + r.tools.map(function (t) { return 'T' + t; }).join(' ')));
    li.appendChild(head);
    li.appendChild(el('p', 'help-rep-text', (r.label ? '[' + r.label + '] ' : '') + r.text));
    var m = matchError(r.text);
    if (m && BY[m.sym]) li.appendChild(btn('Open: ' + BY[m.sym].title, function () { INDX.help.show(m.sym, r.tools && r.tools.length === 1 ? r.tools[0] : null); }, 'linkish'));
    return li;
  }
  function repList(rows) {
    var ul = el('ul');
    rows.forEach(function (r) { ul.appendChild(repRow(r)); });
    return ul;
  }
  function repUi(state) {
    var card = $('help-rep');
    if (!card) return;
    var d = state.indx_data, r = d && d.report, rows = $('help-rep-rows'), msg = $('help-rep-msg'), go = $('help-rep-go'), cp = $('help-rep-copy');
    // INDX Macros has no module that counts: it says what to send instead.
    // A full install whose Klipper still runs the module from before an update has none either
    if (!d || !r) {
      go.hidden = cp.hidden = true;
      card.hidden = !!d;
      if (!d && state.print_stats && !rows.querySelector('.full-note')) {
        INDX.fullNote(rows, 'The printer counts the stops in its INDX log here, each with the problem it points to. On INDX Macros: send klippy.log with your question and say what you have tried.');
      }
      return;
    }
    card.hidden = false;
    go.hidden = false;
    var printing = /^(printing|paused)$/.test((state.print_stats || {}).state || ''), shown = !$('panel-help').hidden;
    if (shown && r.file && r.at && !r.busy && (r.at !== repTried || (repFail && Date.now() - repFail > REP_RETRY_MS))) repLoad(r.file, r.at);
    var idle = !printing && (state.webhooks || {}).state === 'ready' && (state.idle_timeout || {}).state !== 'Printing';
    // a count the printer stopped because it got busy is asked for again, sooner
    var stopped = /got busy/.test(r.error || '');
    if ((repWant || stopped) && shown && idle && !r.busy && INDX.mr.connected && Date.now() - repAsked > (stopped ? REP_RETRY_MS : REP_AGAIN_MS)) {
      // the interface's own call, once for each time the tab is opened: quiet, and
      // the printer makes none when it is busy or has a fresh one
      repWant = false;
      repAsked = Date.now();
      INDX.mr.call('printer.gcode.script', { script: 'INDX_SUPPORT_REPORT QUIET=1' }).catch(function () {});
    }
    go.disabled = printing || !!r.busy;
    go.title = printing ? 'After the print: nothing is read from the log while it runs.' : '';
    cp.hidden = !(rep && rep.brief);
    var s = JSON.stringify([repAt, r.busy, r.error, printing, repNewer, repFail > 0, rep && rep.made]);
    if (s === repSig) return;
    repSig = s;
    var counted = rep ? 'Counted ' + repWhen(rep.made) + (rep.from != null ? ', from the log of ' + repWhen(rep.from) + ' to ' + repWhen(rep.to) : '') + '.' +
      (rep.utc != null ? ' Times are the printer\'s clock.' : '') : '';
    msg.textContent = r.busy ? 'Counting the log...'
      : r.error ? ('Could not count it: ' + r.error + ' ' + counted).trim()
      : repNewer ? 'This count was made by a newer INDX than this page: reload the page.'
      : repFail ? ('Could not read the count from the printer. ' + counted).trim()
      : rep ? counted + (printing ? ' Counted again after the print.' : '')
      : printing ? 'Counted after the print: nothing is read from the log while it runs.' : '';
    rows.textContent = '';
    if (!rep) return;
    var st = rep.stops, er = rep.errors;
    if (!st) rows.appendChild(el('p', null, 'The stops could not be counted. The support bundle has the log itself.'));
    else if (st.rows.length) {
      rows.appendChild(repList(st.rows));
      if (st.more) rows.appendChild(el('p', 'hint', 'And ' + st.more + ' more different stop message' + (st.more === 1 ? '' : 's') + ', older than these. The report in a support bundle lists more.'));
    } else {
      rows.appendChild(el('p', null, rep.from == null ? 'The INDX log is empty: it fills as the printer starts, prints and runs setup steps.' : 'No stop in the log.'));
      if (er && er.rows.length) {
        rows.appendChild(el('p', 'hint', 'The newest error lines:'));
        rows.appendChild(repList(er.rows.slice(0, 3)));
      }
    }
  }
  $('help-rep-go').addEventListener('click', function () { repAsked = Date.now(); INDX.run('INDX_SUPPORT_REPORT'); });
  // the count in a few lines (made on the printer too), with what was tried here
  $('help-rep-copy').addEventListener('click', function () {
    var m = $('help-rep-copy-msg'), t = ((rep && rep.brief) || '').replace(/\s+$/, ''), tl = triedLines();
    if (tl.length > 9) tl = tl.slice(0, 2).concat(['- (' + (tl.length - 8) + ' earlier steps left out)'], tl.slice(-6));
    // what was tried stays whole: the count gives up its last lines for it
    var tail = tl.length ? '\n\n' + tl.join('\n').slice(0, REP_TRIED) : '', bl = t.split('\n'), cut = false;
    while (bl.length > 2 && bl.join('\n').length + tail.length > REP_PASTE - 4) { bl.pop(); cut = true; }
    if (cut && /^\d+x  /.test(bl[bl.length - 1])) bl.pop();       // a count is not left without its message
    t = '```\n' + bl.join('\n') + (cut ? '\n...' : '') + tail + '\n```';
    (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function () { m.textContent = 'Copied: paste it with your question.'; },
      function () {
        var a = $('help-ticket-text');
        $('help-ticket-out').hidden = false;
        a.value = t; a.select();
        m.textContent = 'Selected below: copy it with Ctrl+C.';
      });
  });
  $('tab-help').addEventListener('click', function () { repWant = true; setTimeout(function () { repSig = ''; repUi(INDX.state); }, 0); });

  INDX.onStatus(render);
  INDX.onStatus(repUi);
  INDX.onStatus(logDl);
  INDX.onStatus(bundleHelp);
  INDX.onStatus(bundleSet);
  INDX.onStatus(bundleTop);
  INDX.onStatus(bundleMacros);
})();
