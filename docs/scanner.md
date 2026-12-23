# INDX Eddy Current Scanner

The INDX toolboard has the LDC1612 sensor chip on board; the INDX Eddy Current Scanner coil is a separate product that connects to it. With the coil, INDX moves from Essential to Plus: fast bed meshes from the scanner, and with the full install a contactless first approach before the Z home.

What stays the same: **Z for printing is always set by the load cell**, with the nozzle touching the bed. The scanner supplies the shape of the bed and a first approach, never the height you print at. Every tool offset, the first-layer gap and the purge lane work the same with or without a scanner.

## Contents

- [What You Need](#what-you-need)
- [Configuration](#configuration)
- [Calibration](#calibration)
- [Scanning a Mesh](#scanning-a-mesh)
- [Safer Z Home (Full Install)](#safer-z-home-full-install)
- [Beacon and Cartographer](#beacon-and-cartographer)
- [Clearances](#clearances)
- [Troubleshooting](#troubleshooting)
- [Bed Mesh, Scanner and XY Sensors](#bed-mesh-scanner-and-xy-sensors)

## What You Need

- **An up-to-date Kalico, with the mesh-based twist compensation.** The twist map needs it. If your Kalico is older, update it first (Mainsail or Fluidd, Update Manager). <!-- EL-DOC-002 --> Mainline Klipper does not support the scanner yet.
- **Kalico's INDX plugin** for the coil temperature sensor (`sensor_type: indx`). It comes with Kalico: nothing to install.

## Configuration

Add this to `printer.cfg`, next to `[load_cell_probe]`. [examples/printer-indx.cfg](../examples/printer-indx.cfg) has it with every other printer.cfg section INDX recommends:

```ini
[probe_eddy_current scanner]
sensor_type: ldc1612
i2c_mcu: indxmcu
i2c_bus: sercom3
intb_pin: indxmcu:ldc_int
# The toolboard clocks the LDC1612 from its 25 MHz crystal
frequency: 25000000
# Scanner coil position relative to the nozzle (Smart Head CAD)
x_offset: 0
y_offset: 34.472
z_offset: 1.0
# The load cell stays the default probe; the scanner is picked with PROBE=scanner
register_as_probe: False
# The INDX coil trips the amplitude-low error in normal use
amplitude_errors: high

# Scanner coil temperature, for monitoring
[temperature_sensor scanner_coil]
sensor_type: indx
indx_sensor: ldc_coil
```

`amplitude_errors: high` matters. With `both` (the default) or `low`, scans stop with "Sensor readout error". `none` also works but hides a real fault.

`register_as_probe: False` matters too. Without it Kalico refuses to start, because the load cell is already the default probe.

### Bed Mesh

```ini
[bed_mesh]                       # fill in the <...> values for your bed, see below
speed: 300                      # travel between points, and the rapid scan speed
horizontal_move_z: 2            # must be above the scanner z_offset
mesh_min: <X>, <Y>              # scanner positions, about 20 mm in from the sheet edges
mesh_max: <X>, <Y>
probe_count: 6, 6               # COUNT= of INDX_SCANNER_MESH, or _INDX_SCAN_MESH count, for a denser scan
algorithm: lagrange
zero_reference_position: <probe_x>, <probe_y>   # the G28 Z probe point
```

- **`horizontal_move_z` above `z_offset`.** It is also the height of the rapid scan, and it must stay inside the scanner calibration (0 to 4 mm).
- **Mesh coordinates are scanner positions.** The nozzle is 34.47 mm further toward the front. In front of the docks the nozzle has to stay at `clearance_y` or behind, so the smallest `mesh_min` Y is your `clearance_y` plus 34.47, rounded up. The strip in front of that is extrapolated from the front row; INDX keeps its purge lane and prime checks on the load cell for that reason.
- **`zero_reference_position` is the G28 Z probe point** (`probe_x`, `probe_y` in `indx.cfg`, or the bed center). The mesh is then zeroed where the load cell set Z0, so the scanner only supplies the shape of the bed and any overall height drift of the scanner cancels out.
- **Off the sheet edges.** The coil is about 17.6 mm across. Where part of it is over the edge of the steel sheet it reads the bed too far away, steeply more the closer it gets. Keep every mesh point about 20 mm in from the sheet edges: `mesh_min` at the sheet's left and front edges plus 20, `mesh_max` at its right and back edges minus 20 (in machine coordinates, as the scanner sits over them).
- **Spacing.** A mesh spacing near the coil size already resolves what the scanner can see; a denser mesh mostly adds time.

### Twist Map

The scanner sits 34.47 mm behind the nozzle. If the gantry or the X rail twists a little, the head tilts differently at each place, and the scanner sees a slightly different bed height there than the nozzle does. Kalico's twist compensation corrects that with a map per probe: measured once against the load cell, it is applied to every probing with the scanner, scanner meshes included. Add this next to `[bed_mesh]`:

```ini
[axis_twist_compensation]
reference_probe: load_cell_probe   # the scanner is measured against the load cell
mesh_min: <X>, <Y>                 # the same as [bed_mesh]
mesh_max: <X>, <Y>                 # the same as [bed_mesh]
probe_count: 7, 6
algorithm: bicubic
mesh_pps: 2, 2
horizontal_move_z: 3
speed: 150
```

- **The map has to cover the scanned area.** Use the same `mesh_min` and `mesh_max` as `[bed_mesh]`. Outside the map Kalico uses its nearest edge, so the twist there stays in the mesh. `INDX_CAL_SCANNER_TWIST` warns when the map does not cover the `[bed_mesh]` area.
- **`reference_probe: load_cell_probe`** is required. Without it Kalico would ask for a paper test at every point; `INDX_CAL_SCANNER_TWIST` refuses to start.
- **Both probes visit every point**, so the area must be reachable by the nozzle for the load cell taps and by the scanner (the nozzle 34.47 mm further toward the front), on the print side of `clearance_y`.
- **Without the map the scanner still scans,** by hand and in the print start, with a warning: the first layer can be off by up to about 0.2 mm toward the edges of the bed.
- `SAVE_CONFIG` after the calibration adds `[axis_twist_compensation scanner]` with the map. Do not edit that section by hand.
- If Kalico refuses to start with this section, update Kalico: an older Kalico has a different twist compensation that does not know these options.

## Calibration

Once, with T0 on the head, the nozzles cold and the bed at the temperature you print at most:

1. `G28`, then `LDC_CALIBRATE_DRIVE_CURRENT CHIP=scanner`, then `SAVE_CONFIG`.
2. `G28` again, then `PROBE_EDDY_CURRENT_CALIBRATE CHIP=scanner`. Bring the nozzle down until it just touches the bed in the manual probe dialog, accept, then `SAVE_CONFIG`.
3. `G28` again, then measure the twist map: `INDX_CAL_SCANNER_TWIST` (below), then `SAVE_CONFIG`.

Redo all three after you move or replace the scanner, or change the Smart Head mount. Measure the twist map again after you change the gantry.

### Scanner Twist

```
INDX_CAL_SCANNER_TWIST
```

It asks first (`CONFIRM=1` skips the question from the console). Run it with the reference tool on the head (cold, clean and fully locked), the bed clear and heated to the temperature you print at most. INDX checks first: the printer homed, the reference tool on the head and not frozen (it fetches it if needed), the nozzle under 50 °C, the bed at its target temperature, every map point on the print side of the clearance line, and a loaded tool flagged clean (if it is not, it asks: clean it with `INDX_HOT_CLEAN` and let it cool, or confirm that the tip is clean). Then Kalico's `AXIS_TWIST_COMPENSATION_CALIBRATE` reads every map point with the scanner, then taps the same points with the load cell. The difference, with its average removed, is the map.

- **The time depends on the points and your bed**: the first dialog says how long it will take.
- The map is active at once. The console gives its spread across the bed, and a dialog offers `SAVE_CONFIG` (Klipper restarts). Without it the map is gone after the next restart.
- The scanner meshes saved before are not reused: the next scanner mesh scans again.

**After an update from an earlier INDX beta:** INDX measured the scanner twist itself before (`scanner_twist` in `variables.cfg`). That is dropped at the first start, with one console line: run `INDX_CAL_SCANNER_TWIST` once.

### Checking It Against the Load Cell

Scan a mesh, then tap a few spots with the load cell and compare. With the twist map and the mesh zeroed at the Z probe point, expect them to agree within about 0.02 mm. <!-- EL-DOC-220 --> If they differ near the edges only, check that the twist map covers the whole `[bed_mesh]` area.

On a warped bed, or with a cold coil (a 60 °C bed for PLA), the scanner can read dips somewhat too deep. If your first layers show it, scan with the bed soaked at its print temperature.

## Scanning a Mesh

With the full install and a scanner in `printer.cfg` (INDX's eddy scanner, or a Beacon or a Cartographer: [Beacon and Cartographer](#beacon-and-cartographer)):

```
INDX_SCANNER_MESH
```

This runs Kalico's rapid scan with the scanner, `BED_MESH_CALIBRATE PROBE=scanner METHOD=rapid_scan`, over the `[bed_mesh]` area. Nothing touches the bed. Kalico applies the scanner's twist map to every reading.

- **Measure the twist map once** (`INDX_CAL_SCANNER_TWIST`). Without one the scan still runs, with a warning in the console: the first layer can be off by up to about 0.2 mm toward the edges of the bed. The Print start card shows whether `printer.cfg` has a map. A scan made without a map is not reused after you measure one.
- **It refuses on an older Kalico with twist values.** The older line-based twist compensation adds its measured values to every probe, whichever probe they were measured with, so a scan would come out wrong. Update Kalico, then run `INDX_CAL_SCANNER_TWIST`. With no values measured it scans, with the warning.
- **It refuses without a twist map when Kalico has no rapid scan for the scanner.** Kalico would then tap point by point with the scanner, or stop. Update Kalico (and the Beacon plugin, with a Beacon).
- **Before it runs:** the printer must be homed (X, Y and Z) with a tool on the head, and every mesh row must keep the nozzle on the print side of the clearance line.
- **Zeroed where the load cell set Z.** The mesh is 0 at `zero_reference_position` (the G28 Z tap point), so Z0 stays the load cell's and only the shape of the bed comes from the scanner. `zero_reference_position` is required.
- **The result** is loaded as the active mesh at once and saved as the bed mesh profile `scanner_<bed temperature>`, for example `scanner_60` (for the session: `SAVE_CONFIG` keeps it in `printer.cfg`). The console gives the points and the range (highest minus lowest point).
- **With KAMP.** KAMP's `BED_MESH_CALIBRATE` drops `PROBE=`, `METHOD=` and `PROFILE=`. `INDX_SCANNER_MESH` calls the command KAMP renamed (`_BED_MESH_CALIBRATE`) instead, so the scan works with KAMP installed.

| Parameter | What it does | Default |
|---|---|---|
| `COUNT=` | points per axis, for example `15` for 15 x 15. More than 6 uses bicubic interpolation | `count` of `_INDX_SCAN_MESH`, 0: the `[bed_mesh]` `probe_count` |
| `SPEED=` | scan speed, mm/s (at most `max_velocity`) | `speed` of `_INDX_SCAN_MESH`, 0: the `[bed_mesh]` `speed` |
| `BED=` | the bed temperature the scan belongs to | the bed's target temperature |
| `REUSE=1` | load the scan made at this bed temperature instead, when there is one (below) | 0 |

`INDX_SCANNER_MESH` refuses during a print (the print start runs it itself).

**Mesh with the nozzles cold.** The induction heater disturbs the scanner, and a nozzle that has just primed warms the coil and shifts its reading. INDX's print start meshes before any priming for this reason.

**Clear the bed first.** The nozzle passes about 2 mm above the bed over the whole mesh area, as with a load cell mesh: purge blobs left on the bed from the last print are in the way.

### In the Print Start

```
INDX_PRINT_SETUP MESH=scanner
```

or choose **The scanner** for the bed mesh in the Print start card (Print tab). The print start then runs `INDX_SCANNER_MESH` after the bed is at temperature and Z is homed, before the tools are primed. Without a twist map it scans too, with a warning in the console. It meshes the full bed with the load cell instead, and says why, with the older Cartographer module, with an older Kalico whose line-based twist compensation has measured values, and without a twist map when Kalico has no rapid scan for the scanner.

**Reuse.** With the setting **Reuse a scanner mesh saved at the same bed temperature** on (Settings, Machine, Purge lane and print start; on by default), a print start whose bed temperature is within 2 °C of a saved scan loads that scan instead of scanning. A scan is not reused once the twist map, the `[bed_mesh]` area or zero point, the points per axis or the scanner calibration changed, or when its profile is gone (a restart without `SAVE_CONFIG`). INDX keeps the last 6 scans, one per bed temperature (`scanner_scans` in `variables.cfg`, `keep` of `_INDX_SCAN_MESH`). **Scan again** in the Print start card (or `INDX_SCANNER_MESH`) makes a new one at any time, for example after changing the build plate. Off (`INDX_SETTING MACRO=_INDX_SCAN_MESH VAR=mesh_reuse VALUE=0`): a new scan at every print start. The points per axis and the scan speed are `count` and `speed` in `_INDX_SCAN_MESH` (`INDX_SETTING MACRO=_INDX_SCAN_MESH VAR=count VALUE=15`).

Without a scanner in `printer.cfg`, or on INDX Macros, `MESH=scanner` meshes the full bed with the load cell and says so.

**KAMP.** KAMP's `BED_MESH_CALIBRATE` drops every argument. With `MESH=adaptive`, `full` or `custom` and mesh arguments (`MESH_ARGS=`), the print start warns before the mesh that KAMP drops them and names the command to call instead (`_BED_MESH_CALIBRATE`, in `MESH=custom`).

`INDX_PRINT_START DRY=1` lists the steps it would run, so you can check the mesh line before a print.

**Leveling uses the load cell by default.** `QUAD_GANTRY_LEVEL` and `Z_TILT_ADJUST` tap with the load cell, and that is what we recommend. The scanner sits 34.47 mm behind the nozzle and reads the gantry tilt slightly differently from the nozzle, enough to matter at leveling tolerances.

To level with the scanner instead (faster, off by default), give INDX its Kalico probe name as `LIST_PROBES` shows it (letters, digits and underscore; anything else is ignored with a line in the console):

```
INDX_SETTING MACRO=_INDX_HOME_LEVEL VAR=scanner_probe VALUE=<probe name>
```

INDX then runs `QUAD_GANTRY_LEVEL` or `Z_TILT_ADJUST` with `PROBE=<probe name> METHOD=rapid_scan`, in the print start and wherever an INDX routine levels first, and homes Z with the load cell after it as before. A Cartographer has no rapid scan: Kalico says so and probes the points with it one by one. `INDX_SETTING MACRO=_INDX_HOME_LEVEL VAR=scanner_probe RESET=1` goes back to the load cell.

Check these first, on a gantry that is not levelled (after the motors were off), because the rapid scan takes what the scanner reads:

- **The scan height stays inside the scanner calibration at every point.** The rapid scan runs at `horizontal_move_z` of `[quad_gantry_level]` or `[z_tilt]`, not of `[bed_mesh]`. On a racked gantry the corners can sit a few mm higher or lower than at the homing spot. A reading outside the calibration stops the leveling (Kalico: "gathered one or more invalid samples"); a reading inside it is used as it is.
- **The scanner reads the bed at every point.** The points are where the scanner is, behind the nozzle: none on a bed edge, a magnet, a clip or a cutout, where the reading is wrong but in range and the gantry is levelled to it.
- **The scanner calibration is from the bed temperature you level at.** A scanner calibrated cold reads a hot bed a little off; the levelling takes that as tilt.

After one leveling with the scanner, `QUAD_GANTRY_LEVEL` (or `Z_TILT_ADJUST`) with the load cell should find almost nothing left to correct. If it does, go back to the load cell.

## Safer Z Home (Full Install)

With the full install, the `scanner_z_seek` module uses the scanner for a contactless first approach:

```ini
[scanner_z_seek]
probe: scanner
```

and in `indx.cfg`:

```ini
variable_home_z_cmd: "LOAD_CELL_Z_HOME"
```

G28 then finds the bed with the scanner first and homes Z on the load cell with a floor: it stops 0.5 mm past where the scanner says the touch should be. A missing tool, or a wrong Z, stops in the air instead of in the bed. The Z frame is the same as with `G28 Z`, so your offsets do not change.

**The touch check follows the bed temperature.** Where the load cell touches, against the scanner's Z, moves with the bed temperature (a hotter bed can touch a few tenths of a millimetre earlier). INDX keeps the last 30 touches with their bed temperature (`z_touch_hist`). A touch is expected where the homes within 5 °C touched (3 or more), else on a line fitted over the recorded bed temperatures (5 or more homes at least 10 °C apart, used up to 15 °C beyond them), else at the median of all homes. A touch more than `touch_tol` (0.25 mm) from that stops the home as before (the tool not seated, something under the nozzle). Each touch is also kept with where its Z came from: a first home right after the scanner found the bed, or a re-home with Z already from the load cell (the G28 Z after leveling, which touches about 0). A home is compared with homes of its own kind once 5 are on record. The expected touch of first homes after the scanner moves the scanner Z onto the load cell frame for the reference tool's clean before G28; re-homes are never used for that. At a bed temperature with no homes on record the check uses all homes and the error says so: if the tool is seated and the nozzle clean, `LOAD_CELL_Z_HOME ACCEPT=1` starts the history again.

## Beacon and Cartographer

<!-- EL-SET-056 -->
INDX picks up a Beacon or a Cartographer in `printer.cfg` as the printer's scanner, the same way as its own eddy scanner: `INDX_SCANNER_MESH`, the print start's `MESH=scanner`, the scanner twist map (`INDX_CAL_SCANNER_TWIST`) and the reuse of a scan made at the same bed temperature work with each of them. INDX's load cell stays the printer's default probe and homes Z; the scanner supplies the shape of the bed. One scanner at a time: with more than one in `printer.cfg`, INDX takes its own eddy scanner first, then a Beacon, then a Cartographer.

What INDX does with each scanner:

| | INDX eddy scanner | Beacon | Cartographer (the current plugin) | The older Cartographer module |
|---|---|---|---|---|
| Scanner mesh | Kalico's rapid scan, `BED_MESH_CALIBRATE PROBE=<name> METHOD=rapid_scan` | Kalico's rapid scan, `BED_MESH_CALIBRATE PROBE=beacon_proximity METHOD=rapid_scan` | Cartographer's own scan, `BED_MESH_CALIBRATE PROBE=cartographer METHOD=scan` | no |
| Twist map | `[axis_twist_compensation <name>]` | `[axis_twist_compensation beacon_proximity]` | `[axis_twist_compensation cartographer]` | no |
| A scan reused until the calibration changes | the `calibrate` of `[probe_eddy_current <name>]` | its model, `[beacon model <name>]` | its scan model, `[cartographer scan_model <name>]` | no |
| Safer Z Home (`scanner_z_seek`) | yes | yes, proximity only | yes, scan mode only | no |

Where the `scanner_z_seek` module says it cannot seek with your scanner, G28 refuses `home_z_cmd: "LOAD_CELL_Z_HOME"` before anything moves, and the frozen reference tool and the reference clean before Z is known go the way they go without a scanner, with a console line that says why.

**INDX homes Z with the load cell.** `[stepper_z]` keeps `endstop_pin: probe:z_virtual_endstop` of the load cell. Leave the scanner's own homing options unset: a Beacon with `home_xy_position` replaces G28 and then refuses to start beside INDX's `[homing_override]`.

**`zero_reference_position` is where INDX homes Z** (`probe_x`, `probe_y` in `indx.cfg`, or the middle of the axes). A scanner mesh is zeroed there, and the load cell sets Z0 at the home point: if the two differ, the mesh's zero and Z0 sit at different places on the bed and the first layer is off by the bed's height difference between them. INDX checks this at every start and says what to set.

**The calibration and the twist map.** Calibrate the scanner with its own commands (a Beacon: `BEACON_CALIBRATE`; a Cartographer: `CARTOGRAPHER_SCAN_CALIBRATE`), then measure the twist map with `INDX_CAL_SCANNER_TWIST` as in [Scanner Twist](#scanner-twist) and `SAVE_CONFIG`. The `[bed_mesh]` and `[axis_twist_compensation]` sections are the same as for INDX's scanner, with the mesh coordinates of your scanner's position.

### Beacon

```ini
[beacon]
serial: <your Beacon's serial>
x_offset: <your sensor's X offset>
y_offset: <your sensor's Y offset>
# INDX's load cell stays the default probe
register_as_probe: false
# the Beacon's own probe commands get the BEACON_ prefix (BEACON_PROBE);
# PROBE stays the load cell's
prefixed_probe_commands: true
```

`register_as_probe: false` matters: without it the Beacon makes itself the default probe, and Kalico does not start beside the load cell. INDX's scan passes `PROBE=beacon_proximity` itself, so a `BED_MESH_CALIBRATE` macro of your own that adds `PROBE_METHOD=proximity` is not needed for it: `INDX_SCANNER_MESH` calls the command your macro renamed.

### Cartographer

The current Cartographer plugin (cartographer3d-plugin):

```ini
[mcu cartographer]
canbus_uuid: <your Cartographer's UUID>   # or serial:

[cartographer]
mcu: cartographer
x_offset: <your sensor's X offset>
y_offset: <your sensor's Y offset>
# INDX's load cell stays the default probe
register_as_probe: false
```

The Cartographer has no rapid scan: INDX runs its own scan, at the height of `mesh_height` in `[cartographer scan]`. `SPEED=` of `INDX_SCANNER_MESH` is at least 50 mm/s with a Cartographer (its scan refuses less). Cartographer requires `zero_reference_position` in `[bed_mesh]`.

### The Older Cartographer Module

The older Cartographer module (cartographer-klipper: a `[scanner]` section, or `[cartographer]` or `[idm]` with its options) always registers itself as the printer's probe. INDX's load cell has to be the printer's probe, so this module cannot run beside INDX as it is; Kalico does not start with both. The current Cartographer plugin can: install it and set up `[cartographer]` as above. INDX names the module at the start and in `INDX_STATUS`.

### No Contact or Touch From the Scanner

INDX never runs a Beacon's contact probing or a Cartographer's touch. They check only the temperature of the active tool, while INDX keeps several tools with heaters of their own, and the older Cartographer module's touch changes the nozzle's heater target by itself before it touches. Every touch on an INDX printer is the load cell's, under INDX's heat rules.

### The Z Seek Module With a Beacon or a Cartographer

`[scanner_z_seek]` works with three kinds of scanner: the INDX scanner (`[probe_eddy_current]`), a Beacon (`[beacon]`) and the Cartographer plugin (`[cartographer]`, generation 2).

`probe:` names a `[probe_eddy_current]` section and selects it. Without `probe:`, the module takes the first it finds of `[probe_eddy_current scanner]`, `[beacon]` and `[cartographer]`. On a printer with two of them, `scanner: indx`, `scanner: beacon` or `scanner: cartographer` picks one (the default is `auto`). With none of them, Klipper stops at start with an error that names the three.

| Option | What it does | Default |
|---|---|---|
| `probe:` | the `[probe_eddy_current]` section to use | `scanner` |
| `scanner:` | `auto`, `indx`, `beacon` or `cartographer` | `auto` |

- **INDX scanner:** everything on this page. The trigger height is its `z_offset`.
- **Beacon:** proximity only; INDX never uses its contact mode. `SCANNER_Z_SEEK` uses its proximity probe (`beacon_proximity` in Kalico's probe list) and `INDX_SCANNER_READ` reads its distance. It needs a Beacon model (`BEACON_CALIBRATE`). The trigger height is its `trigger_distance`.
- **Cartographer plugin:** scan mode only; INDX never uses touch. It needs a scan model (`CARTOGRAPHER_SCAN_CALIBRATE`). The trigger height is fixed at 2 mm.
- **Cartographer generation 1** (`[scanner]`, or the old `[cartographer]` module): not supported. It always registers itself as the printer's default probe, which the load cell has to be. Klipper still starts; the module's status says why, and `SCANNER_Z_SEEK` and `INDX_SCANNER_READ` refuse.

The seek is the same with every scanner. It refuses before anything moves when the scanner has no calibration, and a Beacon or a Cartographer also has to give a distance first. It descends at most the Z range of the printer, stops where the scanner reads its trigger height, and stops with an error at the end of that travel when the scanner never triggers. A seek that starts too close to the bed backs off 10 mm and tries once more. Z for printing still comes from the load cell.

The module's status (`printer.scanner_z_seek`) gives `kind` (`indx`, `beacon`, `cartographer` or `cartographer_gen1`), `probe_name` (the name Kalico's `PROBE=` takes), `supported` with a `reason` when it is not, `calibrated`, `x_offset`, `y_offset` and `trigger_z`. `probe` stays the `[probe_eddy_current]` name.

## Clearances

The scanner hangs below the Smart Head behind the nozzle:

| Feature | Position from the nozzle |
|---|---|
| Coil center | 34.47 mm behind, X offset 0 |
| PCB underside | 2.56 mm above the tip |
| Mounting screw heads (the lowest point) | about 0.89 mm above the tip, 51.3 mm behind |

The screw heads catch anything more than about 0.9 mm above the current layer: curled overhangs, warped corners, blobs. During a tool pickup they pass over Y16 to Y18 at the dock X positions; the purge lane keeps prime blobs out of that area.

## Troubleshooting

| What you see | Why, and what to do |
|---|---|
| Klipper will not start: more than one probe registers itself | Set `register_as_probe: False` in `[probe_eddy_current scanner]`. |
| Klipper will not start because of `[axis_twist_compensation]` (an option such as `mesh_min` is not valid, or `calibrate_start_x` must be specified) | This Kalico has the older twist compensation: update Kalico. |
| "Sensor readout error" during a scan | Set `amplitude_errors: high`. |
| "horizontal_move_z can't be less than probe's z_offset" | Raise `horizontal_move_z` in `[bed_mesh]` above the scanner `z_offset`. |
| `Scanner mesh: there is no twist map for the scanner` | A warning, the scan runs. The first layer can be off by up to about 0.2 mm toward the edges. Run `INDX_CAL_SCANNER_TWIST` once, then `SAVE_CONFIG`. The line says when `printer.cfg` needs the section ([Twist Map](#twist-map)) or Kalico an update first. |
| `... the older line-based twist compensation` | Update Kalico (Mainsail or Fluidd, Update Manager), then run `INDX_CAL_SCANNER_TWIST`. |
| `INDX_CAL_SCANNER_TWIST: printer.cfg has no [axis_twist_compensation]` | Add the section ([Twist Map](#twist-map)), restart, then run `INDX_CAL_SCANNER_TWIST`. |
| `INDX_CAL_SCANNER_TWIST: [axis_twist_compensation] has reference_probe: ...` | Set `reference_probe: load_cell_probe`. |
| `... does not cover the scanned area` | Set `mesh_min` and `mesh_max` of `[axis_twist_compensation]` to those of `[bed_mesh]`, restart and measure the map again. |
| `... past the clearance line` | Move `mesh_min` (or `mesh_max` with the docks at the back) of `[bed_mesh]` or `[axis_twist_compensation]` so the nozzle stays on the print side. |
| The print start meshes by touching the bed with `MESH=scanner` | There is no scanner in `printer.cfg` (or it is the older Cartographer module), INDX Macros is installed, or an older Kalico has line-based twist values: the print start falls back to the load cell and says why. |
| `[beacon] makes the Beacon the printer's default probe` (or the Cartographer, or the INDX eddy scanner) at the start | Add `register_as_probe: false` under that section and restart. |
| `... is the older Cartographer module` at the start | It cannot run beside INDX: install the current Cartographer plugin ([The Older Cartographer Module](#the-older-cartographer-module)). |
| `[bed_mesh] zero_reference_position is ..., but INDX homes Z at ...` at the start | Set `zero_reference_position` to the values in the line, where INDX homes Z. |
| A scanner mesh differs from load cell taps near the edges | The twist map does not reach there: make it cover the `[bed_mesh]` area. Keep mesh points about 20 mm in from the sheet edges. |
| `KAMP's BED_MESH_CALIBRATE drops the mesh arguments` in the print start | Your mesh arguments do not reach the mesh. Use `MESH=custom` with `_BED_MESH_CALIBRATE` and the arguments, or leave them out. |
| `LOAD_CELL_Z_HOME: touched ... at other bed temperatures` | The first home at a new bed temperature, further from the others than `touch_tol`. With the tool seated and the nozzle clean: `LOAD_CELL_Z_HOME ACCEPT=1`. |
| The first layer is uneven although the mesh looks right | Make sure `zero_reference_position` is the Z probe point, the mesh ran with cold nozzles, and the scanner and its twist map were calibrated after its last move. Compare a few spots with the load cell (above). A reused scan is from an earlier print: **Scan again** after a plate change. |

## Bed Mesh, Scanner and XY Sensors

With the INDX eddy current scanner, see [docs/scanner.md](scanner.md): configuration, the twist map, calibration, scanner meshes (`INDX_SCANNER_MESH`), the print start, the safer Z home and troubleshooting. A Beacon or a Cartographer (the current Cartographer plugin) is picked up as the scanner too, for scanner meshes and the twist map, with the load cell still homing Z ([Beacon and Cartographer](#beacon-and-cartographer)). <!-- EL-SET-056 --> In short:

- **Z always comes from the load cell;** the scanner gives only the bed's shape. Set `zero_reference_position` to the G28 Z tap point so the mesh is zeroed where the load cell set Z0.
- **Scanner Z seek** (full install, `[scanner_z_seek]` and `home_z_cmd: "LOAD_CELL_Z_HOME"`): G28 finds the bed with the scanner first, then homes Z on the load cell with a floor 0.5 mm past where the scanner expects the touch. A missing tool or a wrong Z stops in the air, not in the bed. See [docs/scanner.md, Safer Z home](#safer-z-home-full-install).
- **The mesh cannot reach the front strip.** The coil sits 34.47 mm behind the nozzle, and in front of the docks the nozzle must stay at Y0 or behind ([clearances](machine-and-host.md#machine-geometry-and-clearances)), so the scanner reaches Y34.5 at best and `mesh_min` Y is 35. In front of that the mesh is extrapolated from the front row.
- **Keep the mesh off the sheet edges.** The coil is about 17.6 mm across; a point closer than about 15 mm to the edge of the steel sheet reads too far from the bed. Start `mesh_min` X about 20 mm in from the left sheet edge and keep `mesh_max` as far from the right one.
- **The scanner Z follows the bed temperature.** Each load cell home is kept with its bed temperature. The G28 reference clean and the home's touch check expect the touch of homes at the same bed temperature (within 5 °C), else a line fitted over the recorded temperatures, else all homes.
- **Scanner twist** (`INDX_CAL_SCANNER_TWIST`): Kalico's twist map of the scanner, measured against the load cell over the whole `[bed_mesh]` area and applied by Kalico to every scanner mesh. It needs an up-to-date Kalico and an `[axis_twist_compensation]` section. See [docs/scanner.md, Twist map](#twist-map).
- **Without a scanner,** `BED_MESH_CALIBRATE` probes with the load cell, one touch per point. Mesh while the nozzles are cold either way.

### Scanner Bed Mesh

`INDX_SCANNER_MESH` (full install, `[scanner_z_seek]`) runs Kalico's rapid scan with the scanner (`BED_MESH_CALIBRATE PROBE=scanner METHOD=rapid_scan`) over the `[bed_mesh]` area, without touching, with the printer homed and a tool on the head. Kalico applies the scanner's twist map (`[axis_twist_compensation]`, measured with `INDX_CAL_SCANNER_TWIST`) to every reading; without a map the scan runs with a warning. The mesh is zeroed at `zero_reference_position`, so Z0 stays the load cell's. The result is the active mesh and the bed mesh profile `scanner_<bed temperature>`; the console gives the points and the range.

- With KAMP installed it calls the command KAMP renamed (`_BED_MESH_CALIBRATE`), because KAMP's `BED_MESH_CALIBRATE` drops `PROBE=`, `METHOD=` and `PROFILE=`.
- `COUNT=` (points per axis) and `SPEED=` change a scan.
- **In the print start** choose `MESH=scanner` (or The eddy scanner in the Print start card). The scan runs after the bed is at temperature and Z is homed; without a twist map it scans too, with a warning.
- With **Reuse a scanner mesh** on (Settings, Machine, Purge lane and print start; on by default), a print at the same bed temperature (within 2 °C) as a saved scan loads it instead of scanning, until the twist map, the mesh area or the scanner calibration changes. **Scan again** in the Print start card, or `INDX_SCANNER_MESH`, makes a new one, for example after a plate change.

Details: [docs/scanner.md, Scanning a mesh](#scanning-a-mesh).

**Tool XY offsets with an inductive sensor:** [docs/tool-align.md](tool-align.md). A fixed, upward-facing inductive sensor measures each tool's XY offset against the reference tool (`INDX_ALIGN_CALIBRATE`, then `INDX_ALIGN_APPLY`), with every tool change through `CHANGE_TOOL` and `PARK_TOOL`.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
