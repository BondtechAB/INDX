# Park Cooling: Cool a Parked Tool's Nozzle

On by default: `_INDX_PARK_COOL.enabled` (Settings, Machine, Park cooling); a saved `INDX_SETTING` override still wins.

## Modes

- `mode: blast` (default). The part fan at full speed for 5 s regardless of filament: after that the nozzle pretty much stops oozing. The fan blows for `blast_s` (5 s), then goes back to its speed and settles (`settle_ms`). When the blast starts is `blast_start`: `heater_off` (default) turns the fan to full speed at the park's heater off, right after the Z hop and before the travel to the dock, and `blast_s` counts from there; the dock (or station) then waits only what is left of it, if anything, so a change with a long travel to its dock loses no time at all to the blast. The speed put back after it is the one read at the heater off. `dock` starts the blast in the dock: on arrival, right after the park check's seated reading and before the magnet, so the magnet, the unlock dance and the open run under it and only the rest is waited right before the peel (at a station: the whole blast there). With the fast tool changes (`[indx_tc_fast]`, no drain at the heater off) the fan, like the heater off, follows the queued moves; a slicer `M106` sent just before the change may then not be the speed put back. Material, Tg, chamber and temperature targets are not read. A nozzle under `blast_min_c` (80 °C) is skipped, so parks of cold tools (homing, setup) do not wait. The support log event carries `mode: blast`.
- `fan_pct` (default 100): the part fan's speed while it cools, 10 to 100 %, in both modes (Settings, Machine, Park cooling, "Fan speed while it cools"). It is never slower than the fan was running before the park. A lower speed cools less in a blast and takes longer to a temperature target, up to `max_s`.
- `mode: target`. The temperature target mode described below (fraction, tg_above, min_above, chamber, sensor, max_s).

## Why

A tool parked straight from print temperature keeps that heat in its dock. It flows up into the cold end and the filament (heat creep), the nozzle oozes, and filament that softens at the gears can come loose. Taking most of the heat off right at the park reduces all three. It costs time at every tool change: the temperature target mode about 10 to 20 s, the blast mode (the default) about 6 s.

## Where the Cooling Happens

The park turns the heater off at its start, after the Z hop and before any dock approach (`M104 S0` after `M400`, or `INDX_HEATER_OFF_AT_END` with the fast tool changes). Then it travels out to the clearance line, along X, in to the approach point, takes the park check's "seated" load cell reading, goes onto the magnet, runs the unlock dance and opens the latch (the tool is now in its dock), peels away (`_LINEAR_EXIT`), takes the park check's reading of the empty head, and homes the latch.

### In the Dock (Default, `where: dock`)

The wait sits between the latch open in the dock and the peel, but the dock steps never wait for the fan: the unlock dance and the open run while it cools. The fan is on before the head reaches the magnet, and the head only stands still for what is left, right before the peel. The order in the dock:

1. The heater off, then (`blast_start: heater_off`, the default) the fan at full speed, then the travel to the approach point in front of the dock.
2. The park check's seated reading at the approach point (150 ms, drain, read).
3. `blast_start: dock` or `mode: target`: the fan at full speed now, on arrival (`_INDX_PARK_BLAST_START`), after the seated reading.
4. Onto the magnet, the unlock dance, the latch open: all with the fan blowing.
5. Right before the peel (`_INDX_PARK_COOL_WAIT EARLY=1`): the drain the dance ends with anyway, then what is left of `blast_s` counted from the fan on (blast), or the 0.5 s steps until the target with `max_s` counted from the fan on (target); often nothing is left. The record, then the fan back to its speed before the park.
6. With the park check: `settle_ms`, still in the dock, then the peel. Without it (race mode, `CHECK=0`) no settle: nothing reads after the exit.
7. The peel and the exit (`_LINEAR_EXIT`), 250 ms, the park check's empty-head reading, the latch homing.

Why the readings sit where they do:

- The empty-head reading after the exit is the one that needs the fan back: it is the park check's second reading and, in a tool change, the empty-head reference of the pickup that follows (its seat check). So the fan goes back and settles before the peel, and that reading runs under the same conditions as without park cooling. The settle stays in the dock before the peel rather than after the exit: the time from the fan back to the reading is the same as without park cooling (settle, exit, 250 ms); only the dock steps before it run under the fan.
- The seated reading at the approach point is not moved. With `blast_start: dock` and target mode the fan goes on right after it, so it reads with the fan as the print left it, like the empty one. With `blast_start: heater_off` (the default) the fan is already at full speed there: the park check compares a full-fan seated reading with an empty reading under the print's fan. Taking the seated reading with the fan back would need the blast stopped and settled at the approach point (a standstill with the fan off, which the park otherwise does not have), and an empty reading under full fan would spoil the pickup's empty reference, so neither is done. The park check's margin is large (370 g against a released tool's preload, about 1000 to 2300 g in real grams).
- Never over the print, and nothing can ooze onto the part.
- The latch is open and the tool is in its dock during the wait: the "never enter a dock with the latch closed" rule is untouched; the head simply stays where the dance left it.
- A tool recorded with its latch open stops in front of the dock before the magnet: the fan is not turned on at the dock arrival then.
- With the fast tool changes, `INDX_TMC_AT` (the stealthChop switch for the latch homing) stays right before `_LINEAR_EXIT`, after the cooling, so its 300 ms settle still passes during the exit.

