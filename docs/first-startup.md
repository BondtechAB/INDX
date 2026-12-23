# First Startup

The checks to run when an INDX printer first powers up on Kalico or Klipper: which come before the INDX software is installed, which the setup guide (`INDX_SETUP`) runs for you, and the input shaper calibration after the setup's first home.

Before calibrating a dock or running any tool change, make sure the Smart Head talks to the printer and its parts work. The checks come in this order, because some of them use INDX commands that exist only once the INDX software is installed:

1. **Before the INDX software.** `printer.cfg` has the board's sections from [printer-cfg.md](printer-cfg.md) (the INDX board, the extruder, the part fan, the accelerometer, saved variables, respond and the load cell probe), but not yet the INDX include lines: they point at files that `install.sh` links in, so they go in when INDX is installed. Check the toolboard connection, the part fan and the accelerometer with Klipper's own commands.
2. **Install the INDX software:** [beta-install.md](beta-install.md) (or [Installing](../README.md#installing)). Step 4 there adds the include lines to `printer.cfg`.
3. **The setup guide** (`INDX_SETUP`, [Setup and Calibration](../README.md#setup-and-calibration)) checks the extruder direction, calibrates the load cell, homes the printer for the first time and measures the heater model, with the other steps.
4. **After the setup's first home** (step 3 of the setup), calibrate the input shaper if you want to: homing needs the calibrated load cell and INDX's own homing.

On RepRapFirmware, see [rrf.md](rrf.md).

| Check | When | How |
|---|---|---|
| [1. The toolboard connects](#1-check-the-toolboard-connection) | before the INDX software | by hand, first |
| [2. Part cooling fan](#2-part-cooling-fan) | before the INDX software | by hand: spin it once. The setup's step 1 then reads the fan config. |
| [3. Accelerometer](#3-accelerometer) | before the INDX software | by hand |
| [4. Extruder motor direction](#4-extruder-motor-direction) | in the setup | the latch wave, step 1 (`INDX_CAL_HARDWARE`) |
| [5. First heat-up and the heater model](#5-first-heat-up-and-the-heater-model) | in the setup | step 5 (`INDX_CAL_HEATER`), the fan term optional (`INDX_CAL_FAN`) |
| [6. Input shaper calibration](#6-input-shaper-calibration) | after the setup's first home | by hand, optional |

## Before the INDX Software

### 1. Check the Toolboard Connection

Power on the printer and open Mainsail or Fluidd. Check the MCU status there: `indxmcu` should show as connected.

If Klipper reports a timeout or cannot connect to `indxmcu`, the most common causes are:

- **Firmware not flashed:** the most likely cause on a first startup. If you have not flashed the Bondtech INDX PCB yet, or the flash did not complete, go back to [flashing.md](flashing.md) first.
- **Firmware from another Klipper version:** after a Kalico or Klipper update the toolboard needs firmware built from the same version ([The Firmware Must Match Klipper](flashing.md#the-firmware-must-match-klipper)).
- **Wrong `serial` path:** run `ls /dev/serial/by-id/` over SSH again and check that the path matches the one in `[mcu indxmcu]` ([Finding Your Serial Path](printer-cfg.md#finding-your-serial-path)).
- **Communication mode switch** not set right: the switch on the INDX MCU PCB and the one on the Link Board must both be on USB for Kalico and Klipper ([Switch Configuration](hardware-install.md#switch-configuration)).
- **Link Board fuse** not fitted: the fuse is packed separately in the box ([Wiring](hardware-install.md#3-wiring)).
- **INDX Link Cable** not fully seated at either end.

Once `indxmcu` shows as connected, go on. If Mainsail or Fluidd shows a temperature for the INDX MCU, it reads about 100 °C: a known conversion error in Kalico, not overheating and not a fault ([Firmware Notes](machine-and-host.md#firmware-notes)).

### 2. Part Cooling Fan

If a part cooling fan is connected to the Bondtech INDX PCB, switch it on from the console and check that it spins:

```gcode
M106 S255   ; fan full speed
M107        ; fan off
```

Skip this if no fan is connected yet.

The setup's first step asks which part cooling the head has and reads the fan config: an `off_below` on the part fan, no part fan at all, or several fans of which one is the part fan, each shown with the fix ([Part Cooling in the Setup](setup-streamline.md#part-cooling-in-the-setup)). It does not spin the fan.

### 3. Accelerometer

The Bondtech INDX PCB has a built-in accelerometer, so no external ADXL345 or similar sensor is needed. Check that it responds:

```gcode
ACCELEROMETER_QUERY
```

The console should show X, Y and Z acceleration values. If you get an error, check the `[lis2dw]` section for the right `i2c_mcu` and `i2c_bus` values ([Part Fan, LEDs, Endstop, Accelerometer and Encoder](printer-cfg.md#part-fan-leds-endstop-accelerometer-and-encoder)).

## In the Setup Guide

### 4. Extruder Motor Direction

The INDX extruder motor also drives the latch. The setup's first step checks its direction with the latch wave, with no filament and no heat: INDX drives the latch back to its open stop, then two short steps forward and one longer step back, over and over until you answer, so the latch never moves toward the lock side. You confirm the pattern is cw, cw, ccw. Run it from the setup, or on its own with `INDX_CAL_HARDWARE`.

If it turns the other way, add `!` to `dir_pin` in `[extruder]` (`dir_pin: !indxmcu:motor_dir`); the dialog's button restarts Klipper and the wave runs again. Details: [Hardware Checks](setup-streamline.md#hardware-checks).

Do not check the direction with an extrude command (`G1 E...`) by hand: it moves the latch too, and INDX then no longer knows where the latch is. If that happened, see [When the Latch Is Not Where INDX Says It Is](by-hand.md#when-the-latch-is-not-where-indx-says-it-is).

### 5. First Heat-Up and the Heater Model

The induction heater is controlled by an on/off (watermark) loop, which suits induction's very fast thermal response. Kalico's INDX support also runs, on the host, a **heater model** of the nozzle and tool. A passive tool has no thermistor, so the model is a safety check: when it runs more than `max_model_error` (50 °C in Kalico) above the measured nozzle temperature, Klipper shuts down ([Heater Soft Stop](../README.md#heater-soft-stop)). INDX also uses it to see the filament arrive in the melt zone during a load ([One Tool at a Time](../README.md#one-tool-at-a-time)) and tip forming uses its nozzle temperature and cooling curve ([tip-forming.md](tip-forming.md)). The model has to be calibrated before first use, and Kalico heats nothing until it is. The results go into `[indx]` in `printer.cfg` with `SAVE_CONFIG`.

**The setup guide does this** (step 5, INDX calibrates by itself), in place of the commands you ran by hand before:

| Before | In the setup | What it does |
|---|---|---|
| `T0`, then `INDX_CALIBRATE` | `INDX_CAL_HEATER` | Right after the trigger offset, on the reference tool already on the head (empty), over a spare purge lane slot, runs `INDX_CALIBRATE`: it heats the nozzle through a controlled ramp in the air with the part fan off and fits the thermal model parameters (`max_power`, `model_thermal_capacity`, `model_to_ambient_r` in `[indx]`). |
| `INDX_FAN_CALIBRATE` | assumed values, or `INDX_CAL_FAN` | Until measured, the part fan term takes values assumed for the part cooling you chose in step 1. `INDX_CAL_FAN` measures it on this printer (optional; it runs in the bed soak step, or with `INDX_CAL_HEATER FAN=1` straight after the heater ramp). |
| `INDX_LOAD_FILAMENT` | the filament step (`INDX_LOAD`, `LOAD_FILAMENT`) | Loads the filament and gives the model the filament's heat capacity ([Filament Heat Capacity](#filament-heat-capacity)). |
| `SAVE_CONFIG` | the setup's final `SAVE_CONFIG` | Writes the measured model into `[indx]` and restarts. |

- The nozzle gets hot during the calibration: keep flammable material away from the Smart Head. `INDX_CAL_HEATER` asks first, needs the printer homed and the part cooling chosen, and never runs on a tool with filament in it.
- The measured model is used at once, so the loads follow without a restart. A restart before the final `SAVE_CONFIG` loses it, and the step goes back to to do.
- The model and the fan term belong to the nozzle kind and the part cooling: do not hand-edit them afterwards. Run the calibration again when the part cooling changes, or on one tool of a kind when that kind's nozzles change. Choosing another part cooling later marks the heater model for redo by itself.

#### One Heater Model per Nozzle Kind

A CHT nozzle and a Standard nozzle take heat differently, so INDX keeps one heater model per nozzle kind. The kind of each tool is the one recorded with `INDX_SET_NOZZLE` (or Tool properties in the tool's tile on the Tools tab of the INDX Suite interface).

- `INDX_CAL_HEATER` stores what it measures as the model of the kind of the tool it ran on. At each pickup INDX applies the model of the tool's kind, only when it differs from the one in use: one command, no motion, no wait.
- On a printer with both kinds, the setup measures one kind (on the first tool to load). Run `INDX_CAL_HEATER TOOL=<n>` once more on one empty tool of the other kind. Until then that kind runs on the model in `printer.cfg`, as every tool did before, and `INDX_STATUS` says which kind runs on which model. A kind that already has its own model keeps it when you calibrate the other kind.
- Run it again for a kind when its nozzles change. Changing a tool's kind takes effect at its next pickup, and at once for the tool on the head.
- `SAVE_CONFIG` writes the last calibration into `[indx]`; the model per kind is kept in `variables.cfg` (`heater_models`). An install from before this has none stored: every tool keeps using `[indx]` until you run `INDX_CAL_HEATER` again.
- The part fan term stays one for the printer.
- **A tool's own model.** `INDX_CAL_HEATER` also stores what it measured as the model of that tool (`t<n>_heater_model`), and a pickup applies a tool's own model before its kind's. The model follows the tool like its lock force: into the tool library, back, and into another dock. A tool without its own runs on its kind's model, exactly as before. A new nozzle on the tool (`INDX_SET_NOZZLE` with another kind or size, or `INDX_NOZZLE_CHANGED`) drops its own model, says so, and the tool runs on its kind's model until you calibrate it again. Applying it at a pickup is the same one command as before: no move, no wait, nothing saved. <!-- EL-HEAT-011 -->
- The nozzle kinds are one table (`_INDX_HEAT_MODEL`, `kinds` and `kind_table`): each kind's name, whether it is a CHT nozzle (the clog watch's force limit), its smallest nozzle size, its heater model defaults and whether it extrudes (a kind that does not runs its heater model with no filament term; both kinds INDX has extrude). Standard and CHT have no defaults of their own, so a kind without a measured model runs on `[indx]`, as before. <!-- EL-HEAT-010 -->
- INDX remembers what `[indx]` holds once an `INDX_CAL_HEATER` is saved. When `[indx]` later holds another model (a restart without `SAVE_CONFIG` after a calibration, `INDX_CALIBRATE` run by hand, or an edit of `[indx]`), INDX puts the models per kind on hold, says so once and every tool runs on the model in `printer.cfg`; `INDX_CAL_HEATER TOOL=<n>` on one tool of each kind stores the models again.
- If your Kalico does not take the model terms at a tool change, INDX says so once, puts the model from `printer.cfg` back and every tool runs on that one model. Update Kalico to use a model per kind.
- Why the setup runs it there, and the fan term values per part cooling: [Heat and Filament in the Setup](setup-streamline.md#heat-and-filament-in-the-setup) and [Part Fan Term](setup-streamline.md#part-fan-term).

#### Calibrating a CPAP or Other High-Flow Part Cooling

CPAP blowers need more care than the dual 40×10 fans. Getting this wrong is the most common cause of a printer that runs fine until part cooling starts and then shuts down a minute later. That shutdown is the safety model working: the fan removes more heat than the model predicts, the divergence exceeds `max_model_error`, and the printer stops. With the full install the print pauses first ([Heater Soft Stop](../README.md#heater-soft-stop)).

In the setup's first step, choose Bondtech INDX CPAP Part Cooling, or another CPAP or remote blower. Until the fan term is measured the setup uses values measured on an INDX CPAP head for both ([Part Fan Term](setup-streamline.md#part-fan-term)). For any other blower, measure it.

**Your fan must respond across the whole commanded range.** The fan calibration fits a power law with a negative exponent:

```
part_cooling_fan_a × fan_speed ^ (−part_cooling_fan_k)
```

so the fit is most sensitive at *low* fan speeds. If your fan config uses `off_below`, every commanded speed under that threshold sets the fan to zero, so the calibration records "5% commanded, no cooling measured" exactly where it matters most, and the fitted curve is wrong across the whole range. The setup's hardware check shows an `off_below` on the part fan.

Use `min_power` rather than `off_below` for a blower. `min_power` rescales the commanded range onto the range the blower can actually turn in, so the commanded speed keeps tracking real airflow all the way down:

```ini
[fan]
pin: ...
min_power: 0.14       # not off_below: set to your blower's real minimum
kick_start_time: 0.1
cycle_time: 0.0003
```

**Watch the fan while the fan term is measured (step 2 below).** It steps through its speed range, and it should visibly change speed at every step. If it does not, the fan config still cuts off the low end, and the fit will be wrong again however many times you run it.

**Then calibrate in this order,** with the hose attached and the duct in its final configuration:

1. The heater model with the part fan **off**: `INDX_CAL_HEATER` (the setup runs it).
2. The fan term: `INDX_CAL_FAN`. It runs `INDX_FAN_CALIBRATE BREAKS=50 MIN_SPEED=0.01 HOLD_TIME=20` with the nozzle at Z0.2 over the tool's purge lane slot (the Z homing spot without a purge lane), over the build plate, so ooze from a used tool lands in the lane. It takes about 15 minutes and needs the bed clear.
3. `SAVE_CONFIG`.

INDX keeps the fit only when it gives at least 1.5 W of cooling at full fan; a fit under that was measured with the fan not reaching the nozzle and is not kept ([Part Fan Term](setup-streamline.md#part-fan-term)).

Both details of step 2 matter: calibrating without the hose, or with the nozzle up in free air, measures airflow that does not match what the nozzle sees while printing, and the model is only as good as the conditions it was fitted in.

**Do not raise `max_model_error` to stop the shutdowns.** A passive tool has no thermistor, so model divergence is the main thing standing between a misbehaving coil and overheating. Raising the limit hides the symptom and removes the protection. If the model keeps diverging, the fan calibration is wrong: fix that instead. In race mode a tool that is not fully seated can be another cause; after such a shutdown in race mode the next start switches to normal mode (full install, see [Tool Change Speed Modes](machine-and-host.md#tool-change-speed-modes)).

#### Filament Heat Capacity

Different filaments carry heat away from the nozzle at different rates, so the safety model also needs to know which filament is in the tool on the head. It is set when filament goes into a tool, not in the one-time calibration above:

- **By type:** `LOAD_FILAMENT TOOL=<n> TYPE=<material>` (and `INDX_LOAD`, and the setup's filament step) applies the density and heat capacity of a preset for that material.
- **Measured:** `LOAD_FILAMENT TOOL=<n> MEASURE=1` measures the heat capacity while it loads (`INDX_LOAD_FILAMENT`). It is applied at once and recorded for that tool, like a preset; no `SAVE_CONFIG` is needed. Until the measurement the heater model runs on a provisional filament term, never none: the tool's last measurement of the `TYPE=` material, else the tool's saved value when it already holds that material and the value is no preset, else the `TYPE=` preset, else the preset of the material the tool reports (or held before), else the preset with the least heat taken. Without `TYPE=` no earlier measurement is used, and no other tool's. A measurement during which the nozzle's heater was turned off (by the heat soft stop's heater off during a load with no print) or its target changed is void and not saved; a soft stop that only reports leaves it valid. If an error ends the load early, the part fan comes back as it was (full install). <!-- EL-HEAT-015 EL-HEAT-016 -->
- **Plausible range:** a measured density x heat capacity is saved only within 0.5 to 2.0 times the `TYPE=` preset's, and within 0.7 to 4.5 J/cm³/K (without `TYPE=` or a preset, that range alone). A value outside it soaked up a heater model that does not fit: it is not saved, the tool keeps its earlier values (or the preset), and the message asks for `INDX_CAL_HEATER` and `INDX_CAL_FAN` first. The limits are `variable_ratio_lo`, `ratio_hi`, `abs_lo` and `abs_hi` of `_INDX_FIL_MEASURED`. <!-- EL-HEAT-017 -->
- **The part fan during a load:** every `LOAD_FILAMENT` turns the part fan off from the heat-up to the end of the feed and puts it back after. The tip forming that follows cools the nozzle with the part fan at full, and a purge station runs it at its own speed on the way out, so the load sets the speed from before the load once more at its very end: after the load the part fan runs as it did before, also inside a print. A part fan driven only by an `M106` macro, with no `[fan]` or `[fan_generic]` to read its speed from, stays off after the load. <!-- EL-HEAT-014 -->
- **Set directly,** for a tool at any time:

```gcode
SET_TOOL_FILAMENT TOOL=1 DENSITY=1.21 HEAT_CAPACITY=1.80
```

`INDX_SET_MODEL_PARAMS FILAMENT_DENSITY=… FILAMENT_HEAT_CAPACITY=…` sets the live model only, for the tool on the head now, and is not kept for a tool.

**The model only uses the product.** Density and heat capacity are always multiplied together, never used separately, so how the value is split between the two does not matter: only that density × heat capacity is right for the material. That is why a measured run reports `model_filament_density = 1.0000`: the measurement can only recover the product, so it sets density to 1 and puts everything into the heat capacity. That is not a failed measurement.

**Values are remembered per tool.** Every pickup of a tool restores its recorded values before the tool heats. Without that, the model would keep whichever material was loaded last on any tool, which on a multi-material print is the wrong filament for most of the job. A tool never loaded through `LOAD_FILAMENT`, `INDX_LOAD` or `SET_TOOL_FILAMENT` leaves the model untouched at its pickup; unloading a tool clears its values.

How loading works: [Loading Filament](../README.md#loading-filament).

## After the First Home

### 6. Input Shaper Calibration

Optional but recommended. Run it once the setup has homed the printer for the first time (its step 3): `G28` needs the calibrated load cell and INDX's own homing, which the setup provides. With the built-in accelerometer working, Klipper's resonance testing calibrates the input shaper with no external ADXL345.

**Install the Python packages.** Most Klipper hosts do not have them. Run this once on the host:

```bash
sudo apt install python3-numpy python3-matplotlib libatlas-base-dev libopenblas-dev -y
~/klippy-env/bin/pip install numpy matplotlib --upgrade
```

Then restart Klipper:

```bash
sudo systemctl restart klipper
```

**Add the resonance tester config.** `[resonance_tester]` names the built-in accelerometer and a probe point near the centre of your bed:

```ini
[resonance_tester]
accel_chip: lis2dw
probe_points:
    <X_CENTER>, <Y_CENTER>, 20    # replace with your bed centre coordinates
```

The built-in accelerometer on the INDX PCB is a **LIS2DW**, not an ADXL345: use `accel_chip: lis2dw`, not `adxl345`.

**Run the tests.** Home the printer with `G28` (after the setup's first home), then run one axis at a time from the console:

```gcode
TEST_RESONANCES AXIS=X
TEST_RESONANCES AXIS=Y
```

Klipper moves the toolhead through a frequency sweep and records the resonance data. Once both axes are done, run:

```gcode
SHAPER_CALIBRATE
```

It analyses the data and recommends input shaper settings. Put the suggested values in your `[input_shaper]` section, then save and restart Klipper.

If `TEST_RESONANCES` returns an error about missing modules, the Python packages above did not install. Run the `apt install` and `pip install` commands again and restart Klipper.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
