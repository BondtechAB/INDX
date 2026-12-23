# Print Start: Priming, the Purge Lane, the Prime Bucket and the Order

What the print start does beyond its settings: priming the tools, the purge lane, using your own purge, the prime bucket, a Z offset for one print and why the print start runs in this order. The settings and the holds are in the [README](../README.md#print-start).

## Contents

- [Priming the Tools](#priming-the-tools)
- [With a Purge Station](#with-a-purge-station)
- [Cold Z Check on the XY Sensor](#cold-z-check-on-the-xy-sensor)
- [Where the Purge Goes](#where-the-purge-goes)
- [Using Your Own Purge Instead](#using-your-own-purge-instead)
- [The Prime Bucket](#the-prime-bucket)
- [A Z Offset for One Print](#a-z-offset-for-one-print)
- [Why This Order](#why-this-order)

## Priming the Tools

The print start primes every tool of the print, not only the first one. `TOOLS=` lists the tools the print uses, and `PRIME_GRID` primes each of them in its own slot (with a purge station, the tools other than the reference tool prime there at their first pickup, see below). <!-- EL-UI-046 -->

Print by layer. By object is not supported with more than one tool: its tool changes travel to the docks at the height of the object being printed, past objects already finished, and the slicer's `TOOLS=` list can leave out tools, which then miss this prime. When the first tool (`TOOL=`) is not in `TOOLS=`, the print start adds it, primes it with the others and says so in the console before anything heats.

| Tool | By default | With **Clean and Z check every tool at print start** on |
|---|---|---|
| The reference tool | Primed, cleaned (`PRIME_CLEAN`) and tapped at the Z homing spot against its saved Z offset. Its tap re-zeroes Z (`ZERO_Z_ACTIVE_TOOL`). | The same; the first tool's tap re-zeroes Z. |
| Every other tool | Only primed: one tap in its slot for plastic on the tip, an old line or a bed that sits high, then its retraction is pushed back and the flow check line runs at the tapped height. No clean, no Z check. | Primed, cleaned and tapped. The print start pauses with a message if it still touches more than 0.15 mm away after an extra clean (a tap that touches lower gets a second tap without a clean: plastic on the tip touches higher, so a clean cannot fix it). |

The setting is in the INDX Suite interface (Settings, Machine, Purge lane and print start), or `INDX_SETTING MACRO=_PRIME_SETTINGS VAR=bed_z_check VALUE=1`. It is off by default.

- **What only priming checks and skips.** Before a tool that is only primed goes down to the bed, it taps once in its slot, as `PRIME_CLEAN` does first. Plastic on the tip holds the print start with a message, an old line in the slot moves it on to an unused slot, and the prime line runs at the tapped height. When the tap reads the lane more than 0.1 mm low, a second one follows at the start of the line ([A Purge Lane That Sits Lower](prime-clean.md#a-purge-lane-that-sits-lower)). It is not compared with the tool's saved Z offset: a tool whose offset is off prints its first layer off by that much, and its tip is not cleaned.
- **The reference tool is not in the print.** The print's first tool takes its place: it is cleaned, Z-checked and re-zeroes Z, and the other tools are only primed.
- **The same distance off again after a clean** means the saved offset is probably off, not the tip. The console says so and the tool is not cleaned again; `CAL_Z` measures it again.
- **Several tools off by about the same amount in the same direction:** one line points at the reference tool's offset or the load cell.
- **The print's first tool** is primed last, so it starts the print full: after its clean and re-zero it gets a short re-prime line at print temperature, and a first tool that is only primed is left full.

- On the first layer, each other tool gets the same line in its own row at its first pickup (`PRINT_TOOLCHANGE`).
- Each prime ends with the tool retracted for its cooldown; these lines refill it. A tool first picked up above the first layer has it pushed back at the end of that change, as after a purge station (on the way back, or over its infill).
- A tool picked up frozen (its latch short of the release) is pushed past the release in the air over its slot before its first tap, whether it is cleaned or only primed. See [Frozen filament and probing](../README.md#frozen-filament-and-probing).

## With a Purge Station

When a purge station extension is installed, ready and also takes the first layer's tool changes, only the reference tool primes, cleans and re-zeroes on the bed. The other tools get no bed prime or bed Z check: each primes in the station at its first pickup (the refill of its retraction, the purge and its flow check). A print that starts with another tool picks it up through the station right after the bed part. With **Clean and Z check every tool at print start** on, every tool primes, cleans and is Z-checked on the bed instead, as without a station.

A tool leaves the station with what the slicer expects at the very end of the tool change: the station's retraction is pushed back, except the slicer's own tool change retraction, which the slicer then deretracts.

- The push back rides on the way back to the print, never at a standstill (that lets the nozzle ooze): on the move past a front purge lane and on a straight move away from the docks in Y at the travel height, as long as the extruder's `max_extrude_cross_section` needs. The nozzle stays retracted by at least the slicer's retraction all along, so nothing comes out on the way.
- Above the first layer the refill instead runs over the incoming tool's own infill, see [The end of a tool change in a print: back over the infill](tool-change-checks.md#the-end-of-a-tool-change-in-a-print-back-over-the-infill).

## Cold Z Check on the XY Sensor

With the inductive XY sensor installed, `CAL_Z` also reads every cold tool on the sensor right after its pickup (one coarse and one slow sample) and saves its height against the reference tool's (`t<n>_sensor_dz`, `sensor_ref_z`, with the Z offsets). In a print that primes tools in a purge station, each such tool's first pickup reads it again on the sensor, still cold, before it heats.

- More than `z_check_limit` (0.10 mm, Settings, Machine, Purge lane and print start, Expert) from the `CAL_Z` reading stops the print, naming the tool and the difference; within it, one console line.
- Not read (one line says why): a warm tool, a tool short of the release (frozen), one without a `CAL_Z` reading.
- The sensor reads metal, so this checks how the nozzle sits on the head (a loose or changed nozzle, a tool not seated right), not plastic on the tip.
- `INDX_STATUS` and the setup guide flag missing readings once the XY step has found the sensor, so the guide runs `CAL_Z` again after it: the Z step stays open until `CAL_Z` with empty, cold tools has recorded them. `CAL_Z_LOADED` heats the tools and does not read them; with filament recorded, the guide says to unload, clean and run `CAL_Z`.

## Where the Purge Goes

The purge happens in a lane of fixed 80 x 3 mm slots (the prime moves are laid out for that size), one per tool of the print, filled from the corner along the edge, then the next 3 mm row inward. A row holds as many slots as fit 80 mm wide along the edge; a one-tool print uses one slot in the corner. Slots where the scanner passes during tool pickups are skipped. At every print start the console says where the lane went and how much of the bed edge to keep free for all your tools: keep that strip free in the slicer.

Each slot holds, left to right: the flow check line (12 mm, the prime), the cleaning blob (4 mm), the coast (up to 20 mm), the cold wipe, and two short re-prime lines (the first tool's after the Z re-zero, and each tool's first-layer re-prime when it is picked up again). A tool that is only primed uses the flow check line's place and nothing else.

### Every Print Starts From the First Slot

- The lane holds a slot for each of your tools plus as many spares as tools (at least two), for an extra clean or a restarted print start. Each print start fills it again from the first slot, so clear the strip between prints.
- Within one print no slot is used twice: every tool's prime, an extra clean (the next free slot) and the restart after a held print start each take a slot that print has not used. The first tool's re-zero line and each tool's first-layer re-prime go into the second half of that tool's own slot, which nothing else uses.
- Unloading, a cold pull and `CAL_Z_LOADED` use the lane too, but leave nothing that changes the next print.
- **Out of slots:** the print is not stopped. The console says so and the print start goes on from the first slot again (not a tool's own slot), on top of that print's own lines, where the Z checks can read high. `INDX_STATUS` shows how many slots the last print start took. For more room, raise `lane_rows` (INDX Suite interface, Settings, Machine, Purge lane and print start, Expert; the default 0 is as deep as your tools and their spares need); that takes more of the bed edge.

### An Old Line Under a Slot

A print started again over a cancelled one's lines, or a strip not cleared, leaves a line where the prime wants to go, and the first height tap in a slot reads high. A tap 0.15 mm or more above the bed (`occupied_mm` in `_PRIME_SETTINGS`), but below what counts as plastic stuck to the nozzle, means an occupied slot, not a dirty tip: INDX moves on to the next slot this print has not used and taps again, at most twice. Still high there, the tip is dirty and the usual cleaning applies. A spot that reads higher than that is compared with the next unused slot: a lump on the bed is skipped, plastic on the nozzle or a bed that sits high holds the print start. See [A Spot That Reads High Hot and Cold](tool-change-checks.md#a-spot-that-reads-high-hot-and-cold). A slot is only skipped while an unused slot stays for every tool still to prime.

### Tool Changes Across a Front Lane

On the first layers, tool changes keep the nozzle at `clear_z` (in `_PRIME_SETTINGS`, 1.7 mm: the cold blob height plus 0.5 mm) or higher while it crosses a front lane. After a prime that went on from a lump on the bed, they cross at least 0.5 mm over that lump for the rest of the print. <!-- EL-DOC-004 --> Dropping to print height at the clearance line in front of the bed, as INDX normally does, would let the slicer's next travel cross the lane's blobs at layer height; `PRINT_TOOLCHANGE` instead moves straight back past the lane before dropping. Each tool gets its first-layer re-prime once, at its first pickup.

### Purge Lane Settings

In `indx.cfg`, in `TOOL_POSITIONS`:

```ini
variable_prime_enabled: True
variable_prime_corner: "front_right"   # front_left, back_right, back_left
variable_prime_bed_size: []            # []: from [stepper_x] / [stepper_y]; or [x, y]
variable_prime_margin_enabled: False   # True: keep the lane prime_margin from the edges
variable_prime_margin: 15              # mm from the bed edges, when enabled
variable_prime_area: []                # or [x_min, y_min, x_max, y_max]
variable_prime_near_print: True        # the lane next to the print when its objects are known
variable_prime_print_gap: 10           # mm between that lane and the print
```

- `prime_bed_size: []` reads the bed from the X and Y axis limits (Y from 0, the docks are in front of that), so any bed works unchanged. Set `[x, y]` if the sheet is smaller than the axis travel.
- `prime_margin_enabled: False` (the default) starts the lane at the bed edge, using the least bed: the purge measures its own heights with the load cell, so the edge, where the mesh does not reach, is fine. `True` keeps it `prime_margin` mm in from the edges, for example when taps at the very edge read wrong, and takes more bed.
- `prime_area: [x_min, y_min, x_max, y_max]` keeps the lane inside that rectangle instead (a clip, a magnet or a sensor on the bed edge); the corner then says where in it the slots start. It must lie on the bed, be at least one slot (80 mm) wide, and deep enough for the slots in rows of 3 mm: an area two slots wide takes 8 slots in 4 rows, 12 mm deep.
- `prime_near_print: True` (the default) puts the lane `prime_print_gap` mm in front of the print for a front corner, or behind it for a back corner, across the print's width (at least two slots), when the gcode defines its objects (`EXCLUDE_OBJECT_DEFINE`, which an adaptive mesh needs too). That shortens the travel to the print and the re-prime lines. If it does not fit there, or the objects are not known, the usual lane is used; `False` always uses it.
- `prime_corner`: front right, the default, keeps the lane away from the tool pickups. `INDX_PRINT_START ... GRID_CORNER=<corner>` changes it for one print.

## Using Your Own Purge Instead

Set `variable_prime_enabled: False` (or `INDX_PRINT_START ... PRIME=0` for one print) to use your own purge, such as a slicer purge line or a wipe tower. `PRIME_GRID` then only picks up and heats the first tool.

You lose what the prime makes possible: the per-tool Z check, the re-zero with the cleaned print tool and the first-layer re-prime. Z stays as `G28` measured it with the reference tool, so the tools' first layers depend on clean tips and up-to-date Z offsets.

## The Prime Bucket

The prime bucket, the first INDX extension, is an example purge station on the dock rail, built like Prusa's CORE One INDX nozzle cleaner with the same silicone V groove and bristles, turned 90 degrees and 80 mm long. The tool purges in the groove, the pellet cools there until the next visit flicks it into the bin, and the bristles scrub the nozzle. Everything goes through the extension API, so INDX works the same without it.

![Line drawing of the prime bucket seen from its open corner and a little above: the printed bin with its upright mounting tab and two slotted holes, the silicone V groove and the silicone bristles drawn in red, and the two calibration Vs in the walls at the far end.](../extensions/prime_bucket/img/prime-bucket-parts.svg)

*The prime bucket station. The red parts are the two silicone parts.*

1. The printed base, the bin.
2. Its mounting tab, with two slotted holes.
3. The silicone V groove.
4. The silicone bristles.
5. The two calibration Vs.

Enabled and calibrated, the bucket takes every tool change of a print, the first layer included, as PrusaSlicer's CORE One INDX tool change G-code does with the wipe tower off. Every tool but the reference tool primes there at its first pickup in the print (see [With a Purge Station](#with-a-purge-station)). G28 with a frozen reference tool purges it there until the latch is past the release (see [Frozen Filament and Probing](../README.md#frozen-filament-and-probing)), and `INDX_LOAD` primes at its purge point.

**Checks and the bin.** Each visit is checked on the load cell: the drag of the eject through the silicone (a bucket that sits too low), the push before the purge (too high) and the flow of the purge (not extruding). A failed visit or a full bin holds the print: the head parks away from the docks, and `RESUME` purges again and goes on. INDX counts and weighs the pellets, warns from 90 % of the bin's capacity and pauses the print when the bin is full. Empty the bin before a print with many tool changes, then run `BUCKET_EMPTIED`. Set `capacity_g` to what the bin holds when it should be emptied (let it fill and weigh it).

**Slicer.** The wipe tower must be off. Add `WIPE_TOWER={if wipe_tower}1{else}0{endif}` to the `INDX_PRINT_START` line: with it, the print start stops before anything heats when the wipe tower is on.

**Hardware, install and calibration** are in the extension's README: [The Hardware](../extensions/prime_bucket/README.md#the-hardware), [Build It](../extensions/prime_bucket/README.md#build-it), [Install](../extensions/prime_bucket/README.md#install-on-a-printer) and [Calibrate](../extensions/prime_bucket/README.md#calibrate). Its settings are under Settings, Extensions, Prime bucket in the INDX Suite interface.

The design and the sequences follow Prusa Research's CORE One INDX nozzle cleaner, used with Prusa's agreement: [Credits](credits.md#credits).

## A Z Offset for One Print

<!-- EL-TC-171 -->
For a first layer that needs to sit a little higher or lower with one material or one plate, add `Z_ADJUST=<mm>` to the `INDX_PRINT_START` line (+ is higher, from -0.5 to +0.5 mm).

- It applies to every tool of that print, from the print start's `G28` on: each pickup, a `G28` in the print, the print start re-zero, the trim commands and a redo after `RESUME`.
- It is never saved, and it belongs to the print it was set in. `INDX_PRINT_END`, a cancel through `_INDX_CANCEL_HOOK` and the next `INDX_PRINT_START` take it out of the live offset; a restart forgets it. A print that ends any other way (an error, a cancel without the hook, a print end of your own without the line below) leaves it in the live offset until INDX next applies one, never saved, and it never applies in another print: the next print's first Z offset leaves it out and one console line says so.
- It survives a pause and `RESUME`, on the full install and on INDX Macros.
- Your babysteps during the print still work as before: the next tool change carries them into the first-layer trim (`global_z_offset`) and saves them. The print's own offset is never part of that.
- Outside -0.5 to +0.5 mm, or not a number, the print start stops before anything heats or moves and says why. An empty value counts as 0.

**PrusaSlicer, per material** (Printer settings, Custom G-code, Start G-code), at the end of the `INDX_PRINT_START` line:

```gcode
 Z_ADJUST={if filament_type[initial_tool]=="PETG"}0.03{else}0{endif}
```

**OrcaSlicer, per plate** (Printer settings, Machine G-code, Machine start G-code), at the end of the `INDX_PRINT_START` line:

```gcode
 Z_ADJUST={if curr_bed_type=="Textured PEI Plate"}-0.04{else}0{endif}
```

The material and plate names must match your slicer's exactly. Neither line has been sliced and printed on an INDX printer yet: check the first print's start line in the G-code file.

**From G-code that runs after the print start**: `INDX_PRINT_Z_ADJUST Z_ADJUST=<mm>`. It replaces the print's own offset (it does not add to it), applies at once to the tool on the head, and is accepted only during a print. On INDX Macros it is refused while the print is paused (`RESUME` would put the old offset back): send it after `RESUME`.

**Per material, in a filament's start G-code.** PrusaSlicer and OrcaSlicer put a filament's start G-code (Filament settings, Custom G-code, Start G-code) after every tool change, not once per print. So `INDX_PRINT_Z_ADJUST` there works per material: each change picks up the next tool with the offset the last material set, and the line right after it sets the one for the material now on the head, at once. Give every filament a line, `INDX_PRINT_Z_ADJUST Z_ADJUST=0` for the ones without an offset, or a material that needs none keeps the last one's. Your babysteps are still carried and saved at each change; the per-material offsets never are.

```gcode
INDX_PRINT_Z_ADJUST Z_ADJUST=0.03
```

**A print end of your own.** `INDX_PRINT_END` ends the offset. A print end or cancel macro that does not call it sends `INDX_PRINT_Z_ADJUST CLEAR=1`, as the [Voron example](../examples/voron-2.4/print_start_end.cfg) does. Anywhere in the macro works, inside a `SAVE_GCODE_STATE` and `RESTORE_GCODE_STATE` pair too, and so do those lines on separate lines of the slicer's end G-code: the offset ends at once, stays in the live offset (never saved) until the print has ended, and comes out within a few seconds after that, so no restore in the print end can bring it back. `CLEAR=1` is for the print's end; to drop the offset in the middle of a print, send `INDX_PRINT_Z_ADJUST Z_ADJUST=0`. Only a `RESTORE_GCODE_STATE` of a state saved during the print, sent later as its own command, puts that print's offsets back; the next tool change then takes the difference for a babystep and saves it.

**A file continued with `M24` after an error** counts as a new print (Klipper starts the print's clock again): its first Z offset leaves the print's own offset out, with one console line. Send `INDX_PRINT_Z_ADJUST` again if the rest of that file needs it.

While a print's own offset is active, change the Z offset with babysteps (the interface's buttons) or INDX's commands, not with an absolute `SET_GCODE_OFFSET Z=`: INDX cannot tell how much of that value is the print's own, and a following `SYNC_GLOBAL_Z` saves a wrong trim.

**Do not** put `SET_GCODE_OFFSET Z_ADJUST=` in the start G-code. INDX cannot tell it from a babystep, so the next tool change saves it into the first-layer trim, and the next print adds it again. The console line that reports a carried babystep says so.

## Why This Order

- The bed is heated and soaked before G28, so Z is homed on the bed as it will print.
- The reference tool is cleaned on the bed before the last Z home before the mesh: the `G28 Z` after the levelling when one runs, otherwise the first `G28`, never the `G28` before a levelling (the gantry is level for the clean's taps). With a levelling and no Z home after it (`rehome_z` off), a `G28 Z` follows only when the reference tool needs the clean. The clean flags the tool clean, so it runs once (see [G28 with a Loaded Reference Tool](tool-change-checks.md#g28-with-a-loaded-reference-tool)).
- The mesh runs before priming, while the nozzles are cold: an induction-heated nozzle disturbs the scanner, and a nozzle that has just primed warms the scanner and shifts its reading.
- The mesh belongs to its print: the print end clears it, and so does a cancel (`_INDX_CANCEL_HOOK`), so an adaptive mesh of a cancelled print does not stay active under what you do on the bed next. <!-- EL-PRI-059 -->
- Z is re-zeroed with the cleaned reference tool (with every tool cleaned: the first tool), at the same spot and in the same condition (clean tip, 70 °C) as its saved offset (see [ZERO_Z_ACTIVE_TOOL](../README.md#zero_z_active_tool)).
- With every tool cleaned, the other tools are only checked, not re-zeroed: on a soaked bed a clean tool lands close to its saved offset, so a clearly larger difference means a dirty tip or a wrong offset. <!-- EL-DOC-005 -->

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