### At a Station (Option, `where: station`)

Machines with a spot for it (an ooze stopper, part of a purge station) can cool there instead, with the tool still on the head, before it goes to its dock. The spot is `station_x`, `station_y`, `station_z` (Settings, Machine, Park cooling; `station_z` below 0 means not set), or per tool with `INDX_SET_PARK_STATION TOOL=n X= Y= Z=` (or `HERE=1`), kept in `indx_park_station`. Coordinates are G-code coordinates; Z with the tool's Z offset as at the park.

Which station (`station`):

- `auto` (default): the first registered station (`[indx_station <name>]`, `klipper_extras/indx_station.py`) that is ready: its `enabled_by` switch on, its `ready_when` saved value present, its origin saved. None ready: the spot below.
- a station's name: that station. Not registered or not ready: the dock, with a console line saying why.
- `spot`: the spot below (`station_x`, `station_y`, `station_z`, or the tool's own from `INDX_SET_PARK_STATION`).

A registered station cools in one of two ways:

- **Its own cooling point.** A station that declares `cool_enter` and `cool_leave` (macros, they go together) gets the head at the clearance line (anywhere along it; the tool locked on the head, the heater off, the G-code XY offset 0 as for the docks, `TOOL=` passed) and takes it along its own safe path to its cooling point; `cool_leave` takes it back to the clearance line. Neither extrudes. INDX checks the station's zone before (`_INDX_STATION_CHECK`, as before every station call) and that the head is back on the clearance line after (`_INDX_STATION_RETURN`).
- **The clearance line in front of it** (the fallback, when it declares none): the nozzle on the clearance line at the middle of the station's zone in X (from its origin, with the tool's XY offset), at the height the park's Z hop left it. Outside the station's frame on the bed side; nothing is entered, so no zone check is needed: the clearance line is the lane every dock approach travels.

A purge station that declares no cooling point uses the fallback. Its inside is a no-go except for its own visit path, and a blast at full part fan right at its entry can blow cooling purge out of it; in front of it, on the clearance line, the nozzle is outside its frame on the bed side.

Stations sit behind the clearance line on the dock side, like the docks, never in the print area. The travel is a dock approach: out to the clearance line (`_INDX_TO_LANE`), along it in X, straight in Y to the spot, down to its Z, cool, back up to the travel height (the hop, or the spot's Z if higher), straight back out to the clearance line; then the park as before. It can never cross the print. Nothing is extruded at the station (only a purge station's own purge point extrudes, and only when asked).

Every park checks the spot first, and uses the dock instead, with a console line saying why, when:

- no spot is set, or it is outside the axes;
- it is not behind the clearance line on the dock side;
- it is closer than `dock_min_dx` (36 mm, the nozzle camera rule) in X to any dock: the head and the tool on it go in beside the docks, so they keep clear of every dock and docked tool. The station's own Y depth is the user's: the spot is where the nozzle sits, and the station must leave room for the head there.

A tool with its latch locked never comes near a dock's activation line on the way: it stays 36 mm or more from every dock in X.

## The Target

- A known material (the one recorded for the tool, `t<n>_material`): its glass transition plus `tg_above` of it, 20 %. A few percent above Tg is enough to stop heat creep, ooze and loose filament, and stopping there is faster than going lower.
- An unknown material, TPU, PP or an empty tool (no useful Tg): chamber + (1 - `fraction`) x (print temperature - chamber), the share of the heat above the chamber to take off (0.6).
- Never below chamber + `min_above` (25 °C): the fan cannot take the nozzle much below the chamber, and the last degrees take longest.

| Material | Tg | Target |
|---|---|---|
| PLA | 60 | 72 °C |
| PETG, PCTG | 80 | 96 °C |
| ABS | 105 | 126 °C |
| ASA, HIPS | 100 | 120 °C |
| PA (PA6, PA12, CF) | 70 | 84 °C |
| PC | 145 | 174 °C |
| PVA | 75 | 90 °C |
| TPU, PP, unknown or empty | none | the share: 113 °C at 230 °C in a 35 °C chamber |

