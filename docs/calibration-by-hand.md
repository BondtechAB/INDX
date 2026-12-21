# Calibration by Hand

How to do or check a calibration step yourself, from the console: the load cell, the docks, a first tool change, the tool offsets and the Z offsets. The setup guide (`INDX_SETUP`) is the main path and runs all of these for you; see [Setup and Calibration](../README.md#setup-and-calibration).

## Contents

- [When to Use This](#when-to-use-this)
- [Take It Slow Near the Docks](#take-it-slow-near-the-docks)
- [Load Cell](#load-cell)
- [Docks](#docks)
- [First Tool Change Test](#first-tool-change-test)
- [Tool Offsets](#tool-offsets)
- [Z Offsets: CAL_Z](#z-offsets-cal_z)
- [Loaded Z Offsets: CAL_Z_LOADED](#loaded-z-offsets-cal_z_loaded)
- [Which Method to Use](#which-method-to-use)

## When to Use This

Every setup step also runs on its own from the console, in any order, with its own dialogs. Use the commands here when you want to repeat one step (a dock you moved, a new tool, a load cell you changed), or to check a result by hand. Each one checks what it needs before anything moves, and a result is checked and saved by INDX: you never paste a value into `indx.cfg` ([Measured Values Are Saved, Never Pasted](saved-variables.md#measured-values-are-saved-never-pasted)).

The commands of INDX main still work under their old names (`CALIBRATE_LOAD_CELL`, `CAL_SET_DOCK_Y`, `READ_DOCK_POSITION`, `CAL_ONE_SET_CAMERA_REF` and the others): see [Renamed Commands](commands.md#renamed-commands).

## Take It Slow Near the Docks

Moving the head into the dock area without measured dock positions is one of the steps where a crash is most likely. A misaligned approach at speed can damage the head, the tools or the docks.

- Use the smallest jog steps (0.1 mm or less) when you approach a tool. `INDX_JOG AXIS=Y` (or `X`, `Z`) shows jog buttons; it allows only 0.1 mm steps within 3 mm of a dock and no X moves inside the dock row.
- Never jog in Y toward the dock until you are sure the X position is right.
- Keep a hand near the emergency stop (or have it open in your browser) the whole time.
- If anything looks wrong, stop at once and look before you go on.

**Home regularly.** A motor can lose steps in a crash or a hard stop, and the position the interface shows then no longer matches the head. Home (`G28`) before you record a position, and again after any crash or unexpected move. If you think steps were lost, throw away every position taken since the last home and start that tool's calibration over.

## Load Cell

The head's load cell senses the touch of the tool and nozzle and is the printer's Z probe, so it is calibrated before the first Z home, and so before the docks and the Z offsets.

`INDX_CAL_LOADCELL` calibrates it against the latch spring force (1480 g, `spring_force_g`). The tool it is calibrated with must be empty (no filament at the extruder gears). It asks first (`CONFIRM=1` skips the question) and is refused while a print runs or is paused.

| Route | What happens |
|---|---|
| `INDX_CAL_LOADCELL DOCK=1` (the default on a first install) | The one slide: X and Y home, the empty head is zeroed, the motors go off, you slide the head onto the reference tool in its dock. INDX locks it, homes X and Y from the dock (which measures that dock) and calibrates with the tool out of the dock. The tool stays on the head. See [Load Cell and the T0 Dock, One Slide](setup-streamline.md#2-load-cell-and-the-t0-dock-one-slide-lc). |
| `INDX_CAL_LOADCELL`, then `INDX_CAL_LOADCELL_FINISH` | By hand, in two steps: the empty head is zeroed and the latch opens; you seat an empty tool on the head by hand; `INDX_CAL_LOADCELL_FINISH` locks it, calibrates and unlocks it again, so you can take it off. `KEEP=1` keeps the reference tool locked on and records it on the head, ready for the first home. |
| `INDX_CAL_LOADCELL TOOL=<n>` (docks measured) | The empty head is zeroed, then INDX picks the tool up from its dock and calibrates out of the dock. |

Then `SAVE_CONFIG`. The setup counts an unsaved calibration as not done.

The firmware commands underneath are Kalico's: `LOAD_CELL_CALIBRATE`, `TARE` with an empty head, then with an empty tool seated and the latch locked `CALIBRATE GRAMS=1480` and `ACCEPT`, then `SAVE_CONFIG`. INDX's commands run these with the latch moves and the checks around them; use them rather than the firmware commands.

**The first home before the docks are measured.** A new `indx.cfg` has `variable_docks_calibrated: False`, and its dock positions are placeholders, so INDX never drives into a dock that is not measured: G28 does not fetch T0 from its dock. Put T0 on the head by hand and run `INDX_SEAT_TOOL_BY_HAND TOOL=0`, then `G28`. Z then probes with the load cell.

## Docks

INDX measures a dock by homing X and Y with the head sitting on the tool in its dock: `INDX_CAL_DOCK TOOL=<n>` turns the motors off, you slide the empty head over the tool until it sits fully on it, and X and Y home from there. The steps, the checks on the result and the dock count are in [Docks](../README.md#docks) in the README; spacing, ooze stoppers and the careful first approach are in [docks.md](docks.md).

A printable jig helps to line the head up with a dock: `INDX_Dock_calibration_tool.stl` in the CAD files of the public INDX repository ([CAD Files and Templates](designing.md#cad-files-and-templates)); how it sets the dock height is in [Setting the Height With the Alignment Jig](hardware-install.md#setting-the-height-with-the-alignment-jig). Print it before you start.

### What INDX Stores for a Dock

| Value | Where | Meaning |
|---|---|---|
| `t<n>_dock_x` | `variables.cfg` (measured) | X of the tool holder center (mm) |
| `t<n>_dock_y` | `variables.cfg` (measured) | Y where the tool sits fully in the dock (mm) |
| `variable_t0_x`, `variable_t0_dock_y`, `variable_dock_spacing` | `indx.cfg` | Where INDX expects a dock before it is measured. INDX never drives into a dock that is not measured. |
| `variable_dock_dir` | `indx.cfg` | Y sign into the dock: `-1` front (min Y, the default), `+1` rear (max Y) |
| `variable_clearance_y` | `indx.cfg` | The clearance line. `"auto"` (the default) follows the docks: the most protruding dock plus `tool_clearance_depth` (26 mm: a tool on the head needs 25 mm, plus 1 mm margin) |

The dock approach (the magnet line, 9 mm in front of `dock_y`) is derived; you set nothing for it. For rear docks set `variable_dock_dir: 1`; the clearance line is then on the bed side of the tools. G28, `CHANGE_TOOL` and `PARK_TOOL` refuse when the clearance line is too close to a dock and name the dock. `INDX_SET_CLEARANCE` changes the line without editing `indx.cfg`. After measuring a dock again, the `"auto"` line follows it.

### Measuring by Hand With the Jog

When the slide does not suit your printer, measure X and Y separately with the jog. Each result waits for Save, next to the old value.

**Dock Y (the fully seated position).** With a tool on the head (`INDX_SEAT_TOOL_BY_HAND TOOL=<n>` if you put it there by hand) and the printer homed, jog in Y in small steps until the tool sits fully in its dock. When it feels fully engaged, run `INDX_CAL_DOCK_Y_HERE`. It takes the current Y as the dock Y of the tool on the head.

**Dock X (the tool center), three ways:**

- `CALIBRATE_DOCK_X TOOL=<n>`: needs no home first. `M84`, slide the head to the dock by hand, run it: it homes X and Y from there (`COREXY_MOTOR_HOME` with sensorless CoreXY, else `INDX_DOCK_MEASURE`, which takes the dock position from the step counts across the homing) and offers the measured X. Repeat for each tool; no restart is needed in between. `INDX_CAL_DOCK` does X and Y in one go with dialogs.
- `INDX_CAL_DOCK_X_HERE TOOL=<n>`: with the printer homed, jog the head to the dock's X and run it. It takes the current X.
- By eye: home, jog to the dock X and note the X the interface shows. Then use `INDX_CAL_DOCK_X_HERE` at that spot, so the value is saved and checked like the others.

## First Tool Change Test

Before you set up the remaining tools, prove one pickup and park slowly.

- `INDX_CAL_DOCK_CHECK TOOL=<n>` goes up, out to the clearance line, along X, then straight in at 20 % speed to 5 mm before the dock. You look whether the pins line up, step in 1 mm at a time, then pick up slowly, or back out.
- `INDX_TEST_ALL_TOOLS` picks up and parks every tool in turn, then leaves the head empty. The first run after the docks were measured goes at 20 % speed (`SLOW=1` or `SLOW=0` to choose).
- By hand: `G28`, then `T0`, and watch that the head locks onto the tool. Then `PARK_TOOL`, and watch that the tool goes cleanly into its dock and the head comes back to a safe position. The first pickup or park at a newly measured dock runs at 20 % speed by itself. A tool picked up with nothing heating is not heated: to check that the extruder feeds, heat it (`M109 S<temperature>`) and extrude a short length by hand.

Keep a hand near the emergency stop throughout. If a pickup or park fails, do not try again at speed: measure that dock again.

## Tool Offsets

Each tool sits a little differently on the head. The offsets put every tool's prints where the reference tool's go. They are differences from the reference tool (`ref_tool`, T0 unless changed), whose offsets are 0.

`INDX_RESET_OFFSETS` zeroes the X, Y and Z offset of every tool to start over. It asks first and prints the old values, so you can copy them back from the console. The global Z offset (the first-layer trim) stays; `RESET_GLOBAL_Z` sets that to 0.

`INDX_CAL_XY` asks which XY method to use. Each tool's offset can also be stepped by hand at any time: `INDX_SET_TOOL_OFFSET TOOL=<n>` shows an editor with buttons; `X=` `Y=` (absolute) or `ADJUST_X=` `ADJUST_Y=` (steps) make a change, `SAVE=1` saves it. An offset more than 3 mm from the reference tool is refused: check that the tool sits right on the head.

### Print and Measure (No Extra Hardware)

`INDX_CAL_XY_PRINT`. Print a multi-tool XY test, measure how far each tool's lines sit from the reference tool's, and step that tool's offset: a tool that prints too far toward +X needs X minus, too far toward +Y needs Y minus. Repeat until the lines meet. It needs filament in every tool.

This costs nothing but is the least precise method and takes the most time. A good test print is the [Offset XY Dual Extruder / IDEX Calibration print](https://www.printables.com/model/129617-offset-xy-dual-extruder-idex-calibration): print it with two tools, measure the X and Y misalignment with calipers, change the offsets, and print again until they line up.

The test prints two tools at a time, so always pair the reference tool with one other: the reference tool with T1, then with T2, then with T3, and so on. Do not calibrate T1 against T2 directly; every tool is measured against the reference tool.

Precision: low to medium. Cost: free.

### Nozzle Camera (Add-On)

A nozzle-mounted or fixed camera system (for example [Axiscope](https://github.com/nic335/Axiscope)) measures each tool's XY offset from a picture of its tip, from image analysis rather than physical contact. The INDX Suite interface finds the nozzle center itself and computes the offset; from the console the commands are `INDX_CAM_START` (camera off the bed: it homes and levels), `INDX_CAM_ON_BED` (the camera is on), `INDX_CAM_GOTO TOOL=<n>`, `INDX_CAM_NUDGE`, `INDX_CAM_SET_REF` and `INDX_CAM_SAVE_TOOL` (in INDX main: `CAL_TWO_PREP_TOOL_CAL`, `CAL_ONE_SET_CAMERA_REF`, `CAL_THREE_SAVE_XY_OFFSET`). The interface's Camera tab leads through it [step by step](web-page.md#camera-xy-step-by-step), and a camera that was moved needs only [its new spot](web-page.md#camera-moved), not new offsets. See [Nozzle Camera (Add-On)](../README.md#nozzle-camera-add-on). Offsets are saved as `t<n>_offset_x` and `t<n>_offset_y` and apply at the next pickup.

Precision: very high. Cost: medium to high (camera hardware).

### Inductive XY Sensor (Add-On)

A fixed inductive sensor measures every tool's XY offset by itself: [tool-align.md](tool-align.md).

### Other Probes

A contact probe such as [Nudge](https://github.com/zruncho3d/nudge), on which the nozzle touches a pin from several directions, can measure X, Y and Z offsets on its own software. Its makers give a repeatability below 0.003 mm standard deviation over 10 samples, and it can stay mounted in a heated chamber. INDX Suite has no commands for it: enter offsets measured with it, or any other tool, with `INDX_SET_TOOL_OFFSET TOOL=<n> X=<mm> Y=<mm> SAVE=1`, and check the sign against a test print first.

## Z Offsets: CAL_Z

Whatever the XY method, the Z offsets come from the load cell. `INDX_CAL_Z` asks whether the tools hold filament and picks the method: `CAL_Z` for empty tools, `CAL_Z_LOADED` for loaded ones (it primes and cleans each first, then taps at 70 °C). The results wait for Save, with the old values next to them.

`CAL_Z` taps every tool with the load cell, against the reference tool:

```
CAL_Z
```

| Option | What it does |
|---|---|
| `TOOLS=1,2` | Only those tools, against the reference tool (a new tool). |
| `NOZZLE_TEMP=<C>` `SOAK=<s>` | Measure every tool at the same nozzle temperature: each tool is heated after its pickup and held at the target for `SOAK=` seconds, then measured. The tool's heater is off before it is parked. The bed is not heated by `CAL_Z`. Without `NOZZLE_TEMP=` it measures cold. |
| `SAVE=1` | Saves at the end without asking (scripts). `SAVE=0` only reports. |

It needs:

- Homed (it homes if not).
- **No filament at the extruder gears in any tool.** With filament there, the latch moves at the pickup can make the load cell readings jump and the calibration fail. Loaded tools: use `CAL_Z_LOADED` (through `INDX_CAL_Z`).
- Clean nozzle tips, more so with `NOZZLE_TEMP=`: softened filament on a nozzle changes the reading.

For each tool it:

1. Picks the tool up.
2. Taps 3 times at the tool's own debris-clearing spot beside the measuring spot, to clean the tip.
3. Taps at the measuring spot (the Z homing spot by default) until the standard deviation of the last 4 taps is under the probe's repeatability (from the setup's probe accuracy check, 0.002 to 0.010 mm, 0.005 mm without it). After 7 taps without that it moves to the next of 6 points on a 3 mm circle; after 2 such moves it probes at half speed.
4. Takes the median of 5 more taps as the result.
5. Goes on to the next tool.

The reference tool's Z offset is 0: Z itself comes from G28 with the reference tool ([The Reference Tool's Z Offset Is 0](z-reference.md#the-reference-tools-z-offset-is-0)). Every other tool is saved as `t<n>_offset_z` against it. `INDX_STATUS DETAIL=1` shows the offsets (INDX main: `CAL_CHECK_OFFSETS`). `INDX_STOP` ends a run with the heater off and nothing saved.

## Loaded Z Offsets: CAL_Z_LOADED

`CAL_Z_LOADED` is for tools with filament in them. It primes and cleans each tool in its purge lane slot, then taps it at the Z homing spot at 70 °C, the reference tool first and last.

```
CAL_Z_LOADED
```

| Option | What it does |
|---|---|
| `TOOLS=1,2` | Only those tools, against the reference tool. |
| `LOADED=1,3` | Only those are primed and cleaned; the other measured tools are tapped as they are. Default: every measured tool. |
| `EMPTY=1` | The tools in `LOADED=` have no filament but dirty tips: each is heated and coasted on the bed, not primed. |
| `TEMP=<C>` `TEMPS=<C>,<C>,...` | The prime temperature (default: each tool's recorded one). |
| `SAVE=1` | Saves at the end without asking. `SAVE=0` only reports. |

A prime feeds filament and checks that it comes out (the flow check). A tool with no filament fails that check after it has heated, so `CAL_Z_LOADED` checks first: when a tool it would prime is recorded empty (its last filament record said empty, as an unload or `INDX_SET_MATERIAL ... TYPE=NONE` leaves it), it stops before anything heats or moves and names the tool. A tool with no filament record at all (loaded by hand and never recorded) gets a note instead and the run goes on.

**Some tools loaded, some empty.** Run it twice, each time for one kind:

1. The loaded tools: `CAL_Z_LOADED TOOLS=1,3` (or `CAL_Z_LOADED LOADED=1,3`, which also taps the empty ones without priming them).
2. The empty tools: `CAL_Z TOOLS=2` when their tips are clean, or `CAL_Z_LOADED TOOLS=2 EMPTY=1` when they are dirty.

Each run measures against the reference tool, so the results of the two fit together. A tool that has filament but is recorded empty: record it first with `INDX_SET_MATERIAL TOOL=<n> TYPE=<material>` (nothing moves). Naming it in `LOADED=` also works: the run goes on with a note.

## Which Method to Use

| You need | Use |
|---|---|
| Z offsets only | `INDX_CAL_Z` (`CAL_Z` for empty tools) |
| XY and Z, no extra hardware | Print and measure for XY, `CAL_Z` for Z |
| XY measured by itself, without a camera | The inductive XY sensor for XY, `CAL_Z` for Z |
| The most precise XY | The nozzle camera for XY, `CAL_Z` for Z |

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
