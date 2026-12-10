# Saved Variables and Where Measured Values Go

Where each measurement is saved, and every variable INDX keeps in `variables.cfg`, who sets it and what it is.

## Measured Values Are Saved, Never Pasted

Each measurement is checked (dock spacing and the rail line, the axis limits, the trigger range, the Z change, the lock force change, the sensor move). One that passes is saved by itself, with one console line giving what was saved and the old value, and shows as a "new" row until the setup ends. One that fails waits in a dialog with Save anyway, Measure again and Discard (`INDX_SAVE_PENDING`; `INDX_DISCARD_PENDING` throws it away).

Results go into `variables.cfg` and are used at once, with no RESTART:

- **Docks:** `t<n>_dock_x`, `t<n>_dock_y`. A dock counts as measured once they are there. Until then INDX estimates it from the measured docks and `dock_spacing` in `indx.cfg` (or a `t<n>_x` pair an older `indx.cfg` still has) and never drives into it.
- **Dock count:** `tool_count`, saved by the dock actions and applied after every restart. `tool_count` in `indx.cfg` is only where a new printer starts; a printer set up before the count was saved takes it from there once, when every dock up to it is measured. The first pickup or park at a newly measured dock runs at 20 % speed and acceleration.
- **Clearance line:** `clearance_y: "auto"` in `indx.cfg`, or `INDX_SET_CLEARANCE AUTO=1`, uses the most protruding dock plus `tool_clearance_depth` (26 mm by default: a stock tool needs 25 mm; set more for deeper tool designs, in `indx.cfg` or in the INDX Suite interface under Settings, Machine, Docks and tool change, Tool clearance depth). `INDX_CLEARANCE_GUIDE` (the setup's clearance line step) checks it against your measured docks and `[stepper_y]`; run it as soon as the first dock is measured, as it allows for the docks still to come, so the Y axis changes once. With a shift it gives, in the same dialog, the new values for everything else in `printer.cfg` that is in machine Y and that it can read: `mesh_min`, `mesh_max`, `zero_reference_position` and the faulty regions of `[bed_mesh]`, `home_xy_position` of `[safe_z_home]`, the points of `[quad_gantry_level]` and `[z_tilt]`. So one restart takes it all. It gives no numbers when the saved docks lie further apart in Y than the tool clearance depth (one of them was measured wrong): it names the dock to measure again.
- **Docks after a `[stepper_y]` change:** each saved dock keeps the Y axis it was measured in (`position_endstop` and the end Y homes to). After a restart with a changed `position_endstop`, the docks measured before it are marked: their pickups and parks are refused, the setup lists them, and `INDX_CLEARANCE_GUIDE` asks you to measure them again instead of asking for the same change twice. Measuring a dock again clears its mark. `position_min` and `position_max` alone change nothing. Docks saved before INDX kept this get the Y axis loaded at the first start with it (one console line): a change made before that is not known, so measure those docks again if you changed `position_endstop` after measuring them.
  - Docks toward Y min (`dock_dir: -1`): the slicer prints from Y 0, so the clearance line must lie at or below Y 0, and every dock must lie inside the Y axis. A line up to 0.75 mm above Y 0 passes: a dock at its nominal Y -26 puts the line at Y 0 exactly, and the 26 mm keeps 1 mm in hand (a `tool_clearance_depth` under 26 gets less). A dock inside the axis but within 2 mm of its end is advice only. Otherwise it gives the three values to change in one go, `position_endstop`, `position_min` and `position_max`, next to the ones you have, with the docks and saved positions to measure again after the restart. Until a dock is measured again, tool changes to it are refused.
  - Docks toward Y max (`dock_dir: 1`): it checks that the docks are inside the axis and says where your slicer's bed must end (at the clearance line or before).
  - Nothing to change: it says so and sets the clearance line to follow the docks.
- **Trigger offset:** `lc_trigger_offset` replaces the value in `indx_prime.cfg`.
- **Soak time per bed temperature:** `INDX_PRINT_START` uses it when `SOAK=` is not given.
- **Z and XY offsets:** `t<n>_offset_*` as before. Re-measuring a dock that moved, or `INDX_NOZZLE_CHANGED TOOL=n`, marks that tool's offsets for redo (not the reference tool: it has none, the others are measured against it).

`docks_calibrated: True` in `indx.cfg` still accepts every dock as written there.

## Saved Variables

INDX keeps its calibration results and state in Klipper's `variables.cfg` (`[save_variables]`). Klipper rewrites that whole file on every save, at every tool change, so it can't carry comments, and a hand edit is lost or leaves INDX's record of the head wrong: do not edit it by hand. That holds under whatever name your `[save_variables]` gives the file (for example `indx_vars.cfg`) and for the editor in Mainsail or Fluidd: open it to look, never save it. <!-- EL-UI-046 -->

- `SHOW_VARIABLES` prints every variable with its value and what it does; `SHOW_VARIABLES NAME=t1` only tool 1's. It does not yet describe every variable below: a name from this table that it marks "not used by INDX" is still in use, so leave it.
- `SAVE_VARIABLE VARIABLE=<name> VALUE=<value>` changes one from the console, at once. "calibration" values are best changed by running the calibration again; editing them works if you know the value. "INDX" values are INDX's own state: leave them alone.
- To start the setup over (docks moved, an axis changed), `INDX_SETUP_FRESH` (full install; INDX Suite interface, Setup tab, Start the setup over) sets aside what the setup measured and decided, keeps a dated copy of the whole file next to it (`<file>.<date>-<time>.before-fresh.txt`) and restarts Klipper into the first setup step. The head and latch state, filament, tool names, the tool library, counters and settings stay. `INDX_SETUP_FRESH LIST=1` lists the copies, `INDX_SETUP_FRESH RESTORE=<copy>` puts the setup of one back. The install guide (docs/beta-install.md, Starting the Setup Over) lists what is set aside.

| Variable | Who sets it | What it is |
|---|---|---|
| `active_tool` | INDX | Tool on the head, -1 = none. Fix a wrong value with `INDX_SEAT_TOOL_BY_HAND TOOL=n`, `INDX_RELEASE_TOOL_BY_HAND` or `INDX_FORGET_TOOL`, never by editing. |
| `seat_suspect` | INDX | Tool a failed pickup or park may have left half seated or hanging on the head (-1 none); G28 Z, `CHANGE_TOOL` and `PARK_TOOL` refuse until it is cleared (see [The pickup and the seat check](tool-change-checks.md#the-pickup-and-the-seat-check)). |
| `tool_unverified` | INDX | 1 = a stop kept the tool recorded on the head without proof; the next G28 Z checks it (push test or `INDX_CONFIRM_TOOL`). |
| `race_history` | INDX | Each tool's last 8 pickups with the seat check, one letter each: `o` seated, `s` seated after a lock that stopped short, `f` not seated (full install; race pickups have no seat check and add nothing). `MODE_RACE` and a print start in race mode name the tools that did not seat every time ([Race Mode](machine-and-host.md#race-mode)). |
| `toolhead_state` | INDX | Latch state: 0 locked, 2 open. Fix a wrong value with `INDX_LATCH_BY_HAND`, never by editing. |
| `lock_clear_e` | INDX | How far the latch still has to go to the release; retraction is blocked until then. Kept across a restart. |
| `lock_short` | INDX | 1 = the last lock stopped short of the release (frozen filament): no probing until the tool has moved `lock_clear_e` forward. Kept across a restart. |
| `t<n>_expansion` | calibration | Tool n's expansion profile (`INDX_CAL_TOOL_EXPANSION`): `pts` [C, mm longer than at the cold reference], `t0`, `fit`, `k`, `err`, `rms`, `res`, `close`, `n`, `m`, `force`, `bed`, `date`, `use`, `why`. See [Tool expansion profile](z-reference.md#tool-expansion-profile). |
| `tN_sensor_dz` | cal | Tool N's cold trigger height on the inductive XY sensor minus the reference tool's, mm (`CAL_Z` with the sensor); the cold Z check at a print's first pickup compares with it. `sensor_ref_z` is the reference tool's own reading. |
| `xy_sensor_found` | cal | The XY sensor position the setup found by hand (`{x, y, z}`: its center and face, machine mm). The setup's last `SAVE_CONFIG` writes it into `[indx_tool_align]`; a restart before that stages it again from here. Set aside by `INDX_SETUP_FRESH`. |
| `tN_tip_shaped` | INDX | How far tool N was retracted by its last tip shaping; the next pickup takes the lock feed off `tN_retracted` and clears it. |
| `latch_sg_stop`, `latch_sg_band` | calibration | Latch homing threshold and free-running band (`INDX_CAL_LATCH`). |
| `t<n>_latch_stop` | INDX | Dock n's own latch homing normal: where the homing found the stop after its recent good parks (mm), their median and band, with the tool, the latch homing calibration and the dock position they belong to. |
| `t<n>_lock_g`, `t<n>_pass_g`, `t<n>_confirm_g`, `t<n>_lock_clamp_g`, `t<n>_seat_g`, `t<n>_close_peak_g` | calibration | Tool n's lock target, seat pass and confirm levels, clamp, seat weight and close peak (`INDX_CAL_LOCK`). The tool change reads these. The tool library keeps the same values with each tool and its calibration dates, and writes them here when the tool goes into a dock. |
| `lc_cpg`, `lc_cpg_src` | INDX | The load cell counts per gram the saved gram values belong to, and what the calibration rests on (`spring`, `seats` or `weight`). |
| `tc_mode` | you | Tool change speed: `normal`, `stealth`, `sport` or `race` (`MODE_NORMAL`, `MODE_STEALTH`, `MODE_SPORT`, `MODE_RACE`), see [Tool change speed modes](machine-and-host.md#tool-change-speed-modes). |
| `toolchange_count` | INDX | Tool changes so far. `TC_RESET_COUNT` sets it to 0. |
| `ref_tool` | INDX | The reference tool: Z homes on it and every offset is relative to it (`INDX_SET_REFERENCE`). Missing = T0. |
| `global_z_offset` | you | First-layer height trim for every tool, mm, + = higher, plus `zero_z_shift`. Change it with `INDX_FIRST_LAYER`. |
| `zero_z_shift` | INDX | The part of `global_z_offset` set by the print start Z re-zero, mm. `ZERO_Z_CLEAR` (and every G28) removes it. |
| `z_home_tool` | INDX | Tool that set Z at the last G28 (normally the reference tool). |
| `t<n>_offset_x`, `t<n>_offset_y` | calibration | Tool n's nozzle position relative to the reference tool, mm (`INDX_CAL_XY`, the camera, or `INDX_ALIGN_APPLY`). |
| `t<n>_offset_z` | calibration | Tool n's nozzle height relative to the reference tool, mm, + = higher (`CAL_Z` or `CAL_Z_LOADED`). Always 0 for the reference tool. |
| `t<n>_fil_density`, `t<n>_fil_hc` | calibration | Tool n's filament density (g/cm3) and heat capacity (J/g/K) for the heater safety model (`LOAD_FILAMENT` or `SET_TOOL_FILAMENT`). |
| `t<n>_material`, `t<n>_temp`, `t<n>_color`, `t<n>_nozzle`, `t<n>_name` | INDX / you | What is in tool n and its load temperature (`INDX_LOAD`, `INDX_SET_MATERIAL`), its nozzle size (`INDX_SET_NOZZLE`) and name (`INDX_SET_TOOL_NAME`). Empty material = unloaded. |
| `t<n>_retracted` | INDX | How far tool n's filament is retracted, mm; the next prime refills it. |
| `cam_pos_x`, `cam_pos_y`, `cam_pos_z` | calibration | Nozzle camera reference position with the reference tool, machine mm (`INDX_CAM_SET_REF`). |
| `cam_on_bed` | INDX | 1 = the camera step noted the camera as on the bed: a Z home or Z tap within `cam_keepout_mm` (40 mm) of where it stood stops first. Kept across G28 and restarts; `INDX_CAM_OFF_BED` sets 0. |
| `tool_count` | INDX | The number of docks, 1 to 64, counted by the setup (`INDX_DOCK_ADD`, `INDX_TOOL_REMOVE`; `indx_cal` `docks_done` once you said that was the last dock, "No dock there"). Wins over `tool_count` in `indx.cfg`. Never edit it: add or remove docks with the commands. |
| `t<n>_dock_x`, `t<n>_dock_y` | calibration | Tool n's measured dock, machine mm (`INDX_CAL_DOCK`). Wins over the pair in `indx.cfg`. `t<n>_dock_y_meas` keeps the measured Y; `INDX_CAL_DOCK_Y_FINE` never grabs more than 0.4 mm out of it. |
| `t<n>_dock_new` | INDX | 1 while a measured dock has not been driven into yet: the first pickup or park there runs at 20 % speed. |
| `indx_clearance` | you | `"auto"` or a number: overrides `clearance_y` in `indx.cfg` (`INDX_SET_CLEARANCE`; `CFG=1` goes back to `indx.cfg`). |
| `lc_trigger_offset` | calibration | Load cell trigger offset, mm (`INDX_CAL_TRIGGER`). |
| `heater_models` | calibration | The heater model per nozzle kind (`cht`, `standard`): `max_power`, `max_power_temp_coeff`, `thermal_capacity`, `to_ambient_r` as `INDX_CAL_HEATER` measured them, and `tool`, the tool it was measured on (-1: the model that kind ran on, kept when another kind was measured). A pickup applies the model of the tool's kind (`t<n>_cht`); a kind without an entry runs on `[indx]`. See [One Heater Model per Nozzle Kind](first-startup.md#one-heater-model-per-nozzle-kind). |
| `indx_cal` | INDX | Setup progress: steps confirmed, soak times per bed temperature, offsets to redo, and the plan after the last dock (`plan` once its Start was pressed, `xy_method`: print, camera, hand or sensor, `fil_plan`: the material per tool to load, `xyfind_later` when the XY sensor's find was put off), the steps marked done by hand (`marks`: per step `src` hand, `at` the date and time with the full install, `tc` the tool change count) and `latch_kept` when latch homing kept its default rule (the band, its readings and the three check homings' stops). `y_frame`: per dock, the Y axis it was measured in (`position_endstop` and the end Y homes to); `y_shift`: the docks measured before a `[stepper_y]` change, refused until measured again. `INDX_STATUS` shows it. |
| `indx_clash_ok` | you | Macros of your own that replace an INDX macro of the same name on purpose (`INDX_MACRO_CHECK OK=<name>`): INDX does not warn or stop a print start for them. |
| `indx_setup_rev` | INDX | The INDX release the setup was made with (the setup revision). `INDX_SETUP_REDONE` stamps the current one. |
| `indx_print` | you | The print start setup (`INDX_PRINT_SETUP`). |
| `scanner_scans` | INDX | The scanner meshes `INDX_SCANNER_MESH` made (bed mesh profiles `scanner_<bed C>`), each with its bed temperature and what it was made with, for the print start to reuse. A new scan replaces the one at the same bed temperature. |
| `scanner_twist`, `scanner_meshes` | INDX | From earlier betas: INDX's own scanner twist and scanner meshes, emptied at startup. Kalico's twist map replaces them. |
| `indx_settings`, `indx_tools_db`, `indx_pending`, `indx_health` and other `indx_*` | INDX | The INDX Suite interface's settings, tool library, unsaved results and health check counters. Change them in the interface. |
| `v2z_*` | INDX | Old `CAL_Z` working state, no longer written (CAL_Z keeps it in memory). Safe to ignore. |

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
