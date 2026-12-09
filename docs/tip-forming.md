# Tip Forming: Short, Blunt, No Wisps

The tip forming runs inside `INDX_TIP_SHAPE` (the print end, the end of a load, the G28 frozen paths) and inside `INDX_UNLOAD`, through one inner macro, `_INDX_TIP_FORM_REST` in `macros/indx-tc-macros.cfg`. Per material values live in the filament presets (`LOAD_FILAMENT` `filament_presets`, Settings in the INDX Suite interface).

## The Problem

A filament end that is pulled slowly out of a hot nozzle comes out as a long tapered thread with hair-thin wisps at the end. The melt does not part: it is drawn. Such a tip catches in the heat break and the PTFE, leaves strings in the nozzle, and the next cold pickup meets a plug the lock cannot pass (the tool is frozen). What we want is a tip that is short and blunt, parts cleanly, and stays where the retraction left it.

INDX has three things to work with that a plain extruder does not: a load cell on the head that sees the force on the filament at 500 samples a second, a heater model that gives the nozzle temperature and its cooling curve with the part fan, and a fixed geometry from the drive gears to the nozzle tip (about 60 mm). The constraint is the retraction: at most 10 mm from a full nozzle when a tool is shaped for its next pickup, because the drive gears grip the filament only over the last part of the latch travel and a park and the next pickup net about zero filament motion, so the tip stays where the shaping left it; further and the filament could leave the gears or move in the dock.

## The Principles

Four things make a tip part cleanly instead of being drawn into a string. They are general to melt behavior, and INDX's sequence is built from them.

1. **Work the melt before you part it.** A column of melt that has sat in the nozzle is stuck to the wall and may hold a pocket of cooler plastic. A few fast back-and-forth strokes shear it loose and make it one piece, so the pull that follows acts on all of it at once. INDX does this with pulls and smaller pushes, so the net motion is backwards and nothing comes out of the nozzle.
2. **Part the melt fast.** A slow pull lets the melt flow after the filament: it necks slowly into a long thread. A fast pull of a few millimetres strains the melt faster than it can flow, so it necks hard right at the nozzle and parts there. The stringier the material (PETG, PA), the faster.
3. **Keep the soft tip moving while it cools.** Right after the separation the tip sits in the heat break, still soft, with a thread between it and what is left in the nozzle. Left still, it fuses to the wall and the thread sets as a wisp. Small slow strokes while the nozzle cools keep it free, draw the thread thin until it breaks, and let the tip set as a blunt cone. The heater is held low (`min_extrude_temp` plus 2 °C) and the part fan is on for this, so it is as short as the material allows, and the moves follow the nozzle temperature rather than a fixed clock.
4. **Finish when the tip is solid, not before.** At a temperature where the tip is a solid cone but still comes away from the wall, one more pull tears off whatever thread is left. Too hot and it draws a new string; too cold and the tip is stuck.

## The Sequence

