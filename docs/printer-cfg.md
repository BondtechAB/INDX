# printer.cfg for Kalico and Klipper

Every `printer.cfg` section an INDX printer needs, and why: the INDX include lines, the INDX board, the extruder and the toolhead's parts, saved variables, the load cell probe, and what INDX's homing and checks expect of your config.

[examples/printer-indx.cfg](../examples/printer-indx.cfg) collects the sections INDX recommends, with notes; the blocks below that are in it are copied from it. RepRapFirmware is in [rrf.md](rrf.md).

## Contents

- [What Comes From Where](#what-comes-from-where)
- [The INDX Include Lines](#the-indx-include-lines)
- [The INDX Macro Files](#the-indx-macro-files)
- [The INDX Board](#the-indx-board)
- [The Extruder](#the-extruder)
- [Part Fan, LEDs, Endstop, Accelerometer and Encoder](#part-fan-leds-endstop-accelerometer-and-encoder)
- [Saved Variables and Respond](#saved-variables-and-respond)
- [Load Cell Probe](#load-cell-probe)
- [Eddy Current Scanner (Optional)](#eddy-current-scanner-optional)
- [Tools and Docks](#tools-and-docks)
- [Homing](#homing)
- [Your Print Start and M104, M109](#your-print-start-and-m104-m109)
- [Display Alerts](#display-alerts)

## What Comes From Where

INDX's host-side support gives the printer what it needs to talk to the Smart Head: the `indx` temperature sensor, induction heater control, the extruder and accessory pin names, and the heater calibration commands. How you get it depends on your firmware:

- **Kalico:** built in. There is nothing to install on the host: the `[indx]` object and the `indx` sensor type are part of Kalico, and so is the MCU firmware. Once the Bondtech INDX PCB is flashed from the Kalico tree ([flashing.md](flashing.md)), go on to the sections below. The full install needs Kalico.
- **Mainline Klipper:** the [`indx_klipper`](https://github.com/BondtechAB/indx_klipper) module adds the same host-side support to a stock Klipper install ([Mainline Klipper by Hand](flashing.md#mainline-klipper-by-hand)). With it, mainline Klipper runs INDX Macros.

The tool change, calibration and setup macros come from INDX Suite, installed with `install.sh` ([beta-install.md](beta-install.md)). What the full install adds over INDX Macros: [Full Install (Recommended) or INDX Macros](../README.md#full-install-recommended-or-indx-macros).

## The INDX Include Lines

These lines are added when the INDX software is installed ([step 4 of the install guide](beta-install.md#4-printercfg)), not before: they point at files in `~/printer_data/config/indx/` that `install.sh` links in, and until then Klipper cannot find them. The board's sections below go in first, for the checks before the INDX install ([First Startup](first-startup.md)).

Near the top of `printer.cfg`:

```ini
[include indx/indx.cfg]
[include indx/indx_includes.cfg]
```

Only if your printer has an LCD display (`[display]` in printer.cfg), add this one as well:

```ini
[include indx/indx_menu.cfg]
```

An earlier INDX's include lines (for example `indx-tc-macros.cfg`, `indx-cal.cfg` and `homing.cfg` one by one) go: the two lines above replace them ([Upgrading From INDX main](upgrading.md#upgrading-from-indx-main)).

Only on mainline Klipper (INDX Macros; Kalico needs nothing here), add this as well, unless your `printer.cfg` already has it:

```ini
[force_move]
enable_force_move: True
```

INDX's homing uses `SET_KINEMATIC_POSITION`, which Klipper only has with this setting. Without it INDX says so in the console at every start.

## The INDX Macro Files

`install.sh` links the INDX files into `~/printer_data/config/indx/`. Two are yours to include:

| File | Role |
|---|---|
| `indx.cfg` | Your settings for this printer: Z homing spot, homing, the clearance line, tools that are never heated, the purge lane. Copied from the template only when there is none, and never updated. **The only INDX file you edit.** Most settings are also in the INDX Suite interface (Settings). |
| `indx_includes.cfg` | Includes every other INDX file, in order. An INDX update adds new files here, so printer.cfg needs no change. Do not edit. |

`indx_includes.cfg` brings in:

| File | Role |
|---|---|
| `indx-tc-macros.cfg` | Tool changes: `CHANGE_TOOL`, `PARK_TOOL`, the latch, the start after a restart. |
| `indx-cal.cfg` | Calibration: Z offsets (`CAL_Z`), the load cell, filament loading. |
| `homing.cfg` | INDX's `[homing_override]` ([Homing](#homing)). |
| `indx_setup.cfg` | The setup guide (`INDX_SETUP`), its steps and dialogs. |
| `indx_prime.cfg` | The prime, the clean and the heat rules (`PRIME_CLEAN`, `INDX_SET_TEMP`). |
| `indx_screen.cfg` | The KlipperScreen and display helpers. |
| `indx_print*.cfg` | `INDX_PRINT_START` and `INDX_PRINT_END`. |
| `indx_client*.cfg` | INDX's hooks in Mainsail's and Fluidd's RESUME and CANCEL_PRINT. |
| `indx_ext*.cfg` | The INDX extension API. |
| `indx_heat_watch*.cfg` | The heater soft stop's settings (full install). |
| `indx_suite*.cfg` | The full install: its Klipper modules (`[indx_api]`, `[indx_clog]`, `[indx_preflight]`, `[tmc_sg_log]`, `[indx_heat_watch]`) and the macros that need them. |
| `indx_macros_only*.cfg` | INDX Macros: `M104` and `M109` with INDX's heat rules. |
| `ext/*.cfg` | The installed extensions. |

The files are included with wildcards, so a file that is not linked (the full install's on INDX Macros, or the other way round) is simply not there. The full install's modules need no section in printer.cfg; to change one of their options, add the section under the same name and Klipper merges the two ([What the Installer Does](../README.md#what-the-installer-does)).

## The INDX Board

The toolboard is its own MCU. The `serial` path under `[mcu indxmcu]` is unique to your board ([Finding Your Serial Path](#finding-your-serial-path)).

```ini
[mcu indxmcu]
# Replace the serial path below with the one from your board. See "Finding your serial path" below.
serial: /dev/serial/by-id/usb-Bondtech_INDX_<your-serial-here>

[indx]
mcu: indxmcu

# These are control parameters for the induction heater: leave them at these values
pid_kp: 1.0
pid_ti: 0.0
pid_td: 0.0
pid_b: 1.0
```

`[indx]` also holds the heater model. `SAVE_CONFIG` writes it there after the heater calibration ([first-startup.md](first-startup.md#5-first-heat-up-and-the-heater-model)); do not write those values by hand.

### Finding Your Serial Path

SSH into your printer ([Connect to Your Printer via SSH](flashing.md#connect-to-your-printer-via-ssh)) and run:

```bash
ls /dev/serial/by-id/
```

Copy the path that starts with `usb-Bondtech_INDX` and paste it into your config.

## The Extruder

The INDX toolhead's extruder: the heater and its sensor run on the INDX board, and the same motor drives the latch. The pins are the INDX board's own names.

```ini
[extruder]
sensor_type: indx
heater_pin: indx:heater
control: watermark
min_temp: 0
max_temp: 300
# The INDX board reports the nozzle temperature every 0.1 s: a shorter
# smoothing than Klipper's default 1 s follows the fast heat-up closely.
smooth_time: 0.3
nozzle_diameter: 0.4
filament_diameter: 1.75
step_pin: indxmcu:motor_step
dir_pin: indxmcu:motor_dir
enable_pin: !indxmcu:motor_enable
microsteps: 32
rotation_distance: 5.7
# min_extrude_temp: leave it at Klipper's default (170). The latch moves
# with the extruder motor also when the nozzle is cold (every pickup and
# park); those moves go past the cold check (INDX_EXTRUDER_MOVE, from the
# INDX board's module), and INDX's own filament moves wait for heat.
# Filament loads and the purges move more than Klipper's default 50 mm.
max_extrude_only_distance: 150
# Required. The print start's prime and the purge lane lay short, wide
# lines, and Klipper stops any move that extrudes more than this over its
# length. Without it Klipper uses 4 x nozzle_diameter squared, and the print
# start stops after the homing, the mesh and the heat up with Klipper's own
# error: Move exceeds maximum extrusion (1.203mm^2 vs 0.640mm^2), followed by
# See the 'max_extrude_cross_section' config option for details.
# INDX says so at startup and stops the print start before it heats.
max_extrude_cross_section: 50.0
# A starting point for the INDX nozzle; the slicer's filament profile
# sets its own value per filament.
pressure_advance: 0.04
pressure_advance_smooth_time: 0.040
# The setup's first hardware check (the latch wave) tells you when the
# extruder direction is the wrong way round: then invert dir_pin here
# (dir_pin: !indxmcu:motor_dir).

[tmc2240 extruder]
cs_pin: indxmcu:motor_cs
spi_software_sclk_pin: indxmcu:motor_sclk
spi_software_mosi_pin: indxmcu:motor_mosi
spi_software_miso_pin: indxmcu:motor_miso
rref: 24000
run_current: 0.6
# spreadCycle; INDX switches the driver's mode itself for the moves that
# need another
stealthchop_threshold: 0
```

- **`sensor_type: indx`** reads the nozzle temperature with the IR sensor on the induction board.
- **`control: watermark`.** Induction heating uses watermark (on/off) control, not PID, which suits its very fast response. Do not change it to pid.
- **`max_temp: 300`.** The INDX nozzle is rated for 300 °C. INDX refuses any tool or filament temperature above `max_temp` ([Nozzle Temperature](../README.md#nozzle-temperature)).
- **`nozzle_diameter`:** match your passive tool nozzle size (0.25, 0.4, 0.5, 0.6, 0.8 or 1.0: [Thin Passive Tools](hardware-specs.md#thin-passive-tools)). Per-tool nozzle sizes and temperatures are set in your slicer.
- **`rref: 24000`** is the reference resistor of the TMC2240 on the INDX PCB. Do not change it.
- **`smooth_time: 0.3`.** The INDX MCU reports the nozzle temperature every 0.1 seconds. Klipper's default one-second heater smoothing can lag well behind the measured temperature during the very fast induction heat-up, which delays the displayed temperature and the end of a temperature wait. `smooth_time: 0.3` reduces that lag while still smoothing across several reports.

**Do not change `rotation_distance`.** `rotation_distance: 5.7` is pre-calibrated for the DX extruder, and the INDX tool change macros use it for the filament and latch moves of every tool change. Changing it, even slightly, puts the filament in the wrong place and makes tool changes fail. It is not a value to tune: adjust the extrusion multiplier in the slicer instead.

**One `[extruder]` for every tool.** The block above is the Smart Head's single DX extruder. INDX passive tools are not separate Klipper extruders: there is only ever one `[extruder]`. The tools are counted and measured by the setup ([Tools and Docks](#tools-and-docks)).

## Part Fan, LEDs, Endstop, Accelerometer and Encoder

The other parts on the INDX board, with their pin names:

```ini
[fan]
pin: indxmcu:part_cooling
tachometer_pin: indxmcu:part_cooling_tacho

[neopixel indx]
pin: indxmcu:led
chain_count: 16  # Fixed for the Smart Head LED array: do not change

[gcode_button endstop]
pin: ^indxmcu:endstop
press_gcode: {action_respond_info("press")}
release_gcode: {action_respond_info("release")}
```

<!-- EL-DOC-230 -->
The `[gcode_button endstop]` block only prints "press" and "release" in the console when the switch on the INDX board's endstop connector changes, which is a way to check the wiring. It is not needed for INDX to work. A pin can be used once: if the same board pin (`indxmcu:endstop`) is the `endstop_pin` of your `[stepper_x]`, or of any other endstop, remove the `[gcode_button endstop]` block, because Klipper refuses a pin that is configured twice (`pin ... used multiple times in config`). Check that switch with `QUERY_ENDSTOPS` instead.

```ini
[lis2dw]
# Built-in accelerometer on the INDX PCB: used for input shaper calibration
i2c_mcu: indxmcu
i2c_bus: sercom3

[angle indx]
# Optional addon: only with an AS5047D encoder fitted (see below)
sensor_type: as5047d
stepper: extruder
cs_pin: indxmcu:encoder_cs
spi_bus: sercom5
```

- **The part fan.** INDX runs the part fan during every nozzle cool-down, and the fan calibration steps through low speeds, so leave `off_below` out. A `[fan_generic]` (often a CPAP blower with an `M106` macro in front) works too: the setup's hardware check asks which fan is the part fan ([Part Cooling in the Setup](setup-streamline.md#part-cooling-in-the-setup)). A blower's settings: [Calibrating a CPAP or Other High-Flow Part Cooling](first-startup.md#calibrating-a-cpap-or-other-high-flow-part-cooling).
- **`[neopixel indx]`** is the head's front LEDs. A recognized nozzle tap pattern flashes them ([Hot Cleaning and Nozzle Taps](../README.md#hot-cleaning-and-nozzle-taps)); another `[neopixel]` or `[led]` name goes in `variable_led` of `_INDX_TAP_ACK`.
- **`[lis2dw]`** is the built-in accelerometer, used for input shaper calibration ([Input Shaper Calibration](first-startup.md#6-input-shaper-calibration)).
- **`[angle indx]`** is the AS5047D magnetic encoder that reads the extruder's rotation. It is an optional addon, not part of a standard setup, and the INDX Suite does not use it: leave the section out unless you fitted one. It has its own bus on the INDX board, `sercom5`; `sercom1` is the load cell's, and with it the encoder reads 0 at every sample. It reads only with a magnet on the back of the extruder motor's shaft. Run `ANGLE_CALIBRATE CHIP=indx` once (the extruder motor turns about 1.5 turns each way: not with the head at a dock, where the motor drives the latch), then `SAVE_CONFIG`.

## Saved Variables and Respond

The INDX macros depend on two stock Klipper modules. If either is missing from `printer.cfg`, the macros fail when they run rather than at startup, which makes the cause hard to spot.

```ini
# INDX keeps its calibration results and state in variables.cfg.
[save_variables]
filename: ~/printer_data/config/variables.cfg
```

```ini
[respond]
```

- **`[save_variables]`** keeps what INDX must remember across a restart: the tool on the head, the latch state, the measured docks, every tool's offsets, the tool change count, the speed mode and the rest. Without it the printer forgets which tool is on the head across a restart. Do not edit the file by hand: Klipper rewrites it at every tool change. Every variable: [saved-variables.md](saved-variables.md).
- **`[respond]`** gives the `RESPOND` command that every INDX macro uses for console lines and dialogs.

## Load Cell Probe

The Smart Head's load cell is the printer's Z probe, so `[load_cell_probe]` is required. The ADS131M02 that reads the load cell sits on the INDX toolboard, so its pins are addressed through the `indxmcu` MCU:

```ini
[load_cell_probe]
sensor_type: ads131m02
cs_pin: indxmcu:loadcell_cs
spi_bus: sercom1
data_ready_pin: indxmcu:loadcell_drdy
channels: 0
sample_rate: 500
z_offset: -0.15
force_safety_limit: 3200
trigger_force: 150
speed: 2
retry_speed: 1.0
lift_speed: 15
pullback_distance: 0.35
pullback_speed: 0.3
samples: 3
samples_result: median
sample_retract_dist: 0.35
samples_tolerance: 0.05
samples_tolerance_retries: 3
```

The pins are named aliases rather than raw MCU pins, so this config stays valid across INDX PCB revisions.

- **`trigger_force`** is the contact force in grams that counts as a touch.
- **`z_offset` is per machine, not a constant.** The nozzle is the probe, so there is no probe-to-nozzle distance to correct for, but the tool and the Smart Head still deflect slightly under the trigger force before contact is registered. The value above came from a working machine and is a starting point. In INDX Suite, `z_offset` is the trigger height: the first-layer gap is the trigger offset minus `z_offset` ([How INDX Defines Z](../README.md#how-indx-defines-z)). Tune the first layer with `INDX_FIRST_LAYER`, not by editing `z_offset`; `INDX_FIRST_LAYER BAKE=1` moves the trim into `z_offset` ([First Layer: One Knob](../README.md#first-layer-one-knob)).
- **`pullback_distance` and `pullback_speed`** set what happens right after contact: the toolhead retracts a short distance at a slow speed while the load cell keeps sampling, and the tap analysis uses that force curve to find the moment the nozzle touched. Slower and shorter gives a cleaner curve; too slow and every probe takes noticeably longer.
- **`samples: 3` with `samples_result: median`** takes three probes and keeps the middle one, which throws out a single bad reading rather than averaging it in. That matters most for `G28 Z`, where one probe decides your Z origin. `CAL_Z` runs its own sampling across many probes on top of this, so the two are not redundant: the probe-level median cleans up each reading that the higher-level sampling then works from.
- **`speed: 2` and `retry_speed: 1.0`** are slow on purpose. A faster approach overshoots the trigger point before the load cell reacts, which both marks the bed and reads high.
- **`counts_per_gram` and `reference_tare_counts`** are left out of the block on purpose. They come from the load cell calibration (`INDX_CAL_LOADCELL`, step 2 of the setup: [The Steps, in Order](../README.md#the-steps-in-order)), and `SAVE_CONFIG` writes them to the block at the bottom of your `printer.cfg`. Do not set them by hand.

**Kalico and mainline Klipper differ here.** Mainline Klipper also has a `[load_cell_probe]`, but it is a different implementation and does **not** accept `pullback_distance`, `pullback_speed`, `disable_pullback_move` or `drift_safety_limit`. On mainline Klipper, drop the two pullback lines; everything else above is common to both. Mainline also clamps `force_safety_limit` to a minimum of 100 where Kalico allows lower values, so a config written for one is not guaranteed to load on the other.

### Running a Beacon or Cartographer as Well

The load cell registers itself as the printer's probe, so a scanning probe on the same machine has to be told not to: `register_as_probe: false` in its section, and for a Beacon also `prefixed_probe_commands: true`. The blocks and what INDX does with each: [Beacon and Cartographer](scanner.md#beacon-and-cartographer). The current Cartographer plugin takes only the first line: it rejects `prefixed_probe_commands`.

## Eddy Current Scanner (Optional)

The INDX toolboard has the LDC1612 sensor chip on board. With the INDX Eddy Current Scanner coil connected (a separate product), it scans bed meshes; Z homing stays on the load cell, and the scanner supplies only the shape of the bed, never its height. It needs an up-to-date Kalico; mainline Klipper does not support it yet.

The `printer.cfg` sections (`[probe_eddy_current scanner]`, `[temperature_sensor scanner_coil]`, `[bed_mesh]`, `[axis_twist_compensation]`, `[scanner_z_seek]`), the calibration, meshing with `INDX_SCANNER_MESH`, the print start and the troubleshooting are in [scanner.md](scanner.md).

Two more of Kalico's own options and messages, for meshing by hand with `BED_MESH_CALIBRATE PROBE=scanner METHOD=rapid_scan`:

- `ADAPTIVE=1` scans only the area of the print, and `SCAN_SPEED=` sets the scan speed (default the `[bed_mesh]` `speed`).
- "Sample rate is not high enough for the requested speed": lower `SCAN_SPEED=` to the speed the message names, or below.
- "METHOD=rapid_scan not supported ... using automatic": update Kalico, or check that `PROBE=` names the scanner.

## Tools and Docks

**How many tools.** Nothing to set in printer.cfg or `indx.cfg`: the setup guide counts the docks. It adds each dock as you slide the head onto its tool (`INDX_DOCK_ADD`; in the setup the head goes to the next dock by itself), and where there is no dock you say that was the last one ("No dock there", `INDX_DOCK_DONE`), from the reference tool alone up to 64 docks. The count is saved in `variables.cfg` (`tool_count`). The `variable_tool_count` in `indx.cfg` is only where a new printer starts.

**Dock positions are measured.** You do not type them in: `INDX_CAL_DOCK TOOL=n` measures a dock with the empty head slid onto the tool, checks the result and saves it in `variables.cfg` ([Docks](../README.md#docks)). Until a dock is measured INDX estimates it from the measured docks and `dock_spacing` in `indx.cfg`, and never drives into it. The one exception is a printer whose dock positions are already known: there you can type them as `t<n>_x` / `t<n>_dock_y` pairs in `indx.cfg`, and `docks_calibrated: True` accepts them as they are, unmeasured.

**Measuring a dock without a prior G28.** The measurement homes X and Y from the dock with the head on the tool: `COREXY_MOTOR_HOME` with sensorless CoreXY homing (`[xy_dual_stall]`, full install), else `INDX_DOCK_MEASURE`, a command of Kalico's INDX support that energises the XY motors, homes Y then X from the dock and derives the dock position from the raw stepper counts. The commands that use it:

| Command | What it does |
|---|---|
| `INDX_CAL_DOCK TOOL=n` | Measures X and Y of a dock, with dialogs; Save keeps it. The setup runs it. |
| `CALIBRATE_DOCK_X TOOL=n` | Measures only X of a dock (after `M84` and sliding the head to the dock by hand); Save keeps it. |
| `INDX_CAL_DOCK_X_HERE TOOL=n` | Saves the current X (head jogged to the dock center, printer homed) as that dock's X. The old name `READ_DOCK_POSITION` still works. |

**Tools that do not print.** A dock position does not have to hold a nozzle. For a pen, a cutter, a camera or anything else with nothing to heat, list its tool number in `variable_no_heat_tools` in `indx.cfg`, for example `variable_no_heat_tools: [3]`. It is changed like any tool; only the induction coil never turns on for it. Set it here rather than in the slicer: the change filament G-code is a single template shared by every tool, so it passes a temperature for the pen along with everything else, and this makes the printer ignore it. The tool still needs a dock and counts like any other.

**Offsets.** Per-tool XY and Z offsets come from the setup (`CAL_Z` and the XY step: [The Steps, in Order](../README.md#the-steps-in-order)).

## Homing

INDX brings its own `[homing_override]` (in `indx/homing.cfg`, included by `indx_includes.cfg`). With a dock on the printer a plain homing sequence can crash: the Smart Head must move away from the docks before X is homed, and Z homing needs a seated tool, because the load cell is the nozzle probe.

If your `printer.cfg` has a `[homing_override]` of its own, remove it: Klipper uses only one, and yours replaces INDX's. INDX's checks at the Z home then do not run, and a tool change or park on a printer that is not homed stops instead of homing. A `[safe_z_home]` has to go too (Klipper does not start with both). At every start INDX says in the console when the homing in use is not its own. An override of your own that calls `_INDX_HOME_AXES` (merged with INDX's) counts as INDX's.

<!-- EL-HOM-039 -->
A print start with a homing that is not INDX's asks first, before anything heats: its G28 would run that homing with none of INDX's checks. The full install holds the print paused with the question; INDX Macros cannot hold a print, so the print start stops. Use INDX's homing to make the question go away. The dialog's **Proceed anyway** runs the print with your homing (on INDX Macros: the next start), and **Remember my choice** keeps that for every print until you turn it off in Settings, Machine, Homing and Z (`INDX_SETTING MACRO=_INDX_HOME_OWNER VAR=allow_print VALUE=0`). See [The Print Start Asks About the Homing](troubleshooting.md#the-print-start-asks-about-the-homing).

A tool change or park on a printer that is not homed homes only X and Y, never Z: [A Tool Change Before Homing](../README.md#a-tool-change-before-homing).

**The sequence of a full `G28`** (`macros/homing.cfg`):

1. Raise to `probe_z_clearance` (`indx.cfg`). With Z unknown, a blind hop of that height.
2. Home Y. By default X always needs Y first (the other order: Homing Order below).
3. Home X, from `clearance_y` when the head is on the dock side of it. Homing X crosses every dock position. `dock_dir` in `indx.cfg` says which side the docks are on.
4. Make the reference tool the tool on the head (T0 unless set otherwise with `INDX_SET_REFERENCE`). Tool Z offsets are differences from it, which is why Z always homes on it. With it locked on there is no dock trip; another tool is parked first; an empty head fetches it. A reference tool short of the release (frozen filament) is unfrozen first, never probed as it is, and a loaded reference tool is cleaned on the bed first when an INDX routine asked for it (the print start, `INDX_REF_CLEAN`; a G28 you type only homes) ([Frozen Filament and Probing](../README.md#frozen-filament-and-probing), [G28 with a Loaded Reference Tool](tool-change-checks.md#g28-with-a-loaded-reference-tool)).
5. Probe at `probe_x` / `probe_y` (or the bed center), with `home_z_cmd` (`G28 Z`, or the capped `LOAD_CELL_Z_HOME` with the eddy scanner: [Safer Z Home](scanner.md#safer-z-home-full-install)).

INDX never drives into a dock that is not measured. Before the reference dock is measured, put the reference tool on the head by hand and run `INDX_SEAT_TOOL_BY_HAND TOOL=0`, then `G28`. The setup's first slide measures that dock anyway ([One Slide for the Reference Tool](setup-streamline.md#one-slide-for-the-reference-tool)).

`G28` only homes: it levels the gantry only when an INDX routine asks for it.

**The seat check before the Z home.** `home_check_seat` in `indx.cfg` (on by default) asks the load cell whether the recorded tool really is on the head before `G28 Z` probes, with `home_min_force_g` (590 g) as the least a seated tool must pull it. What it does when they disagree, and how to turn it off: [Homing Seat Check](../README.md#homing-seat-check-home_check_seat).

**Sensorless XY homing.** No override of your own is needed: the StallGuard threshold, home current and acceleration per axis are INDX settings (`INDX_SETTING MACRO=_INDX_HOME_AXIS`), and driver changes go in your own `_INDX_XY_HOME_BEGIN` and `_INDX_XY_HOME_END` macros in `printer.cfg`, after the INDX includes (the comments at those two macros in `indx/homing.cfg` have an example). A third hook, `_INDX_XY_HOME_BETWEEN`, runs in a G28 that homes both X and Y, after the first of them and before the second; it gets `FIRST=` and `NEXT=` (the axis just homed and the one about to home). With Y first, the move out to `clearance_y` comes after it, so the hook cannot skip that move.

<!-- EL-HOM-041 EL-HOM-042 -->
**Homing order.** Y first is the default and the safe order: wherever the head is, Y homes, the head moves out to the clearance line, and only then does X home, so homing X never sweeps the head along the dock row. Some machines cannot home Y safely until X is at a known place (a cable or a part in the way). For those only, `INDX_SETTING MACRO=_INDX_HOME_AXIS VAR=order VALUE=xy` (Settings, Homing and Z) homes X first, then the hook above, then Y. X first is not the recommended setup. With X first:

- When Y is known (homed since the motors were last on, and no pickup position stop since), X homes at once; when the head is on the dock side of the clearance line, it moves out to the line first, straight in Y.
- When Y is not known (the first home after a start, the motors were off, or a pickup position stop said X or Y may have lost steps), G28 refuses before anything moves and asks whether the head is clear of the docks. Move the head toward the bed, clear of the docks (by hand with the motors off), then press the dialog's button or run `INDX_HOME_X_FIRST CONFIRM=1`: it homes once, with the same axes. The confirmation counts for that one G28 only, and is gone after a restart.
- Before the first home INDX cannot know where the head is. Your confirmation is then the only protection: confirming with the head in the dock row sweeps it across the docked tools.
- In a print nobody can confirm: a G28 that would have to ask stops the print with an error instead. Home the printer yourself before the print.
- `G28 X` homes X alone under the same rule, `G28 Y` with X unknown homes X first, and `G28 Z` is the same in both orders.

<!-- EL-HOM-043 -->
**The move off the stops.** Before a G28 with X and Y already known and the head out of the docks, INDX first moves the head at least 30 mm from the X and Y max stops, because a sensorless home that starts at its stop can stall short of it and home in the wrong place. `INDX_SETTING MACRO=_INDX_HOME_AXIS VAR=premove VALUE=0` turns that move off; on a printer with sensorless X or Y homing, leave it on. With X first, this move never takes Y toward the docks.

**Pickup and park checks.** Every pickup and park is checked with the load cell (race mode turns these checks off: [Race Mode](machine-and-host.md#race-mode)), separately from the homing seat check: [The Pickup and the Seat Check](tool-change-checks.md#the-pickup-and-the-seat-check) and [Park Check](tool-change-checks.md#park-check), with what to do when one stops in [troubleshooting.md](troubleshooting.md).

## Your Print Start and M104, M109

INDX ships its own print start and end, `INDX_PRINT_START` and `INDX_PRINT_END`: call them from the slicer, or from your own `PRINT_START` and `PRINT_END` ([Print Start](../README.md#print-start)).

If you keep a `PRINT_START` from a single-toolhead printer, it almost certainly heats the nozzle before printing starts, something like `M104 S{first_layer_temperature}` or `M109 S{first_layer_temperature}`. With INDX there is nothing to heat until a tool is on the head. Move every `M104`, `M109` and temperature wait in it to after the first tool pickup (`T<n>` or `CHANGE_TOOL`). If you write a fresh macro, pick up a tool first, then heat.

INDX's own `M104` and `M109` keep to its heat rules (`INDX_SET_TEMP`): with no tool on the head nothing heats, a tool in `no_heat_tools` is never heated, and `M104 T<n>` or `M109 T<n>` for a tool that is not on the head is ignored instead of stopping the print (slicers send these for parked tools). With the full install they come from its Klipper module, with INDX Macros from `indx_macros_only.cfg`. If your config defines its own `M104` or `M109`, INDX does not add its own and says so at the start: make yours call `INDX_SET_TEMP TARGET=<S> WAIT=<0 or 1> SRC=<M104 or M109>` ([indx-macros-safe-side.md](indx-macros-safe-side.md)).

## Display Alerts

Warnings that are dangerous to ignore (`! ...`) and moments when you need to act (`> ...`) are also shown with `M117` on the printer display. The display line is short; the console keeps the full message. An INDX alert is cleared after a good pickup, a `G28` or a `RESUME`, and only when INDX put it there, so your own `M117` text is never cleared.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
