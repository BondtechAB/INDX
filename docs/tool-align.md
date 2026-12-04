# Tool XY Alignment With an Inductive Sensor

`klipper_extras/indx_tool_align.py` measures each tool's XY offset (and optionally a relative Z) on a fixed, upward-facing inductive proximity sensor, as an alternative to the camera routine. The full install links it into Klipper with the other `indx_*.py` modules; it does nothing until you add an `[indx_tool_align]` section.

## How It Works

The nozzle crosses the sensor at a fixed height. Each axis is found by approaching from both sides with an endstop-style probing move (the trigger stops the move in the MCU) and taking the midpoint of the two trigger positions, which cancels the trigger distance, the hysteresis and sensor drift. Offsets are each tool's center minus the reference tool's (`ref_tool`, T0 unless you changed it), the same convention as the camera routine (`tN_offset_x` / `tN_offset_y`). The reference tool's own offsets stay 0.

Tools are measured cold: the module turns the heaters off and refuses a mounted nozzle warmer than `max_tool_temp`. Nothing is saved until you ask.

## Hardware

A PNP normally-open inductive sensor (for example a Telemecanique XS106B3PAL2, 24 V) on a free endstop or probe input, mounted face up somewhere the nozzle can reach, clear of the docks and the bed. If the board input is 5 V or 3.3 V logic, use the board's probe port with its level shifting, or a divider.

## Configuration

```ini
[indx_tool_align]
pin: ~PC5                    # your sensor input; INDX_ALIGN_QUERY to check polarity
clearance: 1.0               # nozzle tip to face during the XY passes (mm)
min_clearance: 0.7           # Z probing never goes below this above the face
safe_height: 10              # travel height above the face
z_start_height: 4            # Z probing starts this high above the face
approach_distance: 4.5       # XY approach starts this far from the center
max_travel: 7                # longest XY probing move
backoff: 0.5                 # back-off before each slow sample
coarse_speed: 8
fine_speed: 2.0
samples: 3                   # slow samples per side, median used
pickups: 2                   # separate pickups per tool in INDX_ALIGN_CALIBRATE
ref_every: 4                 # the reference tool again after this many tool measurements (0: once per round)
settle_pass: True            # one discarded pass of the reference tool before its first measurement
ref_step_max: 0.023, 0.046, 0.014  # largest step of the reference between two of its measurements, X Y Z (mm)
drift_rate: 0.001            # drift allowed on top of that, mm per minute between the two
method: sweep                # sweep: steady passes, the edges timed by the MCU; probe: stop at every trigger (the older method)
sweep_pairs: 3               # sweep: pass pairs (there and back) per axis
sweep_speed: 3.0             # sweep: speed of the measuring passes (mm/s)
sweep_margin: 0.5            # sweep: the first pair reaches this far past the field the find pass saw (mm)
sweep_tail: 0.6              # sweep: after the first pair every pass ends this far past where its exit was (mm)
sweep_rest_time: 0.0001      # sweep: the MCU's check interval while a pass is armed (s)
measure_z: False             # no Z touch over the sensor: the tool Z offsets come from CAL_Z
max_tool_temp: 50            # refuse a nozzle warmer than this
#min_y:                      # lowest Y the head may reach here (the dock line)
#tool_change_y: 5            # Y to leave the dock strip to before a tool change
```

`sensor_x`, `sensor_y` and `face_z` are found with `INDX_ALIGN_SET_SENSOR` and kept with `SAVE_CONFIG`.

## Commands

| Command | What it does |
|---|---|
| `INDX_ALIGN_QUERY` | Sensor state, to check the polarity (`~!` on the pin if it reads inverted) |
| `INDX_ALIGN_SET_SENSOR [X= Y=] [FACE_Z=] [FROM_TOOLHEAD=XY\|Z]` | Set the sensor position, typed or from where the nozzle is |
| `INDX_ALIGN_PROBE_Z` | Trigger height of the mounted tool; set `clearance` a few tenths below it |
| `INDX_ALIGN_MEASURE [DRY_RUN=1]` | Measure the mounted tool's center (`DRY_RUN=1` traces the path high) |
| `INDX_ALIGN_CALIBRATE [TOOLS=] [PICKUPS=] [REF_EVERY=] [SETTLE=0\|1]` | Measure every tool against the reference tool, each picked up fresh every round, the reference again after every `REF_EVERY` tool measurements |
| `INDX_ALIGN_REPEATABILITY [RUNS=] [STATIC=1]` | Repeat the routine and report the spread |
| `INDX_ALIGN_APPLY [Z=1] CONFIRM=1` | Save the last result to `tN_offset_x/y` (and `_z` with `Z=1`); refuses if the reference tool changed since |

