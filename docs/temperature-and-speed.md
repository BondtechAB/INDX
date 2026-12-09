# Temperature and Speed

How nozzle temperatures work with induction heating and passive tools, and how the tool change speed modes scale the head's travel during a tool change.

## Contents

- [Temperature](#temperature)
- [No Preheat, No Standby Temperatures](#no-preheat-no-standby-temperatures)
- [Tool Change Speed Modes](#tool-change-speed-modes)

## Temperature

Set temperatures in the slicer, as for any printer: a temperature for each filament. The tool change G-code from the Print tab of the INDX Suite interface (with INDX Macros: [the same G-code](using-indx.md#the-g-code-for-prusaslicer-and-orcaslicer)) passes each tool's own temperature (`TEMP=` on `PRINT_TOOLCHANGE`, the first layer temperature on the first layer), and INDX heats the tool to it at its pickup ([Slicer Setup](../README.md#slicer-setup)). A tool change without `TEMP=` heats the incoming tool to the outgoing tool's target.

The difference from a heater block is the heat-up time. A conventional heater block takes 30 to 60 seconds to reach printing temperature. Induction heats the nozzle directly, and the nozzle has very little thermal mass: INDX reaches printing temperature in about 4 to 14 seconds, depending on the starting and the target temperature.

**No power or frequency settings.** The induction board handles the heating; there are no power or frequency parameters to configure. What INDX does need:

- **A heater model.** Kalico's INDX heater refuses to heat until a heater model exists. The setup measures it right after the trigger offset, on the reference tool (`INDX_CAL_HEATER`); `INDX_CAL_FAN` measures how the part fan affects it. See [Heat and Filament in the Setup](setup-streamline.md#heat-and-filament-in-the-setup).
- **The filament in each tool.** The heater safety model uses the filament recorded for the tool on the head (`LOAD_FILAMENT`, `INDX_SET_MATERIAL`, or Tool properties in the INDX Suite interface). A wrong record can make the heater check stop the print.
- **`max_temp: 300`** in `[extruder]`: the INDX nozzle is rated for 300 °C, and INDX refuses any tool or filament temperature above it ([Nozzle Temperature](../README.md#nozzle-temperature)).

With the full install the heater soft stop pauses a print before Klipper's own heater check would shut it down: [Heater Soft Stop](../README.md#heater-soft-stop).

## No Preheat, No Standby Temperatures

A passive tool has no electronics. There is one heater, on the head, so a tool parked in its dock cannot be heated or kept warm.

- Do not set standby or preheat temperatures for the tools in the slicer. They do nothing: INDX's `M104` and `M109` ignore a `T` for a tool that is not on the head.
- Turn the slicer's ooze prevention off (PrusaSlicer: Print settings, Multiple Extruders, Ooze prevention; OrcaSlicer: Process, Multimaterial, Ooze prevention). The Print tab lists it.
- A parked tool is retracted so it does not ooze in its dock, and the part fan cools its nozzle: [Tool Change Retraction and the Park Retraction](../README.md#tool-change-retraction-and-the-park-retraction) and [park-cool.md](park-cool.md).

## Tool Change Speed Modes

The speed mode sets the head's travel speed and acceleration during a tool change as a share of `max_velocity` and `max_accel` in `printer.cfg`. INDX reads those limits from your printer's configuration, so the modes scale to any printer without numbers of their own. The mode table, race mode and when the mode drops back to normal are in [Tool Change Speed Modes](machine-and-host.md#tool-change-speed-modes); this section adds what that one does not say.

| Mode | Command | Speed and acceleration | XY drivers |
|---|---|---|---|
| Stealth | `MODE_STEALTH` | 20 % | StealthChop (quiet) |
| Normal (the default) | `MODE_NORMAL` | 70 % | SpreadCycle |
| Sport | `MODE_SPORT` | 100 % | SpreadCycle |
| Race | `MODE_RACE` | 100 %, the slow safety checks off ([Race Mode](machine-and-host.md#race-mode)) | SpreadCycle |

- **Stealth** switches the X and Y drivers to StealthChop, which makes the tool change nearly silent: for overnight prints or a quiet room. The cost is a longer tool change and slightly warmer motors.
- **Normal** balances speed, noise and reliability for most printers and materials.
- **Sport** uses the full `max_velocity` and `max_accel` of your `printer.cfg`. Make sure those limits are what your printer can really do: limits set too high show at once in Sport. Tune input shaping before you run Sport; without it, fast tool change moves can make the motors lose steps. After raising the limits or the mode, run `INDX_CAL_LOCK` with all tools empty (full install only: INDX Macros has a fixed latch lock).

**The drivers.** A mode change sets StealthChop or SpreadCycle on every X and Y driver it finds in `printer.cfg`: `tmc2208`, `tmc2209`, `tmc2130`, `tmc2240` or `tmc5160`, on `stepper_x` and `stepper_y`, and on `stepper_x1` and `stepper_y1` of an AWD printer when they exist. Each driver is read on its own, so mixed drivers work. If none of the X and Y motors has one of these drivers, the mode still changes the speed and acceleration, and the console says `INDX: no supported XY TMC driver found, speed mode set without changing StealthChop/SpreadCycle`.

**Only during a tool change.** At the start of a change INDX saves the speed and acceleration limits in use (what the slicer set) and applies the mode's share of the `printer.cfg` limits. The limits in use are put back once the new tool is on the head, so the print goes on at its own speeds. The moves into and out of the dock and the latch moves keep their own fixed speeds in every mode.

**Kept after a restart.** The mode is saved (`tc_mode`). Set it from the console, or the INDX Suite interface (Tools tab, Tool change speed):

```gcode
MODE_STEALTH   ; quiet, slow
MODE_NORMAL    ; the default
MODE_SPORT     ; full speed
```

Set it before the print, not in the slicer's start G-code: while a print runs or is paused, switching to or from Stealth and turning Race on are refused (with a console line, the print goes on); Normal and Sport can be picked.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
