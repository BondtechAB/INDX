# Upgrading From INDX main and Your PAUSE Macros

Moving a printer from INDX main to INDX Suite: the steps, what the installer does to `indx.cfg`, and how your own PAUSE, RESUME and CANCEL_PRINT macros work with INDX.

## Upgrading From INDX main

1. **Run `install.sh`** as in [Installing](../README.md#installing). It links the INDX Suite files over the old ones and brings your `indx.cfg` up to the INDX Suite template: see [What the Installer Does to indx.cfg](#what-the-installer-does-to-indxcfg).
2. **Take out the old INDX macros first, then add INDX Suite's.** Replace your old INDX includes in printer.cfg (`indx-tc-macros.cfg`, `indx-cal.cfg`, `homing.cfg` one by one) with the two include lines in [step 4 of the install guide](beta-install.md#4-printercfg). `indx_includes.cfg` includes every macro file and gets new ones with updates. The order matters: [Old Macros Go First](#old-macros-go-first).
3. **RESUME, CANCEL_PRINT and PAUSE.** With Mainsail's or Fluidd's own macros the hooks need nothing; if INDX warns that the pause parks in the dock zone, move the park. For that and for macros of your own, see [Your PAUSE, RESUME and CANCEL_PRINT Macros](#your-pause-resume-and-cancel_print-macros).
4. **Old command names** keep working: see [Renamed commands](commands.md#renamed-commands).
5. **A non-zero T0 Z offset** in your old config: INDX offers `INDX_REF_Z_ZERO` at startup. It moves that offset into the global Z offset and subtracts it from every tool, so each tool prints at the same height as before. It shows every value before and after and asks first.
6. **Run `INDX_SETUP`.** It shows which calibrations INDX Suite adds (latch homing, lock force per tool, trigger offset, soak time).

### Old Macros Go First

<!-- EL-DOC-231 -->
The old INDX macro files and the include lines that load them come out of `printer.cfg` before the INDX Suite's `indx/*.cfg` files go in: remove the old `[include ...]` lines, then add the two include lines of [step 4 of the install guide](beta-install.md#4-printercfg). Copies of the old files in the config folder do no harm while nothing includes them; delete them once the INDX Suite runs.

Do not load both sets. The INDX Suite defines macros under the same names as the old files, and the same `[homing_override]`. Klipper does not refuse this: a section that appears twice is merged, and for each option the definition loaded last wins. With both sets loaded you run a mix of old and new macros without any error, which is not a working INDX. After the move, search `printer.cfg` and the files it includes for an old INDX include line that is still there, and remove it.

### What the Installer Does to indx.cfg

`install.sh` rewrites your `indx.cfg` as the INDX Suite template with your values in it, after a backup next to it (`indx.cfg.before-v1-<date>`). A file that already has every setting is left alone.

| Setting | What happens |
|---|---|
| Every setting you have | Keeps its value. |
| Settings new to INDX Suite | Get their defaults. |
| `lc_stick_g` | `80.0`, the earlier default, gets the new default, 140 g (measured load cell stick across printers), and the report says so. Any other value stays. A value set in the INDX Suite interface is kept in `variables.cfg` and still applies. |
| `home_check_seat` | Keeps its name. `True` stays; INDX main's default `False` gets INDX Suite's default, `True`, and the report says so. |
| `home_min_force_g` | Gets INDX Suite's default, 590 g, whatever it was: in INDX Suite this level also judges every pickup, not only G28. The report gives your old value. Set it again in the INDX Suite interface if you need another. |
| `seat_check_enabled`, `seat_min_force_g`, `seat_empty_max_g`, `park_min_change_g` (INDX main's pickup and park check) | Not carried over: INDX Suite checks every pickup and park from per-tool values measured in the setup. |
| An older file with only `seat_check_enabled` and `seat_min_force_g` | They are renamed to `home_check_seat` and `home_min_force_g`. |
| Settings INDX Suite no longer reads | Move to a commented block at the end. |
| Your docks, `T<n>` macros and your own options | Stay. |

- **To see the changes first:** `python3 ~/INDX-Suite/tools/indx_migrate.py --dry-run ~/printer_data/config/indx/indx.cfg`
- **After an update:** the INDX Suite interface's Repair (Settings, System, INDX updates) does the same, and restarts Klipper only when it is idle.

### Your PAUSE, RESUME and CANCEL_PRINT Macros

| You have | Do this |
|---|---|
| Mainsail's or Fluidd's macros | Nothing. If INDX warns about the park, set `variable_use_custom_pos: True` and `variable_custom_park_y` on the bed side in your `_CLIENT_VARIABLE`. |
| Your own RESUME or CANCEL_PRINT | Make `_INDX_RESUME_HOOK` the first line of RESUME and `_INDX_CANCEL_HOOK` the first line of CANCEL_PRINT. |
| Your own PAUSE | After its base PAUSE, replace its park move with `_INDX_PAUSE_PARK`. |

**When INDX says RESUME or CANCEL_PRINT does not run the hook.** Add the lines for your case and restart Klipper.

Mainsail's or Fluidd's macros: in your own `_CLIENT_VARIABLE` (or a new one in printer.cfg when you have none):

```
[gcode_macro _CLIENT_VARIABLE]
variable_user_resume_macro: "_INDX_RESUME_HOOK"
variable_user_cancel_macro: "_INDX_CANCEL_HOOK"
gcode:
```

Keep the other `variable_` lines your `_CLIENT_VARIABLE` has. Your own RESUME and CANCEL_PRINT: the hook as the first line of each, before anything else they do:

```
[gcode_macro RESUME]
rename_existing: RESUME_BASE
gcode:
    _INDX_RESUME_HOOK
    # ... the rest of your RESUME, ending with RESUME_BASE

[gcode_macro CANCEL_PRINT]
rename_existing: CANCEL_PRINT_BASE
gcode:
    _INDX_CANCEL_HOOK
    # ... the rest of your CANCEL_PRINT, ending with CANCEL_PRINT_BASE
```

Until it is fixed, resume a print INDX holds with `INDX_RESUME`.

**How INDX hooks in.** `indx_client.cfg` (included by `indx_includes.cfg`) sets `variable_user_resume_macro: "_INDX_RESUME_HOOK"` and `variable_user_cancel_macro: "_INDX_CANCEL_HOOK"` in `_CLIENT_VARIABLE`. Klipper merges that into your own `_CLIENT_VARIABLE`, which keeps its other settings; if yours sets either of the two as well, the one Klipper reads last wins. The print start and `INDX_STATUS` warn when RESUME or CANCEL_PRINT no longer runs the hook. The CANCEL_PRINT check also reads `_CLIENT_VARIABLE.variable_user_cancel_macro` when the gcode command itself is not wired. Call the hook on every RESUME. Do not gate the hook on `PRIME_GRID` `held` alone.

**When INDX holds a print** (a held print start, a failed tool change, a failed purge station visit), it uses the base PAUSE, so your PAUSE macro does not run.

- INDX saves each G-code state your PAUSE macro saves by a fixed name (`SAVE_GCODE_STATE NAME=PAUSEPARK` and the like), at the hold and again where it resumes, so a RESTORE_GCODE_STATE of that name in your RESUME finds it.
- A state name built from a template cannot be read. Your RESUME must then skip its RESTORE_GCODE_STATE when its PAUSE did not save it: keep a variable that your PAUSE sets and your RESUME clears.
- On RESUME the hook either redoes the held step and resumes the print itself, or raises with the print still held. INDX gives the print back its E position and M82 or M83 as they were at the hold, so filament you extrude by hand while it is held does not shift the print.
- After the hook has resumed the print, the rest of your RESUME runs in the running print. Mainsail's and Fluidd's RESUME then extrude their unretract (`_CLIENT_EXTRUDE`, 1 mm unless `variable_unretract` says otherwise); INDX retracts the same length first where it resumes the print, so the two net nothing. `INDX_RESUME` runs only the hook. A RESUME of your own must not extrude or switch G90/G91 or M82/M83 once the hook has resumed the print. Put those steps in a macro of their own after the hook: it renders when it runs, so it sees whether the print is still paused (an ordinary pause, where your PAUSE retracted) or already resumed (an INDX hold, where nothing was retracted):

```
[gcode_macro RESUME]
rename_existing: RESUME_BASE
gcode:
    _INDX_RESUME_HOOK
    _MY_RESUME_REST

[gcode_macro _MY_RESUME_REST]
gcode:
    {% if printer.pause_resume.is_paused %}
        # ... your unretract and the rest of your RESUME
        RESUME_BASE
    {% endif %}
```

**Where a pause parks.** The usual PAUSE macros park with one diagonal move to a fixed point: a Voron PAUSE at the front center (`G1 X{max_x/2} Y{min_y+5}`), Mainsail's and Fluidd's at the back right or your `custom_park_x`/`custom_park_y`. On an INDX machine that point can lie in the dock zone, behind the dock clearance line where the docks and a purge station hang, and the RESUME comes back the same way and primes there.

- **The check:** at every start and print start (`_INDX_PAUSE_CHECK`, also in `INDX_STATUS`) INDX renders your PAUSE and the macros it calls, and reads every absolute Y it moves to. A park in the dock zone, or less than 30 mm from it (`_INDX_PAUSE_PARK` `min_clear`), gets a warning with the fix.
- **Until it is fixed,** INDX pauses with its own park instead: the base PAUSE, the G-code states your PAUSE saves, then `_INDX_PAUSE_PARK`. It does the same for any PAUSE while the head is behind the clearance line. Your macro's retract and park height then do not run. Mainsail's and Fluidd's RESUME extrude their unretract at INDX's park, and INDX retracts the same length there first, so the nozzle is as it was at the pause. A RESUME of your own still primes its usual amount, at INDX's park.
- **To switch the check off:** `_INDX_PAUSE_PARK` `guard: False` lets your PAUSE always run as it is.

`_INDX_PAUSE_PARK` first goes straight out to the clearance line when the head is behind it, and saves the pause position again there, so RESUME comes back to the line and never cuts into the dock zone. It then lifts Z by 10 mm, moves in Y onto the bed side and along X to the park point: by default the middle in X at the bed edge away from the docks, 5 mm in (`park_x`, `park_y`, `z_hop`, or `X=` `Y=` `Z_HOP=` on the call). The return to the print is then a straight line on the bed side, and a RESUME that primes at the park primes there, away from the docks and stations.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
