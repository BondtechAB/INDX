# Known Issues and Normal Behavior (Beta)

Things beta testers see that look like faults but are not, and the known limits of this beta. Each item says what you see, why, and what to do. The [README](../README.md) has the full detail behind each.

## Contents

- [Frozen Pickups Are Normal](#frozen-pickups-are-normal)
- [The Hot Coast Tap Can Read High on Ooze](#the-hot-coast-tap-can-read-high-on-ooze)
- [The Return Over the Infill: A Wipe, and the Refill](#the-return-over-the-infill-a-wipe-and-the-refill)
- [Filament Walks Out After Many Cold Tool Changes](#filament-walks-out-after-many-cold-tool-changes)
- [G28 With a Tool on the Head](#g28-with-a-tool-on-the-head)
- [G28 Sees a Tool on an Empty Head](#g28-sees-a-tool-on-an-empty-head)
- [A Machine Where Y Cannot Home Before X](#a-machine-where-y-cannot-home-before-x)
- [G28 Stops Its Z Home: "Something Is Under the Nozzle"](#g28-stops-its-z-home-something-is-under-the-nozzle)
- [INDX Macros on Mainline Klipper](#indx-macros-on-mainline-klipper)
- [Stop Messages on INDX Macros Start With "Error evaluating"](#stop-messages-on-indx-macros-start-with-error-evaluating)
- [Tool Mapping Shows Only in the Dialog](#tool-mapping-shows-only-in-the-dialog)
- [KlipperScreen and Memory on 1 GB Hosts (Raspberry Pi 3B)](#klipperscreen-and-memory-on-1-gb-hosts-raspberry-pi-3b)
- [Never Reload the Macros During a Print](#never-reload-the-macros-during-a-print)
- [What Clog Warnings Mean](#what-clog-warnings-mean)
- [Scanner Mesh: Sheet Edges and the Twist Map (Plus and Pro)](#scanner-mesh-sheet-edges-and-the-twist-map-plus-and-pro)
- [Z Home: "No Trigger on Z After Full Movement" With the Bed Far Down](#z-home-no-trigger-on-z-after-full-movement-with-the-bed-far-down)
- [A Cancel Right After a Tool Change Can Unclamp the Tool](#a-cancel-right-after-a-tool-change-can-unclamp-the-tool)
- [The Purge Lane on the Edge of the Bed](#the-purge-lane-on-the-edge-of-the-bed)
- [A Park Whose Unlock Lost Steps](#a-park-whose-unlock-lost-steps)
- [The Lock Force Step After Updating to Beta 6](#the-lock-force-step-after-updating-to-beta-6)
- [A Tool That Seats Weak](#a-tool-that-seats-weak)
- [Fine Dock Y Is Off on the Full Install](#fine-dock-y-is-off-on-the-full-install)
- [The Printer Stays Shut Down After a Service Restart](#the-printer-stays-shut-down-after-a-service-restart)
- [INDX Says the Homing in Use Is Not Its Own](#indx-says-the-homing-in-use-is-not-its-own)
- ["Timer Too Close" on Slower Hosts](#timer-too-close-on-slower-hosts)
- [Levelling Stops With "INSUFFICIENT_Z_TRAVEL" After an Emergency Stop](#levelling-stops-with-insufficient_z_travel-after-an-emergency-stop)
- ["Move out of Range" Stop During Setup](#move-out-of-range-stop-during-setup)
- [A Dock Measured at an Endstop (Sensorless Homing)](#a-dock-measured-at-an-endstop-sensorless-homing)
- [Saved Y Positions After Shifting the Y Axis for the Clearance Line](#saved-y-positions-after-shifting-the-y-axis-for-the-clearance-line)
- [Heater Model Has No Data for ABS With the Part Fan On](#heater-model-has-no-data-for-abs-with-the-part-fan-on)
- [Heater Pauses on the One Tool With Another Nozzle Kind](#heater-pauses-on-the-one-tool-with-another-nozzle-kind)
- [Moonraker Cannot Connect to Klipper After Switching to Kalico](#moonraker-cannot-connect-to-klipper-after-switching-to-kalico)
- [Leftovers After Removing INDX by Hand](#leftovers-after-removing-indx-by-hand)

## Frozen Pickups Are Normal

**What you see:** `INDX > lock: the filament met its plug at <mm> mm ...: frozen, the latch stays short of the release until the first heated prime`, or a tool flagged frozen at a pickup.

**Why:** the latch is driven by the extruder motor, and the drive gears grip the filament over the last part of the latch travel. A tool parked with filament in its nozzle comes back to its own cold plug at its next pickup, and the latch stops short of the release. INDX expects this and handles it: the first heated push (the print start prime, a purge station visit, or `INDX_TIP_SHAPE`) carries the latch past the release, and the console says `the latch is past the release now`.

**What INDX does meanwhile:** nothing probes with a frozen tool (no Z home, tap or Z check). G28 with a frozen reference tool unfreezes it first (a purge station or the scanner) or asks. The clog watch ignores the latch moves, so a frozen pickup is not reported as a clog.

**What to do:** nothing during a print. To avoid it before a G28, keep the reference tool unfrozen: the print end shapes its tip, `INDX_TIP_SHAPE TOOL=<n>` does it by hand, or unload it. See [Frozen filament and probing](../README.md#frozen-filament-and-probing).

## The Hot Coast Tap Can Read High on Ooze

**What you see:** in a `PRIME_CLEAN` that starts hot (the G28 reference clean, `HOT_START=1`), `PRIME_CLEAN: hot coast tap +0.4x mm ...`, followed by `tip clean (cold check ... against the cold coast contact, the hot contact read ... higher, probably on ooze where it heated)`.

**Why:** the hot tap is taken at the start of the prime line, where the nozzle just heated at Z0.3 and oozed, and it can land on that puddle. A hot tap only ever lowers the coast and the wipe, never raises them, and the check tap after the wipe is judged against the lower of the hot contact and the cold coast contact, so a high hot tap cannot pass a dirty tip as clean.

**What to do:** nothing. A real stop (`plastic left on it`) after the wipe is a different message: clean the tip (`INDX_HOT_CLEAN`, or a brass brush while it is warm), then start again.

## The Return Over the Infill: A Wipe, and the Refill

**What you see:** above the first layer, after a tool change, the returning tool goes to a spot on its own infill for this layer, dips to 0.3 mm over what is printed there, wipes 4 mm along the line and lifts, before the slicer's first move. After a purge station visit the refill is pushed back there before the wipe: what the station retracted beyond what the slicer deretracts, plus the refill loss and the tool's refill adjustment. When the slicer does not deretract the tool (its first pickup in the print), that is the whole retraction, and the nozzle is handed back full.

**Why:** a returning tool comes back retracted, and refilling it oozes. The wipe sheds that ooze onto a line the slicer prints next on the same layer, instead of onto the outer wall. When the slicer deretracts the tool, its own deretract at its first point refills its own retraction.

**The settings:** `refill_loss_mm3` (Settings, Machine, Docks and tool change, or `INDX_SETTING MACRO=_TC_INFILL VAR=refill_loss_mm3 VALUE=<mm3>`), 0 to 20 mm3, default 0, for every tool, and each tool's refill adjustment (Tool properties on the Tools tab or the Tool library on the Settings tab, `t<n>_refill_adj_mm`), -5 to 5 mm, default 0. Tune a filament with the slicer's deretract first. Starved starts after a tool change: raise them; a blob at the start: lower them (a negative adjustment can retract extra at the spot, through the latch guard). With a short tool change retraction in the slicer (about 0.8 mm) the station leaves the tool retracted by just that, the slicer deretracts it, and only these two are pushed on top. A parked tool is retracted further by INDX up to its park retraction (`park_retract_mm`, 5 mm by default; per tool in Tool properties); `INDX_REFILL_TUNE PARK=<mm>` tries another. `INDX_REFILL_TUNE LOSS=<mm3>` or `INDX_REFILL_TUNE TOOL=<n> ADJ=<mm>` tries a value in the running print from the next tool change, `SAVE=1` keeps it; a refill tower (`tools/refill_tower.py`) tries several in one print. The earlier `push_mm` is gone: a saved value is dropped at the next start with a console line. With external perimeters printed last in the slicer, any small blob that is left ends up inside the wall.

**When there is no spot:** on the first layer, without an infill line of at least 3 mm for that tool on the layer, outside a file print, and in a few other cases, the change ends the plain way (the push back on the way, the slicer's deretract). See [The end of a tool change in a print](tool-change-checks.md#the-end-of-a-tool-change-in-a-print-back-over-the-infill).

## Filament Walks Out After Many Cold Tool Changes

**What you see:** after a run of tool changes with the nozzles cold and nothing printed (testing pickups and parks, a calibration loop), the next purge or prime of a cycled tool comes out thin or not at all, and the purge station stops with `T<n> not extruding? The purge read ... g`.

**Why:** the latch is driven by the extruder motor. Each cold pickup and park turns the drive gears a little with the filament in them, and over many cycles the filament creeps back out of the gears.

**What to do:** after a cold tool change loop, check the filament of every tool you cycled before you print: push it back down to the gears by hand if it has backed out. If a purge station stop happens, push the filament back in, then `RESUME` (a fully empty melt zone can need a second `RESUME`). Normal printing does not do this; the tool changes there are hot.

## G28 With a Tool on the Head

**What you see:** `INDX ! G28: the first X/Y home did not agree with the reference touch ... homing X and Y once more, 30 mm from the stops`, and G28 carries on. Rarely, the second try fails as well and G28 stops with X and Y unhomed.

**Why:** the sensorless X and Y home can stop a few mm early, most often with a tool on the head (a heavier head), on the first home after a restart or a cold night, or when it starts right at its stop. The reference touch after it catches that, and G28 homes once more from 30 mm out. Nothing goes near a dock in between.

**What to do:** nothing when the second try passes. If G28 stops, turn the motors off (`M84`), move the head by hand to about the middle of the bed, then run `G28` again. When you can, park the tool before a G28 (`PARK_TOOL`) so the head is empty.

## G28 Sees a Tool on an Empty Head

**What you see:** with no tool on the head, `G28` stops with `Cannot home Z: the load cell reads <g> g in the seated direction ... but INDX has no tool on the head.`

**Why:** the seat check weighs the head from the load cell calibration's zero, and that zero drifts with time and temperature. Within 10 minutes of a park, G28 weighs against that park's empty head instead, so drift no longer stops it there. After a restart, or later than 10 minutes after the last park, the calibration's zero is all it has.

**What to do:** look at the head. Empty: `INDX_CONFIRM_EMPTY`, then `G28` within 10 minutes; it trusts the empty head once and stores nothing, so you no longer need to calibrate the load cell each morning. See [G28 Sees a Tool on an Empty Head](troubleshooting.md#g28-sees-a-tool-on-an-empty-head). `INDX_FORGET_TOOL` does not help here. If it comes back every day, send a support bundle: the seat reads now log the temperatures.

## A Machine Where Y Cannot Home Before X

**What you see:** on your machine the head or a cable is in the way when Y homes before X is at a known place, and INDX homes Y first.

**Why:** Y first is the default because it is the safe order with docks: the head leaves the dock row before X moves. INDX can home X first, with a confirmation from you whenever it cannot know that the head is clear of the docks.

**What to do:** `INDX_SETTING MACRO=_INDX_HOME_AXIS VAR=order VALUE=xy`, and read [Homing](printer-cfg.md#homing) first: with X first, a G28 with Y not known moves nothing until you confirm that the head is clear of the docks, and a print that has to home in that state stops. Do not replace INDX's `[homing_override]` for this: your own moves go in `_INDX_XY_HOME_BETWEEN`. Two paths still home Y first whatever the setting: the second try after a failed reference touch, and the dock measurement without a prior G28.

## G28 Stops Its Z Home: "Something Is Under the Nozzle"

**What you see:** `LOAD_CELL_Z_HOME: touched +0.5 mm from the expected height ... the tool is not seated right, or something is under the nozzle. Lifted 5 mm, Z not set.`

**Why:** the Z home touched the bed much earlier than the recent homes did. Almost always that is plastic on the tip, or on the bed at the Z homing spot (the middle of the bed unless you set it).

**What to do:** look at the tip and at the bed under it, clean both, then `G28` again. Only if the tool is seated, the tip and the bed are clean, and you changed something on purpose (a new nozzle, a Z calibration), use `LOAD_CELL_Z_HOME ACCEPT=1`.

## INDX Macros on Mainline Klipper

INDX Macros (`install.sh --macros-only`) runs on mainline Klipper with the INDX toolboard support from BondtechAB/indx_klipper. This is a beta feature that has not been tested outside Bondtech yet: expect rough edges and tell us what you find. The full install needs Kalico.

## Stop Messages on INDX Macros Start With "Error evaluating"

**What you see:** on INDX Macros (no INDX Python), an INDX stop reads `Error evaluating 'gcode_macro <name>:gcode': klippy.gcode.CommandError: <message>`.

**Why:** that is how Kalico and Klipper word an error raised from a macro. The full install removes the prefix for INDX's own stops; INDX Macros cannot.

**What to do:** read the message after `CommandError:`. The line above it often has the full explanation.

## Tool Mapping Shows Only in the Dialog

**What you see:** during a print that runs with a tool mapping, the INDX Suite interface and Mainsail show the tools by dock number, with no sign of which slicer tool each one prints.

**Why:** the mapping is shown in the dialog at print start. The INDX Suite interface does not show it yet.

**What to do:** type `INDX_REMAP` in the console. It lists this print's mapping (for example "slicer T0 on T2") and any spool join.

## KlipperScreen and Memory on 1 GB Hosts (Raspberry Pi 3B)

**What you see:** a long print stops with `Timer too close`, or a heater error such as `not heating at expected rate`, on a host with 1 GB of memory.

**Why:** once the host runs out of memory and swaps, Klipper can stall long enough for the MCUs to shut down. KlipperScreen with its X server takes about 270 MB on a 1 GB Pi. INDX itself keeps nothing that grows with the print length.

**What to do on a Pi 3B:**

- Run KlipperScreen on another device (a phone or a tablet), or not at all during long prints.
- Keep webcam streams to one, at a modest resolution.
- Keep at least 200 MB available during a print (`INDX_MEM`, or `free -m`).
- Use compressed swap in memory (zram) rather than a swap file on the SD card.

See [Long prints and small hosts](machine-and-host.md#long-prints-and-small-hosts-raspberry-pi-3b).

## Never Reload the Macros During a Print

`RELOAD_GCODE_MACROS` compiles every macro again in Klipper's main thread: about 20 s on a Pi 3B with nothing else running. The head stops, Klipper turns the heaters off and the print ends on a heater error. INDX refuses it while printing. Change macros between prints, then reload or restart. If a change cannot wait, reload in a pause with every heater off (`RELOAD_GCODE_MACROS FORCE=1`), as the [README](machine-and-host.md#long-prints-and-small-hosts-raspberry-pi-3b) describes.

Outside a print, run `FIRMWARE_RESTART` after a reload before anything moves, or instead of it: the move after a long reload can end in `Timer too close` (see ["Timer Too Close" on Slower Hosts](#timer-too-close-on-slower-hosts)).

## What Clog Warnings Mean

The clog watch (full install) compares the load cell with the extruder's motion while printing. It warns, it does not stop a print (unless you set `INDX_CLOG MODE=pause`).

- `INDX clog watch: T<n> skipping: <count> force drops in <s> s`: the extruder could not push and slipped during steady extrusion.
- `INDX clog watch: T<n> high extrusion force: <g> g`: the force stayed high. Only in a print: outside a print (a load, a purge, an extrusion by hand) a high force finding is logged in the support log (`clog_finding` with `notice` 0) and counted, but not told, since loading and purging push hard by design.
- After the tool is parked: `INDX ! T<n> shows a sign of skipping (<count> force drops in <s> s, peak <g> g). The print goes on. If little or nothing comes out of that nozzle: Help in the INDX Suite interface.` It is a warning, not an error. It comes once per tool per print, with the display line and one notification. Later signs of the same tool in that print are only counted (in `INDX_CLOG MODE=pause` each one still pauses). A high extrusion force is told again when its peak is more than 10 % over the highest one told for that tool, or 30 minutes after the last one told, with how many times so far; every finding is still counted and logged. A sign in the print start's priming (`PRIME_GRID`) ends with "in the print start's priming" and is counted apart: it does not use up the tool's warning for the print itself.
- When the print ends: `INDX > T<n> gave the clog watch's skipping sign <count> times in this print (highest peak <g> g).`, one line per tool that showed it, and a line that ends "in the print start's priming" for the signs there. The INDX Suite interface keeps the print's finding per tool until the next print starts.

**Not a clog:** extrusion forces of a few kilograms in normal printing with CHT nozzles; the latch moves of pickups and parks (a frozen pickup); the purge station visit; force drops in the 6 s from a tool's first extrusion after a pickup in a print, while the melt that cooled in the dock builds pressure again (they are counted in the support log as held back, never as a sign of skipping: an extruder that goes on skipping after them is still found). On older INDX versions, pressure advance could raise a warning at every tool change while the prints were good: update INDX.

**What to do after a real warning:** check the filament path (spool, tube, ground filament), then dry the filament, then the Help tab of the INDX Suite interface, Little or nothing comes out of the nozzle (prime test, hot cleaning, cold pull). When it flows again, `INDX_CLOG ACK=<n>` clears that tool's finding. Send the support log with a report of a missed or a false warning.

## Scanner Mesh: Sheet Edges and the Twist Map (Plus and Pro)

**Edges:** the scanner coil is about 17.6 mm across. Where part of it is over the edge of the steel sheet it reads the bed too far away. Keep every mesh point about 20 mm in from the sheet edges (`mesh_min`, `mesh_max`). Mesh coordinates are scanner positions, 34.5 mm behind the nozzle, so the strip in front of the first row is extrapolated; the purge lane and the prime checks use the load cell for that reason.

**Twist map:** measure Kalico's twist map for the scanner once: the `[axis_twist_compensation]` section ([docs/scanner.md, Twist Map](scanner.md#twist-map)), then `INDX_CAL_SCANNER_TWIST` (the reference tool cold, clean and fully locked, the bed clear and at your usual temperature), then `SAVE_CONFIG`. Without the map the scanner still scans, with a warning: the first layer can be off by up to about 0.2 mm toward the edges of the bed. The map has to cover the whole `[bed_mesh]` area: a scanner mesh that differs from load cell taps near the edges only is the sign of a map that is too small. If Kalico refuses to start with the section, update Kalico. Measure the map again after you move the scanner or change the gantry.

## Z Home: "No Trigger on Z After Full Movement" With the Bed Far Down

**What you see:** a print start or `G28` stops with `No trigger on z after full movement`, the motors go off, and from beta 7 INDX adds `Z home: the first approach stopped on its trigger after <mm> mm of travel and the second found nothing ...`. The bed did not reach the nozzle.

**Why:** Klipper homes Z in two approaches and sets the load cell to zero once at the start of each. When the bed starts far below the nozzle (a print end macro of your own that lowers the bed, then a Klipper restart), the first approach takes most of a minute. In that time the load cell can drift past its trigger force, more so while the tool on the head is still cooling: the approach stops in the air, and the short second approach finds nothing.

**What to do:** home again with `G28`: the bed is now that much closer and the home is short. If your own print end lowers the bed all the way, lower it less, or home before you restart Klipper. Tell us with a support bundle if you see it with the bed close to the nozzle.

## A Cancel Right After a Tool Change Can Unclamp the Tool

**What you see:** on INDX Macros (or the full install before beta 7), you cancel a print within about 10 seconds of a pickup. Afterwards a park stops with `T<n> may still be on the head`, or the next print start stops with `T<n> may be half seated or loose on the head` or `Cannot home Z: the load cell reads ... g in the seated direction (an empty head, a seated tool reads ... g or more) but active_tool says T<n>. ...`.

**Why:** right after a pickup the latch is still in mesh with the motor, until the filament has been pushed forward a little. INDX holds its own retractions back for that time. The cancel macro of Mainsail and Fluidd retracts on its own (5 mm by default), their PAUSE retracts 1 mm, and a slicer can retract too. A retraction in that moment drives the latch open: the tool is no longer clamped.

**On the full install (beta 7):** INDX holds back every retraction that does not come from INDX itself while the latch is still in mesh: the cancel's, the pause's, the slicer's, or one you type. The console says `INDX > A retraction of <mm> mm was held back. T<n>'s latch is still in mesh after the pickup. The tool stays clamped.` The filament does not move back, and the push forward that would undo the retraction is skipped too, so nothing extra comes out. The head still moves as asked. INDX's own moves of the latch and the filament are not touched. Nothing to do. To turn it off: `retract_guard: False` under `[indx_clog]` in `printer.cfg`.

**What to do on INDX Macros:** the stop opens a dialog with these choices as buttons (the same commands as below). Look at the head before anything moves. The tool on the head: hold it, `INDX_RELEASE_TOOL_BY_HAND`, put it in its dock by hand. The tool in its dock and the head empty: `INDX_FORGET_TOOL`. Then `G28`. To avoid it: wait until the new tool has started printing before you cancel, or set `variable_cancel_retract: 0` in your `_CLIENT_VARIABLE` macro. INDX Macros has none of INDX's Python, so it cannot hold back a retraction that is not its own.

## The Purge Lane on the Edge of the Bed

**What you see:** `PRIME_CLEAN: the purge lane is <mm> mm lower than the bed.`, `PRIME_CLEAN: the bed is <mm> mm lower than Z0 says. Re-home before priming.` again after a clean home, a print start that stops with `No trigger on probe after full movement` over the purge lane, or purge lines that do not stick.

**Why:** the purge lane starts at the edge of the bed. On some beds the edge is lower than the bed (a sheet's rounded edge, a notch for a handle), and after shifting the Y axis for the clearance line the edge may not be exactly where Y 0 is. Before the first open beta update a raised first-layer trim gave the same message: it no longer does, and when the cold tap of the same run found the bed where Z0 says, the message names the hot tap instead of the bed edge.

A lane up to 0.5 mm lower is no problem: the prime follows it. In a print start it follows a lane down to 1.0 mm, after one more tap beside the Z homing spot has shown that Z is right. When that tap reads low too, the message is `Z was homed wrong, the bed is not the cause`: clean the nozzle and home Z again, the lane is fine. G28's own clean of the reference tool still stops at 0.5 mm. See [A Purge Lane That Sits Lower](prime-clean.md#a-purge-lane-that-sits-lower).

**What to do:** in the INDX Suite interface, Settings, Machine, Purge lane and print start, turn on "Keep a margin from the bed edge" (`prime_margin_enabled` in `indx.cfg`). The lane moves in by the margin below it.

## A Park Whose Unlock Lost Steps

**What you see:** after a park, `T<n> park: the unlock ran <mm> mm short; the latch homing in the dock made it up. Checking that the head is empty ...`, the latch closes and opens once, and then either `T<n> park: nothing clamped ... the head is empty, T<n> is in its dock. The park goes on.` or a stop: `T<n> is still on the head ...`. Without a load cell reading, or when the latch homing found no stop at all, the stop reads `T<n> may still hang on the head ...`.

**Why:** the latch did not open as far as it was driven: the unlock lost steps. That happens when a park misses its dock (the head off in X or Y) and the tool stays hanging on the head, and it can also happen when a tool or its dock makes the release heavy while the tool does go into its dock. The load cell cannot tell a tool hanging unclamped from an empty head. So from beta 6 the latch homing runs in the dock and makes the lost steps up there, and after the exit INDX closes the latch with the load cell watching: on an empty head nothing clamps, a tool on the head is clamped and held. The check takes about two seconds and runs only on such a park: a stop past 2.0 mm into the search, the same at every dock. When the latch homing in the dock finds no stop at all, it backs off and homes once more before anything stops; a stop on that second try is still checked the same way after the exit. That covers an unlock that did not move the latch at all: the console then says `second try: stop <mm> mm into its search. ... the unlock ran about <mm> mm short`, the two homings open the latch, and the park goes on when the head is empty.

**What to do:** "the head is empty": nothing, the park went on. If it comes again and again for one tool, look at that dock (its position, anything in it, its magnet) and at the tool's latch, and tell us with a support bundle. A stop of 1.8 to 2.7 mm is marked in the support log (and in the console line about the unlock that ran short, from just over 2.0 mm) as looking as if the first moves of the park turned nothing; that is a mark and not a diagnosis, as a park that missed its dock can stop there too. A park whose stop comes late (from 1.2 mm) but within 2.0 mm goes on without a check: after 5 late parks of a dock's last 8 the console and `INDX_STATUS` warn, naming that dock's magnet and its tool, or the head when three or more docks have 3 or more late parks each by then. See [A Late Latch Stop](tool-change-checks.md#a-late-latch-stop). `T<n> is still on the head`: the tool is held on the head, not locked. Hold it, `INDX_RELEASE_TOOL_BY_HAND`, put it in its dock by hand, then `G28 X Y`. `T<n> may still hang on the head`: look at the head and the dock. Its text says what the load cell saw at this park: it either saw the clamp let go of the tool, which does not tell whether the tool left the head, or it could not tell. The tool in its dock and the head empty: `INDX_FORGET_TOOL`, only after you have looked (it goes by what you say; not sure how the latch is, answer closed), then `G28 X Y`. The tool on the head: hold it, `INDX_RELEASE_TOOL_BY_HAND`, put it in its dock by hand, then `G28 X Y`.

## The Lock Force Step After Updating to Beta 6

**What you see:** the Setup tab shows the lock force step as "redo": `Lock force of T<n> measured in the dock by an earlier version. The lock force is now read out of the dock: measure again`. Or the lock force step stops with `Load Cell: Too Far Off`.

**Why:** from beta 6 the latch closes after the tool has left its dock, and the lock force and the seat are read there. Values measured in the dock by an earlier beta do not fit, and the seat with the latch fully closed reads higher than the old one on most printers.

**What to do:** unload every tool and run the lock force step (`INDX_CAL_LOCK CONFIRM=1`). If it stops with `Load Cell: Too Far Off`, calibrate the load cell with a tool first (`INDX_CAL_LOADCELL TOOL=0 CONFIRM=1`, then save), and run the lock force step again.

## A Tool That Seats Weak

**What you see:** the lock force result names a tool that "seats weak", with its numbers, and the setup shows the lock step as done with a warning.

**Why:** that tool holds well while it is picked up, but with the latch fully closed it presses less on the load cell than the others. INDX marks it and judges its pickups by how the latch closed on it instead of by its weight, and its parks by the latch homing.

**What to do:** nothing: it changes tools like the others. Tell us if you have one, with a support bundle. `G28` with that tool on the head can stop with "Cannot home Z: the load cell reads ... g in the seated direction, more than an empty head ... but under the ... g of a tool held at full lock, and active_tool says T<n>. ..." (if it reads above an empty head) or "Cannot home Z: the load cell reads ... g in the seated direction (...) but active_tool says T<n>. ..." (if it reads like an empty head): park it before homing, or confirm it with `INDX_CONFIRM_TOOL TOOL=<n>`.

## Fine Dock Y Is Off on the Full Install

**What you see:** `INDX_CAL_DOCK_Y_FINE: not available with the latch sensed ...`, before anything moves.

**Why:** it placed the dock by the lock force read in the dock, and INDX no longer reads there.

**What to do:** nothing in this beta. The dock positions from the dock measurement are what INDX uses.

## The Printer Stays Shut Down After a Service Restart

**What you see:** after `sudo systemctl restart klipper` (or a restart from the Moonraker services menu), Klipper reports "Can not update MCU 'mcu' config as it is shutdown" and stays shut down.

**Why:** a known issue of the current Kalico, not of INDX. An update done by hand needs this service restart (the install guide, step 5), so you may see it after every update.

**What to do:** run `FIRMWARE_RESTART`. The printer starts normally after it, with the updated INDX modules: the service restart has already loaded them.

## INDX Says the Homing in Use Is Not Its Own

**What you see:** from beta 8, a red line at every start: `The [homing_override] in use is not INDX's` (or that a `[safe_z_home]` homes the printer, or that there is no `[homing_override]`). A tool change, a park or the setup's tool change test on a printer that is not homed stops with `home first (G28)`. A print start asks before anything heats: the full install waits paused with a dialog, and INDX Macros stops the start, where "Proceed anyway" in the dialog lets the next start through. Before beta 8 the same printers stopped with `Macro _INDX_CHANGE_TOOL called recursively` or `Macro PARK_TOOL called recursively`.

**Why:** Klipper uses one `[homing_override]`. One in your `printer.cfg` after the INDX include replaces INDX's, so G28 runs yours. INDX's checks at the Z home then do not run: the seat check, fetching the reference tool, the stop after a tool change that was cut off. And when your override changes tools itself, a tool change that has to home first runs into itself.

**What to do:** remove your own `[homing_override]` (and `[safe_z_home]`) from `printer.cfg` and restart Klipper. Sensorless homing settings have their own places: the install guide, step 4, names them. Until then, home with `G28` before a tool change or a park. "Remember my choice" in the print start's dialog stops the question until you turn it off again in Settings, Machine, Homing and Z: see [The Print Start Asks About the Homing](troubleshooting.md#the-print-start-asks-about-the-homing). If your override is there only because Y cannot home before X on your machine, see "A Machine Where Y Cannot Home Before X" in this file.

## "Timer Too Close" on Slower Hosts

**What you see:** the main board shuts down with `Timer too close`, most often right as a job ends (`G28`, a calibration), in a tool change, or in a homing or probing move while a web page of the printer is opened. Slower hosts than a Raspberry Pi 4 show it most.

**Why:** while a move runs, Klipper has to keep sending it. Anything that keeps Klipper busy for a few tenths of a second at that moment makes the main board give up. Beta 7 took the largest such cost out of the tool change, and beta 8 out of INDX's status (which the INDX Suite interface asks for when a job ends), `G28`, the calibrations, the prime and the print start and end. Beta 10 took out one more, on the full install: a web page that connects asks Klipper for its whole status, and writing that out stopped a homing or probing move. Klipper's status is now about half as large, and an answer that large waits until the move ends. The changes of beta 7 and 8 have not run on the slow hosts that showed it, so we do not know yet whether that was all of it. INDX Macros has none of the beta 10 change: it needs INDX's Python.

A second cause is not about the host: fast X and Y moves at high microsteps can need more step data than a slow serial link carries (a UART at 500 kbaud, for one), and the board shuts down in the middle of such a move.

A third cause is a stall of about 7 to 11 s or more, for example a `RELOAD_GCODE_MACROS`, also one an add-on sends by itself. Klipper then loses count of a board's clock and needs about 5 minutes to find it again, and a move in that time can stop the printer, even with nothing else running. On the full install INDX refuses the setup, calibration, camera and jog commands for that time, with `Klipper was held up ... s`. Tool changes, parks, `G28` and prints are not refused. Wait the time it says, or run `FIRMWARE_RESTART` and home again. See [After a Long Stall](machine-and-host.md#after-a-long-stall-nothing-moves-for-a-while-full-install).

**What to do:** update to beta 10 or later, and restart the Klipper service after the update (the install guide, step 5): `RESTART` keeps the old modules running. On a slow serial link, use fewer microsteps on X and Y, or connect the main board over USB. If it still happens, send a support bundle right after it (INDX Suite interface: the box button in the header, Make a support bundle) and tell us what was running. A main board firmware older than the Kalico on the host is worth updating too: the first lines of the Klipper log show both versions.

## Levelling Stops With "INSUFFICIENT_Z_TRAVEL" After an Emergency Stop

**What you see:** `QUAD_GANTRY_LEVEL` or `Z_TILT_ADJUST` stops with `INSUFFICIENT_Z_TRAVEL - TapValidationError: ... Probe decelerated before triggering. Check that Z position_min allows the probe to travel below Z=...`. With the full install a line from INDX follows it.

**Why:** Kalico words it as if `position_min` were wrong. On a tool changer it is far more often the gantry: after an emergency stop or a power cut one corner can sit well out of level, so the bed there is further down than Z can travel below zero. In one printer the gantry was about 1.7 mm out and the other corners read right.

**What to do:** level the gantry roughly by hand (or look for what moved), then `G28` and level again. Change `position_min` only if the gantry is level and the stop stays. With INDX Macros alone the line from INDX does not appear: this entry is the explanation.

## "Move out of Range" Stop During Setup

**What you see:** a stop during setup with "Move out of range" on a printer where the configured axis limits look fine.

**Why:** in beta 4 and earlier, the X/Y endstop accuracy check of the machine checks stepped a little past where the switch fired. With the switch at the very end of the axis (`position_endstop` equal to `position_max`, or to `position_min`) that step was refused. Beta 5 makes room for it.

**What to do:** update to beta 5 or later. If you still see it, send a support bundle (INDX Suite interface: the box button in the header, Make a support bundle) and tell us what step it stopped on and what preceded it: the support log records the axis limits and the position with every error.

## A Dock Measured at an Endstop (Sensorless Homing)

**What you see:** after sliding the head onto a tool, the dock dialog says `X <mm> is within <mm> mm of where X homes (position_endstop <mm>): the sensorless home from the dock barely moved, as when a stall fires at once`, and waits with Save anyway, Measure again and Discard. Or, with a dock saved by an earlier beta: `INDX > T<n> dock is within 2 mm of an X axis limit` once after each start, with the dock nowhere near there.

**Why:** the dock is measured by homing X and Y from the dock. With sensorless homing a stall can fire the moment the home starts, and the dock then reads at the endstop.

**What to do:** look where the head is. Save only if the dock really sits there. Otherwise Discard, check that the axis homes right (`G28`, then move it to the middle and look), and measure again. With a wrong dock already saved: do not park or change tools, take the tool off the head by hand (`INDX_RELEASE_TOOL_BY_HAND`), then measure the dock again (`INDX_CAL_DOCK TOOL=<n>`). If your printer switches its drivers for sensorless homing (TMC autotune), put that in your own `_INDX_XY_HOME_BEGIN` and `_INDX_XY_HOME_END` macros in `printer.cfg`, after the INDX includes (the comments at those two macros in `indx/homing.cfg` have an example): the dock measurement runs them too.

## Saved Y Positions After Shifting the Y Axis for the Clearance Line

**What you see:** `INDX_CLEARANCE_GUIDE` (the setup's clearance line step) asks for three new values in `[stepper_y]`: `position_endstop`, `position_min` and `position_max`, and in the same message the `[bed_mesh]`, `[safe_z_home]`, `[quad_gantry_level]` and `[z_tilt]` values that move with them. After the restart, `INDX ! The Y axis is shifted by <mm> mm since T<n> ... were measured`, and tool changes to those docks stop with `the T<n> dock was measured before the Y axis was shifted`.

**Why:** a shift changes no physical position, only the numbers: every machine Y reads that much less. The positions INDX saved before it are off by the shift, and INDX does not shift them for you yet. Driving to a dock at its old Y would stop short of it, so INDX refuses that dock until it is measured again. From the first open beta update INDX keeps the Y axis each dock was measured with, so the docks are marked however `[stepper_y]` was changed (the guide's button, the interface or by hand), and putting `[stepper_y]` back clears the mark. A change made before that update cannot be found: if you changed `[stepper_y]` then and did not measure the docks again, measure them now.

**What to do:** do what the step lists after the restart, in its order: measure the docks again (the dock step in the INDX Suite interface, or `INDX_CAL_DOCK TOOL=<n>`), then set again what you entered in machine Y on your printer (the step names them: the camera position, the XY sensor position, `probe_y`, `prime_area`, `[bed_mesh]`, Y in your own macros), then run `INDX_CLEARANCE_GUIDE` again. It should say nothing to change. On a new printer, run it as soon as the first dock is measured: its numbers allow for the docks still to come, so you change `[stepper_y]` once.

If the printer still has a `[safe_z_home]`, the step also names its `home_xy_position`. INDX asks for that `[safe_z_home]` to be removed (see "INDX Says the Homing in Use Is Not Its Own" in this file).

## Heater Model Has No Data for ABS With the Part Fan On

**What you see:** with ABS and the part fan running, the heater soft stop uses assumed values for how the part fan affects the nozzle temperature.

**Why:** the heater model's part fan data for ABS has not been calibrated in beta testing yet. INDX falls back to assumed values when the fan term has not been measured.

**What to do:** run `INDX_CAL_FAN` (about 15 minutes, the bed clear) to measure the fan term on your printer.

## Heater Pauses on the One Tool With Another Nozzle Kind

**What you see:** on a printer with CHT and Standard nozzles, the heat watch pauses prints on the tool whose nozzle kind differs from the tool the heater model was measured on.

**Why:** a CHT and a Standard nozzle take heat differently, and until the first update every tool ran on the one model in `[indx]`.

**What to do:** run `INDX_CAL_HEATER TOOL=<n>` once on one empty tool of each nozzle kind, then `SAVE_CONFIG`. See [One Heater Model per Nozzle Kind](first-startup.md#one-heater-model-per-nozzle-kind). An install that never does this runs as before.

## Moonraker Cannot Connect to Klipper After Switching to Kalico

**What you see:** after a printer that ran mainline Klipper was switched to Kalico, Mainsail or Fluidd says "Moonraker can't connect to Klipper", and Klipper writes no `klippy.log`. The Klipper service's log ends in a `ModuleNotFoundError: No module named ...` (`journalctl -u klipper -n 40 --no-pager`).

**Why:** Klipper's Python environment (`~/klippy-env`) was built for mainline Klipper and lacks packages Kalico needs, so Klipper stops before it writes anything.

**What to do:** install Kalico's requirements into that environment and restart Klipper: `~/klippy-env/bin/pip install -r ~/klipper/scripts/klippy-requirements.txt`, then `sudo systemctl restart klipper` (use your Kalico folder's name instead of `~/klipper` if it differs). The steps for the whole switch are in [beta-install.md](beta-install.md), If Your Printer Runs Mainline Klipper.

## Leftovers After Removing INDX by Hand

**What you see:** after removing INDX by deleting its files, an INDX webcam, INDX in Mainsail's sidebar, or `[indx]` and `[update_manager indx]` in `moonraker.conf` are still there.

**Why:** the installer adds those outside the INDX folder, and deleting files does not remove them.

**What to do:** `bash ~/INDX-Suite/install.sh --uninstall` (clone INDX again first if the folder is gone). It removes exactly what the installer added and never touches `printer.cfg` or your calibration. See [Uninstalling](beta-install.md#uninstalling).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
