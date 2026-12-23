# Troubleshooting: Stop Messages and What to Do

The stop messages that come with a table of what to do, and the print start and cancel cases, each under a heading that names the situation, in the order you meet them: after the print start, at a pickup, at a park, at G28, and when you cancel.

The Help tab of the INDX Suite interface, What Is Wrong?, is a guided troubleshooter for 23 problems; a pasted error message finds the right one.

![The Help tab's What Is Wrong? card: a box "Describe it, or paste an error message", a Tool choice from T0 to T3 with each tool's name and the button Stop the calibration, heater off; below, the first problems of the list, such as Little or nothing comes out of the nozzle and Oozing, strings or blobs at tool changes.](img/page-help.png)

*The top of the Help tab. Pick a problem or paste the message.* Below are the cases it does not walk through. For a message that may be normal in this beta, see [docs/beta-known-issues.md](beta-known-issues.md).

Problems with the hardware, the connection to the INDX board and the first setup (a board that does not connect, an [MCU protocol error after a Kalico update](troubleshooting-hardware.md#mcu-protocol-error-after-a-kalico-update), the extruder direction, a nozzle that does not heat, a jam) are in [troubleshooting-hardware.md](troubleshooting-hardware.md).

## Contents

- [First Layer Too High After the Print Start](#first-layer-too-high-after-the-print-start)
- [Re-Zero Shift Is Large](#re-zero-shift-is-large)
- [The Print Start Stopped After a Dialog](#the-print-start-stopped-after-a-dialog)
- [The Print Start Asks About the Homing](#the-print-start-asks-about-the-homing)
- [A Pickup Fails the Seat Check](#a-pickup-fails-the-seat-check)
- [A Pickup Reads a Weak Hold After the Peel](#a-pickup-reads-a-weak-hold-after-the-peel)
- [The Half-Seated Interlock](#the-half-seated-interlock)
- [The Latch Homing Finds No Stop](#the-latch-homing-finds-no-stop)
- [No Automatic Retry](#no-automatic-retry)
- [A Tool Left Hanging on the Head](#a-tool-left-hanging-on-the-head)
- [The Heater Soft Stop: the Heater Model Expects the Nozzle Hotter](#the-heater-soft-stop-the-heater-model-expects-the-nozzle-hotter)
- [A Tool Touches the Bed Lower Than Its Saved Z Offset](#a-tool-touches-the-bed-lower-than-its-saved-z-offset)
- [G28 Sees a Tool on an Empty Head](#g28-sees-a-tool-on-an-empty-head)
- [A Tool on the Head Is Not Confirmed](#a-tool-on-the-head-is-not-confirmed)
- [G28 with a Frozen Reference Tool](#g28-with-a-frozen-reference-tool)
- [Camera On The Bed?](#camera-on-the-bed)
- [The Camera Was Moved](#the-camera-was-moved)
- [The Load Cell Calibration Finds Almost No Force](#the-load-cell-calibration-finds-almost-no-force)
- [A Macro of Your Own Has an INDX Macro's Name](#a-macro-of-your-own-has-an-indx-macros-name)
- [A Load Was Stopped or Refused](#a-load-was-stopped-or-refused)
- [Cancel Does Not Stop the Print](#cancel-does-not-stop-the-print)
- [What Is Locked During a Print](#what-is-locked-during-a-print)

## First Layer Too High After the Print Start

The tip carried residue into the re-zero. Check it with a camera if you have one, or with the [residue check](z-reference.md#residue-check-against-a-cold-clean-tool). Make sure `PRIME_CLEAN` includes the cold wipe.

## Re-Zero Shift Is Large

Compare the two `re-zero` lines in the console. A shift inside the noise band is reported and not applied.

| The two lines show | It points to |
|---|---|
| Both small, within about 0.01 mm of each other | A clean run |
| A large shift in pass 1 that pass 2 does not repeat | Residue |
| A large shift in both | The tool's CAL_Z offset, or bed growth after G28 |

## The Print Start Stopped After a Dialog

<!-- [EL-PRI-064] -->
**What you see.** You answered the tool mapping dialog (or the homing question), and then the print start stopped, for example because the print check found a material that does not fit: "INDX: the print start stopped (...). The print is cancelled".

**Why.** The print file is already past its print start line when you answer a dialog. A RESUME would print the rest of the file with no bed heat, homing, levelling, mesh or prime, so INDX cancels the print instead, the same way a print without a dialog ends when its print start stops.

**What to do.** Fix what the console says (for example load the right filament, or record what is loaded), then start the print again. If the cancel itself did not go through, the print stays paused and RESUME is refused: run `CANCEL_PRINT`, then start the print again. Never resume a print whose start stopped.

## The Print Start Asks About the Homing

<!-- [EL-HOM-039] -->
**What you see.** The print waits (full install) or stops (INDX Macros) before anything heats, with a dialog "INDX Homing Is Not in Use".

**Why.** Your `printer.cfg` replaces INDX's `[homing_override]` (or uses `[safe_z_home]`, or has none). The print start's G28 would then run that homing with none of INDX's checks: the seat check, fetching the reference tool, the frozen tool handling. A homing that does not know about the docks can drive the head into the dock row.

**What to do.** Use INDX's homing: remove your own `[homing_override]` (or `[safe_z_home]`) from `printer.cfg` and restart, see [Homing](printer-cfg.md#homing). Sensorless homing settings have their own place there. Until then the dialog offers **Proceed anyway**, which runs the print with your homing: on the full install the print goes on, on INDX Macros the next start of the print goes through. With **Remember my choice** ticked it no longer asks; Settings, Machine, Homing and Z, "Let a print start with a homing that is not INDX's" takes that back. **Cancel the print** (or Close) leaves it as it is.

## A Pickup Fails the Seat Check

A pickup locks the latch on the tool in its dock and pulls it out; then the seat check weighs it. A tool that passes: `T<n> seated: load cell <g> g against the empty head`. <!-- EL-TC-166 -->

**The rule.** The check takes the larger of two readings, both against an empty-head reading taken just before the pickup: the seat after the lock, and (full install) the hold after the peel. A pickup stops when that is under `seat_floor_g` (450 g, in `indx.cfg`), and also when the seat after the lock reads like an empty head, under 150 g, however much the hold read: the hold is read with the latch still at its clamp position, the seat after the lock is how the tool prints. Good pickups on the beta printers read 717 g and more, and none seated under 218 g after the lock; an empty head reads under about 150 g. <!-- EL-TC-169 --> Everything else the check reads (the tool's own levels, a lock at its travel limit, a low clamp peak, a lock far over the tool's clamp, a weak hold) is logged with its value, and the few worth a look give one console line: `INDX > T<n>: ... It held <g> g, so it counts as seated ...; logged, the pickup goes on.` Look at that tool when it is convenient. Without a calibrated load cell nothing can be weighed, and the check fails as before for a tool with saved lock values or a lock at its travel limit.

When the check fails, INDX turns the heater off and decides from the reading where the tool is:

| Case | What INDX does, and what to do |
|---|---|
| **Not seated, the tool stayed in its dock** | `T<n> did not seat ... The pickup may have pulled T<n> partly out of its dock`. The head is recorded empty. Push the tool fully back into its dock by hand, then try again. |
| **Possibly on the head, badly seated:** under the floor, but the latch reached its lock target or the load cell still reads the tool's loose level or more | `T<n>: the load cell reads only <g> g against the empty head, under the <g> g a seated tool shows ...`. The tool stays recorded on the head, so the next move parks it instead of driving a loaded head into another dock. |
| **Held after the peel, not after the lock:** the hold read a tool but the seat after the lock reads under 150 g | `T<n>: after the lock the load cell reads only <g> g against the empty head, like an empty head, although it held <g> g after the peel`. The tool stays recorded on the head. |
| **A reading the wrong way** (signed seat check): as much force the other way as the floor is something pressing on the head or a caught tool | Stop. |

In the last two cases INDX also sets the [half-seated interlock](#the-half-seated-interlock). In a print a failed check pauses the print instead ([No Automatic Retry](#no-automatic-retry)).

| Setting | Default | What it does |
|---|---|---|
| `seat_floor_g` | 450 g | The least a pickup must show to count as seated: good pickups on the beta printers read 717 g and more, an empty head under about 150 g. A tool that stops under it needs its seat looked at (its pin, its latch spring, its dock). Raise it if an empty head passes; never under 250 g (an empty head's spread). Settings, Machine, Load cell. |

## A Pickup Reads a Weak Hold After the Peel

<!-- [EL-TC-012] [EL-TC-137] [EL-TC-166] -->
**What you see.** With the full install a pickup's console says the hold after the peel was under 26 % of the tool's spring force, and the pickup goes on.

**Why.** The latch closes in the dock only until the clamp has started, and the head pulls the tool out (the peel). Standing still out of the dock the tool's hold is read before the latch locks it fully. The hold no longer stops a pickup or pauses a print on its own: it counts toward the seat check, which stops when both the hold and the seat after the lock are under `seat_floor_g`, or when the seat after the lock is under 150 g whatever the hold ([A Pickup Fails the Seat Check](#a-pickup-fails-the-seat-check)). A park just before can leave the load cell shifted, which makes a healthy tool's hold read short; the line says so when it did.

**What to do.** Nothing at once. When the same tool says it again and again, look at its pin, its latch spring and its dock.

## The Half-Seated Interlock

The interlock (`seat_suspect`) holds the printer until someone has looked at the head: `G28 Z`, `CHANGE_TOOL` and `PARK_TOOL` refuse with `T<n> may be half seated or loose on the head after a failed pickup or park. Look at the head first.` The stop and the refusal each open a dialog with these choices as buttons. It survives a restart, and the next passed seat check clears it too.

| You see | Clear it with |
|---|---|
| The tool fully on | `INDX_SEAT_TOOL_BY_HAND TOOL=<n> LOCKED=1` (`FORCE=1` locks a loose one) |
| A tool to take off | `INDX_RELEASE_TOOL_BY_HAND` |
| No tool on the head | `INDX_FORGET_TOOL` |

## The Latch Homing Finds No Stop

<!-- [EL-TC-138] [EL-TC-139] -->
**What you see.** With the full install a park, a pickup or `INDX_CAL_LATCH` says the latch homing found no stop, or that it did not run.

| The message says | Why, and what to do |
|---|---|
| `The latch homing needs <mm/s> mm/s, but [extruder] allows only <mm/s> mm/s for moves of the extruder alone` (at the start), or `The latch homing did not run` | The latch homing reads StallGuard only at 80 % of its speed or more. Klipper takes the limits for moves of the extruder alone from `nozzle_diameter` under `[extruder]` when `max_extrude_only_velocity` and `max_extrude_only_accel` are not set. Check `nozzle_diameter` (0.04 where 0.4 was meant holds the latch under 1 mm/s), or set the two limits, then restart. |
| `INDX_CAL_LATCH: the latch is not at its open position (its homing found no stop)` | A latch that is closed opens and homes only with a magnet on the activation button, which a dock gives. With the head out of a dock: pick up a tool and run `INDX_CAL_LATCH` again (it parks that tool first, and the park homes the latch in the dock), or hold a magnet, or another tool's magnets, on the button. If no clear stop is found with the magnet either, check as in the next row. |
| `INDX_CAL_LATCH: the free-running band is too low or too short` or `Latch homing threshold <n> not saved` | Check in this order. 1. Hold a magnet on the activation button on the head through the whole calibration, not only at its start. 2. The extruder motor's wiring and its `run_current`. Then run `INDX_CAL_LATCH` again. If it still fails, send a support bundle taken right after: the numbers in the message help in a report. <!-- EL-CAL-035 --> |
| `its homing found a stop <mm> mm into its search, not trusted` | The stop came outside the band where the opening stop is expected. Something else stopped the latch: look at the latch and the tool in the dock. |
| `INDX ! T<n> dock: the latch stop came late in <n> of its last <n> parks` or `The latch stop came late in many of the last parks at <n> docks` | A warning, nothing is stopped. The stop is one point in the head, the same for every dock; late is 1.2 mm or more into the search, or no stop on the first try. At one dock it points at that dock's magnet or its tool: look at both when the printer is free. At three docks or more it points at the head: look at its activation gear. INDX_STATUS shows it too. See [A Late Latch Stop](tool-change-checks.md#a-late-latch-stop). |
| A park or pickup in a dock finds no stop, with the limits in order | Run `INDX_CAL_LATCH` so the homing gets a threshold of its own. If it still finds none at one dock only, check that the dock's magnet is still in place. Otherwise send a support bundle. |
| `Latch homing in the dock found no stop (StallGuard <a> to <b>, ...). Backing off ... and homing once more.` | A park's homing found no stop and tries once more. Found the second time, the head is probed for a tool after the exit and the park goes on when it is empty. `second try: stop <mm> mm into its search. ... the unlock ran about <mm> mm short` means the unlock moved the latch little or not at all and the two homings opened it instead: the park goes on the same way, but if it comes again and again, send a support bundle. A stop that follows (`found no stop (...), and a second homing after a back-off ...`) carries both homings' StallGuard values: send a support bundle with it. <!-- EL-TC-143 EL-TC-148 --> |

## No Automatic Retry

A pickup that touched the tool without clamping it can pull it partly out of its dock, and a second attempt would drive into it.

| When | A failed pickup |
|---|---|
| During a print | Pauses the print with the heater off. RESUME redoes the tool change once you have dealt with it. For holds at print start, see [When the Print Start Holds](../README.md#when-the-print-start-holds). |
| Outside a print | Stops. |
| Inside G28 (the reference tool fetch) | Always stops, so the print start stops with it. |
| In sport or race mode | Switches to normal tool change speed and says so. It stays normal, also after a restart, until you choose the mode again. |

## A Tool Left Hanging on the Head

A park that missed its dock (the head off in X or Y: lost steps, a wrong X/Y home) can open the latch with the tool still on the head, hanging unclamped. <!-- EL-TC-075, EL-TC-097, EL-TC-098 --> The park check cannot see that, since such a tool reads like an empty head, but the latch homing can: a good park finds the stop within about a millimetre, while an open that ran against a hanging tool lost steps and the stop comes further in. The band is the same for every dock: no dock learns a wider one of its own.

**When it stops.** A park's latch homing that finds its stop outside the band, or finds no stop once `INDX_CAL_LATCH` has set its threshold, stops right after the exit, before the head goes anywhere else: heater off, the tool still recorded on the head, the [half-seated interlock](#the-half-seated-interlock) set, and `T<n> may still hang on the head: the park's latch homing, in the dock before the exit, found its opening stop <mm> mm into its search ...`. The text says what the load cell saw at this park: that it saw the clamp let go of the tool (which does not tell whether the tool left the head, as a tool hanging unclamped reads like an empty head), or that it could not tell whether the tool was released. It lists the possible causes: the activation gear in the head engaged late, the latch motor lost steps, or the park missed the dock. Look at the head:

| You see | Do this |
|---|---|
| A tool hanging on the head | Hold it and run `INDX_RELEASE_TOOL_BY_HAND`, then put it in its dock by hand. |
| The tool in its dock and the head empty | `INDX_FORGET_TOOL`, only after you have looked: it moves nothing and goes by what you say. It asks how the latch is: not sure, answer closed. |

Then `G28 X Y` before the next tool change. When `INDX_RELEASE_TOOL_BY_HAND` says the open is not proven, the tool may still be locked on: [Taking a Tool Off by Hand](by-hand.md#taking-a-tool-off-by-hand) has what counts as proof and the way on.

**When the homing made the lost steps up** (the stop later than the band but inside the latch travel), the latch is open and homed, but a park that missed its dock looks the same. So INDX first checks the head for a tool, in about two seconds, at every park whose stop came past 2.0 mm into its search, at every dock alike (except a park from a hard lock or one run with its check off): out of the dock it closes the latch with the load cell watching, the way a pickup senses the clamp.

| Result | What happens |
|---|---|
| Nothing clamps up to the lock limit | The head is empty. The latch goes back open and the park goes on, with a console line that counts how often this tool's unlock has run short (`T<n> park: nothing clamped ... the head is empty`). If it keeps happening, look at that dock and at the tool's latch. |
| A clamp | INDX holds the tool there (latch in mesh, not locked) and stops with `T<n> is still on the head ...`. Hold the tool, `INDX_RELEASE_TOOL_BY_HAND`, put it in its dock by hand, then `G28 X Y`. |

A stop of 1.8 to 2.7 mm into the search is marked in the support log, and in the console line about the unlock that ran short when it is past 2.0 mm: it looks as if the first moves of the park turned nothing. That is a mark, not a diagnosis, and not harmless: a park that missed its dock can stop there too. That the load cell saw the release does not prove that the tool left the head.

Without a load cell reading, or when the homing found no stop, INDX stops as above without this check.

It costs no time of its own: the homing runs anyway. It does not run after a park that opened the latch from a measured lock (no homing there), in race mode or without the full install; there a dock sensor is what can still catch it.

## The Heater Soft Stop: the Heater Model Expects the Nozzle Hotter

**What you see:** the print pauses with a line like `INDX heat watch: extruder reads 219.6 C, at its target of 220 C, but the heater model expects it 40.9 C hotter (260.5 C) for the power it is giving. The model does not fit this filament or fan.` The nozzle is fine: it holds its target.

"Below its heater model" means this: Kalico's INDX heater predicts the nozzle temperature from the power it gives, the tool, the filament and the part fan, and the reading is lower than that prediction by the gap in the message. The model is not a second target, so a model temperature far above the target is not what the nozzle does. It only means the model's filament or fan values do not fit what you print. INDX pauses when the gap reaches 40 °C, 10 °C before Kalico itself would shut the printer down at 50 °C. From 35 °C it warns once and the print goes on.

**What to do, in this order:**

1. If the message says the part fan term gives too few watts at full fan, under the 1.5 W of a working duct, the fan term was measured with the fan not blowing at the nozzle (duct off or loose, or another fan set as the part fan). Fit the duct and run `INDX_CAL_FAN CONFIRM=1`. Measuring the filament does not help then. INDX already runs on the assumed fan term for your part cooling meanwhile ([Part Fan Term](setup-streamline.md#part-fan-term)).
2. If the message says the tool has no heater model measured on its nozzle kind (a printer with CHT and Standard nozzles), run `INDX_CAL_HEATER TOOL=<n>` on that tool, empty: it measures the model for that kind ([One Heater Model per Nozzle Kind](first-startup.md#one-heater-model-per-nozzle-kind)).
3. Measure the filament of the tool on the head: `LOAD_FILAMENT TOOL=<n> MEASURE=1` (the message names the tool). It measures the filament's heat capacity and saves it for that tool. Without it the model uses the preset of the material, or nothing.
4. If the message names `INDX_CAL_FAN`, run it too (about 15 minutes, the bed clear). It measures what the part fan takes from the nozzle.
5. When the message says the filament is measured (and the part fan, when it was on), check the heater, its thermistor and the tool's coupling. With the part fan off at the stop the message does not name the fan: it played no part.

A stop during `LOAD_FILAMENT MEASURE=1` that turns the nozzle's heater off makes that measurement void: the load says so, saves nothing measured, and the tool keeps its earlier filament values (or the preset). The message then does not ask for `MEASURE=1` again but names the cause; fix it and load again. A measurement far outside what the material can take (for example PETG at twice its preset or more) is not saved either: it soaked up the heater model's error, so check `INDX_CAL_HEATER` and `INDX_CAL_FAN` first.

When the reading is far below the target instead (a tool that heats up slower than its model expects), the message says so and names the same fixes in the same order: the filament and the part fan first, the heater, its thermistor and the tool's coupling once both are measured. `RESUME` reheats. The rules and limits: [When It Pauses](tool-change-checks.md#when-it-pauses).

## A Tool Touches the Bed Lower Than Its Saved Z Offset

<!-- [EL-PRI-063] -->
**What you see.** A print start is held, or a Z check outside a print stops, with `T<n> still touches the bed <mm> mm lower than its saved Z offset on a second tap, and its taps do not agree` or `T<n> consistently touches the bed <mm> mm lower than its saved Z offset`.

**Why.** Plastic on a nozzle makes it touch the bed higher, never lower, so cleaning that nozzle is not the fix, and a tap that touches lower is tapped once more without a clean. <!-- [EL-PRI-073] --> Lower points at one of these:

| It points to | What to check |
|---|---|
| The Z home | Z was homed with plastic on the reference tool's nozzle, so every other tool touches low. Clean the reference tool: `INDX_REF_CLEAN` cleans it on the bed and homes Z again (a G28 you type homes with it as it is and says so). `INDX_SETTING MACRO=_INDX_REF_CLEAN VAR=enabled VALUE=1` turns on its clean before INDX's Z homes when it is off; the text says when it is. |
| The tool's saved offset | Tools were moved between docks or a nozzle was changed: run `CAL_Z`. |
| A tool or bed that moves | A tool loose on the head, a nozzle not tight, a bed that is not held down. |
| The reference tool itself touching lower | Its own Z home had plastic on the nozzle that is gone since, or the bed sits lower here than at the Z homing spot. |

**What to do.** Cancel, check those, and start the print again: the start homes Z again. A `RESUME` only starts the prime over against the same Z home. Outside a print, home Z again (`G28`) before the next try.

A tool that touches higher keeps the advice to clean its nozzle.

## G28 Sees a Tool on an Empty Head

<!-- [EL-HOM-044] -->
**What you see.** With no tool on the head, `G28` stops with `Cannot home Z: the load cell reads <g> g in the seated direction against ..., like a tool held on the head ..., but INDX has no tool on the head.`

**Why.** Before it homes Z, G28 weighs the head to check that the load cell and the recorded tool agree: a tool INDX does not know about would be driven into a dock. The weight is counted from the load cell calibration's zero, which drifts with time and temperature, on some printers by a kilogram or more between a cold morning and a warm afternoon. Within 10 minutes of a park that saw its tool leave the head, with no tool picked up or recorded since and the motors still on, G28 counts from the empty head that park weighed instead, so drift does not stop it then. The message says which zero it used and how old it is.

**What to do.** Look at the head. A tool on it: `INDX_SEAT_TOOL_BY_HAND TOOL=<n>` locks the latch on it and records it, then `G28`. The head empty: the calibration zero has drifted. `INDX_FORGET_TOOL` does not help here (INDX already has the head empty, and it changes nothing the check reads). Confirm the empty head once: `INDX_CONFIRM_EMPTY`, or in the INDX Suite interface the button The head is empty but INDX sees a tool (Tools tab, Head: by hand), then `G28` within 10 minutes. The next seat check trusts it once and stores nothing, so a calibration and `SAVE_CONFIG` are not needed: a calibration made warm reads off again on a cold morning. <!-- EL-HOM-049 -->

When the message names a park from the last few minutes, an empty head is unlikely and the confirm does not apply; if the head is empty all the same, calibrate the load cell by hand (`INDX_CAL_LOADCELL CONFIRM=1 HEAD_EMPTY=1`, then `SAVE_CONFIG`). If this comes back every day, send a support bundle: the seat reads now log the temperatures, which is the data for a better fix.

## A Tool on the Head Is Not Confirmed

<!-- [EL-TC-156] -->
**What you see.** `G28`, or a tool change or park while Z is not homed, stops before any dock with `Cannot home Z:` (from G28) or `Cannot change tools (T<n>)` / `Cannot park the tool (PARK_TOOL)`, then `the load cell reads <g> g in the seated direction, at least the <min> g of a tool held at full lock, but T<n> was recorded on the head without proof ...`. Just before it, a line says the tool `is recorded on the head but was not confirmed there since a stop or a race mode pickup`, and often that its last lock `could not feel frozen filament` or `stopped short of the release`, so it cannot be checked by pushing its filament.

**Before it stops.** The INDX Suite interface shows such a tool before anything refuses: the status line says `T<n> on the head, not confirmed.` and the Head: by hand card offers Confirm the tool on the head ([Head: by Hand](by-hand.md#a-tool-on-the-head-not-confirmed)).

**Nothing homes Z on a tool change.** With Z not homed, a tool change homes X and Y only, makes one blind Z hop, and checks the tool on the head before any dock. Its lines name the tool change and say that Z is not homed; this stop is that check, not a Z home. A refused try does not hop Z again: with the motors still on, the next try runs at the same height.

**Why.** A race mode pickup does not check the seat, and some stops keep a tool recorded on the head without proof. Such a tool has to be proven before Z homes or a dock is reached, since a tool that is not there would be driven into a dock. The load cell alone is no proof, however much it reads: it counts from the calibration's zero, which drifts. The proof that does not drift is pushing the tool's filament against its plug, and a lock short of the release on frozen filament (or a race mode lock, which cannot feel it) rules that push out, since the extruder would drive the latch.

**What to do.** Look at the tool on the head.

- It sits fully and firmly on the head: `INDX_CONFIRM_TOOL TOOL=<n>`, or in the INDX Suite interface the button Confirm the tool on the head (Tools tab, Head: by hand), then `G28` or the tool change again. With the reference tool short of the release, G28 heats it and pushes it past the release before Z is probed ([G28 with a Frozen Reference Tool](#g28-with-a-frozen-reference-tool)). Do not lock it again with `INDX_SEAT_TOOL_BY_HAND`: with its lock short of the release that drives the latch into the frozen filament.
- It hangs or moves when you touch it: hold it, `INDX_RELEASE_TOOL_BY_HAND` (a hot tool cools first), put it in its dock, then `G28`.
- The head is empty: `INDX_FORGET_TOOL`, calibrate the load cell with the head empty (`INDX_CAL_LOADCELL`), then `G28`.

<!-- [EL-HOM-048] -->
**The two zeros disagree.** Within 10 minutes of a park that saw its tool leave the head, with the same load cell calibration, G28 also weighs a recorded tool against that park's empty head. A reading that is seated against the calibration but not against that empty head is no pass: the push of the tool's filament decides. When the push cannot prove it, G28 stops with `the load cell reads <g> g in the seated direction against the load cell calibration, but <g> g against the empty head the T<n> park weighed <s> s ago ... the zeros disagree, so the weight is no proof`. Look at the tool and answer as above. This only ever makes the check stricter: a reading the calibration already finds under the seated level is never passed by the park's zero.

A reading under the full-lock value but over an empty head's is a different case: a tool on the head not held at full lock. The message says so and what to do.

## G28 with a Frozen Reference Tool

Z homes with the reference tool, which is usually loaded, so G28 has its own way out instead of the plain stop:

| Your machine has | G28 does |
|---|---|
| **A purge station** that can unfreeze a tool (an extension, calibrated and enabled) | Purges the tool at the station until the latch is past the release, shapes the tip, cools the nozzle to 70 °C with the part fan, then homes Z on the load cell. |
| **An eddy scanner** (`[scanner_z_seek]`), or Z still homed | Z from the scanner only, then the push in the air 5 mm over the tool's purge lane slot, the tip shaping, the cooldown, and the normal load cell Z home. |
| **Neither**, Z not known | The push in the air over the tool's purge lane slot at the blind hop height (Z is not moved), the tip shaping and the cooldown. Z is homed on the load cell, the reference clean runs on the bed now that Z is known, and Z is homed again. |

- Inside a print (the print start's G28) only the push runs, no tip forming: the print start primes the tool next.
- This runs whether or not the tool is flagged clean. A frozen plug cannot be pushed at the filament's glass transition (Tg), so the unfreeze runs at print temperature and flags the tool as needing cleaning, and the reference clean on the bed runs before the touch.
- To avoid all of this, keep the reference tool unfrozen: the print end shapes its tip ([Tip Shaping](tip-forming.md#tip-shaping)), `INDX_TIP_SHAPE` does it by hand, or unload it.

**Unfreeze, then the clean while still hot.** When the reference clean follows (the setting on, the tool loaded and not flagged clean), the nozzle is not cooled in between: cooling first would let the filament ooze and set under the tip, and the clean's cold first tap would then stop the G28.

- The heater stays at print temperature (`INDX > G28: T<n> is past the release: the heater stays at <temp> C, no cooldown before the reference clean`) and `PRIME_CLEAN` starts hot, so its prime and wipe on the bed take off whatever the station or the push left; only then does the nozzle cool to 70 °C for the load cell touch.
- With no clean to follow (the setting off, the tool flagged clean, the purge lane off, no scanner with Z unknown) the nozzle cools right after the unfreeze.
- The tool is past the release before any tap either way.

For a frozen, dirty reference tool:

1. `INDX > G28: T0 is 1.80 mm short of the release (frozen filament). Unfreezing it at the purge station ...`: the station's purge at print temperature carries the latch past the release, then the head goes back to the clearance line (a scanner or a homed Z: the push in the air over its slot instead).
2. The heater stays at print temperature; Z from the scanner when it is not known yet.
3. `PRIME_CLEAN ... HOT_START=1 DIRTY=1` in its purge lane slot: `PRIME_CLEAN: T0 starts hot ...`, the coast and wipe taps as hot taps (heater off, 100 g, read at the cold reference by the tool's expansion profile), then the prime, blob, coast, the retraction for the cooldown, the soft wipe on the way down, the cold wipe and check tap as always.
4. Heater off, the part fan cools it to 70 °C, the load cell homes Z.

## Camera On The Bed?

<!-- [EL-CAL-023] -->
**What you see.** A step stops before anything moves with the dialog "Camera On The Bed?" and one of these:

- `<step> comes down on the bed at X<mm> Y<mm>, <mm> mm from where the camera stood at the last camera step`: a `G28` with Z, the soak measurement, the probe accuracy check or the Z offsets (`CAL_Z`). <!-- EL-CAL-025 -->
- `<step> works low over the bed, lower than the camera on it, and can hit the camera wherever it stands`: a clean or a prime (`PRIME_CLEAN`, `PRIME_LINE`, `PRIME_GRID`, `INDX_PRIME_TEST`, `INDX_HOT_CLEAN`), a Z check (`TOOL_Z_MEASURE`, `ZERO_Z_ACTIVE_TOOL`), a load, an unload, tip shaping, a cold pull or a clog test, a scanner mesh, and the setup steps that clean, prime or tap on the bed (the Z offsets, the probe accuracy check and the soak measurement among them). <!-- EL-CAL-033 -->
- `<step> crosses the bed with the nozzle at Z <mm> (<setting>), lower than the camera on the bed: the nozzle passes over it at Z <mm>`: a gantry level (`QUAD_GANTRY_LEVEL`, `Z_TILT_ADJUST`), a `G28` with Z, or a print start, before it heats.
- `<step> crosses the bed with the nozzle at Z <mm> (<setting>), and INDX does not know the height of the camera on the bed yet`: the same steps, before the camera reference is saved.

**Why.** The nozzle camera stands on the bed, and a Z home or a Z tap that comes down on it breaks it. INDX notes the camera as on the bed when you say so (`INDX_CAM_ON_BED`, "The camera is on the bed") or when the head goes to it (a camera view, a camera calibration, saving the camera position) and keeps that note through restarts until you say the camera is off. While it is noted, anything that would come down within 40 mm of where the camera stood stops first. A gantry level and the way to the Z homing spot cross the bed too, usually at about 10 mm (`horizontal_move_z`, `probe_z_clearance`), and most cameras are taller than that, so those stop wherever the camera stands. Cleans, primes, loads and Z taps work at a few millimeters over the bed and cross it there, so they stop wherever the camera stands too, homed or not. With no camera position saved, every Z home and Z tap stops: INDX does not know where the camera is.

**What to do.** Take the camera off the bed, press "The camera is off the bed" (or run `INDX_CAM_OFF_BED`), and run the step again. If the camera was off already, the button is all it takes. In a camera step the button reads "The camera is off the bed: go on": INDX then homes and levels, asks you to put the camera back on, and goes on where it was.

Keep the camera more than 40 mm from the Z homing spot. `cam_keepout_mm: 0` turns that distance check off, not the others.

**Not covered.** A Z move by hand, Klipper's own `BED_MESH_CALIBRATE` and `PROBE`, a tool change, anything a running or paused print does, and a camera on the bed that INDX has not been told about. Take the camera off before you print: the print start checks only its Z home and its gantry level. With INDX Macros, a `QUAD_GANTRY_LEVEL` or `Z_TILT_ADJUST` you type yourself is not checked either; the ones INDX runs are.

## The Camera Was Moved

<!-- [EL-CAL-028] -->
**What you see.** T0 goes to the camera and the nozzle is not in the image, or `INDX_CAM_SET_REF` refuses with "this spot is ... from the saved camera reference. Was the camera moved?".

**Why.** INDX goes to the place where the camera stood last. The tool offsets are differences from the reference tool, so they do not change when the camera moves.

**What to do.** On the Camera tab press "Camera moved" and follow the steps ([Camera Moved](web-page.md#camera-moved)). If the camera stands more than 12 mm from its old spot, choose "Move T0 by hand" there. If it is another camera, choose "Another one, or not sure" in step 3: it may be taller than the old one.

**"The camera image stands still."** The camera sends the same image again and again, so INDX does not lower the tool: what you see is not what is under the nozzle now. Restart the camera's stream (or its service), close other views of it, and press the button again. A snapshot address in the camera settings is the surest source. <!-- [EL-UI-054] -->

**The focus is not found.** "The image is about as sharp at every height" means that the nozzle is still far from the focus: lower or raise it until its tip gets clearly sharper. "What looks like a nozzle is somewhere else in every image" means that the image is too dark or too blurred: more light, and a clean lens.

**The steps show a countdown.** "Klipper was held up" means that the printer's computer did not answer for some seconds. Nothing moves until the clocks of the boards have settled, up to 5 minutes. Wait and press "Go on", or restart the firmware: then the camera comes off the bed and the printer homes again.

## The Load Cell Calibration Finds Almost No Force

<!-- [EL-LC-009] -->
**What you see.** The load cell calibration against the latch spring (in the setup, or `INDX_CAL_LOADCELL`) stops with the dialog "Load Cell: Almost No Force". With INDX Macros, or before this check existed, the same thing ends in Klipper's own error: "Tare and Calibration readings are less than 1% different! Use more force when calibrating or a higher sensor gain."

**Why.** The calibration locks the latch on a tool and takes the latch spring's force as the known force. Here the latch locked and the load cell hardly moved, so the spring's force did not reach it: the latch did not grip the tool. More force or a higher sensor gain is not the fix.

**What to do.**

1. Look at the tool on the head: is it fully on, and did the latch close on it?
2. Look at the tool's pin, the small steel pin the latch catches: worn, bent or missing?
3. Try another tool in its place. When that one calibrates, it is the first tool.
4. When no tool calibrates, check that the load cell is connected, then the latch.

Nothing is applied by a calibration that stops this way: the one in use, if there is one, stays.

## A Macro of Your Own Has an INDX Macro's Name

<!-- [EL-SET-081] -->
**What you see.** `INDX_STATUS` or the setup warns "printer.cfg has its own LOAD_FILAMENT macro: Klipper runs it in place of INDX's of the same name", or a print stops before it heats with "printer.cfg has its own PRIME_CLEAN macro, which replaces INDX's". Before this check existed the sign was a load that did not record the tool as loaded and ended in "INDX_TIP_SHAPE: T<n> has no filament recorded".

**Why.** Klipper merges two `[gcode_macro]` sections with the same name, option by option, and the one it reads last wins. A macro of your own after the INDX include lines keeps INDX's settings and runs your commands in place of INDX's, with no error.

**What to do.**

1. Run `INDX_MACRO_CHECK`. It lists each of your macros that replaces one of INDX's, with what it changes.
2. Rename or remove yours in `printer.cfg` (or in the file it includes), then restart Klipper. A renamed macro still works under its new name.
3. If you replaced it on purpose: `INDX_MACRO_CHECK OK=<name>`. INDX then no longer warns about it and a print start does not stop for it; what INDX's own macro did there is yours to do. `INDX_MACRO_CHECK OK=none` takes it back.

`LOAD_FILAMENT` and `PRIME_LINE` are names many configs have. INDX's own loads (`INDX_LOAD`, `INDX_LOAD_ALL`, the menu) and the print's re-prime lines run inner macros, so they work either way; only the command `LOAD_FILAMENT` or `PRIME_LINE` itself runs yours. A print start stops only for a macro INDX's print flow runs itself: `PRIME_CLEAN`, `PRIME_GRID`, `PRINT_TOOLCHANGE`, `PARK_TOOL`, `TOOL_Z_MEASURE`, `ZERO_Z_CLEAR`, and `CHANGE_TOOL` with INDX Macros.

A macro of your own that Klipper reads before INDX's is the other way round: INDX's commands run and yours are replaced. INDX works and cannot see it; rename yours if its command stopped doing what you wrote.

## A Load Was Stopped or Refused

<!-- [EL-SET-096] -->
**"LOAD_FILAMENT: T<n> has <material> recorded, and a load is for an empty tool."** INDX has a material recorded for the tool, so it takes the tool as loaded, and a load into a loaded tool feeds that filament out through the nozzle. Nothing moved. `INDX_LOAD` asks the same thing in a dialog.

- The filament is in the tool: unload it first (`INDX_UNLOAD TOOL=<n>`, or Unload first in the dialog), then load.
- The filament is out already (pulled out by hand), or it ran out and the new one is pushed in behind it: Load anyway in the dialog, or `LOAD_FILAMENT TOOL=<n> TYPE=<material> RELOAD=1`.
- A macro of your own calls `LOAD_FILAMENT` for that tool (a filament change, a runout): it is refused the same way. Add `RELOAD=1` to its line once the macro has made sure the old filament is out.

The check goes by INDX's record only. A tool recorded empty that still has filament in it is not caught: look at the tool before you load it.

**"LOAD_FILAMENT: stopped by INDX_STOP ..."** `INDX_STOP` came while the load ran (the full install; the INDX Suite interface's Stop the calibration, heater off sends it). The message says where the load was and what was fed. The tool stays on the head, the heater is off and no material is recorded for it.

- Stopped after the pickup or in the heat-up: nothing was fed into the nozzle (the gears may hold the first few mm). Load again when you are ready.
- Stopped in the feed: the extruder ran on for a few seconds. That is the feed Klipper had already planned when the stop came, which INDX cannot take back; no more was added. The filament is somewhere between the gears and the nozzle: `INDX_UNLOAD TOOL=<n>` takes it out, or `INDX_LOAD TOOL=<n>` loads again.
- The load finished although you pressed stop: the filament was in already. Once the feed has ended the load records the filament and forms the tip, so the tool is not left with a full, unrecorded nozzle.

**"INDX_LOAD_ALL: stopped by INDX_STOP before the load of T<n>."** The tools loaded before it stay loaded. Nothing moved for T<n> and the tools after it: load them again with `INDX_LOAD_ALL` or one at a time.

**The stop did nothing until the load was over.** It was sent from the printer's own LCD menu (it waits there; the console, the INDX Suite interface and screens reach the load), a print was running or paused (`INDX_STOP` is not for prints: use Cancel), or the printer runs INDX Macros. For a stop that must act at once whatever runs, use Emergency stop (M112): afterwards the printer needs `FIRMWARE_RESTART` and homing.

## Cancel Does Not Stop the Print

See the `CANCEL_PRINT` note in [Firmware notes](machine-and-host.md#firmware-notes).


## What Is Locked During a Print

While a print runs or is paused, INDX refuses the commands below. <!-- [EL-SET-061] --> The first-layer trim and the tool offsets stay live. An unload and recording a tool empty are refused only while the print runs; in a paused print they work.

- Dock positions, the clearance line, the dock side and the tool clearance depth.
- A tool's kind.
- Reset all.
- SAVE_CONFIG dialogs.
- Calibrations and measuring steps.
- Turning race mode on, and switching to or from stealth.

A refused command changes nothing and says so in the console.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
