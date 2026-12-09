# Tool Change Checks: How They Work

How the checks of a tool change work: latch homing, the latch at rest, the MCU latch stop, the seat check, frozen filament and probing, the park check, the heater soft stop, the retraction and the return over the infill. The stop messages and what to do for each are in [troubleshooting.md](troubleshooting.md); the rules to know are in the [README](../README.md#tool-changes-and-their-checks).

## Contents

- [Latch Homing (Full Install)](#latch-homing-full-install)
- [The Latch at Rest (Full Install)](#the-latch-at-rest-full-install)
- [MCU Latch Stop (Optional, Full Install)](#mcu-latch-stop-optional-full-install)
- [The Pickup and the Seat Check](#the-pickup-and-the-seat-check)
- [Why a Lock Stops Short](#why-a-lock-stops-short)
- [Unfreezing at the Print Start](#unfreezing-at-the-print-start)
- [A Dirty Reference Tool with a Cold Blob](#a-dirty-reference-tool-with-a-cold-blob)
- [Warm, Clean Reference Tool](#warm-clean-reference-tool)
- [G28 with a Loaded Reference Tool](#g28-with-a-loaded-reference-tool)
- [Clean Flag](#clean-flag)
- [Park Check](#park-check)
- [When It Pauses](#when-it-pauses)
- [After the Pause](#after-the-pause)
- [Retraction by Way of Printing](#retraction-by-way-of-printing)
- [The End of a Tool Change in a Print: Back Over the Infill](#the-end-of-a-tool-change-in-a-print-back-over-the-infill)

## Latch Homing (Full Install)

At every park the latch is homed against its opening stop, in the dock, right after it has opened and before the head leaves, so the next pickup knows where it starts. Steps the unlock lost show there and the homing makes them up, so the latch is fully open before the exit. Park cooling in the dock runs after it, so the homing costs no time there.

| Setting | Default | What it does |
|---|---|---|
| `latch_home_expect_mm` | 0.65 mm | Where the stop should be, into the search. It is normally found within about a millimetre of it. |
| `latch_home_band_mm` | 1.35 mm | A stop further than this from the expected point is not trusted. |
| `latch_home_learn_max_mm` | 2.0 mm | The furthest past the usual a dock's own normal may sit. |

The first two are in `_INDX_CONSTANTS` (`indx-tc-macros.cfg`) and are not meant to be tuned per machine.

A stop that is not trusted (a slipped or broken gear tooth, a false stall, a latch past the release whose gear is out of mesh) gives `Latch homing found a stop <mm> mm into its search ... Not trusted: the latch position is unknown`, and the next pickup homes the latch again in the dock. If that one is off too, the pickup stops in the dock with the tool still in it and the head empty: check the latch and the activation gear, then `INDX_CAL_LATCH` or try again.

A park's homing in the dock that finds no stop, with the latch homing calibrated, backs off by the open position's distance (2.06 mm, the move every homing that finds its stop makes) and homes once more, the same search at the same current, before the hanging tool check decides. Only such parks do it; a park whose homing finds its stop is as before. When the second homing finds the stop where the back-off left it, the latch is open and homed, and the head is probed for a tool after the exit, as after an unlock that ran short: nothing is learned from it. The second homing can also find the stop further in than that: the unlock moved the latch little or not at all, and the first search ended before the stop. When both searches together, less the back-off, fit within the latch travel (and 0.5 mm), the two have made the unlock up: the latch is open and homed, and the head is probed the same way after the exit. No stop twice, a second stop before its place or beyond the latch travel, or no load cell reading to probe with: the stop as before. Every homing in the dock with no stop says the StallGuard band it ran in, on the console and in the support log (`latch_nostop`), and a second homing that finds a stop logs where (`latch_again`). <!-- EL-TC-143 EL-TC-148 -->

### A Dock's Own Normal

Some docks always stop a little later after a park, as the unlock there runs short by about the same amount each time (a mechanical tolerance of the dock or its tool). INDX learns each dock's normal from its own good parks (the park check saw the tool leave the head, and the stop was inside its window or the check that follows found the head empty):

- From 10 such parks, the normal is the median of the last 20 and 5.2 times their spread (at its upper 95 % bound), at least 0.5 mm and at most `latch_home_band_mm`. A park at that dock is then judged against it. The usual edge (2.0 mm) is never made stricter, and the lower edge stays.
- A dock whose normal sits more than `latch_home_learn_max_mm` past the usual keeps the usual check. A dock whose normal is far from the others is said once in the console and shown in `INDX_STATUS`, as information.
- Nothing is moved or read for it; the record (`t<n>_latch_stop`) is saved after the tool change. It starts over when another tool goes in the dock, the dock is measured again or `INDX_CAL_LATCH` runs.

## The Latch at Rest (Full Install)

An open latch holds its spring stretched. With no tool on the head and the printer idle, INDX closes the latch where the head stands, so the spring rests. <!-- EL-TC-116 -->

| When | |
|---|---|
| A print ends with the head empty | At once, after the move away from the docks (`END_PARK=1`, or a print that ends without a tool). |
| A print is cancelled or has ended with the head empty | 2 s after the printer stops moving, whatever `CANCEL_PRINT` runs, unless the next print has started by then. |
| The idle timeout | Before its own G-code, which normally turns the motors off. |
| The printer stands idle | After 10 minutes with nothing moving and no command running, when that comes before the idle timeout. The close is a move, so the idle timeout counts again from it: heaters and motors go off up to that much later. |

- **Never:** in a print's tool changes (a park and the next pickup are as before), while a print runs or is paused (a hold included: the latch stays as the hold left it), while a tool change, a homing, a setup routine or the setup guide runs, or with a tool on the head.
- **Race mode:** a race park leaves the latch open but not homed, so it does not close after a race mode print until a park outside race mode has homed the latch.
- **Only when INDX knows the latch exactly:** recorded open and homed by the last park, the extruder not moved since, X and Y homed and the head in front of the dock clearance line (in a dock the latch would grab the tool). Otherwise it stays open and klippy.log says why, once.
- **The move:** from the open position to the end of the latch travel, past the release, where the latch of a locked tool stands. Cold, at the latch's normal speed and current. The console says `INDX ok Latch closed with the head empty (...)`.
- **The record:** the latch locked, the head empty (`INDX_STATUS` and the INDX Suite interface say closed at rest). A restart keeps it.
- **The cost:** the first pickup after it opens the latch at the dock's magnet line first, dances in and homes the latch in the dock, three to four seconds on that pickup only. Away from a dock the closed latch opens only with a magnet: see [Taking a tool off by hand](by-hand.md#taking-a-tool-off-by-hand).
- **A close that fails** (an error in its move) says `INDX > The latch could not be closed (...)` once, and the idle timeout's own G-code still runs after it.
- **Motors off by hand** (`M84`, the motors off button) does not close it: INDX's own routines turn the motors off for a slide by hand onto a docked tool.

| Setting (INDX Suite interface: Settings, Machine, Latch at rest) | Default | |
|---|---|---|
| `_INDX_IDLE_LATCH.enabled` | on | Off: the latch stays open as before. `INDX_SETTING MACRO=_INDX_IDLE_LATCH VAR=enabled VALUE=0` |
| `_INDX_IDLE_LATCH.minutes` | 10 | The idle time before it closes, 1 to 240. |

INDX Macros has the setting, and it does nothing there: without latch homing INDX does not know where the open latch stands, so it cannot close it safely.

## MCU Latch Stop (Optional, Full Install)

An optional latch stop on the load cell's MCU, for the sensed latch moves of a pickup (the force lock and the lock past). It is off by default and changes nothing until you turn it on.

| Command | What it does |
|---|---|
| `INDX_LC_MCU` | Shows the mode and whether it can run on this printer. |
| `INDX_LC_MCU MODE=shadow` | The latch is stopped as usual, and each sensed move records where the MCU stop would have acted. The support log keeps the records. |
| `INDX_LC_MCU MODE=live` | The MCU stop acts. It needs `lc_mcu_live: True` in `[tmc_sg_log]` (printer.cfg, then restart) and a Kalico build INDX lists as tested; otherwise it is refused and the mode stays as it was. |
| `INDX_LC_MCU LOADED=1,2` (or `all`) | In live mode, tools with filament stay in shadow unless you name them here. |
| `INDX_LC_MCU MODE=off` | Turns it off. |

Shadow and live make each sensed move start a little later (about 0.1 to 0.2 s). Send the support log with any report about it.

## The Pickup and the Seat Check

When a pickup fails the check, what INDX does and what to do is in [A Pickup Fails the Seat Check](troubleshooting.md#a-pickup-fails-the-seat-check) in [troubleshooting.md](troubleshooting.md).

![Line drawing of the head seen from the front left and a little below, with a tool a short way off its front, toward the dock side. The tool is drawn in red and the head in the normal line colour.](img/tool-off-head.svg)

*A tool leaving the head toward the docks, as in a park. A pickup is the same move the other way.*

**The loose level** is 20 % of the tool's calibrated seat less 130 g for the noise of the two readings and less 80 g for the load cell stick (`lc_stick_seat_g`, fixed), at most `retry_empty_max_g` (also the level of a tool without a calibrated seat). For a 1430 g seat that is 76 g, so a failed pickup of a light tool stops and asks more often than it retries.

### How the Pickup Closes the Latch

With the full install the latch closes in the dock only until the clamp has clearly started (felt on the load cell), and the head pulls the tool out (the peel). Standing still out of the dock, the tool must hold `close_hold_frac` of its spring force (read with the latch partly closed, so a well held tool reads about half), never less than the loose tool level; then the latch closes fully there. No lock force is read in the dock, where the ooze stopper pushes on the nozzle and the dock magnets pull on the tool. <!-- EL-TC-085 -->

A tool that holds too little stops out of the dock with the heater off and the latch in mesh, not locked. In a print's tool change the print is paused instead of stopped, since the stop would end the print: nothing closes the latch, and `INDX_RESUME` parks whatever is on the head and runs the tool change again. In `G28` and in the print start prime it stops as before. A hold under the limit but over the loose tool level is read once more 0.3 s later, for the support log only; the decision is the first reading's. <!-- EL-TC-141 EL-TC-142 -->

### What the Seat Check Requires

The check weighs the tool against an empty-head reading taken seconds before the pickup, so load cell drift does not matter. The tool must pull the load cell by at least `home_min_force_g` in the direction a seated tool pulls it, and the lock must have reached the tool's spring force: for an empty tool on the full install, its clamp peak while closing must reach 75 % of its calibrated one. Or, at the latch's travel limit, the tool must weigh at least its pass level out of the dock: 68 % of its calibrated seat, and at least what a partly seated tool reads, 56 % of the seat, plus 130 g for the noise of the two readings and 80 g for the load cell stick. <!-- EL-TC-134 -->

| Setting | Default | What it does |
|---|---|---|
| `close_hold_frac` | 26 % | The share of its spring force a tool must hold after the peel. When the park before left the load cell shifted in the seated direction, the limit comes down by that shift (to the loose tool level at the lowest, which comes down with it, never under 130 g): the shift lets go when the next tool clamps, and the hold would read short by it. |
| `retry_empty_max_g` | 250 g | The loose tool level at most (per tool from its seat). |
| `home_min_force_g` | 590 g | The least a seated tool must pull the load cell. |
| `lc_stick_seat_g` | 80 g | The load cell stick inside the seat check's levels (`_INDX_CONSTANTS`, fixed). Not `lc_stick_g`, the allowance of the checks against a learned history. |
| `latch_over_force_mult` | 1.5 | Over-force: an empty tool's lock against its own clamp. |

### A Tool That Seats Weak

Some tools hold and clamp like the others but read a low or falling seat once the latch is fully closed. `INDX_CAL_LOCK` saves such a tool like the others, marks it (`t<n>_seat_weak`), names it with its numbers and leaves its seats out of the load cell refinement; the setup shows a warning. A marked tool passes its seat check:

- **Empty:** when its close was good (it held after the peel and its clamp peak reached 75 % of its calibrated one) and the load cell shows a tool at all (at least the loose level, never under 210 g, the noise of an empty head). The pickups of `INDX_CAL_LOCK` itself are judged the same way. <!-- EL-TC-087 -->
- **With filament** (or at its loading pickup): when it held after the peel and its sensed lock out of the dock reached its target.
- **After a frozen stop** (the filament met its plug, the latch short of the release), its weight says little about its seat, since the latch is held at the plug, so it passes by its lock: it held after the peel, the lock reached its target at a clamp this tool gives (up to 1.5 times its calibrated clamp), the lock ran on at least 0.8 mm before the plug (so it felt the tool, not the plug), and the load cell still shows a tool at all. <!-- EL-TC-114 -->

Otherwise (a bad close, a lock at its travel limit, a frozen stop that fails these) the levels above apply. After a bad close, look at its pin and latch spring. The load cell re-zero before a probe does not take a marked tool for a lost one, and its zero is never the one the other tools are compared with. <!-- EL-TC-088 -->

## Why a Lock Stops Short

- **By design:** the drive gears grip the filament only over the last part of the latch travel (from about 11.9 mm, so about 1.5 mm at a pickup), and the park pulls the same back. So a tool parked with a full nozzle comes back to its own plug at its next cold pickup, and a plain pulled tip drags a string up that the lock meets. [Tip shaping](tip-forming.md#tip-shaping) avoids both: it forms a short blunt tip and leaves it where the retraction put it.
- **How it clears:** the first heated forward extrusion of the distance the lock reported (`no retraction for the next <mm> mm`) carries the latch past the release; the console then says `the latch is past the release now`.
- **Without a sensed lock** (INDX Macros; on the full install, race mode locks and a tool recorded locked by hand) every pickup of a tool with filament in it is taken as up to 2 mm short (`INDX > T<n> locked without sensing, with filament in it: ...`) and handled as here until a heated push has carried it past. See [Full Install (Recommended) or INDX Macros](../README.md#full-install-recommended-or-indx-macros).

## Unfreezing at the Print Start

The print start and `CAL_Z_LOADED` unfreeze frozen tools themselves, so the first print after updating needs no extra step for tools already frozen in their docks. Before the first tap of a loaded tool's `PRIME_CLEAN`, a tool short of the release is heated in the air over its purge lane slot and pushed past the release while the head moves a few mm in X+, so the push lands as a short line where the blob goes: `INDX > T<n> is ... mm short of the release (frozen filament): heated and pushed past in the air over its slot before any tap`.

- `PRIME_CLEAN` then starts hot (hot taps). No tap ever runs on a frozen tool, hot or cold. If the push did not carry the latch past, it stops there.
- Primed tools are not tip shaped: their prime ends with the 8 mm retraction for the cooldown (step 7 of [PRIME_CLEAN](../README.md#prime_clean)), refilled before their first extrusion.

## A Dirty Reference Tool with a Cold Blob

When the clean's first (cold) tap touches more than `residue_mm` (0.6 mm) above the bed on a reference tool INDX knows is dirty from its own heating (flagged dirty, or right after an unfreeze), the clean does not stop: `PRIME_CLEAN: T<n> is dirty from INDX's own heating and its cold coast tap touched <mm> mm above the bed: heating it ...`. It heats 2 mm over the bed, taps the same spot again hot at 100 g, and runs the prime and wipe from there.

- A molten blob gives way under that tap. One that still reads `residue_mm` high when hot is something hard on the tip or on the bed, and the clean stops, as it does when the check tap after the wipe still reads `residue_mm` over the hot contact.
- A tool with no clean flag on record (not known to be dirty from INDX's own heating) still stops on a cold blob.

## Warm, Clean Reference Tool

A tool flagged clean can still be warm when G28 homes Z with it, and a warm nozzle is a little longer than a cold one. With an [expansion profile](z-reference.md#tool-expansion-profile) of that tool that covers its temperature, G28 turns the heater off, homes Z as it is and moves Z by the profile to what a cold home gives: `INDX > G28: touched at <T> C: the T<n> nozzle is +0.0xxx mm longer than at its cold reference <t0> C ...`. Nothing is heated for this. The profile is used only when it is known to 0.02 mm at 5.2 sigma (Settings, Machine, Homing and Z), the nozzle is at least 5 °C over its cold reference and no warmer than it was measured. A profile that does not cover it says so in one line; without a profile the home runs without a correction.

## G28 with a Loaded Reference Tool

Ooze or a blob on the reference tool's nozzle (after a load, for example) touches the bed early and sets Z0 higher by its thickness. G28 only homes, as on any Klipper printer: a G28 you type homes with the tool as it is and, when the reference tool has filament and is not flagged clean, says so in one line: `INDX > G28: T<n>, the reference tool, has <material> in it and is not flagged clean, so Z is homed with its tip as it is (plastic on the tip sets Z0 higher by its thickness). INDX_REF_CLEAN cleans it on the bed and homes Z again.`

The clean before the Z home runs when an INDX routine asks for it (on by default): the print start on its last Z home before the mesh (the `G28 Z` after the levelling when one runs, otherwise its `G28`), `INDX_REF_CLEAN`, the hot clean, the loaded Z offsets (`CAL_Z_LOADED`) and the trigger offset (`INDX_CAL_TRIGGER`). It also follows an unfreeze in G28 (see [G28 with a Frozen Reference Tool](troubleshooting.md#g28-with-a-frozen-reference-tool)): the unfrozen tool is hot and has fresh plastic on its tip. The clean says so: `INDX > G28: T<n>, the reference tool, has <material> in it: ...`. It takes Z from the scanner without touching (or Z still homed from before), runs `PRIME_CLEAN` in the tool's own purge lane slot at its print temperature, turns the heater off, retracts the tool and cools the nozzle to 70 °C with the part fan (with the soft wipe on the way), then runs the normal load cell Z home. The print start's prime refills the retraction.

- A prime that stops (residue on the nozzle, no extrusion) stops the G28 and nothing probes.
- Without a scanner and with Z not homed, Z is homed first with the tool as it is, then it is cleaned and Z homes again. With the purge lane off the tool probes as it is (one console line says so).
- On a gantry not levelled since the motors were last off, the bed in the purge lane can sit higher than Z0 says: the clean then never runs below the surface its taps found, and a hot tap lowers the coast and wipe by at most 0.10 mm.
- Loads of the reference tool purge in its purge lane slot too, not at a purge station. Tool change purges during a print do not change.
- The setting is in the INDX Suite interface (Settings, Machine, Homing and Z: Clean the reference tool on the bed when INDX homes Z). `INDX_SETTING MACRO=_INDX_REF_CLEAN VAR=enabled VALUE=0` turns it off: every Z home then probes with the tool as it is and its loads purge at the station.

**The scanner's Z against the load cell's.** The scanner's Z can sit a little off the load cell's, and the clean's taps assume the load cell's. So after the scanner sets Z without a load cell home behind it, INDX moves it by the median of the recent load cell homes against the scanner, counting only homes taken with a clean or empty reference tool (a refused home never counts, and in older history a touch more than 0.1 mm from the others is left out). With fewer than five such homes, Z stays as the scanner set it and the clean skips the hot coast on the bed and the soft wipe on its track (cold wipe only).

## Clean Flag

A tool whose clean passed its check (`PRIME_CLEAN` with a clean check tap, an `INDX_HOT_CLEAN` verdict of clean) is flagged clean (`t<n>_clean`, with what cleaned it and when); the tool tiles in the INDX Suite interface show Tip clean or Tip needs cleaning. As soon as its nozzle is heated above the glass transition of the filament in it (or of the last filament that was in it, when it is empty; 60 °C for an unknown material), it needs cleaning again: `INDX > T<n> heated above <Tg> C (the Tg of <material>): flagged as needing cleaning`. A reference tool flagged clean is not cleaned again before G28 (`INDX > G28: T<n> is flagged clean since ...: no clean before homing`); every probe check still runs.

## Park Check

After a park the load cell must show the tool's preload gone. If it does not, the tool may still be on the head (or something heavy, like a blob from a detached print, hangs on the nozzle). INDX then stops with the heater off and keeps the tool recorded on the head, not verified, with the latch recorded open as the park left it. Look, then record what you see: `G28 Z`, `CHANGE_TOOL` and `PARK_TOOL` wait until you run `INDX_SEAT_TOOL_BY_HAND`, `INDX_RELEASE_TOOL_BY_HAND` or `INDX_FORGET_TOOL`.

| Setting | Default | What it does |
|---|---|---|
| `min_change_g` | 380 g | The usual limit: the least the reading must change between the tool seated at the approach point and the empty head after the exit. |
| `lc_stick_g` | 140 g | The load cell stick allowance, taken off a stopper dock's own limit. |
| `lc_stick_seat_g` | 80 g | The load cell stick added to the floor (`_INDX_CONSTANTS`, fixed). |

- A released tool changes the reading by its preload, about 1000 to 2300 g.
- A [tool that seats weak](#a-tool-that-seats-weak) can move the load cell less than the limit when it leaves. With the full install the latch homing after the park checks it instead and the park goes on, with one console line. <!-- EL-TC-087 -->
- The support log gets every park (`park`: tool, change, limit, ooze stopper or not, and the load cell stick indicator, see Load cell stick).

### Docks with an Ooze Stopper

A stopper may hold the parked nozzle and lower a dock's park change, so a stopper dock is checked against its own normal once it has one. INDX records the change of its good parks (those that pass the usual limit, the last 20, in `t<n>_park_g`, with the tool in the dock and the load cell calibration).

- From 10 parks on, the dock's limit is their median less 5.2 sigma (sigma at its upper 95 % bound) less the stick allowance (`lc_stick_g`). It is never more than the usual limit (a dock's normal never stops a park the usual limit passes) and never under the floor, 300 g plus 80 g for the stick (`lc_stick_seat_g`).
- The usual limit is never under that floor either. With the defaults both are 380 g, so a stopper dock is held to the usual limit. A larger allowance lowers a dock's own limit only, never the floor or the usual limit. <!-- EL-TC-134 -->
- A park that passes only through the dock's own normal says so in the console and is not recorded, so the normal cannot teach itself downward.
- Another tool in the dock, a new load cell calibration or a change of the flag starts the record again.

**Why 300 g.** A tool still locked on the head carries its preload in both readings, so its change is only the noise of two readings seconds apart. 300 g clears that by the 5.2 sigma margin and stays well under the weakest released preload. <!-- EL-DOC-216 --> A load cell stick can add to that noise, hence the 80 g on top. <!-- EL-TC-073 --> A tool that hangs loose on the head after its latch opened changes the reading by its whole preload, like a parked one, so the park check passes it; the latch homing after the park catches that case ([A Tool Left Hanging on the Head](troubleshooting.md#a-tool-left-hanging-on-the-head)).

## When It Pauses

- **Deviation:** a heater settled at its target that reads more than 30 °C away from it for 3 s in a row. On a heater with Kalico's MPC, also more than 30 °C away from the model's temperature; on the INDX heater, also more than 30 °C above its model. A model above the reading has its own rule, below. A working heater held at its target stays within a few degrees; 30 °C means a fault such as a loose thermistor, a tool that does not couple to the induction coil, or a heater fault.
- **Before a `verify_heater` shutdown:** INDX keeps the same count `verify_heater` keeps (its `max_error`, `hysteresis`, `heating_gain` and `check_gain_time`, read from your config) and pauses when that count would shut Klipper down within 5 s, on two readings in a row. A fast fall therefore pauses sooner than the 3 s above.
- **Before a model shutdown:** when the INDX heater model expects the nozzle more than 40 °C hotter than the reading (10 °C short of Kalico's 50 °C limit), on one reading, also during a tool change or homing. The heater model is Kalico's prediction of the nozzle temperature from the power the heater gives, not a second target. A gap between 35 and 40 °C stops nothing: with the nozzle on its target it means the model does not fit the filament or the part fan, and INDX says so once per print and names the fix. <!-- EL-HEAT-003 --> While heating up the model can run far ahead of the reading, so this rule acts then too, on one reading more than 40 °C above it (10 °C short of Kalico's limit).
- The message and the warning name the fix from what is measured for the tool on the head: `LOAD_FILAMENT TOOL=<n> MEASURE=1` first when the tool has no measured filament values (none saved, or only the preset's), `INDX_CAL_FAN` as well when the part fan term is still the assumed one, and the heater, its thermistor and the tool's coupling when both are measured. With the reading far below the target it says it is a heating problem and names the hardware. [What to do](troubleshooting.md#the-heater-soft-stop-the-heater-model-expects-the-nozzle-hotter).

It leaves alone: heating up and cooling down to a new target for the deviation rule and the `verify_heater` count (they start once the heater has reached it), a heater with target 0 (every heater off INDX does: parks, park cooling, tool changes, taps), the deviation rule during a tool change or homing, and everything while the heater model is calibrated. A drop of more than about 120 °C within a second (a thermistor torn off, an open circuit), or a model gap growing by more than a few °C a second, still reaches Klipper's own checks first, and they stop Klipper at once.

## After the Pause

The heater stays as the pause leaves it. A pause waits for a running tool change or purge to finish, and the heater is never turned off under it. Only once the print is paused, and only when the heater keeps drifting and `verify_heater` would still shut Klipper down within 2 s, or the model gap comes within 10 °C of its limit, does INDX set that one heater's target to 0 (the state the shutdown would leave it in, without the shutdown) and say so. `verify_heater`, `max_temp` and every other Klipper check stay on and unchanged.

**Settings** (Settings, Machine, Safety watches): on/off, the deviation (30 °C), the time (3 s), the bed.

Suggested by steviemcwonder (Discord).

## Retraction by Way of Printing

| Way of printing | What happens |
|---|---|
| **Purge station** | The park adds the park retraction. The station refills the whole park total into the purge, purges, and retracts only the slicer's tool change retraction, which the slicer deretracts at the first print move. Nothing more is pushed back over the print than `refill_loss_mm3` and the tool's refill adjustment (both 0 by default). |
| **The first use of a tool in a print** | PrusaSlicer deretracts a tool at its first print move only when it retracted it before. INDX's PrusaSlicer tool change G-code sets the slicer's own record of that (`e_retracted`, as Prusa's CORE One INDX profile does) with the wipe tower off and tells INDX the amount (`DERETRACT=`), so the tool reaches the print retracted by the slicer's short retraction and the slicer deretracts it there, never refilled on the way. Without `DERETRACT=` (OrcaSlicer, an older G-code) INDX pushes the retraction back on the way at a tool's first use, as before. |
| **Wipe tower** (`TOWER=1`) | No park retraction (the slicer handles the old tool on the tower). Anything INDX left retracted beyond the slicer's retraction is pushed back on the way to the tower, so the tower primes from a full nozzle; the tower's own deretract is the slicer's retraction, not counted twice. No return over the infill: the slicer goes to the tower. |
| **Neither** (`TOWER=0`, no station) | The park adds the park retraction, as with a station, whatever the slicer's retraction. At the next pickup INDX pushes back what the slicer will not deretract, at the infill spot or on the way back, and the slicer deretracts its own short retraction. |
| **No `TOWER=` on the line** (an older tool change G-code) | INDX uses `WIPE_TOWER=` from the `INDX_PRINT_START` line when it is there. Otherwise it adds no park retraction (except for a purge station change, which implies the tower is off) and everything else works as before. |

## The End of a Tool Change in a Print: Back Over the Infill

A returning tool comes back retracted (by the slicer's tool change retraction, or by a purge station's own). Refilling it lets the hot nozzle ooze for a moment; done on the way back over the print, or in the slicer's first deretract (at its first point, often the outer wall's seam), that leaves a blob on the wall after each change. So, above the first layer:

1. `PRINT_TOOLCHANGE` reads ahead in the print file (from the line after it) for the incoming tool's own first infill line on this layer, at least 3 mm long: sparse infill or internal solid infill, never top solid infill, bridges or ironing, never an excluded object.
2. At the end of the change the head travels there at the z_hop height with the nozzle still retracted, goes down to `clear_mm` over the highest point printed so far at that spot, and pushes back the refill there ([Refill and Bookkeeping](#refill-and-bookkeeping)).
3. It wipes 4 mm along the line and goes back up to the z_hop height. The wipe sheds what oozed onto a line the slicer prints next, on this layer.
4. When the slicer deretracts the tool, it then travels to its first point and deretracts (its `G1 E<RETRACT>`): that refills its own retraction.

Nothing printed is higher than the height the change started at, nor than the print height of that infill line (under it lies an earlier layer). The nozzle stops 0.3 mm over the lower of the two and never touches.

The change ends the plain way (the push back on the way, the slicer's deretract at its first point) when there is no such line (a tool that prints only walls on that layer, before its next change or the next layer), on the first layer, with a front purge lane in use, when the print is not printed from a file, when the spot is not at least 2 mm on the bed side of the dock clearance line, when a purge station held the print, or for a plain change whose retraction is shorter than the latch guard's 2 mm right after a pickup.

### Refill and Bookkeeping

After a purge station visit the tool is retracted by what the station left it at (`t<n>_retracted`: the slicer's tool change retraction after a tool change purge). The slicer deretracts it by its tool change retraction (`RETRACT`) when it retracted it, else by nothing. INDX pushes back the sum of:

- the net: the station's retraction less the slicer's, 0 when the slicer retracted the tool;
- `refill_loss_mm3` (`_TC_INFILL`), as length of the extruder's filament: a refill from a deep retraction does not fill the melt zone again completely, and that volume would be missing from the start of the next line;
- the tool's own refill adjustment `t<n>_refill_adj_mm` (Tool properties on the Tools tab, or the Tool library on the Settings tab; a tool without its own uses `refill_adj_mm`).

Tune a filament further with the slicer's deretract.

- The sum is never silently less than the net: only a negative adjustment can take it below. A sum below 0 is retracted at the spot after the wipe, just before the hand back (through the latch guard; skipped with a console line if the guard refuses).
- Without a spot, the same sum is pushed on the way back, and on the station's RESUME after it held the print.
- A station that left less than the slicer deretracts: the difference is retracted there and nothing is added.
- INDX's own retraction (a tool's first pickup in the print after the print start prime) gets the plain difference.
- Either way `t<n>_retracted` is set to 0 after the spot: the nozzle counts as the slicer expects it.
- The macros read the values at each change, so a new value applies at the next tool change, no reload.

**Tuning.** `INDX_REFILL_TUNE LOSS=<mm3>` and `INDX_REFILL_TUNE TOOL=<n> ADJ=<mm>` set the refill loss and a tool's adjustment for the running print only (safe between tool changes, the next change uses them) and print them in one console line. `SAVE=1` keeps the given values, `RESET=1` goes back to the saved ones, no parameters shows them. `tools/refill_tower.py` writes a tuning tower: one small square per tool, every tool on every layer, bands with one value each and a groove at the start of every band. Print one for the refill loss with all tools, save the band whose starts look right (`INDX_REFILL_TUNE LOSS=<mm3> SAVE=1`), then one per tool that still starts starved or with a blob, for its adjustment.

### Infill Spot Settings

Settings, Machine, Docks and tool change; or `INDX_SETTING MACRO=_TC_INFILL VAR=<name> VALUE=<value>`.

| Setting | Default | What it does |
|---|---|---|
| `enabled` | on | Off: the push back on the way, the slicer's deretract at its first point. |
| `clear_mm` | 0.3 mm | How far over the highest printed point the nozzle stops. |
| `refill_loss_mm3` | 0 mm3 (0 to 20 mm3) | Added to the refill after a purge station visit. |
| `refill_adj_mm` | 0 mm (-5 to 5) | The refill adjustment of a tool without its own; a tool's own `t<n>_refill_adj_mm` has the same range. |
| `wipe_mm` | 4 mm | The wipe along the line; 0 for no wipe. |
| `park_retract_mm` | 5 mm (0 to 15) | See [Tool change retraction and the park retraction](../README.md#tool-change-retraction-and-the-park-retraction). |

`printer.indx_api.tc_spot` shows the last spot found, or why there was none.

### Why It Reads the Print File

Klipper does not see the slicer's comments, and no slicer passes such a point to the tool change G-code. PrusaSlicer (2.7 to 2.9, and its CORE One INDX profile) gives the tool change G-code the tools, the layer number, `layer_z`, `toolchange_z`, `max_layer_z`, the tool change count and the position before the change; the next point is the outer wall's seam, not infill. OrcaSlicer's `x_after_toolchange` and `y_after_toolchange` are the wipe tower's start. Klipper's object outlines for excluding objects are footprints over all layers: their middle can lie over a finished top surface or over air, so they are not used.

**Slicer tip.** With external perimeters printed first (PrusaSlicer `external_perimeters_first`, OrcaSlicer wall order outer/inner), the slicer's first point after a change is on the outer wall, where any blob shows. Printed last (`external_perimeters_first = 0`, wall order inner/outer), the first point is an inner wall and any small deretract blob that is left ends up inside the wall.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