The material name is matched exactly, then by its first word (PLA-CF, PETG+ to PLA, PETG), then by the longest known name it starts with (PA12 to PA). The table (`materials`) and `tg_above` are settings; the Tg values are typical datasheet values and can be tuned. In a warm chamber `min_above` can decide (PLA in a 60 °C chamber: 85 °C).

With empty tools, targets near 100 °C take about the whole 20 s cap and lower ones (PLA at 72 °C) end at the cap with a notice; `max_s` sets that trade. <!-- EL-DOC-219 -->

| Setting | Default | Meaning |
|---|---|---|
| `fraction` | 0.6 | share of the heat above the chamber to take off |
| `max_s` | 20 s | longest wait; the park goes on when it is up and says how far it got |
| `chamber` | 35 °C | the chamber temperature when no sensor is named |
| `sensor` | "" | a `[temperature_sensor]` or `[heater_generic]` that reads the chamber |
| `min_above` | 25 °C | the target never goes below chamber + this: the fan cannot take the nozzle much below the chamber, and the last degrees take longest |
| `settle_ms` | 1000 ms | after the fan returns to its speed before the park, before the head moves on; in the dock only when the park check reads after the exit |
| `where` | dock | dock or station |
| `station` | auto | which station: auto, a registered station's name, or spot |
| `materials` | PLA 60, PETG 80, PCTG 80, ABS 105, ASA 100, HIPS 100, PA 70, PC 145, PVA 75 | the glass transition per material (C) |
| `tg_above` | 0.2 | a known material is cooled to Tg x (1 + this) |

Examples with the defaults: PETG: 96 °C. ABS: 126 °C. PLA in a 60 °C chamber (sensor): 85 °C (min_above). TPU at 230 °C in a 35 °C chamber: 113 °C (the share).

The print temperature is the heater target when the park starts (read before the heater-off runs), or the nozzle temperature if the heater was already off. A nozzle already under the target is not cooled (a cold tool, a calibration, a test).


## The Part Fan

INDX drives the part fan chosen in the hardware checks (`_INDX_MACHINE.part_fan`, Settings, Machine, Part cooling fan, Part fan name): empty for `[fan]` (`M106`), or the name of a `[fan_generic]`, set with `SET_FAN_SPEED` and read from its status, also when an `M106` macro sits in front of it. Park cooling reads that fan's speed after the drain and puts it back afterwards. With only an `M106` macro and no named fan, the speed cannot be read and is put back to off.

## The Support Log

Each park's cooling is a `park_cool` event in the support log (full install): tool, material, from, target, reached, seconds, whether it reached the target, chamber, where (dock or station). It is written once the wait is over, with the head still standing and nothing queued, before the fan goes back. The same is kept on `_INDX_PARK_COOL.last`.

## Docks With an Ooze Stopper

