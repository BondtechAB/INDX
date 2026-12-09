# Tool Mapping and Spool Join

Full install only. Both are on by default. Neither runs with a tool manager such as AFC, which does its own mapping and handles runouts itself: with a tool manager registered INDX does not pause or switch tools on a runout, and says at the start that `runout_sensors` are not used. Leave `runout_sensors` out of `[indx_remap]` then.

## Tool Mapping at Print Start

Before anything heats or moves, INDX compares the filament each slicer tool needs with the filament loaded in each tool. It reads the file's metadata (material, color, nozzle size, grams), or the print start line's `MATERIALS=`, `NOZZLES=` and `COLORS=` when the file has none.

- **The tools as numbered fit:** the print starts as always. You see nothing.
- **They fit in another order:** the print waits, paused, with a dialog that says why (for example "T0 is empty") and lists, for each slicer tool, the filament the file needs, the tool INDX would print it with, and how well it fits: match, other color, no color recorded or nothing recorded. In the INDX Suite interface it is a grid with a color swatch on each side. **Print with these tools** starts the print with that mapping. **Print as numbered** starts it as sliced, and the print check then decides as usual. **Cancel the print** cancels it.
- **Something is missing:** the dialog says which slicer tool has no tool and why (for example "T1 holds PETG"). Load the filament and start the print again, or print as numbered.

INDX heats and moves nothing while the dialog waits, so it can wait as long as needed. With the INDX slicer profile the slicer heats nothing before `INDX_PRINT_START` either. RESUME doesn't start the print; answer the dialog instead. From the console: `_INDX_REMAP_GO CHOICE=map` or `CHOICE=numbered`.

<!-- EL-PRI-064 -->
If the print start stops after you answer (for example the print check finds a material that does not fit), INDX cancels the print. The file is already past its print start line, so a RESUME would print it with no bed heat, homing, levelling, mesh or prime. Fix what the console says, then start the print again. If the cancel does not go through, the print stays paused and RESUME is refused: run `CANCEL_PRINT`, then start the print again. See [The Print Start Stopped After a Dialog](troubleshooting.md#the-print-start-stopped-after-a-dialog).

How INDX matches:

1. A slicer tool whose own tool holds the same material, nozzle size and color keeps it.
2. The others take a free tool with the same material and nozzle size, the closest color first.
3. Two slicer tools that want the same filament may share one tool. A file with two identical reds then prints on one fewer dock, and INDX skips the tool change between them. Sharing a tool has not been tested in a print yet.
4. Then the slicer tool's own tool, if only its color is off or nothing is recorded for it.
5. Then a free tool with the right material and nozzle size in another color.

"Same color" means close: the same tolerance the print check uses for "the color looks different". A tool with no color recorded comes after every tool with a close color. A file that names no material keeps its own tools. Spoolman's remaining weight is shown in the dialog, but it's never the reason a slicer tool moves.

During a mapped print, everything that carries a slicer tool number follows the mapping: the tool changes, the `T<n>` lines, `M104`/`M109 T<n>`, the print start's temperatures, the prime and the print check. A `T<n>` macro of your own (not INDX's stock `CHANGE_TOOL TOOL=<n>`) can't follow a mapping, so INDX then prints as numbered and says so.

Off: `INDX_REMAP ENABLE=0` (saved). `INDX_REMAP` on its own shows the settings and the current print's mapping.

## Spool Join

Not tested on a printer yet: the spool join is new in this beta and needs runout sensors. Tell us how it goes.

With a runout sensor for each tool's filament, INDX keeps printing when a spool runs out, as long as another loaded tool holds the same filament (same material and nozzle size, both colors recorded and close).

- **The empty tool is on the head and printing:** INDX switches right away. It retracts, changes to the other tool with all the usual checks, heats it, and returns to the point where the print stopped. The print continues from there, mid-line.
- **The empty tool is parked:** its next tool change goes to the other tool.
- **A tool change is running:** INDX finishes the change first. If the empty tool is on the head after it, INDX switches then; if it is in its dock, its next tool change goes to the other tool.
- **The print is paused:** load the spool, or RESUME and INDX switches right after.
- **No tool holds the same filament:** the print pauses, as with any runout. Load the spool, then RESUME.

The other tool picks up where the empty one left off. Every switch is in the console, the notifications and the support log.

Setup, in `printer.cfg`, one sensor per tool that has one:

```
[filament_switch_sensor t0_runout]
switch_pin: <pin>
pause_on_runout: False

[filament_switch_sensor t1_runout]
switch_pin: <pin>
pause_on_runout: False

[indx_remap]
runout_sensors: t0_runout, t1_runout
```

`runout_sensors` lists the sensor names in tool order, T0 first. Leave an empty place for a tool without a sensor: `t0_runout, , t2_runout`. `[filament_motion_sensor]` works too. `pause_on_runout` must be False, or Klipper pauses the print before INDX can switch; INDX says so at start.

Off: `INDX_REMAP JOIN=0` (saved). To report a runout or a reload by hand: `INDX_RUNOUT DOCK=<n>`, or with `PRESENT=1` once the spool is loaded again. A sensor's `runout_gcode` and `insert_gcode` can call it too; what it starts runs right after the command.

Other settings, in `[indx_remap]` in `printer.cfg`:

```
[indx_remap]
#remap: True             the tool mapping at print start
#spool_join: True        the spool join
#join_retract: 0.8       mm the empty tool is retracted before the switch
```

## Tool Mapping and Spool Join (Full Install)

**Tool mapping.** Before anything heats, INDX compares the filament each slicer tool needs (material, color, nozzle size) with what is loaded. When the tools fit in another order than the slicer's, the print waits with a dialog: use INDX's mapping, print as numbered, or cancel. Two slicer tools that want the same filament may share one tool. In a mapped print every slicer tool number follows the mapping (tool changes, `T<n>`, `M104 T<n>`, the print start's lists). Off: `INDX_REMAP ENABLE=0`.

**Spool join.** With a runout sensor per tool (`[indx_remap] runout_sensors:`, the sensors with `pause_on_runout: False`), another tool with the same filament takes over a spool that runs out mid-print, where the print stopped (not tested on a printer yet). Without such a tool the print pauses as with any runout. Off: `INDX_REMAP JOIN=0`.

Both are off with a tool manager such as AFC. Details and setup: [docs/remap.md](remap.md). <!-- EL-PRI-047, EL-PRI-048 -->

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