## Notes

- Z from an inductive sensor depends on the nozzle's metal and shape: use `Z=1` only with identical nozzles, and check the first layer. The load cell Z calibration (`CAL_Z`) stays the reference for Z.
- Tool changes during the calibration go through `CHANGE_TOOL` and `PARK_TOOL`, with every check.
- Drift: the machine can creep slowly over an hour after standing. <!-- EL-UI-004 --> `INDX_ALIGN_CALIBRATE` measures the reference tool again after every `ref_every` tool measurements and takes each tool against the reference interpolated in time to that tool's own measurement, so a smooth creep drops out. Every other round runs the tools in reverse order.
- Steps: a sensor or mount that jumps instead of creeping is caught. Every reference measurement is compared with the one before it; more than `ref_step_max` (5.2 sigma of two fresh pickups of the reference: X 0.023, Y 0.046, Z 0.014 mm) plus `drift_rate` per minute between them is not drift, and the reference is measured again on a fresh pickup. Back where it was: that pickup was the outlier and is left out, the tools stand. Still at the new place: the sensor moved, and the tools measured since the last good reference are measured again against the new place (the setup guide then holds the result for Save: a mount that moved once can move again). A second move in the same run, or a third reading that agrees with neither, stops the run with nothing saved. A step under the limit stays in the result, at most half of it in the mean of a tool's two pickups (they are in different rounds). The camera's automatic run does the same with its own limit, 0.02 mm.
- Sweep (`method: sweep`, or `METHOD=sweep` on INDX_ALIGN_MEASURE, INDX_ALIGN_CALIBRATE and INDX_ALIGN_REPEATABILITY; `SWEEP_PAIRS=`, `SWEEP_SPEED=` and `SWEEP_TAIL=` there for tuning): instead of stopping at every trigger, backing off and coming in again, the nozzle crosses the field at a steady speed and the MCU records when it enters and when it leaves, through an endstop on the sensor pin that stops no motor. The position at each moment is the commanded position from the motion queue, not snapped to the step grid. Passes alternate direction, so the sensor's lag and its hysteresis cancel in each pair, as in the two-sided midpoint. One quick pass finds the field, then `sweep_pairs` pairs cross it at `sweep_speed`, back to back without stopping: the first pair to `sweep_margin` past the field, the rest to `sweep_tail` past where each side's exit was. No hops between sides. An exit that could not be timed (armed after the head had left) stops the measurement instead of being read. It is the default: more precise and faster than the probing, with the same offsets within the pickup noise. <!-- EL-DOC-009 -->
- Z: with `measure_z: False` (the default) there is no Z touch over the sensor: z is 0 in every result and `INDX_ALIGN_APPLY Z=1` refuses. The tool Z offsets come from CAL_Z on the bed.
- Settle pass: the first measurement after homing and a long travel can read slightly off. <!-- EL-UI-004 --> The calibration starts with one pass of the reference tool that is thrown away (one sample per side, about 20 s), then measures it for real.
- Pickups: two pickups per tool keep the offset within the measurement's own noise; a third gains little and costs about a minute per tool. <!-- EL-DOC-217 -->
- The sensor must not move: mount it rigidly, not with adhesive. <!-- EL-DOC-217 --> `INDX_ALIGN_CALIBRATE` measures the reference tool before the other tools and again after the last one; `printer.indx_tool_align.ref_first` and `ref_last` hold those two measurements (`[x, y, z]`).
- In the setup guide (`INDX_CAL_XY_SENSOR`, the XY step's sensor method) the result is saved by itself when the reference moved 0.10 mm or less between those two measurements; otherwise it waits with Save anyway, Measure again and Discard.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
