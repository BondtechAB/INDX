# INDX Suite Patch Notes (Beta)

Compared with the current public INDX release (INDX main).

> **Updating an open beta install?** What changed since the open beta opened: [Since the Open Beta Opened](docs/whats-new.md#since-the-open-beta-opened).

> **Beta.** Items marked *(untested)* have not been tested in a print yet. <!-- EL-DOC-001 -->

> **The support log.** The printer keeps a log of every print, every setup step that runs, Klipper starts and shutdowns, errors and INDX notifications in `logs/indx_log.jsonl`, for troubleshooting and support tickets: forces the load cell measured (seating, extrusion), tool changes, setup progress, errors, and the INDX-related settings and calibration. No file names, network settings, passwords or tool names, and a random code instead of anything that identifies you. It stays on the printer and stays under 2 MB by condensing older prints. Download it from the Help tab (Still stuck?, with a note on what is in it) or from Settings, Support log, and share the file however you like (the Bondtech Discord, a support ticket). **Sharing it with Bondtech is opt-in**, and helps everyone: shared logs tune the default forces and clog limits, smooth out setup steps people get stuck on, speed up tool changes and tune wear warnings on many more machines (off until you turn it on there, or `INDX_SUPPORT_LOG SHARE=1`); the beta uploads nothing, so for now sharing means sending the downloaded file.

## Highlights

- **Print start that copes with any nozzle.** Until now, priming was left to you (a slicer purge line, a prime tower). INDX Suite adds a print start routine that primes, cleans and Z-checks every tool of the print on the bed, then re-zeroes Z with the cleaned first tool. It works from whatever state the tools were parked in (dirty, strung, retracted) and needs only the INDX load cell.
- **Every tool is checked before the first layer.** Each tool taps the Z homing spot after its prime and is compared with its saved Z offset. A tool that still touches more than 0.15 mm off after an extra clean pauses the print with a message saying what to look at, instead of printing a bad first layer.
- **Z is defined by true contact.** `z_offset` now means the first-layer gap, with the measured trigger depth stored separately, so the first layer no longer depends on a value copied from another machine.
- **The seat check reads correctly again.** The seat reading counts from the empty-head calibration, not from the last tare, so it no longer reads near zero after a probe tap.

## Integrations and Upkeep *(untested on a print)*

- **Print preflight.** Before a print heats anything, the file's filament types, nozzle size and grams per tool (Moonraker's file metadata) are compared with the tools: an empty tool, the wrong material or nozzle, a tool without heating asked to extrude, a missing dock or too little filament left on a Spoolman spool stops the print at its first line; abrasive filament in a tool not marked abrasive, a nozzle that will pass its inspection limit, or a color or temperature far off is a warning. `INDX_PREFLIGHT` first in PRINT_START (the example has it); `INDX_PREFLIGHT_SKIP` lets the next print through; Settings sets stop, warn or off.
- **Phone notifications.** Clog findings, failed tool changes, a held print start, preflight stops, nozzles due for a check and wear go to the interface's bell and, when installed, to Mobileraker and to Moonraker's notifier (Telegram, Discord, ntfy and the rest of Apprise; add `remote_action` to its events). `INDX_NOTIFY` for your own macros.
- **Spoolman.** A tool's material, color and temperature fill in from its spool; the preflight checks the spool holds enough for the print.
- **Tool mapping at print start** *(untested on a print)*. Before anything heats, INDX compares the filament each slicer tool needs with what is loaded. When the tools fit in another order than the slicer numbered them, the print waits with a dialog: use INDX's mapping, print as numbered, or cancel. Two slicer tools that want the same filament can share one tool. Full install. See `docs/remap.md`.
- **Spool join** *(untested on a printer)*. With a runout sensor for each tool, a spool that runs out during a print is taken over by another tool with the same filament, at the point where the print stopped. Full install. See `docs/remap.md`.
- **Load several tools in one go** *(untested on a printer)*. Push the filament into each tool in its dock until it stops at the gears, then `INDX_LOAD_ALL` (or Load several tools in the INDX Suite interface's Filament card) loads them in turn, the reference tool last: each is picked up, heated, fed until the filament reaches the melt zone, primed and its tip shaped. A pickup that locks short of the release with the filament in its gears is expected and carried past by the load. This is now the recommended way to load, and the setup's filament step uses it.
- **A new tool is calibrated on its own** *(untested on a printer)*. After a new tool goes into a dock (`INDX_TOOL_NEW`, the INDX Suite interface's tool swap, or the lock force check finding a new tool), a dialog offers its Z offset and then its XY offset against the reference tool only, with every method the printer has: `CAL_Z` or `CAL_Z_LOADED`, the inductive XY sensor, the nozzle camera, or print and measure. `CAL_Z` and `INDX_CAL_Z` take `TOOLS=`.
- **Support bundle without print file names.** The ends of the Klipper and Moonraker logs in a support bundle show a code instead of each print or model file name, the same code for the same file.
- **Support report** *(untested on a printer)*. A support bundle opens with `REPORT.md`: one page of what its logs say, counted and sorted by fixed rules (stops and errors with their counts, the lines around the last stop, parks by time on the head, a row per tool, prints, setup, settings changed in the INDX Suite interface, Klipper's shutdowns and tracebacks). No cause, no advice, nothing the bundle's files do not hold. `klipper_extras/indx_report.py` makes it from any bundle on any computer with Python 3. See `docs/beta-data.md`.
- **What the Log Shows, on the Help tab** *(untested on a printer)*. With the full install, the Help tab of the INDX Suite interface lists the stops the support report counts in the INDX log, newest first, with how often each came and the tools it names; a row opens the problem its message points to. Copy the report (Still Stuck?) puts the counts in short on the clipboard with the steps tried, to paste where help is asked for. `INDX_SUPPORT_REPORT` counts on the printer, from the INDX log alone, when the printer is idle and never during a print; the interface only draws the result. See `docs/beta-data.md`.
- **Stopping a load, and a load into a loaded tool** *(untested on a printer)*. With the full install `INDX_STOP` ends a filament load that is running (`INDX_LOAD`, `INDX_LOAD_ALL`, `LOAD_FILAMENT`): after the pickup, in the heat-up or in the feed. The feed Klipper had already planned, a few seconds, still runs; once the filament is in, the load finishes. A load into a tool that has a material recorded is asked about first (`INDX_LOAD`: Unload first or Load anyway) or refused (`LOAD_FILAMENT`, `RELOAD=1` loads anyway; a macro of your own that loads into such a tool needs it). See `docs/using-indx.md`.
- **Wear trends.** Every pickup's seating and latch lock force are followed per tool against its first 20 pickups; a drift over 15 % is a notification to check the dock magnets, spring and latch. The baseline starts over by itself when the load cell is calibrated again or an ooze stopper is fitted or removed; pickups with frozen filament do not count for the lock force; `INDX_WEAR_RESET [TOOL=]` starts it over by hand.
- **At a glance.** The top of the Tools tab answers the everyday questions in one line each: the printer, the head, what needs attention, setup, calibration (how old the Z offsets are, what to measure again, the camera and probe checks), upkeep and system. Lines with nothing to say stay away; each opens where it is dealt with.
- **KlipperScreen menu.** An INDX menu for a touch screen (`klipperscreen/indx.conf`, linked and included by `install.sh`): change tool, park, load, unload, first layer, hot cleaning, machine checks, Troubleshoot and Setup sub-menus, and first layer and clog watch while printing. Tool actions open a dialog with a button per dock (`INDX_SCREEN_TOOLS`), which works in Mainsail and Fluidd too.
- **Hot cleaning by tapping the nozzle.** `INDX_CLEAN_ALL` brings every tool in turn to the cleaning spot and heats it; at the printer, 3 quick taps on the nozzle go to the next tool, 4 finish (part fan until under 60 °C, then `THEN=`, for example `CAL_Z`), 2 add 20 °C. The load cell tells taps from brushing; each pattern is acknowledged on the head LEDs. Some hand steps (a tool seated by hand, a dock measurement, loading from the INDX Suite interface) take 3 taps as their main button too. `INDX_CLEAN_NEXT`, `INDX_CLEAN_DONE` and the INDX Suite interface for anyone who does not tap; taps need the full install.
- **Part cooling in the setup and in Settings.** Which part cooling the head has (Bondtech INDX Radial or CPAP, another CPAP or blower, another fan, or none), asked in the hardware checks of `INDX_SETUP` and changeable in Settings; the support log records it with every print so cooling can be compared with print results. The heater model records which part cooling its fan term was measured with and asks to be calibrated again after a change. The hardware check reads the part fan's `off_below` from the config instead of asking. Without a part cooling fan INDX never sends `M106`: its cool-downs are passive and take longer (the messages say so), and the print start prime is off unless turned on in Settings (then the nozzle waits on the bed after each cleaning blob until it has cooled).
- **Park cooling (opt-in).** The part fan cools a parked tool's nozzle to a target set relative to the chamber temperature, with a floor per material above its glass transition (at most 20 s by default), so less heat creeps up while it is docked: in the dock after the tool is released, before the head moves away, or at a station (an ooze stopper) before the dock. Off by default; longer tool changes; every check unchanged. See `docs/park-cool.md`.
- **A shorter setup.** T0, seated by hand for the load cell calibration, stays on for the first home and the heater model (two hand actions fewer); a hot tool is never released into a hand: it is cooled to 70 °C first, no further, then asked again, and the dialog says it is still warm; the first home works from an empty head, T0 or another tool on it; the tool change test, latch homing and lock force run in one go after one question; with empty tools, Z offsets are tapped cold and XY follows at once, before any filament goes in (no cool-down wait); the bed soak comes last, unattended. A load cell calibration counts only once `SAVE_CONFIG` has written it. On a printer that has printed before, every tool is hot cleaned and its tip checked against the bed before the Z offsets (`INDX_CAL_CLEAN`, full install), and the trigger offset is measured again after it: plastic on a tip no longer ends up in the offsets. The setup counts what you do: 6 steps on a printer with two tools or more (answer two questions, slide the head onto T0, confirm the first home, slide it onto each other tool, choose the XY method, choose the filament and push it in), with the routines INDX runs by itself listed under each, so `INDX_SETUP` says "2 of 6 steps done" and `INDX_STATUS` keeps every routine's own mark. The heater model in the setup is the heater ramp only (short, so a used tool has little time to ooze); the part fan term takes typical values for your part cooling until the optional part fan tuning, now part of the bed soak step, measures it over the purge lane. See `docs/setup-streamline.md`.
- **Health check reminder.** Every 50 000 tool changes, 500 print hours or 30 days, whichever comes first (each set in Settings), a notification with the machine checks and one tool cycle. These are starting points: shared support logs will show where they typically meet.
- **Troubleshooter that follows the results.** 22 problems, now including oozing at tool changes (with extrusion multiplier calibration), poor overhangs and bridges, a blob of plastic around the nozzle, collisions and layer shifts, a held print start, a preflight stop, toolboard disconnects, one tool under- or over-extruding, heating, the nozzle camera, nozzle wear after abrasive filament and recovering a paused print. Steps that measure (machine checks, a tool's Z, the prime flow check) and questions (did the latch open, do the pins line up) point to the step that follows. Clog findings, wear, a held print start, preflight stops, abrasive nozzle checks and Klipper error messages open the right problem with the right tool; a pasted error message finds it too. Each session (what was tried, what fixed it) goes into the support log, and Prepare a support ticket writes a summary to send with the log.
- **Backup and restore** of everything INDX has measured and set, or the tool library only.
- **Long prints on small hosts** *(untested on a print)*. What INDX keeps in memory no longer depends on the print's length (the clog watch's samples in fixed arrays, about 2 MB instead of 12), the clog watch reads the extruder's motion once per 0.1 s instead of once per sample, the start-up objects are kept out of Python's garbage collector (`gc_freeze`), and klippy.log gets one line per latch move instead of a 4 kB dump (`log_samples`, `verbose` in `[tmc_sg_log]`). `INDX_MEM` shows Klipper's memory and swap. Host stalls (Klipper's main loop 1.5 s or more late) are recorded with the memory at that moment, counted in the support log's print line and listed by `INDX_MEM`; a print that starts on a host short of memory gets one warning. docs/machine-and-host.md: Long Prints and Small Hosts (Raspberry Pi 3B).
- **Clog watch without false warnings** *(untested on a print)*. Force drops count only in steady extrusion (the speed constant for 150 ms), so pressure advance at every speed change no longer reads as a skipping extruder, and the push back of the filament after a purge station visit is no longer watched.
- **Toolhead firmware from the interface.** A Moonraker extension (`moonraker_extras/indx.py`) builds the INDX toolboard firmware from the printer's own Klipper and flashes it over USB, with Klipper stopped and started for you. Shown only where it works (Klipper/Kalico that can flash SAME5x, the build tools, the toolboard on USB). A notification says when the toolboard and Klipper versions differ.
- **Nozzle photos** with the camera, kept with the tool's record, to compare wear.
- **INDX updates itself.** `install.sh` links a git checkout into place and adds it to Moonraker's update manager; Settings shows the version and the changes waiting, Update INDX runs the update and links any new file, and a notification says when one is available. printer.cfg includes `indx/indx_includes.cfg`, so new macro files arrive with updates.
- **Telemetry** now has every tool change's park, pickup and total time with the latch lock force and the seat reading.

## Safety

Everything INDX Suite adds to keep the machine, the tools and the docks from harm. Items marked *(in development)* are not in this beta yet.

**Tool changes**
- **No driving into docks that were never measured.** A new `indx.cfg` ships with `docks_calibrated: False`: INDX then refuses tool changes, parking, and a G28 that would fetch T0, for every dock that has not been measured (`INDX_CAL_DOCK`). Each dock counts on its own, so measured docks can be used while others are still placeholders. To home before the T0 dock is measured, put T0 on the head by hand and run `INDX_SEAT_TOOL_BY_HAND TOOL=0`. `docks_calibrated: True` accepts every dock in `indx.cfg` as it is.
- **First contact with a new dock is slow.** The first pickup or park at a newly measured dock runs at 20 % speed and acceleration. `INDX_CAL_DOCK_CHECK` goes further: it drives up to 5 mm before the trigger line and lets you step in 1 mm at a time before a slow pickup.
- **Nothing destructive in one click.** Opening the latch by hand (`INDX_RELEASE_TOOL_BY_HAND`), forgetting the tool on the head (`INDX_FORGET_TOOL`) and zeroing every tool offset (`INDX_RESET_OFFSETS`) ask first and show the load cell reading; `CONFIRM=1` skips the question from the console.
- **Calibration steps check before they move.** Each setup step checks what it needs (homed, the right tool, an empty head that the load cell agrees is empty) and stops before any move if something is missing, with a button for the fix. After a restart in the middle of a step, nothing continues until you say what is on the head.
- **Safe camera route.** The nozzle camera moves go up, straight out to Y5, along X and straight in, never diagonally through the docks, and never below the bed + 0.2 mm. The camera reference is always taken with the reference tool (T0 unless changed with INDX_SET_REFERENCE), and the camera moves no longer set the gcode Z offset to 0 with another tool on the head (that used to end up in the global Z offset at the next tool change).
- **Dock clearance rule.** `clearance_y` must be at least `tool_clearance_depth` (default 26 mm: a stock tool needs 25 mm, plus 1 mm margin; deeper tool designs set more, on the Settings page or in `indx.cfg`) from the most protruding dock, on the side away from the docks. G28, `CHANGE_TOOL` and `PARK_TOOL` refuse to run otherwise and name the dock and the shortfall. The default `clearance_y` is `"auto"`, which resolves to 0.0 for the default dock positions (-26) and meets the rule.
- **Seat check after every pickup.** A pickup counts only when the latch clamped at the tool's spring force and the load cell shows the tool's preload, in the direction a seated tool pulls it, against an empty-head reading taken seconds before, so load cell drift doesn't matter. A failed pickup is never retried automatically (a pickup that touched the tool without clamping it can pull it partly out of its dock): it pauses a print (RESUME redoes the change) or stops, with the heater off. A failed pickup in sport or race mode switches to normal tool change speed, says so on the console and the display, and stays normal until you choose the mode again.
- **A tool that may still be on the head is never treated as gone.** If the latch clamped but the load cell reads too little, the reading points the wrong way, an empty tool's lock read more than 1.5 times its clamp (over-force), or a tool hangs loosely on the head, the tool stays recorded as on the head, so the next move parks it instead of driving a loaded head into another dock. Until someone has looked (`INDX_SEAT_TOOL_BY_HAND`, `INDX_RELEASE_TOOL_BY_HAND` or `INDX_FORGET_TOOL`), G28 Z, `CHANGE_TOOL` and `PARK_TOOL` refuse; this half-seated interlock survives a restart.
- **Misload stop.** Filament pushed into a docked tool's gears pushes against the latch before the clamp. The pickup then opens the latch again, leaves the tool in its dock and stops with what to do. Load filament with the tool on the head.
- **Latch homing that finds its stop in the wrong place is not trusted.** A stop further than `latch_home_band_mm` from where it should be (`latch_home_expect_mm`) leaves the latch position unknown; the next pickup homes it again in the dock and stops there if that one is off too.
- **No tool change in the first seconds after a restart.** Until INDX has restored its saved state (about 5 s), G28, `CHANGE_TOOL` and `PARK_TOOL` refuse with "INDX is still starting up" instead of acting on defaults.
- **Park check.** After a park the load cell must show the tool's preload gone. If it doesn't, the tool may still be on the head (or something heavy, like a blob from a detached print, is stuck to the nozzle): INDX stops with the heater off and keeps the tool recorded as on the head.
- **Latch protection.** The latch is opened exactly to its open position when its position is known, and further, with a latch homing afterwards, after a lock that needed a lot of force. A tool locked on cold, stuck filament is always released, and the latch motor doesn't skip against its stop. Retraction stays blocked until the latch is past its release point.
- **Heat is not cut mid-extrusion.** A tool change used to turn the heater off as soon as the command was read, while print moves queued before it could still be extruding. The heater now goes off at the park, once those moves have finished, with the nozzle raised and standing still.
- **No heat without a tool, or for tools without heating.** `M104`/`M109` refuse to heat with an empty head, and never heat a tool listed in `no_heat_tools` (pen, cutter, camera). Print start never primes such a tool. A slicer tool change with no temperature keeps the current one instead of going cold.

**Homing**
- **Z never stays "homed" at a guess.** Any failure during G28, including a failed T0 pickup, clears the provisional Z home, so the next Z move can't trust a made-up height.
- **G28 right after a restart** says "INDX is still starting up, try again in a few seconds" instead of failing on half-loaded state.
- **Z homing only with a tool that is proven on the head.** The homing seat check (`home_check_seat`) is on by default in a new `indx.cfg` and weighs once the load cell is calibrated. A tool that a stop kept recorded without proof must pass the push test or `INDX_CONFIRM_TOOL` before the next G28 Z, and a failed reference tool fetch inside G28 always stops.
- **A loaded bed mesh can't block homing.** With Z not homed, G28 drops the mesh first (it has no valid reference then).
- **Capped Z home** (with the eddy scanner): the load cell home stops 0.5 mm past where the scanner says the touch should be, so an empty head can't drive into the bed.

**Print start**
- **Something on the bed stops the print start.** A tap that touches well above the bed while the tool's other tap reads normal means an object on the bed: the heater goes off and the print waits.
- **Every tool is Z-checked before the first layer** (see Highlights); a tool that's still off after an extra clean pauses the print.

**Alerts**
- **Display alerts.** Warnings that are dangerous to ignore (`! ...`: a tool that may still be on the head, an object on the bed, a failed homing, docks too close) and moments when you need to act (`> ...`: a dirty nozzle, a held print start waiting for RESUME) also show as `M117` messages on the printer display. Routine messages stay in the console. An INDX alert clears itself after the next good pickup, G28 or RESUME, and never clears your own `M117` text.

**In development**
- **Latch lock watched to the end of its move.** Needs a change in Kalico; then the lock's maximum travel can come down. *(in development)*

## New

- **Race mode** *(untested)*. `MODE_RACE`: tool changes at full speed with the slow safety checks off (no seat check, no park check, no latch homing after a park, a fixed lock instead of the sensed one). A missed pickup or park is not noticed and can crash into a dock or the print, so it warns every time it is turned on, on the console, in the dialog and in the INDX Suite interface, and `INDX_STATUS` shows a warning while it is on. G28, calibrations and tests always run every check; a failed pickup or any stop switches back to normal. See docs/machine-and-host.md, Tool Change Speed Modes.

### Setup and Calibration

| Macro | What it does |
|---|---|
| `INDX_SETUP` | The front door: what is done, what is next and why, the next step as a button. Resumes safely after an interrupted step. |
| `INDX_STATUS` | Every setup item with a word tag (`[ok]`, `[ ]`, `[redo]`, `[STOP]`), the head and the first-layer numbers. `DETAIL=1` adds the tool offsets. Replaces `TOOL_STATUS`, `INDX` and `CAL_CHECK_OFFSETS`. |
| `INDX_SETUP_REDONE` | INDX notes which release a setup was made with (`INDX_STATUS DETAIL=1` shows it). When a release changes what a setup has to contain, it says so at the start, in `INDX_STATUS` and at the print start; run the setup steps again and confirm with this command. Nothing is refused or erased. |
| `INDX_CAL_DOCK TOOL=n` | Measures a dock with the tool placed by hand (`INDX_DOCK_MEASURE`), checks it and saves it on Save. No copying into `indx.cfg`, no RESTART. |
| `INDX_CAL_DOCK_CHECK TOOL=n` | Slow, stepwise first approach to a dock. |
| `INDX_SET_CLEARANCE` | `clearance_y` from the docks (`AUTO=1`) or a checked number, without editing a file. |
| `INDX_TEST_ALL_TOOLS` | Picks up and parks every tool, at 20 % speed the first time (was `TC_CYCLE_ALL`). |
| `INDX_CAL_TRIGGER` | Measures the load cell trigger offset and saves it (the planned `MEASURE_TRIGGER_OFFSET`). |
| `INDX_CAL_SOAK BED=` | Soak curve for one bed temperature, saved; the example `PRINT_START` uses it when `SOAK=` is not given. |
| `INDX_CAL_Z` | Asks whether the tools are loaded and runs `CAL_Z` or `CAL_Z_LOADED`, then shows old and new offsets with Save. |
| `INDX_CAL_LOADCELL`, `INDX_CAL_HEATER`, `INDX_CAL_HARDWARE`, `INDX_LOAD`, `INDX_CAL_XY` | The other setup steps, each with dialogs. |
| `INDX_SET_TOOL_OFFSET TOOL=n` | XY offset by hand with +/- buttons (for the print-and-measure method). |
| `INDX_FIRST_LAYER` | One knob for the first layer: changes only your trim, never the print start re-zero, and says when a babystep gets kept. `SAVE=1` saves the trim, `BAKE=1` moves the saved trim into `z_offset`. |
| `INDX_JOG` | Jog with buttons; no X moves inside the dock row, only 0.1 mm steps near a dock. |
| `INDX_STOP`, `INDX_HELP`, `INDX_NOZZLE_CHANGED TOOL=n` | Stop a calibration loop; list the commands; mark a tool's offsets for redo after a nozzle swap. |
| `INDX_CAM_*` | Nozzle camera: go, nudge, focus step, set reference, save tool, leave. |

**Where you can do it.** Every step works from the console, from dialogs in Mainsail, Fluidd and KlipperScreen (action:prompt, each choice also printed as a command), from the printer display (optional `indx_menu.cfg`), and from the new INDX Suite interface (`web/`). The interface is static files served next to Mainsail or Fluidd and talks only to Moonraker and the camera; it includes the nozzle camera with auto-calibration. See `docs/web-page.md` and `docs/accessibility.md`.

**Measured, shown, saved.** Results are shown with their checks and the old value, then saved into `variables.cfg` on Save and used at once. Measured docks (`t<n>_dock_x`, `t<n>_dock_y`) win over `indx.cfg`.

### Print Start

| Macro | What it does |
|---|---|
| `PRIME_GRID TOOLS= FIRST= TEMP=` | The print start routine: for every tool of the print, `PRIME_CLEAN` then a Z check against its saved offset, one extra clean if a tap disagrees, pause if it still does. The first tool is done last, re-zeroes Z and gets a short re-prime at print temperature, ready to print. `TEMPS=` takes a temperature per tool number. |
| `PRIME_CLEAN TEMP=` | One prime and clean: two load cell taps where it will coast and wipe, a slow descent to the bed while heating, refill of whatever the tool was left retracted by, a flow check that is also the prime, an overfilled cleaning blob, a coast hugging the bed until the nozzle is below 160 °C, cooling to 70 °C, and a cold wipe that shears off the film the coast leaves on the nozzle face. Heights come from its own taps, not from the mesh. |
| Flow check (inside `PRIME_CLEAN`) | Extrudes 6 mm of filament along a short line at Z0.3 and reads the extrusion force on the load cell. A starved nozzle (filament short of the melt zone) is fed 10 mm more and retried up to five times, then the print pauses with a message. A starved nozzle taps exactly like a full one, so this is the only way to catch it before printing. |
| `PRIME_LINE TEMP= X= Y=` | Short re-prime at print temperature: refill, purge spread over 6 mm, 10 mm line. |
| `INDX_PRIME_TEST [TEMP=]` | A prime test by hand: `PRIME_CLEAN` for the tool on the head in its own purge lane slot, at its filament's print temperature. The Help tab and the display menu use it. |
| `PRINT_TOOLCHANGE NEXT= TEMP= [RETRACT=]` | Slicer tool change: turns the outgoing tool's heater off, records its retraction, and at each tool's first pickup on the first layer re-primes it in its own purge slot. On the first layers it also keeps the nozzle above the purge blobs (`clear_z`, 1.7 mm) while crossing a front purge lane and drops to print height only behind it. After every tool change it leaves the nozzle `z_hop` (indx.cfg) above the height the change started at, so the travel back to the part starts high. Later tool changes heat and go, as before. |
| `M104` (wrapper) | A slicer's `M104 T<n>` for a tool that is not on the head is ignored instead of stopping the print (Klipper has no extruder for it; INDX heats each tool at pickup). PrusaSlicer sends these at the second layer when a filament's temperature changes. If your printer.cfg overrides `M109`, make it skip a `T` that is not the active tool too, or it waits forever for a heater that is not set. |
| `TOOL_Z_MEASURE [MODE=check\|zero]` | Taps the Z homing spot with the active tool and judges it against its saved Z offset. |
| `ZERO_Z_ACTIVE_TOOL` | Re-zeroes Z with the active tool by folding the error into the INDX global Z offset. No `SET_KINEMATIC_POSITION`, no `[force_move]`. |
| `ZERO_Z_CLEAR` | Takes the re-zero back out before the next G28 (PRINT_START and PRINT_END), leaving any user trim alone. |

**Purge lane.** All print start purging happens in 80 x 3 mm slots along one edge of the bed, one slot per tool of the print, laid out automatically from your `[stepper_x]` / `[stepper_y]` limits. A one-tool print uses one slot in the corner; four tools on a 350 mm bed fit in a single 3 mm row at the bed edge (the front 6 mm of the bed, including a spare). Slots in the scanner's path during tool pickups are skipped. The console reports how much of the bed edge to keep free. *(tested without a print; not yet used in a real print)*

**Opt-out.** `variable_prime_enabled: False` in `indx.cfg`, or `PRINT_START ... PRIME=0` for one print, skips the bed prime for users who prefer their own purge. `PRIME_GRID` then only picks up and heats the first tool.

**Retraction tracking.** The slicer's tool change retraction (`PRINT_TOOLCHANGE`) and the end-of-print retraction (`PRINT_END`) are recorded per tool and pushed back at the next prime, so the prime is a full prime and not just a refill. `LOAD_FILAMENT` clears it.

### Calibration and Self-Checks

| Macro | What it does |
|---|---|
| `CAL_Z_LOADED [LOADED=] [TEMP= \| TEMPS=]` | Z offsets for tools with filament loaded. `CAL_Z` is for empty, clean tools; this one primes and cleans each loaded tool first, so the offsets are measured in the same tip condition the print start checks them in. T0 taps first and last, and the drift in between is interpolated out. |
| `SOAK_CURVE TARGET=<bed C>` | Measures how long your bed must soak before homing: heats from cold and taps the Z homing spot about once a minute until the contact stops moving, then reports the soak time to use. `SOAK_CURVE_STOP` ends it early. Load cell only. |

## Changed

- **Renamed commands** (the old names still work and say what the command is called now): `TOOL_STATUS`, `INDX` and `CAL_CHECK_OFFSETS` to `INDX_STATUS`; `CALIBRATE_LOAD_CELL` and `CALIBRATE_LOAD_CELL_APPLY` to `INDX_CAL_LOADCELL` and `INDX_CAL_LOADCELL_FINISH`; `MANUAL_TOOL_SEAT`, `MANUAL_TOOL_REMOVE`, `MANUAL_TOOLHEAD_RESET` to `INDX_SEAT_TOOL_BY_HAND`, `INDX_RELEASE_TOOL_BY_HAND`, `INDX_FORGET_TOOL`; `RESET_TOOL_OFFSETS` to `INDX_RESET_OFFSETS`; `TC_CYCLE_ALL` to `INDX_TEST_ALL_TOOLS`; `CAL_SET_DOCK_Y` and `READ_DOCK_POSITION` to `INDX_CAL_DOCK_Y_HERE` and `INDX_CAL_DOCK_X_HERE`; `CAL_ONE_SET_CAMERA_REF`, `CAL_TWO_PREP_TOOL_CAL`, `CAL_THREE_SAVE_XY_OFFSET` to `INDX_CAM_SET_REF`, `INDX_CAM_GOTO`, `INDX_CAM_SAVE_TOOL`. The release, forget and reset commands now ask first.
- **`Z_OFFSET_APPLY_PROBE`** leaves the print start re-zero shift out of `z_offset`; running `ZERO_Z_CLEAR` first is no longer needed.
- **`CAL_Z`** keeps its working state in memory instead of the `v2z_*` saved variables, shows its progress, stops with `INDX_STOP`, and takes `SAVE=ask` (and `CAL_Z_LOADED` too).
- **Every user macro** has a description saying what it does, what it needs, what moves and what it saves.

- **`z_offset` is the first-layer gap.** G28 sets Z where the load cell trigger fires, which is past true contact. That depth is now stored on its own (`_LOADCELL_TRUE`, `variable_trigger_offset`, -0.07 by default), <!-- EL-DOC-003 --> and `[load_cell_probe] z_offset` minus it is the gap between Z0 and the bed. Tune the first layer with `z_offset` as before; the docs explain what the number means.
- **Seat reading.** The homing seat check, `TOOL_STATUS` and `MANUAL_TOOL_SEAT` count from the empty-head calibration in printer.cfg (`reference_tare_counts`) instead of from the last tare. Before, any probe tap re-tared the cell and the seat check read near zero with a tool seated. `home_check_seat` is now on by default in a new `indx.cfg` and weighs only once the load cell is calibrated; an upgraded `indx.cfg` keeps the setting it had (INDX main's `seat_check_enabled`).
- **Runtime load cell tare (optional).** With `lc_tare_cmd` set, INDX re-zeroes the load cell reference with the tool seated right before the G28 Z tap, and after a pickup when the seated reading is more than 500 g off the reference, so the force safety window follows each tool's latch preload. Needs a Kalico from October 2026 or later (update Kalico) with the runtime reference tare (`LOAD_CELL_CALIBRATE TARE=TRUE`); empty by default.
- **`LOAD_FILAMENT`** marks the tool as fully primed (nothing left for the next prime to refill).
- **`INDX_FILAMENT_PRESET RESET=1`** restores the default presets again (it stopped with `Unable to parse ... as a literal`); a failed reset in the INDX Suite interface says why next to its button.
- **`PRIME_CLEAN` on a gantry not levelled** runs its heat-up, flow check line and blob 0.3 mm over the bed when that is higher than Z0 says, instead of at Z0.3: a cold tap at the line's start and the coast tap past its end bracket the line, and it runs over the higher one (an empty tool too).
- **RESUME and a cold tool.** A tool changed by hand while a print is held keeps the held change for RESUME to redo (it heats); a resume of any other pause heats the tool on the head to its target and waits, or refuses while its heater is off and the nozzle is cold.
- **Clog watch after a pickup.** Force drops whose peak is at or below the resting force, and drops in the first 3 s of extrusion after a pickup whose lock stopped on the filament in the cooled nozzle (nearly every pickup of a loaded tool in a print), no longer make a "sign of skipping" finding; they are counted in the INDX log (`held_back`) and in the support report.
- **Park record.** Each park in the INDX log carries the latch driver's temperature (TMC2240, Klipper's reading of the last second; none while the motor is off), and the support report shows it with a stop and the latch current once.
- **`CAL_Z_LOADED` with empty tools** stops before anything heats or moves when a tool it would prime is recorded empty (its last record said so; a tool never recorded gets a note and the run goes on), and says how to run it (`LOADED=`, `EMPTY=1`, or `CAL_Z` for the empty ones).
- **The RESUME and CANCEL_PRINT hook warnings** point to the lines to add in [Upgrading](docs/upgrading.md#your-pause-resume-and-cancel_print-macros), which now has them.
- **Support report:** `BlockingIOError: [Errno 11]` in klippy.log (a busy write to Klipper's terminal) is counted in its own row, not as a traceback.
- **Levelling with the scanner (off by default).** `INDX_SETTING MACRO=_INDX_HOME_LEVEL VAR=scanner_probe VALUE=<probe name>` levels the gantry with the scanner's rapid scan (`PROBE=` `METHOD=rapid_scan`) instead of load cell taps. Only a plain probe name is taken. The scanner page lists what to check first: a reading in range is used as it is.

## New Settings in `indx.cfg` (`TOOL_POSITIONS`)

| Setting | Default | Meaning |
|---|---|---|
| `lc_tare_cmd` | `""` | Load cell runtime tare command; empty disables it |
| `prime_enabled` | `True` | Print start bed prime on or off |
| `prime_corner` | `"front_right"` | Corner the purge lane starts from |
| `prime_bed_size` | `[]` | Bed size for the purge lane; empty reads the axis limits |
| `single_tool` | `False` | One tool, put on the head by hand, and no dock: no tool change, no move to a dock, and a setup without the dock steps. Set it with `INDX_SINGLE_TOOL` or in the INDX Suite interface, not by hand. See [A Single Tool, No Dock](README.md#a-single-tool-no-dock) |
| `docks_calibrated` | `False` | While `False`, a dock must be measured (`INDX_CAL_DOCK`) before tool changes, parking or a G28 use it. `True` accepts every dock in `indx.cfg` (a missing setting counts as `True`) |
| `clearance_y` | `"auto"` | The most protruding dock plus `tool_clearance_depth`, following measured docks. A fixed number is also accepted |
| `tool_clearance_depth` | new, `26.0` | The distance from the dock sitting furthest in Y+ to the clearance line (stock tool 25 mm plus 1 mm margin). Deeper tool designs set more; also on the Settings page |
| `prime_margin_enabled` | `False` | Keep the purge lane away from the bed edges (opt-in: it takes more of the bed) |
| `prime_margin` | `15` | mm between the bed edges and the purge lane, when enabled |
| `prime_area` | `[]` | `[x_min, y_min, x_max, y_max]` keeps the purge lane inside that rectangle instead of the bed |
| `prime_near_print` | `True` | The purge lane next to the print when the gcode defines its objects (`EXCLUDE_OBJECT_DEFINE`) |
| `prime_print_gap` | `10` | mm between that lane and the print |
| `home_check_seat` | `True` | Homing seat check (INDX main's `seat_check_enabled`; an upgraded file keeps its value) |

You do not add these by hand. `install.sh` and the INDX Suite interface's Updates repair bring an existing `indx.cfg` up to the new template with your values in it, after a backup next to it (`indx.cfg.before-v1-<date>`):

- every setting you had keeps its value, and settings new to INDX Suite get the default above;
- `seat_check_enabled` becomes `home_check_seat` and `seat_min_force_g` becomes `home_min_force_g` (INDX Suite checks pickups against it), with their values;
- `seat_empty_max_g` and `park_min_change_g` are no longer used: they move to a commented block at the end of the file with their old values;
- your tools stay as you have them (more or fewer dock pairs and `T<n>` macros), and options or sections of your own are kept.

A file that already has every setting is left as it is. To see what would change first: `python3 ~/INDX-Suite/tools/indx_migrate.py --dry-run ~/printer_data/config/indx/indx.cfg`.

## Upgrading From the Current Release

1. **Install and includes.** Run `install.sh` from the INDX checkout (README, Install and upgrade). Then replace the old INDX includes in printer.cfg (`indx-tc-macros.cfg`, `indx-cal.cfg`, `homing.cfg` one by one) with `[include indx/indx.cfg]` and `[include indx/indx_includes.cfg]`, which includes every macro file and gets new ones with updates. With a printer display, also `[include indx/indx_menu.cfg]` (Klipper refuses its menu sections without a `[display]`). The full install adds `[indx_clog]`, `[indx_preflight]`, `[tmc_sg_log]` (with `stepper: extruder`) and `[indx_tc_fast]`. Mainsail's and Fluidd's RESUME and CANCEL_PRINT run INDX's hooks through `indx_client.cfg`, included by `indx_includes.cfg`.
2. **PRINT_START.** Heat and soak the bed, then G28, then (optionally) your mesh, then `PRIME_GRID` instead of your own prime. See `examples/` and docs/print-start.md (Why This Order) for the order and why it matters. Add `ZERO_Z_CLEAR` at the start of PRINT_START and the end of PRINT_END.
3. **Soak before homing.** `PRINT_START ... SOAK=<minutes>` (default 10). A bed homed while still growing keeps moving afterwards, and every Z check sees that as a dirty tip. <!-- EL-DOC-005 --> Measure your bed's time once with `SOAK_CURVE`.
4. **Slicer start gcode** passes every tool the print uses and the first tool, for example in PrusaSlicer:
   `PRINT_START ... TOOL=[initial_tool] TOOLS={if is_extruder_used[0]}0,{endif}{if is_extruder_used[1]}1,{endif}...`
5. **Slicer tool change gcode:**

   ```
   {if layer_num >= 0 and not wipe_tower}{if is_nil(filament_retract_length_toolchange[next_extruder])}{e_retracted[next_extruder] = retract_length_toolchange[next_extruder]}{else}{e_retracted[next_extruder] = filament_retract_length_toolchange[next_extruder]}{endif}{endif}
   PRINT_TOOLCHANGE NEXT=[next_extruder] TEMP={if layer_num == 0}{first_layer_temperature[next_extruder]}{else}{temperature[next_extruder]}{endif} TOWER={if wipe_tower}1{else}0{endif} RETRACT={if is_nil(filament_retract_length_toolchange[next_extruder])}{retract_length_toolchange[next_extruder]}{else}{filament_retract_length_toolchange[next_extruder]}{endif} PREV_RETRACT={if previous_extruder < 0}0{elsif is_nil(filament_retract_length_toolchange[max(previous_extruder, 0)])}{retract_length_toolchange[max(previous_extruder, 0)]}{else}{filament_retract_length_toolchange[max(previous_extruder, 0)]}{endif} LAYER=[layer_num] MAXVOL={filament_max_volumetric_speed[next_extruder]} FLEX={if filament_type[next_extruder] == "FLEX" or filament_type[next_extruder] == "TPU"}1{else}0{endif}{if layer_num >= 0 and not wipe_tower} DERETRACT={e_retracted[next_extruder]}{endif}
   T[next_extruder]
   ```

   `RETRACT` and `PREV_RETRACT` are the incoming and the outgoing tool's own tool change retraction, with the filament override when one is set, so the next prime refills each tool by what it was actually retracted. The first line sets PrusaSlicer's `e_retracted` (wipe tower off), so the slicer deretracts the incoming tool at its first print move after every change, also at its first use, as in Prusa's own INDX profile; `DERETRACT` tells INDX that amount. `MAXVOL` and `FLEX` set a purge station's purge speed for the incoming filament. `LAYER` tells it which tool changes are on the first layer; without it, that is guessed from the nozzle height. Turn off the slicer's own temperature commands for tool changes, and set the retraction when a tool is disabled to 5 mm with wipe. `TOWER` says whether the wipe tower is on. Set the tool change retraction short (about 0.8 mm): with the tower off INDX retracts a parked tool further, up to its park retraction (`park_retract_mm`, 5 mm by default), and refills it before it prints again (README, Tool change retraction and the park retraction).
6. **PRINT_END** tops the active tool's retraction up to its tool change retraction and records it, so the next print start refills it exactly. Slicer end gcode:

   ```
   PRINT_END RETRACT={if is_nil(filament_retract_length_toolchange[current_extruder])}{retract_length_toolchange[current_extruder]}{else}{filament_retract_length_toolchange[current_extruder]}{endif} RETRACTED={if is_nil(filament_retract_length[current_extruder])}{retract_length[current_extruder]}{else}{filament_retract_length[current_extruder]}{endif}
   ```

   `RETRACTED` is the slicer's own retraction right before the end gcode; without the parameters it retracts 5 mm as before.
7. Remove your own slicer purge line, or set `prime_enabled: False` to keep it.
8. If your tools already have filament loaded, run `CAL_Z_LOADED` once so the saved Z offsets match the print start's tip condition.

## Documentation

New README chapters: install and upgrade, what each sensor adds, tool changes and their checks, how INDX defines Z (true contact, trigger offset, first-layer gap), print start and the purge lane, soaking the bed, loading filament by detection instead of fixed lengths, PRIME_CLEAN step by step, checking a nozzle tip without a camera, bed mesh guidance, machine geometry and clearances (scanner screw heads 0.9 mm above the nozzle tip), speeds, forces and drift, and troubleshooting for first-layer problems after the print start.

## Requirements

- Kalico or Klipper (the full install needs Kalico). On Kalico nothing needs a `[force_move]` section. On mainline Klipper (INDX Macros) add `[force_move]` with `enable_force_move: True`: G28 uses `SET_KINEMATIC_POSITION`, which Klipper only has with it.
- INDX load cell. The print start, Z checks, flow check and soak measurement use nothing else.
- Optional: a Kalico from October 2026 or later for `lc_tare_cmd` (update Kalico). <!-- EL-DOC-002 -->

## Known Limitations

- The flow check threshold (52 g) and the coast temperature (160 °C) are set for PETG. PLA, ABS, ASA and others may need other values.
- The first-layer re-prime only happens on the first layer. Later tool changes rely on the slicer's wipe tower or none.
