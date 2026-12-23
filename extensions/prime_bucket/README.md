# Prime Bucket Extension

The sequences, amounts and positions in `prime_bucket.cfg` are derived from Prusa's CORE One INDX nozzle cleaner (Prusa-Firmware-Buddy `nozzle_cleaner.cpp` and the PrusaSlicer CORE One INDX printer preset), used with Prusa's permission and credited in [Credits](#credits) below. The wiper base and the bucket body (the STEP and STL files of the extension) are derived from Prusa Research's geometry of the CORE One INDX nozzle cleaner, with Prusa's permission. The silicone V groove and bristles, and how they are used, are patented by Prusa Research. INDX uses them with Prusa's permission, and the parts can only be obtained from Prusa.

A purge station on the dock rail, built like Prusa's cleaner (same silicone V groove and bristle parts), turned 90 degrees and 80 mm long. The tool purges in the groove, the pellet cools there until the next visit flicks it into the bin, and the bristles scrub the nozzle.

It is the first INDX extension and a worked example of one: everything it does goes through the extension API (`macros/indx_ext.cfg`, `klipper_extras/indx_extension.py` and `indx_station.py`). INDX's core never names the bucket, and INDX behaves exactly as before without it.

To write an extension of your own, start with the extension guide, [docs/extensions.md](../../docs/extensions.md). It builds a small station from nothing and lists every option used below. The prime bucket also uses some of INDX's inner macros and variables, which the guide lists in [The Prime Bucket's Inner Names](../../docs/extensions.md#the-prime-buckets-inner-names): do not copy those into an extension of your own. Its retraction and its stops go through the public `INDX_RETRACT` and `INDX_EXT_STOP`.

## Contents

- [The Hardware](#the-hardware)
- [Build It](#build-it)
- [Files](#files)
- [How It Plugs Into INDX](#how-it-plugs-into-indx)
- [What It Does](#what-it-does)
- [Slicer](#slicer)
- [Settings](#settings)
- [Install (on a Printer)](#install-on-a-printer)
- [Calibrate](#calibrate)
- [Credits](#credits)

## The Hardware

![Line drawing of the prime bucket seen from its open corner and a little above: the printed bin with its upright mounting tab and two slotted holes, the silicone V groove and the silicone bristles drawn in red, and the two calibration Vs in the walls at the far end.](img/prime-bucket-parts.svg)

*The prime bucket station. The red parts are the two silicone parts.*

1. The printed base, the bin.
2. Its mounting tab, with two slotted holes.
3. The silicone V groove.
4. The silicone bristles.
5. The two calibration Vs: the X V in the side wall, the Y V in the end wall next to it.

The station is one printed base, 45 x 80 mm in plan, with two silicone parts in it. Along its length it holds the open bin, the V groove (its open end toward the bin), the entry lane, the bristles and, at the far end, the two calibration Vs. This is layout v3 of `prime_bucket.cfg`, whose header gives every position.

- **The bin (1)** catches the pellets. INDX counts and weighs them and pauses the print when the bin is full (see [Capacity](#capacity)).
- **The mounting tab (2)** stands up from the base and fastens the station to the dock rail through its two slotted holes.
- **The V groove (3)** is where the tool purges, at the purge point. The pellet cools there with the part fan until the next visit flicks it out of the groove's open end into the bin. That eject drags the nozzle through the silicone, which the drag check reads.
- **The bristles (4)** scrub the nozzle: after a load, after the G28 unfreeze, after every tool change purge when `scrub_on_change` is on, and with `BUCKET_CLEAN`.
- **The two calibration Vs (5)** are where you place the nozzle by hand to calibrate: the X V (in the side wall that faces the bed) sets X, the Y V (in the end wall) sets Y. They are for calibration only, never part of a visit (see [Calibrate](#calibrate)).

### What to Print

Print the base: `cad/INDX_Prime_bucket_body.stl`. How to print it: [Build It](#build-it), step 1.

`cad/Dev_Kit-Prusa_INDX_wiper_base.step` is the reference geometry: the base with the two silicone parts in place. Use it to fit the station to a printer or to change it, not for printing.

### What Else You Need

- The two silicone parts, the V groove and the bristles. They are Prusa's, the ones of the CORE One INDX nozzle cleaner, and can only be obtained from Prusa: there is no file to print them from. The parts and how they are used are patented by Prusa Research, and INDX uses them with Prusa's permission.
- Two M3x6 screws for the silicone parts, one for each, as on Prusa's original. The screw cuts its thread in the 2.7 mm hole of the 3 mm holder wall and presses into the silicone: an M3x6 reaches 3 mm into the part.
- Two M3 screws and two M3 nuts, to fasten the mounting tab to the 15x15 mm (1515) extrusion of the dock rail. The holes are made for socket head cap screws: each has a 6 mm counterbore for the head, and 5.1 mm of plastic under it. An M3x10 screw leaves 4.9 mm of thread past the tab for the nut. The Tool Dock uses M3x10 on the same extrusion, with 5.6 mm of plastic under the head, so the station's screws reach 0.5 mm deeper into the slot than the dock's: if one bottoms out in your extrusion before the tab is tight, use M3x8 there.

### Where It Goes

The station hangs on the dock rail and rides with the gantry. Its height under the nozzle is set by how it is mounted, and the station never moves Z (`moves_z: False`). You set that height by eye in [Calibrate](#calibrate), step 4.

The X V is the station's origin along X, and all of the station but its end wall with the Y V lies at -X of it. From the origin, in mm along X:

| Part | X from the X V |
|---|---|
| The station's ends | -75.4 to +6.4 |
| The silicone V groove | -32.4 to -22.4 |
| The purge point | -30.4 |
| The entry lane | -17.9 |
| The bristle frame | -18.3 to -2.1 |
| The X calibration V | 0 |
| The Y calibration V | about +5.4 |

The frame is a no-go zone for the nozzle except the visit's own path: in from 12 mm out on the bed side, straight through the entry lane to the groove's center line, along the line, and out the same way, off the line only over the bristles. INDX checks the station's zone against the docks and the axis limits before every call, and the lane guard stops a travel that would start inside the station anywhere but the entry lane or the X V. Where to mount it so that the nozzle's path and the docks are clear: [Build It](#build-it), step 3.

### Orientation

The table above is the station as built here: the bed on its +Y side and the bin at -X of the X V. Its entry always faces the bed, away from the docks, so which way it faces follows the dock side (`dock_dir` in `indx.cfg`) by itself: with the docks at +Y (`dock_dir: 1`) the station runs turned 180 degrees. The one choice left is the body, set with `orientation` in the Prime bucket card in the Extensions tab or with `INDX_SETTING MACRO=_BUCKET VAR=orientation VALUE=<normal or mirrored>`:

| `orientation` | Docks at | The station | The bin | The entry faces |
|---|---|---|---|---|
| `normal` (default) | -Y (`dock_dir: -1`) | as built here | -X of the X V | +Y |
| `normal` (default) | +Y (`dock_dir: 1`) | the same body turned 180 degrees | +X of the X V | -Y |
| `mirrored` | -Y (`dock_dir: -1`) | a mirror image of the body (mirror the STL in the slicer) | +X of the X V | +Y |
| `mirrored` | +Y (`dock_dir: 1`) | the mirror image turned 180 degrees | -X of the X V | -Y |

The distances in the table stay the same, measured from the X V into the station. The visit, the zone check, the lane guard, the calibration moves and the setup dialogs all follow the body and the dock side, and the travel rules stay: out to the dock clearance line first, then along it, then in through the entry lane.

- The calibration keeps the orientation it was taken in (the body and the dock side). After a change of either, the station does not run, and a print with the station ready stops at its start before anything heats, until both Vs are calibrated again (PRIME_BUCKET_SETUP). <!-- EL-BKT-032 -->
- A station calibrated before this setting existed counts as `normal` and keeps working as it was, with nothing to calibrate again, as long as the docks are at -Y.
- `turned` was a setting of its own before. A station set and calibrated `turned` with the docks at +Y keeps running as it was, with nothing to calibrate again: `turned` is still taken and runs as the normal body, turned by the dock side. The card shows it as no longer offered; choose `normal` there when you next save. <!-- EL-BKT-032 -->
- A setting that did not match the dock side (`normal` or `mirrored` with the docks at +Y, `turned` with the docks at -Y) now runs as the dock side says. A station calibrated that way stops with a message that its direction now follows the dock side: calibrate both Vs again.
- The `side` variable is gone. A `[gcode_macro _BUCKET]` of your own that still sets `variable_side` to anything but 1 stops the station and the print start with a message that names `orientation`: set the body, remove `variable_side`, restart and calibrate both Vs again.
- With `dock_dir` neither -1 nor 1 the station's direction is not known: the setup step, the calibration, the station and a print start with the station ready stop before anything moves or heats, with a message that names `dock_dir`.
- A station turned by the dock side is calibrated with `INDX_DOCK_MEASURE` only. `COREXY_MOTOR_HOME` (`[xy_dual_stall]`) always backs out along +Y, which is into a turned station, so PRIME_BUCKET_CALIBRATE refuses it there.
- Whether Prusa's silicone parts fit a mirrored body has not been checked.

#### Turned 90 or 270 Degrees

<!-- EL-BKT-033 -->
> **EXPERIMENTAL: rotation 90 and 270 have never run on a printer.** Rotation 0, the default, is the station as before and is not affected. A turned station is tested off the printer only, and it can run the head into the station. Watch the first runs at low speed, with a hand on the emergency stop. The console repeats this after every restart while rotation is 90 or 270.
>
> Known collision risks:
>
> - **The xy_dual_stall homing reference touch.** `COREXY_MOTOR_TOUCH` ends near X max and Y max, and its retry runs `G28 Y` and a Y move close to the X max end, with no station guard. A station turned 270 (the X max end) with `[xy_dual_stall]` is refused; at 90 the retry path is still not checked.
> - **A station that stands on the machine while its guards are off.** The guards work only once the station is calibrated as it is set: not calibrated, calibrated in another orientation, or with a frame error, nothing keeps G28, the travels or a print clear of it. The console says so after every restart and at each print start. Switched off but calibrated, the guards and the print check still run.
> - **Fixed positions not checked against the station's X band.** Refused when they lie in the band: `probe_x` in `TOOL_POSITIONS`, `home_xy_position` in `[safe_z_home]`, `park_x` in `_INDX_PAUSE_PARK`, and the configured `mesh_min` / `mesh_max` of `[bed_mesh]`. Not checked: the `CAL_Z` `probe_location` (other than `home`), a park in a `PAUSE` macro of your own, the purge lane fallback, the points of an adaptive or manual mesh, and parks in your own `END_PRINT` or other macros.
> - **A head left in the entry lane or behind the station after a restart or a shutdown.** INDX keeps no head position across a restart, and the first Y homing runs from wherever the head stands. Move the head clear of the station by hand before the first G28.
> - **A skirt or brim outside the sliced objects.** The print check reads the object outlines (`EXCLUDE_OBJECT_DEFINE`); a skirt, a brim or a purge line of the slicer outside them is not checked.

A station can also stand turned a quarter at an X end of the machine, anywhere along Y: the groove along Y, the entry facing into the machine along X. Set it with `rotation` in the Prime bucket card or with `INDX_SETTING MACRO=_BUCKET VAR=rotation VALUE=<0, 90 or 270>`. `0` (the default) is the station on the dock rail as in the table above, and every station from before runs as it did. `90` and `270` say the X end, whatever the dock side: `90` stands the station at the X min end, its entry facing +X, `270` at the X max end, its entry facing -X. The end with the Y calibration V must face the direction Y homes in, which INDX reads from `[stepper_y]` (`homing_positive_dir`, else where `position_endstop` lies), so the X end and the Y homing leave one body:

| `rotation` | The X end | Y homes toward | `orientation` | Saved as `bucket_orient` | The entry faces |
|---|---|---|---|---|---|
| 270 | X max | +Y | `normal` | `rot270` | -X |
| 270 | X max | -Y | `mirrored` | `mirrored_rot270` | -X |
| 90 | X min | -Y | `normal` | `rot90` | +X |
| 90 | X min | +Y | `mirrored` | `mirrored_rot90` | +X |

- The other body is refused, with a message that names the right one: its Y V's back-out and the Y homing after the calibration would run back through the station. With `[stepper_y]` not saying where Y homes, a turned station is refused too. `rotation` 180 is refused: it would turn the entry toward the docks. The station, the zone check, the calibration and a print start with the station ready stop before anything moves or heats.
- The station is fixed to the frame at nozzle height: its height under the nozzle never changes, however the bed moves. So it is an obstacle for every move in X and Y, at any print height, not only during its own visits.
- **The station claims the whole X band at its end, over the full Y travel**: from its entry start out to that X end. The entry start is `face_clear` mm (1.65, a setting) out from the station's entry face, at the entry lane: 12 mm from the groove's line, as at 0. A straight move between two points outside the band stays outside it, so INDX keeps every travel outside it except the station's own way in and out, and keeps the print, the purge lane and the docks out of it.
- The way in runs from wherever the head is straight to the entry start, then in along X through the entry lane. The way out runs back along X to the entry start, and the head is handed back there, on the band's edge. No leg runs along the clearance line. Inside the station every move is the same as at 0, turned with it.
- Before every station move, and at a print start before anything heats, INDX checks the nozzle's own positions against the axis limits, less the tools' offsets: the zone, the entry start and both Vs' back-outs. The station's body may reach past the nozzle's travel at its X end; that is not checked. The entry start must lie inside the station's zone (with the groove line offset, `face_clear` up to 1.65 mm with the line 2 mm off) and at least 1 mm on the print side of the clearance line. No dock's X may lie in the band. The station's outline is checked against each dock (its X less and more `dock_half_width`, from the axis edge to the clearance line): it is refused when the two overlap in X and in Y.
- The print start stops before anything heats when a sliced object (the slicer's `EXCLUDE_OBJECT_DEFINE`, label objects set to Firmware) comes within `claim_margin` mm (5, a setting) of the band, at any Y, or when a dock's X, `probe_x`, `[safe_z_home]` `home_xy_position`, the pause `park_x` or the configured bed mesh lies in the band; at the X max end with `[xy_dual_stall]` it always stops. This also holds with the station switched off: it still stands there. A station over the bed's edge is not refused for that alone: the objects decide. With no objects defined it says once per restart that it cannot check the print. A bed mesh that reaches within `claim_margin` of the band gets a warning, once per restart. The purge lane leaves out every slot within `claim_margin` of the band.
- Travel: before a move that may start at a dock or a station (`_INDX_TO_LANE`: park, park cooling, tool changes), the lane guard takes a head that is in the band beside the station straight out along X to the band's edge, at the Y it is at. From inside the station, or from behind the clearance line in the band, it stops: move the head out by hand (PRIME_BUCKET_LEAVE from inside the station). Behind the station, between it and the X end within its Y span, it stops as well: a move out along X would run through it.
- Park cooling at the station: the head cools at the entry start, along the clearance line to its X, then along the band's edge to it, and back the same way. The entry start counts once the station's checks have passed since the last restart (a print start or a visit) for the origin, orientation and `face_clear` they ran with; until then, or with it less than 1 mm on the print side of the clearance line for the tool being parked, it cools as without the station. A rotation the station refuses never cools there either.
- G28 with a turned station, calibrated, switched on or not:
  - With X and Y known it first takes the head out of the band: from the entry lane or the X V straight out along X to the entry start, from beside the station out along X to the band's edge. From anywhere else inside the station G28 stops before anything moves. Y then homes outside the band.
  - When X homes toward the station's X end (`[stepper_x]`), X homes at a Y clear of the station's Y span plus `claim_margin`: after Y has homed, a Y move on the print side first when needed. With Y not known (`_INDX_HOME_AXIS` order `xy`) or no such Y on the print side, G28 stops before X homes. Right after X has homed the head goes out of the band along X.
  - G28's premove (30 mm off the max stops) never ends in the band.
  - After a restart INDX cannot know where the head is, and keeps no position of its own: the first G28 homes Y from wherever the head stands. Before it, the head must not stand in the station's band on its far side from where Y homes; move it out by hand if it might.
  - Without a turned station nothing of this moves: G28 adds one position check per guard call.
- The lane guard, turned: a Y move out runs along the station's line, through its ends, so it stops one from anywhere inside the station.
- The calibration needs `INDX_DOCK_MEASURE`: with `[xy_dual_stall]` PRIME_BUCKET_CALIBRATE refuses, since `COREXY_MOTOR_HOME` backs out along +Y, along the flank of the V. The X V backs out along X to the entry start, the Y V 5 mm along Y toward where Y homes, one axis each, before the homing. Before it runs, PRIME_BUCKET_CALIBRATE checks the back-out against the axis limits and the docks (overlap in X and Y), and the Y homing from its end, at its X, against the docks, from where the nozzle is when X and Y are homed (jog it into the V), or else from this orientation's last calibration. With neither it refuses: home X and Y and jog the nozzle into the V. That the homing runs Y first is an assumption the off-printer tests make, not checked: watch the first calibration. The X V gives `bucket_y` and the Y V `bucket_x`, the other way round from 0.
- The setup does not walk the head to the Y V: jog the nozzle into it by hand. The tap and the groove scans (PRIME_BUCKET_TAPCAL, PRIME_BUCKET_AUTOCAL) are not offered turned.
- After a change of `rotation` the station does not run until both Vs are calibrated again, as after a change of the body or the dock side.
- A calibration in another orientation than the last one (the body, the dock side or the rotation) resets the groove line offset (`bucket_line_dy`, set with PRIME_BUCKET_SET_Y) to the default: it runs along a printer axis, so turned or mirrored it no longer points from the Y V to the line. The purge point is kept.
- After an update, restart the Klipper service, not only Klipper: a plain `RESTART` keeps the old INDX Python modules, and the station's own commands, its zone check and a print start with the station ready then stop with a message saying so. With the station switched off nothing stops; tool changes and park cooling run as before the rotation.

## Build It

### 1. Print the Body

- Print `cad/INDX_Prime_bucket_body.stl` in the orientation the STL has, which is the one the drawing shows: the bin's floor on the bed, the mounting tab standing up.
- Use no supports.
- Use 4 to 5 perimeters, for stiffness: the mounting tab carries the station, and every eject drags the nozzle through the silicone.

### 2. Fit the Two Silicone Parts

- Push the V groove into its holder in the base, its open end toward the bin.
- Put an M3x6 screw in from outside the bin, through the 6 mm opening in the side wall.
- Tighten it until the part sits firm, not further.
- Do the same for the bristles.

### 3. Pick the Place on the Rail

- Turn the station so that the side with the X calibration V faces the bed.
- The line from X -41.4 to -3.3 and the entry lane must be free at nozzle height (positions from the X V, in the table above).
- No docked tool may sit within 22 mm in X of that span: the head sweeps it while behind the dock clearance line, and INDX refuses a dock that close.

### 4. Fasten It to the Dock Rail

- Put two M3 nuts in the slot of the 1515 extrusion of the dock rail.
- Hold the mounting tab against the extrusion: the extrusion sits against the inner face of the tab, above the bin.
- Put the two M3x10 screws through the tab's slotted holes into the nuts (M3x8 where an M3x10 bottoms out, see [What Else You Need](#what-else-you-need)).
- The two holes are 10.5 mm apart and are slots, 3.3 mm wide and 2 mm long up and down, so the station can be set 2 mm higher or lower before the screws are tightened.
- Tighten the screws only so far that the station stays where it is, but slides up and down in its slots when you push it. You set its height in [Calibrate](#calibrate), step 4, and tighten them there.

## Files

- `prime_bucket.cfg`: the two registration sections and every macro of the station. Its header describes the station, its geometry and the commands.
- `install.sh`: links the cfg into INDX's `ext/` include folder.
- `cad/INDX_Prime_bucket_body.stl`: the printed base (the bucket body), for printing.
- `cad/Dev_Kit-Prusa_INDX_wiper_base.step`: the wiper base, as a STEP file: the reference geometry, with the two silicone parts in place.
- `img/prime-bucket-parts.svg`: the drawing of the station in [The Hardware](#the-hardware).
- `README.md`: this file.

## How It Plugs Into INDX

Every option below is explained in the extension guide: [`[indx_extension]`](../../docs/extensions.md#reference-indx_extension-name) and [`[indx_station]`](../../docs/extensions.md#reference-indx_station-name).

### The Registration: `[indx_extension prime_bucket]`

Names the extension (`version`, `api: 1`, `description`). INDX lists it in `INDX_STATUS` (Extensions row) and records it in the support log at every Klipper start.

- `setup_key`, `setup_label`, `setup_cmd`, `setup_needs`, `setup_moves`, `setup_time`, `setup_hand`, `setup_done`, `setup_todo`: its optional setup step (`PRIME_BUCKET_SETUP`, key `bucket`). It shows in `INDX_SETUP`, `INDX_STATUS` and the Setup tab, is never counted and is never the next step on its own. `setup_done: bucket_layout=v3` is the saved value that marks it done.
- `saved`: the saved variables it owns (below).
- `settings_macro: _BUCKET`, `settings_tab`, `settings_note` and one `setting_<var>` line per setting: its card in the Extensions tab of the INDX Suite interface's Settings (see [Settings Options](../../docs/extensions.md#settings-options) in the extension guide). Each setting goes through `INDX_SETTING MACRO=_BUCKET VAR=<name>` and is kept across restarts like INDX's own settings.

### The Station: `[indx_station prime_bucket]`

The places in INDX's own flow where INDX calls the station. INDX checks the station's zone against the docks and the axis limits before every call, and the head's return to the dock clearance line after it.

| Key | Here | What INDX does with it |
|---|---|---|
| `when` | `after_pickup` | calls the station once the new tool is locked and its seat check passed, the head at the clearance line |
| `command` | `PRIME_BUCKET` | the tool change purge, called with `TEMP= RETRACT= PURGE= MAXVOL= FLEX=` |
| `purge` | `True` | the station takes the tool change purge |
| `first_layer` | `True` | on the first layer too, instead of INDX's first-layer re-prime on the bed |
| `unfreeze` | `True` | G28 purges a frozen reference tool here |
| `clean_param` | `CLEAN` | the parameter the G28 unfreeze passes to ask for a scrub |
| `moves_z` | `False` | the station never moves Z (it rides with the gantry) |
| `enabled_by` | `_BUCKET.enabled` | the macro variable that switches the station on |
| `ready_when` | `bucket_layout=v3` | the saved value that says it is calibrated |
| `origin` | `bucket_x, bucket_y` | the saved origin the zone is relative to |
| `zone` | `-41.4, -3.6, -3.3, 14.0` | x_min, y_min, x_max, y_max from the origin: where the nozzle may go |
| `orientation_by` | `_BUCKET.orientation` | the zone above is the normal station's; mirrored, INDX mirrors it in X, and with the docks at +Y it turns it 180 degrees about the origin ([Orientation](#orientation)) |
| (`rotation_by`) | not set: INDX reads `_BUCKET.rotation` by itself | 0, 90 or 270: INDX turns the zone that much further clockwise about the origin ([Turned 90 or 270 Degrees](#turned-90-or-270-degrees)) |
| `return` | `clearance` | the head comes back at the clearance line, at the station's own X |
| `load_enter`, `load_leave` | `_BUCKET_LOAD_ENTER`, `_BUCKET_LOAD_LEAVE` | `INDX_LOAD` primes at the purge point between the two (without the station enabled and calibrated, each tool's load purges in front of its own dock: [Where the Load Purges](../../docs/using-indx.md#where-the-load-purges)) |
| `guard` | `_BUCKET_LANE_GUARD` | `_INDX_TO_LANE` calls it on every travel that may start behind the clearance line: inside the station anywhere but the entry lane or the X calibration V it stops instead of moving straight out in Y |
| `print_start` | `_BUCKET_PRINT_START` | at the print start, before anything heats: the wipe tower check and the fill precheck |

### Saved Values

`bucket_x`, `bucket_y` (the X and Y calibration Vs), `bucket_layout` (v3 once both axes are done; values of an older layout are refused), `bucket_orient` (the orientation the calibration was taken in; none on record is normal), `bucket_line_dy`, `bucket_purge_dx`, `bucket_pellets`, `bucket_g` (the bin by weight), `bucket_flow` (the flow history per tool), `bucket_tap_speed`, `bucket_tap_force`.

## What It Does

### Tool Changes and Loads as Prusa's CORE One INDX

With the station enabled and calibrated, every tool change purges in it, the first layer included, as PrusaSlicer's CORE One INDX tool change G-code does with the wipe tower off: heat at the entry lane, eject the last pellet, refill what the parked tool was retracted by (its park total: the slicer's tool change retraction plus INDX's park retraction), purge, retract by the slicer's tool change retraction only (`RETRACT=`), out. The slicer's own deretract brings that back at the first print move, as Prusa's `e_retracted` bookkeeping. <!-- EL-PRI-044 --> The retraction follows the purge's last move with no stop, as Prusa's (`tc_retract_at_flush`): Klipper starts a move some 0.3 s late after the queue ran empty, and a nozzle standing at full purge pressure that long oozes its pressure away before it retracts. It runs at `tc_retract_speed` (45 mm/s, Prusa's retraction speed on its 0.4 mm tools) and retracts `tc_retract_extra_mm` (0.04 mm, Prusa's) more than `RETRACT=`, which is never refilled: the first move on the print starts that much short of full. The flow check reads after it; a retry pushes it back first. <!-- EL-BKT-028 --> No scrub on a tool change, as Prusa (`scrub_on_change` turns it on). A load purges here as Prusa's `purge_clean`: eject, purge at the purge point, step off, Prusa's `clean` strokes, out. INDX's tip forming stays after a load (over the purge lane).

**Auto retract**, only for purges outside a tool change (the G28 unfreeze) and a faulted visit, as Prusa's `purge_clean` (Prusa `StandardRammingSequence::auto_retract`, `standard_ramming_sequence_indx.cpp`, GPLv3, credited in the macro): after the purge a ram at 8 mm/s, then `auto_retract_mm` back at 80 mm/s and a +1/-1 mm wiggle, through INDX's retraction guard; `t<n>_retracted` records it. The ram is the last part of the purge, not on top of it: <!-- EL-BKT-010 --> a visit extrudes the material's `change_purge` after the refill, ram included; `ram_mm` is at most the whole purge and the flush before it is the rest. The flow check reads the flush; a flush under `flow_flush_min` is read together with the ram, which then runs before the check. Flexible filament: no ram, the plain retract (`RETRACT=`). A faulted visit: no ram, only the retract.

`PRINT_TOOLCHANGE` settles the retraction at the very end of the change, where control returns to the slicer: it pushes back the retraction less what the slicer will deretract (`DERETRACT=` from the PrusaSlicer profile, which makes the slicer deretract after every change as Prusa's; without it its `RETRACT`, only when the slicer retracted this tool), and records 0. <!-- EL-PRI-045 --> There is no standstill: <!-- EL-PRI-030 --> the visit does not drain the queue after its exit, and the push rides on the way back (the Y move past a front lane at `clear_z`, then a straight Y move away from the docks to the slicer's Z hop height) at the deretract speed, within 80 % of `max_extrude_cross_section`. Going up to the Z hop height is its own short Z move first. Only what does not fit within the Y travel is pushed standing. A visit that held the print pushes nothing while paused; its `RESUME` settles it.

**The way back** from the purge point: one move along the line to the entry lane, one straight out in Y, then INDX's clearance check. <!-- EL-BKT-018 --> The lane guard and the dock clearance rules apply.

**Clog watch:** the whole visit (entry to exit) is one quiet window for the clog watch (`INDX_CLOG_QUIET REASON=bucket`), closed after the exit's last move, so the silicone drag and the purge do not read as a skipping extruder. <!-- EL-BKT-020 -->

**Speeds:** every move at the station runs at the tool change speed mode's share of the printer's `max_velocity` and `max_accel` (stealth 20 %, normal 70 %, sport and race 100 %), set for those moves and restored after; there is no fixed station speed. A slow change moves at `slow_mult`. The calibration walks and taps keep their own slow feeds. <!-- EL-BKT-015 -->

**Frozen pickups:** a tool whose latch stopped short of the release waits `melt_s` at temperature before anything pushes, pushes the shortfall (`lock_clear_e`) at `melt_speed`, and rests 0.6 s before the push limit check reads. <!-- EL-BKT-011 --> The purge stays `change_purge` plus the shortfall past the refill.

**Print start with a ready bucket:** only the reference tool primes, cleans and re-zeroes on the bed; the other tools of the print prime here at their first pickup (refill, purge, flow check). When the print starts with another tool, it is picked up through the station right after the bed part. With the inductive XY sensor installed, each such first pickup reads the cold tool on the sensor first and compares its height against the reference tool's from `CAL_Z` (`t<n>_sensor_dz`); beyond `z_check_limit` the print stops before anything heats. `INDX_SETTING MACRO=_PRIME_SETTINGS VAR=bed_z_check VALUE=1` primes and Z-checks every tool on the bed. <!-- EL-BKT-002 -->

### Checks During a Visit

**Drag check:** the eject drags the nozzle through the silicone, which loads the cell upward; under `drag_min_g` the station sits too low and the print is held. With `[indx_tc_fast]` the reading is a load cell window over the eject moves (its `drag_pct` percentile against the mean at rest at the entry lane just before); without it, the load cell status right after the eject. A low first reading goes back to the entry lane, ejects once more and reads again; only the second reading can hold the print, and the visit line says `(read again, first N g)`. With `[indx_tc_fast]` a window without samples is "not read" (read again once; a second one is said and does not hold the print), never the status. <!-- EL-BKT-021 --> Replay: `tools/test_bucket_drag_replay.py`.

**Push limit:** at rest at the purge point after the refill, the upward force must stay under `push_limit` times the calibrated spring force, or the tool lifts off its preload and the purge cannot be read: no purge, the print is held.

**Flow check:** the purge is read on the load cell (extrusion pulls the cell down). Under `flow_min_g` the tool is purged again in place, up to `flow_retries` times, then `flow_action` (pause, warn or off).

**A held print:** a visit that fails its checks (or a full bin) during a print holds it: the tool is retracted, the head leaves the station, the rest of the tool change runs without its push, and once the change has ended the head parks as INDX's pause park does (`_INDX_PAUSE_PARK`: Z up, then on the bed side away from the docks), with the nozzle at `hold_frac` of the print temperature. `RESUME` (through `_INDX_RESUME_HOOK`, or `INDX_RESUME`) purges again, goes back to where the tool change left the head and resumes the print from there. A purge that fails again during `RESUME` holds the same way and the print stays paused, so `RESUME` can be pressed again as often as needed. The hold saves the G-code states your PAUSE macro saves, so a plain `RESUME` never meets an unknown state. <!-- EL-BKT-027 -->

**Flow check against the tool's own median:** a starved visit can read over the fixed `flow_min_g`. Each visit's first flow reading is kept per tool (`bucket_flow`: the last `flow_rel_n` readings under a key of the material and the purge length; a new key starts over). Once `flow_rel_min` are on record, a purge under `flow_rel` of their median counts as not flowing too, and is handled as one under the fixed floor. The limit is never above the median less 5.2 times the tool's spread (robust sigma at its upper bound), so a tool whose readings scatter keeps only the fixed floor. Readings of the flow check before beta 2's window over the flush do not count. <!-- EL-BKT-030 --> The visit line adds `median N g`. `BUCKET_FLOW_RESET [TOOL=<n>]` clears the history (another nozzle, for example). <!-- EL-BKT-006 --> The shortfall push of a frozen tool moves the latch, not filament, and does not reach the flow reading: it runs before the 0.6 s rest, and the flow baseline is read after that rest.

### More Purge on the First Pickup of a Print and After Time Parked

A tool's first visit in a print purges `first_pickup_mm` more, and any visit `idle_mm_per_10min` more per whole 10 min since that tool was last parked after printing, at most `idle_max_mm`. <!-- EL-BKT-007 --> The park time is when the next tool came to the bucket; an unknown one (after a Klipper restart, or the tool that ended the previous print) counts as `idle_max_mm`. The extra is part of the flush, so the flow check reads at its end, and the visit line says `purge + 3.0 mm first in this print, 5.0 mm parked 90 min`.

### Capacity

Every tool change purge drops one pellet into the bin. INDX counts them (`bucket_pellets`, kept across restarts) and, since pellets vary in size, weighs them too (`bucket_g`): every counted visit adds its pellet (the purge plus extras and retries, times the filament area and the material's density from the filament presets, 1.24 when unknown), a load adds `load_mm` of its material. The purge loss (`purge_loss_mm3`) and a frozen tool's latch push do not count. `capacity` (pellets) and `capacity_g` (grams) each warn from 90 % and pause the print when full; `BUCKET_EMPTIED` resets both. Empty the bin before a print with many tool changes rather than in the middle of one. <!-- EL-BKT-008 -->

**Set `capacity_g` for your bin:** let it fill to where it should be emptied, weigh what is in it, and set `capacity_g` to that (`INDX_SETTING MACRO=_BUCKET VAR=capacity_g VALUE=<g>` or the Prime bucket tab).

Purge bucket milestones: every 1000 pellets ("en hel påse lösgodis", then 2, 3 ... påsar), said at the end of the next finished print. The count follows `bucket_pellets` (which `BUCKET_EMPTIED` resets) and is kept in `logs/indx_fun.json`.

### Park Cooling

The station declares no cooling point (`cool_enter` / `cool_leave`), so park cooling at it (`_INDX_PARK_COOL` `where: station`) cools on the clearance line in front of it, outside the frame: inside is a no-go except the visit's own path, and a full fan blast at the entry lane would blow the cooling pellet out of the groove. <!-- EL-BKT-003 -->

### G28 With a Frozen Reference Tool

G28 purges the tool at the bucket's purge point until the latch is past the release (the bucket rides with the gantry, so Z need not be known yet), shapes the tip, cools the nozzle to 70 C with the part fan, then homes Z on the load cell. When the reference clean follows, the nozzle stays hot for it and cools only after it, so no ooze sets under the tip. <!-- EL-PRI-005 --> A bucket visit for it ends with a scrub of the nozzle.

### Return Over the Infill After a Bucket Visit

The bucket leaves the tool retracted by the slicer's tool change retraction (`RETRACT=`). At the infill spot (or on the way back) INDX pushes back that less what the slicer deretracts (0 when the slicer retracted the tool), plus `_TC_INFILL` `refill_loss_mm3` and the tool's `t<n>_refill_adj_mm`; when the slicer does not deretract (a tool's first pickup without `DERETRACT=`), the whole retraction plus the two. <!-- EL-PRI-027, EL-PRI-043 --> The two do not overlap with `purge_loss_mm3`: that covers the refill at the start of a visit (of the slicer's retraction at the park), these the refill back to the print after it.

## Slicer

The wipe tower must be off. Recommended, so INDX can check it: add `WIPE_TOWER={if wipe_tower}1{else}0{endif}` to the `INDX_PRINT_START` line; with it on, the print start stops before anything heats. This holds while the station is ready (switched on, calibrated and its origin saved, the readiness INDX goes by). When it is not, the print start says once that the prime bucket is not used in this print and why, asks nothing of the slicer, and tool changes purge as without the station.

The INDX slicer profile passes `MAXVOL=` (the filament's max volumetric speed) and `FLEX=` (1 for flexible filament) on the `PRINT_TOOLCHANGE` line, so the purge runs at Prusa's speeds for that filament (fast 0.6 and slow 0.3 of it, 1.5 to 6 and 1.5 to 3 mm/s of filament). Without `MAXVOL=`, or 0 (no limit in the slicer), `maxvol_default` (12 mm3/s, Prusa's PLA and PETG on its 0.4 mm INDX tools). <!-- EL-BKT-028 --> Optional: `PURGE=` (minimal purge volume, mm3). Without it PRIME_BUCKET purges the length the filament presets give the tool's material (`change_purge`, mm of filament: PLA 1.7, TPU 7.8, the other materials 3.9 by default; set it with `INDX_FILAMENT_PRESET NAME=<material> CHANGE_PURGE=<mm>` or the INDX Suite interface's filament preset editor). A tool with no material recorded, or a material without a preset, gets the PLA value.

## Settings

The Prime bucket card in the Extensions tab: the part fan during a visit, the scrub after every tool change purge, the flow check retries, the flow check against the tool's own median and what a failed flow check does, the purge loss, the ram, the retract after the purge, the bucket capacity (pellets and grams), the extra purge on a first pickup and after time parked, the melt wait of a frozen tool, and the end of a tool change purge (the retraction right behind the purge, its speed, the 0.04 mm left short, the purge flow without a slicer value). The other values in `_BUCKET` (geometry, drag and push limits) are documented in `prime_bucket.cfg`.

## Install (on a Printer)

1. Update INDX to a version with the extension API and run INDX's `install.sh` once (it links `indx_ext.cfg`, `indx_extension.py` and `indx_station.py`).
2. If printer.cfg includes `internal/prime_bucket.cfg` directly, remove that `[include ...]` line first (back up printer.cfg): both at once would define every macro twice.
3. Run `extensions/prime_bucket/install.sh`. It links `prime_bucket.cfg` to `~/printer_data/config/indx/ext/prime_bucket.cfg`, which `indx_includes.cfg` already includes.
4. Restart Klipper. `INDX_STATUS` lists the extension; `INDX_SETUP STEP=bucket` (or the Setup tab) offers the calibration.

Remove: `install.sh remove`, then restart Klipper.

## Calibrate

The setup step finds the station's origin from its two calibration Vs, where you place the nozzle by hand, one V at a time. Then it walks the nozzle cold to the purge point, where you set the station's height by eye. It takes about 5 minutes. Steps 1 to 5 follow the setup step; [By Hand](#by-hand) gives the same with commands.

### 1. Before You Start

- Build and mount the station first ([Build It](#build-it)), its two screws tight enough to hold it, loose enough to slide it up and down.
- A tool on the head, fully locked (not frozen).
- The nozzle cold, under 50 C.
- The printer homed.
- The load cell calibrated and saved.
- No print running or paused: the setup step refuses during a print.
- Start the step: `INDX_SETUP STEP=bucket`, the Setup tab (Prime bucket calibration (optional)), or `PRIME_BUCKET_SETUP`.
- If the printer is not homed, or the head is empty, the step homes it or fetches the reference tool itself when it can. When it cannot, its dialog says what to do first.
- If the nozzle is warm, the dialog "Bucket: The Nozzle Is Warm" offers "Cool it (heater off, part fan on), then go on". The step goes on by itself once the nozzle is under 50 C.

### 2. The X Calibration V

- The printer switches X and Y off. The head moves freely. Z and the latch stay powered, and the tool stays locked.
- The dialog "Bucket: X Calibration V" opens.
- Move the head by hand so that the nozzle comes in from the bed side into the X calibration V, in the side wall that faces the bed, at the station's end away from the bin (+X as built here, -X with the bin at +X; the dialog says which).
- The nozzle must sit at the bottom of the V. Do not force it.
- Let go of the head and take your hands out of the printer. The nozzle stays in the V by itself.
- Press "It sits in the V, hands out: measure".
- X and Y switch on with a click.
- 3 s later the printer backs the nozzle straight out of the V toward the bed and homes X and Y, which measures X and saves it.
- "Stop here", in this dialog and the next, ends the setup step. X and Y are then on but not homed: home with `G28` before anything moves.

### 3. The Y Calibration V

- The printer moves the head to the dock clearance line just outside the station's end away from the bin and switches X and Y off again. When the X homing left the head on the bin's side of the station (the bin at -X on a printer that homes X at -X, or the bin at +X on one that homes X at +X), it goes around the station on the bed side first: across at the Y where the homing left it, or, when that is nearer the station, first straight out to 12 mm in front of the X V (or to the clearance line, when that lies further out), then straight in to the clearance line outside the end. Its way never passes over the station, wherever the clearance line runs. <!-- EL-BKT-032 -->
- Without an X V measured since Klipper started (`PRIME_BUCKET_SETUP STEP=y` typed after a restart), or with the station's end too close to the axis limit to wait outside it, the head stays where it is and the console says why: move it to the Y V by hand.
- The dialog "Bucket: Y Calibration V" opens.
- Move the head by hand so that the nozzle comes in from outside the station's end away from the bin (the +X side as built here, the -X side with the bin at +X) into the Y calibration V, in the station's end wall.
- The nozzle must sit at the bottom of the V. Do not force it.
- Let go of the head and take your hands out of the printer.
- Press "It sits in the V, hands out: measure".
- X and Y switch on with a click.
- 3 s later the printer backs the nozzle 5 mm out of the V away from the station, then 12 mm toward the bed outside the station, and homes X and Y, which measures Y and saves it.
- INDX then checks the station's zone from the new origin against the docks and the axis limits. If the zone reaches a dock or leaves the axis limits, the step stops here and says why: move the station along the rail ([Build It](#build-it), step 3) and start again.
- When the dock clearance line runs through the station's footprint (closer to the dock rail than the station's bed side face), the console warns and gives the Y to set the clearance line beyond (`INDX_SET_CLEARANCE Y=<mm>`): INDX travels along that line, starts the way into the station from it and, with park cooling at the station, cools tools on it in front of the station. A warning only: the step goes on.

### 4. The Height

- The dialog "Bucket: Both Vs Measured" opens. Press "Walk to the purge point (cold, 5 mm/s)".
- The printer moves the nozzle in through the entry lane, then along the groove line to the purge point at 5 mm/s.
- Watch this first walk: the nozzle must pass the entry lane and the line freely.
- The nozzle stops at the purge point, over the V groove, and the dialog "Bucket: The Groove Line" opens.
- Loosen the two mounting screws.
- Slide the station straight up in its slots until the nozzle fills the V of the groove: it touches both sloped sides and the bottom, as Prusa's guide sets its cleaner. Do not leave the station lower than that: a station that sits too low is the usual fault. Do not push it higher either, so the nozzle is not pressed down into the silicone.
- Tighten the two screws. Do not move the station along the rail while you do.
- If you skip step 5, press "Leave without saving". The nozzle leaves along the line and out through the entry lane. The height is in the mounting: there is nothing to save for it.
- The setup step ends with "INDX ok Prime bucket calibrated". Tool changes purge in the station from now on.

The first visits check the height: the drag check holds the print when the station sits too low, the push limit when it sits too high (see [Checks During a Visit](#checks-during-a-visit)).

### 5. Optional: Center the Line in the Groove

The groove line is saved as an offset from the Y calibration V (`bucket_line_dy`, 0 mm by default). This step moves it to where the groove really is on your station.

- In the same dialog, look from the front.
- Press "Y -0.1" or "Y +0.1" until the nozzle sits in the bottom of the V groove. The jog stops at 1.5 mm off the saved line.
- Check the height again: the nozzle fills the V, touching both sloped sides and the bottom.
- Press "It sits in the bottom: save the line". The printer saves the line (`PRIME_BUCKET_SET_Y`) and the nozzle leaves through the entry lane.

### By Hand

The same without the setup step, from the console. Cold, a tool fully locked on the head.

1. Switch X and Y off: `SET_STEPPER_ENABLE STEPPER=stepper_x ENABLE=0` and `SET_STEPPER_ENABLE STEPPER=stepper_y ENABLE=0`.
2. Slide the nozzle into the X calibration V from the bed side, to the bottom of the V. Let go, then run `PRIME_BUCKET_CALIBRATE AXIS=X`. It backs out toward the bed, homes and saves X.
3. Switch X and Y off again. Slide the nozzle into the Y calibration V from outside the station's end, to the bottom of the V. Let go, then run `PRIME_BUCKET_CALIBRATE AXIS=Y`. It backs out, homes and saves Y.
4. `G28`.
5. `PRIME_BUCKET_GOTO_LINE`: the nozzle walks to the purge point at 5 mm/s. Set the height as in step 4. `PRIME_BUCKET_GOTO_LINE DX=<mm from the X V>` stops at another point of the line, to walk it point by point before anything runs at speed.
6. Optional, with the nozzle in the groove: jog Y only (`G91`, `G1 Y-0.1 F60`, `G90`) until the nozzle sits in the bottom of the groove, then `PRIME_BUCKET_SET_Y`. Do not jog X. `PRIME_BUCKET_SET_Y PURGE=1` also saves the nozzle's X as the purge point.
7. `PRIME_BUCKET_LEAVE`: the nozzle goes along the line to the entry lane and out.

The header of `prime_bucket.cfg` describes each command.

## Credits

- **Prusa Research**: the station follows Prusa's CORE One INDX nozzle cleaner, with the same silicone parts (V groove and bristles), and its sequences come from [Prusa-Firmware-Buddy](https://github.com/prusa3d/Prusa-Firmware-Buddy) (`src/feature/nozzle_cleaner/nozzle_cleaner.cpp`, and the INDX auto retract ramming sequence; GPLv3) and the PrusaSlicer CORE One INDX printer preset. Used with Prusa's agreement. The wiper base and the bucket body (the STEP and STL files of the extension) are derived from Prusa Research's geometry of the CORE One INDX nozzle cleaner, with Prusa's permission. The silicone V groove and bristles, and how they are used, are patented by Prusa Research. INDX uses them with Prusa's permission, and the parts can only be obtained from Prusa. Attribution only: no endorsement by Prusa Research is implied.
- The same attribution is in the header of `prime_bucket.cfg`, on the extension's Settings tab (`settings_note`), in the INDX Suite interface (Settings, Credits) and in the INDX docs (docs/credits.md).
