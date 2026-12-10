# Using INDX Every Day

A short everyday guide: loading filament, the filament path, tool changes from the console, and the slicer. Each part links to the section that has the detail.

## Contents

- [Loading Filament](#loading-filament)
  - [Where the Load Purges](#where-the-load-purges)
- [The Filament Path](#the-filament-path)
- [Tool Changes](#tool-changes)
- [Priming Before a Print](#priming-before-a-print)
- [Slicer Setup](#slicer-setup)
  - [The G-Code for PrusaSlicer and OrcaSlicer](#the-g-code-for-prusaslicer-and-orcaslicer)

## Loading Filament

Load by detection: INDX feeds until the filament reaches the melt zone, then primes and shapes the tip. The commands and what they do are in [Loading Filament](../README.md#loading-filament).

| Where the tool is | How |
|---|---|
| In its dock, several tools at once (recommended) | Push the filament into each tool until it stops at the extruder gears, not past them, then `INDX_LOAD_ALL` (or Load Several Tools on the Filament card of the INDX Suite interface). See [Several Tools at Once](../README.md#several-tools-at-once). |
| On the head, one tool | `INDX_LOAD TOOL=<n>`: INDX picks the tool up first, then asks you to push the filament in. See [One Tool at a Time](../README.md#one-tool-at-a-time). |
| Off the printer, on the bench | Load it by hand, put it in its dock, then record what is in it: `INDX_SET_MATERIAL TOOL=<n> TYPE=<material>` (or Tool properties on the Tools tab). A tool with filament at its gears that INDX has recorded empty can stop its pickup with an over-force stop ([A Pickup Fails the Seat Check](troubleshooting.md#a-pickup-fails-the-seat-check)). Filament cold in its nozzle makes the next pickup lock short of the release; that is normal ([Frozen Pickups Are Normal](beta-known-issues.md#frozen-pickups-are-normal)). |

Your printer, the spool positions and what you prefer decide which suits you.

`LOAD_FILAMENT TOOL=<n> TYPE=<material>` is the load underneath: it picks the tool up, records the filament for the heater safety model, heats, feeds and primes. `TEMP=` overrides the preset temperature; `MEASURE=1` measures the filament's heat capacity while loading instead of taking the preset's; it is applied at once and recorded for that tool, with no `SAVE_CONFIG` ([Filament Heat Capacity](first-startup.md#filament-heat-capacity)). It needs a heater model (the setup measures it, `INDX_CAL_HEATER`).

A material without a preset (PVA, BVOH, HIPS and others) loads with its temperature given: `LOAD_FILAMENT TOOL=<n> TYPE=PVA TEMP=<C>` (or `INDX_LOAD` the same way). The tool then carries that material for the print check. What a preset would add is assumed, and the console says so: for the heater safety model the density and heat capacity of the preset that takes the least heat (so the model never expects the nozzle cooler than for a known material), the default tip forming and feed speed, and the PLA purge length at the prime bucket. Add `MEASURE=1` to measure its heat capacity instead. To pick it in the INDX Suite interface before a tool carries it, or for values of its own, add it as a preset (Settings, or `INDX_FILAMENT_PRESET NAME=PVA TEMP= DENSITY= HC=`). <!-- EL-CAL-024 -->

`INDX_LOAD` and the other loads run that load through an inner macro of INDX's own, so a `LOAD_FILAMENT` macro in your `printer.cfg` does not replace them ([A Macro of Your Own Has an INDX Macro's Name](troubleshooting.md#a-macro-of-your-own-has-an-indx-macros-name)).

**A tool that already holds filament.** A load is for an empty tool. When the tool has a material recorded, `INDX_LOAD` asks before anything moves: **Unload T<n> first**, or **Load anyway** when that filament is out already (pulled out by hand) or ran out and the new one is pushed in behind it. `LOAD_FILAMENT` refuses such a tool with "a load is for an empty tool" and loads it with `RELOAD=1`; `MEASURE=1` is not refused. Load several tools names those tools in its dialog before it starts. INDX goes by what is recorded, not by what is in the tool: a tool recorded empty that has filament in it is loaded as an empty one. <!-- EL-SET-096 -->

**Stopping a load.** With the full install, `INDX_STOP` (Stop the calibration, heater off in the INDX Suite interface) ends a load that is running. Where it ends depends on how far the load is:

| The load is | What a stop does |
|---|---|
| Picking the tool up | The pickup finishes, then the load ends before anything heats. |
| Heating | The wait ends and nothing is fed. A Kalico that cannot interrupt a wait finishes the heat-up first, then feeds nothing. |
| Feeding | No more filament is planned. The feed Klipper had already planned still runs, a few seconds, and the console says how much at most. The filament is then somewhere between the gears and the nozzle. |
| Forming the tip (the filament is in) | The load finishes, with its filament recorded. In Load several tools the run ends there, before the next tool's pickup. |

A load that was ended leaves the tool on the head with no material recorded, and the heater goes off as `INDX_STOP` runs. After a stop in the feed, `INDX_UNLOAD TOOL=<n>` takes the filament out and `INDX_LOAD TOOL=<n>` loads again. The stop has to come from the console, the INDX Suite interface or a screen. Sent from the printer's own LCD menu, or with INDX Macros, it waits until the load is over, as any command does. In a print or a pause `INDX_STOP` ends nothing: use Cancel. Emergency stop halts Klipper at once. See [A Load Was Stopped or Refused](troubleshooting.md#a-load-was-stopped-or-refused).

The built-in materials are `PLA`, `PETG`, `ABS`, `ASA`, `PA`, `PC` and `TPU`. `INDX_FILAMENT_PRESET` adds or changes one (temperature, density, heat capacity, the load feed speed and the tip forming values), and keeps it across updates with the other interface settings. `TPU` feeds at 2 mm/s so the soft filament does not buckle; change it with `INDX_FILAMENT_PRESET NAME=TPU SPEED=<mm/s>`.

**Unloading.** `INDX_UNLOAD TOOL=<n>` picks the tool up, heats it over its purge lane slot, forms the tip and pulls the filament out of the gears, heater off; then you pull it out by hand. `INDX_UNLOAD TOOLS=all` (or `TOOLS=1,3`) does every tool with filament recorded, one after the other, after one question: once you have pulled a tool's filament out, its dialog's button starts the next one, with the count so far ("T3 unloaded, 2 of 3"). Stop here, or `INDX_STOP`, ends it; the tools not reached stay loaded. In the INDX Suite interface: Unload all on the Filament card, shown with two or more tools loaded, and Unload marked tools beside Load marked tools, which unloads only the tools you marked. <!-- EL-SET-079 -->

### Where the Load Purges

A load pushes out about 50 mm of filament after the filament reaches the melt zone (the prime and what the firmware still feeds while it stops), a pile about 12 mm across on the bed. Where it lands:

| The printer has | Where each load purges |
|---|---|
| A purge station with a load spot (the [prime bucket](../extensions/prime_bucket/README.md), or an extension of your own with `load_enter`) | At the station's load spot. The reference tool loads over its purge lane slot instead while INDX cleans it on the bed before a Z home ([G28 with a Loaded Reference Tool](tool-change-checks.md#g28-with-a-loaded-reference-tool)). |
| No purge station | In front of the tool's own dock: at the dock's X, 15 mm out from the clearance line on the print side, and further onto the bed when the bed starts further out, 5 mm above the bed. Each tool has its own spot, so two tools never purge onto the same pile, and a tool loaded again purges on its own spot. |

The spot keeps clear of the line the head travels along between the docks, and INDX lifts off the pile before it moves on. Remove the piles before the next print: a tool change near the first layer runs low and can catch one. When the spot in front of a dock is not over the bed (a dock beside the bed, a bed that ends short of it), that load purges over its purge lane slot as before, or where the head is with the purge lane off, and the console says so in red. <!-- EL-SET-097 -->

## The Filament Path

How the filament gets from the spool to the tool depends on your printer: Bowden tubes from a spool holder to the docks, or a spool close by feeding straight in. INDX sets no limit on the tube length for standard materials.

**PTFE tube management.** With four or more tools, manage the tubes. Loose tubes move during printing and can knock into each other or into docked tools, and can push a tool out of its dock in the middle of a print. That can badly damage the head, the tool or the dock. Two ways work well:

- **Clip the tubes together:** bundle them and clip them at intervals, so they move as one.
- **Mount them along the top inside the printer:** route and fix the tubes along the frame, out of the motion path. Make them long enough to reach every corner of the build area without pulling on the head: a tube that is too short pulls on the head as it moves, which can spoil the print or make tool changes fail.

Either way the tubes no longer reach the docked tools. With four or more tools, do not leave them loose.

**Flexible filaments (TPU and similar).** Keep the path as short as you can: flexible filament buckles in a long Bowden path instead of feeding. Feed it straight into the tool where possible, or through a very short, straight tube, with no sharp bends. INDX does not cold pull flexible filament (`INDX_COLD_PULL` refuses it).

## Tool Changes

In a print the slicer's tool change G-code changes tools (`PRINT_TOOLCHANGE`, see [Slicer Setup](#slicer-setup)). From the console, `T0`, `T1`, `T2` and so on change to that tool; each calls `CHANGE_TOOL TOOL=<n>`, which parks the tool on the head and picks up the new one.

```gcode
T0  ; change to tool 0
T1  ; change to tool 1
PARK_TOOL  ; park the tool on the head, the head stays empty
```

In the INDX Suite interface, the Tools tab has a tile per dock: Pick up on a docked tool changes to it, Park on the tool on the head parks it, and Load, Unload and Tool properties are there too. With the head empty, Seated records a tool you put on the head by hand (it asks first; nothing moves). A new tool (New tool in Tool properties, `INDX_TOOL_NEW`, or a new dock) starts unloaded: recorded empty, with no material, until you load it or record what is in it. <!-- EL-SET-098 -->

Each heated tool's tile says which heater model it runs on: its own, with the day it was calibrated, or its nozzle kind's. Heater model runs `INDX_CAL_HEATER TOOL=<n>` for that tool: it asks first, fetches the tool like Load does, and heats the nozzle in the air. It measures an empty tool, so on a tool with filament the button waits until you unload it, and a print locks it like the other calibrations. The result becomes the tool's own model and goes with it into the tool library and any dock. See [One Heater Model per Nozzle Kind](first-startup.md#one-heater-model-per-nozzle-kind). <!-- EL-UI-048 -->

![The Tools card on the Tools tab of the INDX Suite interface: a tile per dock, T0 to T3, every tool docked, each with its color, its name, nozzle size and material, the filament used and the tool changes so far, Tip clean, Tool properties and the buttons Pick up, Seated, Load and Unload. T0 is marked Reference; T1 to T3 show their offsets. Below them, Add dock T4.](img/page-tools-card.png)

*The Tools card of a printer that is set up and idle, every tool in its dock. Example values, not from a printer.*

Mainsail and Fluidd show the `T<n>` macros as tool buttons and mark the tool INDX has on the head. With the full install there is a `T<n>` for every dock counted. With INDX Macros, `indx.cfg` has `T0` to `T3`; add one per extra dock the same way, with `variable_active: False`, so it shows as active when its tool is on the head:

```ini
[gcode_macro T4]
description: Change to T4 (CHANGE_TOOL TOOL=4)
variable_active: False
gcode: CHANGE_TOOL TOOL=4
```

What a tool change checks, and what to do when one stops: [Tool Changes and Their Checks](../README.md#tool-changes-and-their-checks).

**Never pull a tool off the head while its nozzle is heating.** Taken off with the induction coil on, the INDX board's firmware crashes, and Klipper needs a `FIRMWARE_RESTART` before the printer can be used again. Take a tool off with `INDX_RELEASE_TOOL_BY_HAND`: it cools a hot nozzle to 70 °C before the latch opens ([Taking a Tool Off by Hand](by-hand.md#taking-a-tool-off-by-hand)).

## Priming Before a Print

Prime every nozzle before it prints: it builds pressure in the nozzle and purges filament that has sat idle. `INDX_PRINT_START` does this by itself: it primes each tool of the print in its own slot of the purge lane on the bed edge. See [Print Start](../README.md#print-start) and [Priming the Tools](print-start.md#priming-the-tools). To use a purge of your own instead (a slicer purge line, a wipe tower), see [Using Your Own Purge Instead](print-start.md#using-your-own-purge-instead).

## Slicer Setup

With the full install, every slicer setting, and the start, tool change and end G-code with your tool count, bed and tools filled in, are on the Print tab of the INDX Suite interface for PrusaSlicer and OrcaSlicer ([Slicer Setup](../README.md#slicer-setup)). Paste them from there. With INDX Macros, copy the G-code from [The G-Code for PrusaSlicer and OrcaSlicer](#the-g-code-for-prusaslicer-and-orcaslicer) below. In short:

- One extruder per dock; Single Extruder Multi Material off. That mode is for one nozzle fed with several filaments: with it on, the slicer does not send the `T0`, `T1` commands of a tool changer.
- The tool change G-code calls `PRINT_TOOLCHANGE`, with the incoming tool's temperature, whether the wipe tower is on, and the retractions. Its `T` line stays last.
- The wipe tower on, unless the printer has a purge station. Keep its purge small: each tool has its own nozzle, so there is no color to flush.
- No standby temperatures and no ooze prevention ([No Preheat, No Standby Temperatures](temperature-and-speed.md#no-preheat-no-standby-temperatures)).
- Print by layer: by object (OrcaSlicer's Print sequence, PrusaSlicer's Complete individual objects) is not supported with more than one tool. Its tool changes travel to the docks at the height of the object being printed, past objects already finished, which the head can hit. The slicer's list of the tools in use (`TOOLS=`) can also leave out tools, so a tool may miss the bed prime and the print check. When the first tool is not in that list, the print start adds it and says so in the console.

### The G-Code for PrusaSlicer and OrcaSlicer

With the full install, the Print tab of the INDX Suite interface generates the same G-code with this printer's tool count filled in, and lists every other slicer setting with the reason for it. INDX Macros has no INDX Suite interface, so the blocks are here, as the Print tab shows them for 4 tools (its own content is in `web/js/slicer-content.js`).

**Your tool count.** The start G-code has one entry per tool in each of `TOOLS=`, `TEMPS=`, `MATERIALS=`, `NOZZLES=` and `FLOWS=`, for tools 0 to 3 below. With another number of tools, add or remove entries the same way, so each list runs from 0 to your last tool. The tool change and end G-code are the same for any tool count.

#### PrusaSlicer

Switch PrusaSlicer to Expert mode (top right) to see every setting below. In Printer settings, Custom G-code, Start G-Code options, Emit temperature commands automatically (Expert mode): Off. INDX heats the bed and each tool itself. Left on, PrusaSlicer heats the bed and every tool before INDX_PRINT_START, so the print check runs after heating and a cold bed looks already soaked.

**Printer settings, Custom G-code, Start G-code:**

```gcode
INDX_PRINT_START BED={first_layer_bed_temperature[initial_tool]} EXTRUDER={first_layer_temperature[initial_tool]} TOOL=[initial_tool] TOOLS={if is_extruder_used[0]}0,{endif}{if is_extruder_used[1]}1,{endif}{if is_extruder_used[2]}2,{endif}{if is_extruder_used[3]}3,{endif} TEMPS={first_layer_temperature[0]},{first_layer_temperature[1]},{first_layer_temperature[2]},{first_layer_temperature[3]} MATERIALS={filament_type[0]},{filament_type[1]},{filament_type[2]},{filament_type[3]} NOZZLES={nozzle_diameter[0]},{nozzle_diameter[1]},{nozzle_diameter[2]},{nozzle_diameter[3]} FLOWS={extrusion_multiplier[0]},{extrusion_multiplier[1]},{extrusion_multiplier[2]},{extrusion_multiplier[3]}
```

**Printer settings, Custom G-code, Tool change G-code:**

```gcode
{if layer_num >= 0 and not wipe_tower}{if is_nil(filament_retract_length_toolchange[next_extruder])}{e_retracted[next_extruder] = retract_length_toolchange[next_extruder]}{else}{e_retracted[next_extruder] = filament_retract_length_toolchange[next_extruder]}{endif}{endif}
PRINT_TOOLCHANGE NEXT=[next_extruder] TEMP={if layer_num == 0}{first_layer_temperature[next_extruder]}{else}{temperature[next_extruder]}{endif} TOWER={if wipe_tower}1{else}0{endif} RETRACT={if is_nil(filament_retract_length_toolchange[next_extruder])}{retract_length_toolchange[next_extruder]}{else}{filament_retract_length_toolchange[next_extruder]}{endif} PREV_RETRACT={if previous_extruder < 0}0{elsif is_nil(filament_retract_length_toolchange[max(previous_extruder, 0)])}{retract_length_toolchange[max(previous_extruder, 0)]}{else}{filament_retract_length_toolchange[max(previous_extruder, 0)]}{endif} LAYER=[layer_num] MAXVOL={filament_max_volumetric_speed[next_extruder]} FLEX={if filament_type[next_extruder] == "FLEX" or filament_type[next_extruder] == "TPU"}1{else}0{endif}{if layer_num >= 0 and not wipe_tower} DERETRACT={e_retracted[next_extruder]}{endif}
T[next_extruder]
```

**Printer settings, Custom G-code, End G-code:**

```gcode
INDX_PRINT_END RETRACT={if is_nil(filament_retract_length_toolchange[current_extruder])}{retract_length_toolchange[current_extruder]}{else}{filament_retract_length_toolchange[current_extruder]}{endif} RETRACTED={if is_nil(filament_retract_length[current_extruder])}{retract_length[current_extruder]}{else}{filament_retract_length[current_extruder]}{endif}
```

#### OrcaSlicer

Not yet tested on a printer. The OrcaSlicer G-code here is checked against OrcaSlicer 2.4.2, but it has not been sliced and printed on an INDX printer yet. If slicing fails or a print does something unexpected, please tell us on the Bondtech Discord.

Turn on Advanced in each settings tab to see every setting below. In Printer settings, Basic information, G-code flavor: Klipper. With Klipper, OrcaSlicer heats nothing before the start G-code: INDX_PRINT_START does all the heating.

**Printer settings, Machine G-code, Machine start G-code:**

```gcode
INDX_PRINT_START BED=[bed_temperature_initial_layer_single] EXTRUDER={nozzle_temperature_initial_layer[initial_tool]} TOOL=[initial_tool] TOOLS={if is_extruder_used[0]}0,{endif}{if is_extruder_used[1]}1,{endif}{if is_extruder_used[2]}2,{endif}{if is_extruder_used[3]}3,{endif} TEMPS={nozzle_temperature_initial_layer[0]},{nozzle_temperature_initial_layer[1]},{nozzle_temperature_initial_layer[2]},{nozzle_temperature_initial_layer[3]} MATERIALS={filament_type[0]},{filament_type[1]},{filament_type[2]},{filament_type[3]} NOZZLES={nozzle_diameter[0]},{nozzle_diameter[1]},{nozzle_diameter[2]},{nozzle_diameter[3]} FLOWS={filament_flow_ratio[0]},{filament_flow_ratio[1]},{filament_flow_ratio[2]},{filament_flow_ratio[3]}
```

**Printer settings, Machine G-code, Change filament G-code:**

```gcode
PRINT_TOOLCHANGE NEXT=[next_extruder] TEMP={if layer_num == 0}{nozzle_temperature_initial_layer[next_extruder]}{else}{nozzle_temperature[next_extruder]}{endif} TOWER={if enable_prime_tower}1{else}0{endif} RETRACT={retract_length_toolchange[next_extruder]} PREV_RETRACT={if previous_extruder < 0}0{else}{retract_length_toolchange[max(previous_extruder, 0)]}{endif} LAYER=[layer_num] MAXVOL={filament_max_volumetric_speed[next_extruder]} FLEX={if filament_type[next_extruder] == "FLEX" or filament_type[next_extruder] == "TPU"}1{else}0{endif}
T[next_extruder]
```

**Printer settings, Machine G-code, Machine end G-code:**

```gcode
INDX_PRINT_END RETRACT={retract_length_toolchange[current_extruder]} RETRACTED={retraction_length[current_extruder]}
```

#### What the Blocks Do

- **Start:** `INDX_PRINT_START` gets the bed temperature, the first tool, every tool the print uses with its temperature, and the materials and nozzle sizes for the print check. The slicer heats nothing before it: INDX heats the bed and picks up the first tool itself. What it does on your printer (leveling, mesh, soak) is set with `INDX_PRINT_SETUP` ([Print Start](../README.md#print-start)).
- **Tool change:** `PRINT_TOOLCHANGE` parks the tool, picks up the next one and heats it to `TEMP=`. `RETRACT` and `PREV_RETRACT` are the two tools' tool change retraction, so INDX refills each tool by what it was retracted; `TOWER` says whether the wipe tower is on. In PrusaSlicer the first line makes the slicer deretract the incoming tool at its first print move and `DERETRACT` tells INDX that amount (not with the wipe tower on); OrcaSlicer has no such line, so INDX refills the tool by `PREV_RETRACT` itself. The `T` line must stay last: without it the slicer adds its own `T` command after this G-code.
- **End:** `INDX_PRINT_END` tops up the last tool's retraction to its tool change retraction and records it, so the next print start refills it exactly, turns the heaters off and moves the head away from the docks.

### OrcaSlicer: Tool Changes That Heat to the Filament's Maximum

If tool changes heat to the filament's maximum temperature, the tool change G-code is not the cause. Check **Enable tower interface features** in the print settings. When it is on, OrcaSlicer overrides the incoming filament's temperature on prime tower interface layers, where two materials meet, with that filament's **Interface layer print temperature**. That setting defaults to `-1`, which OrcaSlicer's own tooltip explains as "use max recommended nozzle temperature", so every tool change on an interface layer heats to the filament's maximum, by design.

Fix it in the slicer: give **Interface layer print temperature** a real value on each filament, or turn **Enable tower interface features** off again. It is off by default, so if you have not touched it this does not apply to you. OrcaSlicer applies the override after it fills in the G-code, so no change to the tool change G-code avoids it.

### Other Slicers

Any slicer that writes multi-tool G-code (`T0`, `T1`, `T2`...) can drive INDX: a `T<n>` line runs that tool's macro. The Print tab has tested G-code for PrusaSlicer and OrcaSlicer only. With another slicer, plain `T<n>` lines change tools but miss what `PRINT_TOOLCHANGE` adds (the incoming tool's own temperature, the first-layer prime in the tool's purge lane slot, the retraction refill and the wipe tower flag), and the start and end G-code must call `INDX_PRINT_START` and `INDX_PRINT_END` as in the blocks above.

- **SuperSlicer** uses the same template engine and variable names as PrusaSlicer. The PrusaSlicer tool change G-code of the Print tab has not been tried in it.
- **Cura** (not verified with INDX; ask on the [Bondtech Discord](https://discord.gg/XDX9jDXN6e) if you run into problems). Cura writes the `T<n>` command itself at each tool change and runs a start and end G-code per extruder, so there is no single tool change G-code field.
  1. In **Settings, Printer, Manage Printers, Machine Settings**, set **Number of Extruders** to your tool count. Cura then writes `T0`, `T1`... at each tool change.
  2. Turn on **Prime Tower** (search "prime tower" in the print settings), Cura's wipe tower. Cura moves to it and purges the freshly heated tool itself.
  3. In **Machine Settings**, on each extruder's tab, add to its **Extruder Start G-code** (it runs every time that tool becomes active):

  ```gcode
  M104 S{material_print_temperature}
  TEMPERATURE_WAIT SENSOR=extruder MINIMUM={material_print_temperature}
  ```

  Cura's start and end G-code does not support arithmetic in placeholders (`{material_print_temperature - 5}` does not work), so use the bare target. Do not set a per-extruder **Standby Temperature**.

  A plain `T<n>` heats the incoming tool to the outgoing tool's target at its pickup (as `CHANGE_TOOL` without `TEMP=` does). With tools at different temperatures, a tool that follows a hotter one is then already above its own target, and waiting on `MINIMUM` lets it print before it has cooled. This route has not been checked with INDX Suite.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