A dock flagged with one (`t<n>_ooze_stopper`, `INDX_DOCK_STOPPER TOOL=n ON=1`, the Tool library, the setup guide's question after the dock count) gets no park cooling at all: `cool` is false for it whatever `enabled`, `mode`, `where`, `station` and `blast_start` say, so there is no early blast, no dock wait, no station trip and no settle. The park is otherwise unchanged (the seated reading, the dance, the exit, the park check). The console says it once per dock and print (`_INDX_PARK_STOPPER_NOTE`: `INDX_PRINT_START` clears it, and a print duration lower than the last one seen also counts as a new print), and at every park outside a print. Nothing goes to the support log for it (no `park_cool` event); the park check's own `park` event carries the stopper flag. The park check of a stopper dock learns its own normal: [Park check](tool-change-checks.md#park-check).

## Without a Part Cooling Fan

Park cooling is skipped: passive cooling from 240 °C to 117 °C takes minutes per park, too long for every tool change. Part cooling "none" (setup branch), or no part fan at all (no named `[fan_generic]`, no `[fan]`, no `M106` macro): the park runs as without park cooling. All fan use goes through `_INDX_PART_FAN`.

## Speed Modes

- Every mode, race included: park cooling runs when it is on. Race mode keeps its own choices (no park check), and the cooling adds its wait.
- Slow parks (first contact with a new dock, `SLOW=1`): it runs, like any park; the station travel uses `_TC_G0`, so it is slow too.

## Park Cooling

The part fan blows on a parked tool's nozzle so it stops oozing in its dock: less heat creep, ooze and filament coming loose. On by default (Settings, Machine, Park cooling; off with `INDX_SETTING MACRO=_INDX_PARK_COOL VAR=enabled VALUE=0`). More detail: [docs/park-cool.md](park-cool.md).

### How: a Blast or a Target

- **By default, a blast:** the part fan at full speed (or at `fan_pct`, 10 to 100 %, never slower than the print had it) for 5 s (`blast_s`), whatever the filament; after that the nozzle has pretty much stopped oozing. No temperature target, no material lookup. A nozzle under 80 °C (`blast_min_c`, a tool never heated) is not blasted. The blast starts when the heater turns off at the start of the park (`blast_start: heater_off`), so it runs during the travel and the dock waits only what is left of the 5 s; `blast_start: dock` starts it on arrival at the dock instead.
- **Or to a temperature target** (`mode: target`): the fan runs until the nozzle is down to a target from its material and the chamber, for at most 20 s (`max_s`); the park goes on when that is up and says how far it got. These settings apply only in target mode:
  - A known material (the one recorded for the tool, `t<n>_material`) cools to its glass transition (Tg) x (1 + `tg_above`), 0.2 by default: PETG (Tg 80 °C) to 96 °C, PC (Tg 145 °C) to 174 °C. The Tg per material is the setting `materials`.
  - An unknown material or an empty tool cools to chamber + (1 - `fraction`) x (print temperature - chamber), `fraction` 0.6 by default: 113 °C at 230 °C in a 35 °C chamber.
  - Never below chamber + 25 °C (`min_above`). The chamber is a named sensor (`[temperature_sensor]` or `[heater_generic]`) or a set temperature (35 °C), so a warm chamber is taken into account.

### Where: the Dock or a Station

- **By default, in the dock:** the fan is already blowing when the head reaches the dock (from the heater off, or from the dock arrival with `blast_start: dock` and in target mode), so the magnet, the unlock dance and the open run under it. The head only stands still for what is left, with the tool released in its dock, right before it peels away. Never over the print. The heater is already off from the start of the park, as before.
- **Or at a station** (`where: station`): machines with an ooze stopper or a station spot for it can cool there instead, with the tool still on the head, before it goes to its dock. Nothing is extruded at any of them. `station` picks it: `auto` (default) the first registered station (`[indx_station]`, an extension such as a purge station) that is switched on and calibrated, else the spot; a station's name; or `spot`. A named station that is not ready means the dock, and the console says why.

**How the head gets there**

- A registered station cools at its own cooling point, along its own safe path (its `cool_enter` and `cool_leave` macros), or, when it declares none, on the clearance line in front of it (the middle of its zone in X, outside its frame); its zone is checked like before every station call.
- The spot is set in Settings, Machine, Park cooling, or per tool with `INDX_SET_PARK_STATION TOOL=n X= Y= Z=` or `HERE=1`; the travel goes out to the clearance line, along it, straight in Y to the spot and down to its Z, and back the same way.
- Stations sit behind the clearance line on the dock side, like the docks, so the way in is a dock approach and never crosses the print.
- Every park checks the spot first: set, inside the axes, behind the clearance line on the dock side, and at least 36 mm in X from every dock (the camera rule), so the head and its tool clear the docks and the docked tools. Otherwise the tool is cooled in its dock and the console says why.

### When It Does Not Cool

- **A dock with an ooze stopper** (`t<n>_ooze_stopper`, see [Docks](../README.md#docks)), whatever the mode, the station and the other settings say: the stopper seals the parked nozzle, and the blast and the wait are left out. The console says so once per dock and print.
- **No part cooling fan.**
- **A cold nozzle:** in blast mode under `blast_min_c`; in target mode already under the target.

It runs in race mode too, when it is on. The part fan is the one chosen in the hardware checks: `[fan]`, or a `[fan_generic]` by name (Settings, Machine, Part cooling fan, Part fan name), whose speed INDX reads and puts back.

### The Checks, the Log and the Cost

- **Every park and seat check stays as it is.** Right before the peel the part fan goes back to its speed from before the park and settles for a second, so the empty-head reading after the exit (the park check, and the next pickup's empty reference) is taken as without park cooling. Without a park check (race mode) there is no settle. The seated reading at the approach point stays where it was: with the default `blast_start: heater_off` it reads with the fan at full speed, well inside the park check's margin.
- **The support log** records every park's cooling: mode, tool, material, from, target, reached, seconds, chamber, where.
- **Cost:** every tool change gets longer by what is left of the blast once in the dock (at most 5 s) plus about 1 s settle (none in race mode); in target mode by the wait (estimated 10 to 20 s from a print temperature, at most `max_s`) plus about 1 s; plus the station travel when it is used. Over 100 tool changes that is roughly 20 to 35 minutes.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