With the tool on the head, latch past the release, nozzle at the forming temperature (the load temperature, or the heater's target where the tool stands):

| Step | Moves | Temperature | Why |
|---|---|---|---|
| Push (only if needed) | What the retraction guard needs to carry the latch past the release, plus `margin` (2 mm), plus the material's `tip_purge` (0) | forming | Nothing retracts before the latch is past the release. No fresh plastic unless the preset asks for it: the melt in the nozzle is what the tip is formed from |
| Ramming | `tip_ram` cycles of a pull of `ram_pull` (1.5 mm) and a push of `ram_push` (1.0 mm), at half `tip_speed` | forming, heater on | Principle 1. Every push is smaller than the pull before it, so nothing comes out |
| Separation | one pull of `tip_sep` mm at `tip_speed` mm/s | forming | Principle 2: the melt parts at the nozzle |
| Cooling moves | heater held at `min_extrude_temp` plus 2 °C, part fan on; `cool_n` (5) times: wait for the nozzle to fall one step towards `tip_cool`, pull `cool_pull` (1.0 mm), push `cool_push` (0.8 mm), at `cool_speed` (5 mm/s, or half `tip_speed` if lower) | from the forming temperature down to `tip_cool`, in `cool_n` equal steps | Principle 3. The steps are `TEMPERATURE_WAIT`s on the nozzle sensor, so the moves follow the real cooling curve, with or without a fan |
| Final pull | what is left of the retraction (at least `final_min`, 1.5 mm) at half `tip_speed` | `tip_cool` | Principle 4 |
| Verdict | `INDX_TIP_VERDICT` (full install) | | The load cell judges the final pull, see below |

The parts share the retraction: `retract` (10 mm) minus what the tool already had retracted. The ramming and the cooling moves net 0.5 and 0.2 mm a cycle, the separation pull gives way first when the budget is short, and the final pull takes the rest. A tool that already has most of its retraction gets only the separation pull and the final pull, or only the final pull. The console says what it is about to do: `forming the tip (PETG): 2 ramming cycles, 4.0 mm at 50 mm/s, 5 cooling moves to 195 C, then 4.0 mm: 10.0 mm in all`.

`tip_cool` is clamped to the extruder's `min_extrude_temp` plus 5 °C (the cooling and final moves are ordinary extruder moves and Klipper refuses them under that) and to 10 °C under the forming temperature. A small nozzle under a strong fan falls up to about 10 °C a second there, faster than the once-a-second temperature waits, and with the heater off it fell under `min_extrude_temp` before a move ("Extrude below minimum temp"). So the heater holds `min_extrude_temp` plus 2 °C through the cooling, 3 °C or more under every step, which leaves the cooling to `tip_cool` as fast as before, and each move group waits for `min_extrude_temp` plus 1 °C first, at once when the nozzle is over it. The heater goes off after the final pull. <!-- EL-TC-140 -->

`INDX_UNLOAD` runs the same push and the same forming (from where the filament stands, whatever is retracted), then pulls `unload_length` (65 mm) out of the gears at `unload_speed` (15 mm/s) with the nozzle at `tip_cool`. Its only forward motion is the guard's push plus `tip_purge` plus its own `purge` setting, both 0 by default. <!-- EL-DOC-208 -->

## Per Material Starting Values

In `filament_presets` (`macros/indx-cal.cfg`), changeable with `INDX_FILAMENT_PRESET NAME=... TIP_PURGE= TIP_RAM= TIP_SEP= TIP_SPEED= TIP_COOL=` or in the INDX Suite interface. A material without them, or a `CUSTOM` load, uses the `INDX_TIP_SHAPE` variables of the same names.

| Material | `tip_purge` mm | `tip_ram` | `tip_sep` mm | `tip_speed` mm/s | `tip_cool` °C | Reasoning |
|---|---|---|---|---|---|---|
| PLA | 0 | 2 | 3.5 | 40 | 175 | Parts easily; fairly stiff melt. 175 is the lowest the `min_extrude_temp` clamp allows on most configs |
| PETG | 0 | 2 | 4.0 | 50 | 195 | The stringiest common material: the fastest separation, a longer pull, and a final pull at 195 (190 to 200 is the range to try) |
| ABS, ASA | 0 | 2 | 3.5 | 40 | 205 | Less stringy than PETG, higher glass transition, so the tip is solid at a higher temperature |
| PA | 0 | 3 | 4.0 | 50 | 220 | Stringy and low viscosity when hot: one more ramming cycle and a fast separation; solid late |
| PC | 0 | 2 | 3.5 | 40 | 225 | High glass transition |
| TPU | 0 | 0 | 3.0 | 8 | 180 | Soft: no ramming (it would buckle), slow pulls (it stretches instead of parting), cooling moves at 4 mm/s |
| default | 0 | 2 | 4.0 | 40 | 200 | `INDX_TIP_SHAPE` variables |

These are starting values; the support log is there to tune them. <!-- EL-DOC-209 -->

## Judging the Tip With the Load Cell

Two measurements say what the forming did.

**The final pull's force profile** (`INDX_TIP_VERDICT`, `klipper_extras/indx_clog.py`). The module keeps every load cell sample with the extruder's commanded speed at that moment, so it finds the final pull itself (the last retraction in the samples) and looks at the force relative to the resting force before it, for the pull and 0.4 s after:

- `peak_g`: the largest force while the filament was pulled. A solid tip held by the nozzle loads the cell; a tip that was already free, or a string that is all that is left, barely does.
- `drop_g`: the steepest fall within 40 ms. A clean break lets go in one step.
- `tail_ms`: how long after the move's end the force took to settle inside the noise band (3 standard deviations of the resting force, at least 15 g). A string drawn out keeps pulling with a small force that fades slowly.
- `end_g`: the force still on the filament 0.25 to 0.4 s after the move.

Verdict: `clean` when the peak is at least 40 g, the drop at least 40 % of the peak, and the force is at rest within 150 ms; `wisp` when the force fades over more than 400 ms, never settles, or more than 30 g remains; `free` when the pull met under 40 g (nothing held the tip: the melt had parted before, or only a string was left to draw, which the photograph tells apart); `uncertain` otherwise. The thresholds are starting values (`TIP_*` at the top of `indx_clog.py`) and every line carries the raw numbers, so they are tuned from the log, not the other way round. The console says `INDX > T1 tip clean: held 310 g, let go in one drop of 250 g, at rest 60 ms after the pull`; `INDX_UNLOAD`'s closing dialog carries the same verdict.

**Where the tip really sits.** The next cold pickup's lock reports it: `_INDX_TIP_FEED` logs whether the lock passed or met the plug and where it ended (`tip_pickup` lines). There is also `INDX_TIP_GAP TOOL=n` (full install): with the tool on the head it pushes the filament at 2 mm/s until the load cell feels it meet the plug, reports the gap against the recorded retraction, and pulls the same distance back, so the retraction is as it was. It refuses behind the dock clearance line (the extruder could move a latch there) and on a frozen tool (there is no gap).

## What Goes Into the Support Log

Every forming writes a `tip` line: tool, material, forming temperature, `tip_cool` as used, the retraction, purge, ramming cycles, separation pull and speed, cooling moves, final pull, unload or not, fan or not, and the verdict with `peak_g`, `drop_g`, `tail_ms`, `end_g`, the noise band and the pull's duration. Every lock of a tip shaped tool writes a `tip_pickup` line (retraction, where the lock ended, frozen or not, how much the lock fed). Every `INDX_TIP_GAP` writes a `tip_gap` line.

## Tuning From the Log

- Many `wisp` verdicts for a material: raise `tip_speed` first (the separation parts the melt instead of drawing it), then lower `tip_cool` by 5 °C (the final pull finds a more solid tip). PETG that still strings at 50 mm/s and 190 °C wants a longer `tip_sep` before anything else.
- `free` verdicts with a clean photograph: the separation already parted the melt and the final pull met nothing; fine. `free` with a long thread in the photograph: the melt was drawn at the separation; raise `tip_speed` or add a ramming cycle.
- `tip_pickup` lines with `frozen: 1` after a shaping: the tip sat lower than the retraction says (the pull dragged the plug up with it). <!-- EL-DOC-209 --> Check with `INDX_TIP_GAP` right after a shaping: the gap should be close to the retraction; a gap well under it means the separation or the final pull is drawing melt instead of parting it.
- Nothing may raise `tip_purge` to hide a poor forming: it costs plastic on the purge lane at every shaping. Use it only for a material whose melt degrades in the nozzle between prints.

## Tip Shaping

`INDX_TIP_SHAPE` forms the filament tip and retracts the tool 10 mm in all (`retract`), so the lock of its next cold pickup has room and passes the release. By hand: `INDX_TIP_SHAPE TOOL=<n>`, `TOOLS=0,2` or `TOOLS=all` (every loaded tool), `TEMP=` (default its load temperature); it asks first (`CONFIRM=1` skips that). It runs by itself:

- **At the print end** (`INDX_PRINT_SETUP END_TIP=`, default `ref`): the reference tool, which G28 homes with. On the head it is shaped where it stands, still hot (it only pulls, nothing comes out over the print); in its dock it is picked up, unfrozen and shaped in the air over its own purge lane slot (about a minute). `used`: every tool of the print the same way. `off`: none.
- **At the end of `LOAD_FILAMENT`** (`INDX_SETTING MACRO=INDX_TIP_SHAPE VAR=after_load VALUE=0` turns it off).
- **Inside `INDX_UNLOAD`,** before the filament is pulled out of the gears: the unload pushes only what the latch guard needs (no purge by default), forms the tip the same way, then pulls `unload_length` (65 mm) at `unload_speed` (15 mm/s) with the tip already solid, so the tip that comes out is short and clean and nothing is left in the nozzle.

The forming works the melt loose with a few fast pulls and smaller pushes, parts it with one fast pull, then holds the heater just over the minimum extrude temperature, runs the part fan and keeps the soft tip moving with small strokes at each step of the cooling. It finishes with a pull at the material's tip temperature, when the tip is a solid blunt cone and any thread tears off it.

- Nothing is pushed out for it: every push is smaller than the pull before it.
- A tool still short of the release is pushed first (what it needs plus 2 mm, `margin`, plus the material's tip purge, normally 0), in the air over its purge lane slot. Nothing retracts before its latch is past the release.
- The speeds, the separation pull and the tip temperature are per material in the filament presets (Settings in the INDX Suite interface: tip purge, ramming, separation, its speed, tip temperature). See `docs/tip-forming.md` for the principles and how to tune them.
- With the full install the load cell judges every forming from the force of the final pull (a clean break lets go in one sharp drop, a string fades slowly): `INDX > T<n> tip clean: ...` or `tip wisp: ...`. The forming and the next lock go into the support log (`tip` and `tip_pickup` lines), so the presets are tuned from data.
- The next pickup takes the distance the lock fed back off what the next prime refills (`INDX > T<n>: the lock fed ...`).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
