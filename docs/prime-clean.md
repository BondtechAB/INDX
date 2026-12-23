# PRIME_CLEAN in Detail

What `PRIME_CLEAN` does step by step, the soft wipe range, why it wipes and taps the strip, the prime line tune and the scraping risk. The command and its parameters are in the [README](../README.md#prime_clean).

## What PRIME_CLEAN Does

A tool may arrive dirty (strings and blobs from the last print are normal) or with its filament retracted. `PRIME_CLEAN` copes with both, in order:

1. **Taps the strip.** Two load cell taps (35 g), where the coast and the wipe will run. Their heights come from these taps, not from the mesh, the Z frame or any offset. A dirty tip reads high (a hanging string far too high), so a tap more than 0.05 mm above where the bed should be is capped at that. Where the bed should be is taken in the Z frame of the home and the tool's Z offset, without the first-layer trim: the trim sets how high the first layer prints, not where the bed is. A tap that reads the bed lower than that: see [A Purge Lane That Sits Lower](#a-purge-lane-that-sits-lower).
   - A tool that starts hot (`HOT_START=1`, or the nozzle already at `COAST_TEMP` or more) taps these hot instead: heater off, 100 g (through the molten film), read at the cold reference by its expansion profile.
   - With `DIRTY=1` (G28's reference clean), a cold first tap at `residue_mm` or more heats the tool and taps again hot instead of stopping. A hot tap that comes down but still reads `residue_mm` or more stops. One no more than 0.2 mm (`give_way_mm`) below the cold tap did not give way, so it may be the bed: the next unused purge lane slot is tapped to compare.
   - Without `DIRTY=1`, or on a nozzle that starts hot, a first tap over `residue_mm` in a purge lane slot (`LANE=1`) is compared with the next unused slot first. Normal there: a lump on the bed, and the prime goes on there. If not, it stops. A cold nozzle is heated once before that stop and tapped again, to say plastic or bed (see [A Spot That Reads High Hot and Cold](tool-change-checks.md#a-spot-that-reads-high-hot-and-cold)).
   - On a gantry not levelled since the motors were last off, Z0 is right only at the Z homing spot and the bed here can sit higher than Z0 says: a tap above where the bed should be is not capped (the prime runs at the surface the tap found), and the hot tap lowers the coast and wipe by at most 0.10 mm (`unlevelled_hot_mm`, the usual low end of hot against cold taps).
2. **Heat and descend.** 12 mm before X, starts heating with the nozzle 5 mm over the bed and comes down to Z0.3 in about 5 s while it heats. A cold tip never sits low, where hard residue on it would bear on the bed and push the load cell. On a gantry not levelled since the motors were last off, PRIME_CLEAN also taps the bed cold where the line starts (12 mm before X), so the line has a tap at each end (the coast tap lies past its other end). When either reads the bed higher than Z0 says, the heat-up, the refill, the flow check line and the blob run 0.3 mm over the higher tap instead of at Z0.3, and the console says so: on a tilted gantry the bed between the two taps is no higher than the higher of them. Plastic on the tip reads high the same way and only lifts the line; the flow check measures the extrusion force, not the bed. An empty tool (EMPTY=1) gets the line start tap too, for its heat-up. A levelled gantry (QUAD_GANTRY_LEVEL or Z_TILT_ADJUST since the motors were on) needs none of this and gets no extra tap.
3. **Refill.** At temperature, pushes back whatever the tool was left retracted by (recorded by `PRINT_TOOLCHANGE`, `INDX_PRINT_END` and the end of the last `PRIME_CLEAN`, step 7).
4. **Flow check.** Extrudes 6 mm of filament while moving the 12 mm to X at Z0.3, reading the extrusion force on the load cell. This test line is the prime; it is long because the CHT insert alone can push back before the nozzle is properly primed. A flowing nozzle pushes back hard; a starved one shows no extrusion force, though it taps exactly like a full one, so without this check it would prime and print air. <!-- EL-DOC-214 --> Below 52 g the tool is starved: it goes back to the start of the line, feeds 10 mm more and tries again, up to five times, then pauses with a message if it still does not extrude. The full install writes every try's peak and the idle noise into the support log (`prime_flow`, see [Beta Data](beta-data.md#hot-clean-filament-and-heater-events-in-the-support-log)); nothing reads them back.
5. **Cleaning blob.** Lays E mm of filament over L mm at gcode Z0.3, moving +X, at about 5 mm³/s. Overfilled (5 mm over 4 mm), it wells up around the nozzle and takes what sits above the face with it. Line and blob settle about 2.5 mm wide.
6. **Coast.** Heater off, part fan at 100 %. It coasts off descending from blob height to the tapped contact over the first 2 mm (no wait at blob height, never below the contact), runs on at the contact to 5 mm past the blob, then crawls on in +X at 1 mm/s until the nozzle is below `COAST_TEMP`, for at most `COAST` mm. It never moves back toward the blob and never lifts while hot.
7. **Retract.** Still at the contact, the tool is retracted 8 mm (1.6 mm for flexible filament) through INDX's retraction guard, at the end of the coast or as soon as the nozzle is down to `min_extrude_temp` + 10 °C, while the extruder can still move. A nozzle that cools full of melt oozes a drop that sets under the tip and makes the cold check tap read high. `t<n>_retracted` records it for the next prime to refill (the next `PRIME_CLEAN`, the print start's re-prime line, a purge station, or the push back at the tool's first pickup in the print). <!-- EL-DOC-214 -->
8. **Cool, soft wipe.** Lifts and cools with the fan on. At the filament's [soft temperature](#the-soft-wipe-range), it goes back onto its coast track at the coast's contact height and wipes 6 mm on in +X: anything still hanging from the tip is soft there, shears off and stays on the bed. The nozzle only cools after the coast, so it is shorter here than when it pressed that track. A nozzle already below the range when it lifts (it cooled on the bed past it), or a run without a hot coast (`COAST=0`, no track), gets no soft wipe.
9. **Cool on.** On to `PROBE_TEMP` with the fan on. A primed tip still reads high while warm, so the wipe and the following Z check happen at 70 °C.
10. **Cold wipe.** At the tapped contact, 5 mm past the end of the coast, wipes 6 mm on in +X over clean bed. Nothing moves in Y, so a whole prime fits in a 3 mm row.
11. **Check tap.** A cold tap (30 g) in the 2 mm after the wipe, against the lower of the hot contact and the cold coast contact. Plastic left on the tip is a warning; `residue_mm` (0.6 mm) or more stops, after a reheat or a hot start of a dirty tool.

### The Soft Wipe Range

The soft range runs from the glass transition (Tg) + 80 °C down to Tg + 50 °C: soft enough to shear and stick to the bed, too cool to flow and draw a new string.

| Filament | Soft range |
|---|---|
| PLA | 140 to 110 °C |
| PETG and PCTG | 160 to 130 °C |
| ABS | 185 to 155 °C |
| ASA and HIPS | 180 to 150 °C |
| PA | 150 to 120 °C |
| PC | 225 to 195 °C |
| PVA | 155 to 125 °C |
| Any other filament (TPU, unknown) | 140 to 110 °C |

## Why It Wipes and Taps the Strip

- **The wipe:** the coast leaves its own thread flattened onto the nozzle face. A tap then reads the tip high by the film's thickness, and a re-zero on that tip raises the first layer as much. Once the filament is cold and rigid, the wipe shears the film off. <!-- EL-DOC-213 -->
- **Its own taps:** the prime strip is at the bed edge, where the mesh cannot reach (see [Bed mesh](scanner.md#bed-mesh-scanner-and-xy-sensors)), and the bed there is not flat enough to take from the mesh. <!-- EL-DOC-006 --> A dirty tip reads high, so a dirty start makes the prime run slightly higher, never lower.
- **The hot and cold taps** are compared at each other's temperature when the tool has an [expansion profile](z-reference.md#tool-expansion-profile).
- **A tap that measured nothing is tapped again, once.** A tap that triggered where it started (the load cell fired before the nozzle moved down) is tapped again; twice in a row stops the prime. A hot tap that reads 0.59 mm or more under the cold coast tap of the same run contradicts it (on healthy printers the hot tap reads 0.045 mm above the cold one in the median, rarely more than 0.10 mm below it): it is tapped again, and if the second tap still disagrees, the cold contact is kept, the coast and wipe stay at it, and one line gives both values. A tap that Kalico's tap analysis rates invalid (in `klippy.log`: `Bad tap detected`, for example `TAP_CHRONOLOGY`) gives only the raw trigger height: when that height would make the prime act (a cold tap more than 0.1 mm low or 0.05 mm high, a hot tap that reads the bed more than 0.5 mm lower than Z0), it is tapped again; the second tap is judged as measured, so a bed that really reads low is still found. <!-- [EL-PRI-074] --> A healthy prime never taps twice.

## A Purge Lane That Sits Lower
<!-- [EL-PRI-076] -->
The lane is at the edge of the bed, and the edge can be lower than the bed. On a levelled gantry, `PRIME_CLEAN` and the print start's prime follow it:

- **Up to 0.1 mm lower:** normal, nothing changes.
- **0.1 to 0.5 mm lower:** the coast and the wipe each run at the height the taps around them found, on a slope at its highest point. The flow check line and the blob run 0.3 mm over the higher of the coast tap and the hot tap at the line's start, and never higher than Z0.3. This needs two good cold taps that agree within 0.12 mm (`low_agree_mm`); otherwise the coast and wipe are held 0.1 mm under the expected contact and the line stays at Z0.3. The coast does not follow when the hot tap reads more than 0.21 mm higher than the coast tap or gives no good reading. Neither is pressed deeper into the bed than without following. One console line says which of these it is. It adds no tap and no wait.
- **More than 0.5 mm lower, in a print start:** the lane may be low, or Z may have been homed wrong. The same tool makes one more cold tap 17 mm beside the Z homing spot (`home_tap_mm`), clear of the purge lane.
  - It reads low there too (more than 0.15 mm, `home_ok_mm`): `Z was homed wrong, the bed is not the cause`. There was probably plastic on the nozzle when Z was homed. The prime stops. Clean the nozzle and home Z again.
  - It reads normal there: the lane is low. The prime follows it down to 1.0 mm (`lane_low_max_mm`). A lower lane stops the prime: `the purge lane is <mm> mm lower than the bed`.
  - The tap cannot be made or used (no free spot inside the bed mesh, a camera on the bed, a tap the load cell did not rate good): the prime stops with `the bed is <mm> mm lower than Z0 says` and the reason.
- **More than 0.5 mm lower outside a print start:** the prime stops, because a print may be on the bed. The same for a gantry that is not levelled and for G28's clean of the reference tool, also in a print start: with a loaded reference tool that is not flagged clean, a lane that low stops the start there.

In a lane accepted as low, a hot tap or a check tap 0.3 mm or more (`lane_drop_mm`) under the cold tap stops the prime. Plastic came off the nozzle that was also on it when Z was homed, or the bed falls away there. The hot tap is made twice before it stops.

A tool that is only primed in the print start makes one cold tap. When that one reads more than 0.1 mm low, a second cold tap follows at the start of its line, about 4 s, and the line runs 0.3 mm over the higher of the two. When the two do not agree within 0.21 mm, the line does not go lower than 0.1 mm under its usual height. Up to 0.5 mm low, the second tap never stops the print start. Tool changes in the print never do this.

A Kalico version without the tap rating never follows the lane down.

## The Prime Line Tune

The prime line (the flow check line of step 4) plays a phrase of the Swedish national anthem, Du gamla, du fria (its closing line), on the XY motors.

- A stepper motor sounds at its step rate, so each note is a stretch of the line run at the speed whose step rate is its pitch: f = v × steps per mm, from `[stepper_x]` (`full_steps_per_rotation` × `microsteps` / `rotation_distance`). On CoreXY a pure X or Y move runs both motors at that rate. With 160 steps per mm the notes run at 3.7 to 6.5 mm/s against the plain line's 4.2 mm/s.
- The line is otherwise the same: start, end, height and filament per mm, with a 30 ms rest without extrusion between notes. The taps, the blob, the coast, the wipe and every check are unchanged.
- It keeps the score's tempo (69 BPM) when the line is long enough and plays faster only to fit a shorter one: on the 12 mm prime line about 198 BPM, 2.6 s against 2.9 s plain. A line longer than the phrase plays it once at 69 BPM and holds the last note to the end.
- Only lines along X or Y play; a diagonal line, or a machine that is neither CoreXY nor cartesian, draws the plain line.

Off in Settings, Machine, Console and extras, **Play a tune on the prime line** (on by default), or `INDX_SETTING MACRO=_PRIME_SETTINGS VAR=prime_tune VALUE=0`. In Expert, the octave: Auto picks the one whose note speeds suit the line. Each octave up doubles the speeds; one whose fastest note would extrude more than 10 mm³/s is not played.

**Dated tunes** (full install, on by default; Settings, Machine, Console and extras, Dated tunes, or `_PRIME_SETTINGS.dated_tunes`):

| Date | Tune |
|---|---|
| 6 June | The whole first verse of Du gamla, du fria when the line is long enough for it (else its first line) |
| The week of Midsummer Eve | Små grodorna |
| 13 December | Sankta Lucia |
| The rest of December | Nu är det jul igen |

Traditional melodies, from the sources in Credits; the date is the printer's own. Everything else of the tune stays the same. See `docs/beta-data.md`.

## Scraping Risk

A cold nozzle on textured PEI runs the first hundredths of a millimetre below true contact nearly free; beyond that the machine is stiff and the force rises steeply. <!-- EL-DOC-006 --> Because `PRIME_CLEAN` measures contact where it coasts and wipes, the remaining error is small and the touch is light.

- Do not run the coast or wipe from the mesh alone at the front edge: without the taps they can run into the bed.
- The load cell force safety limit only applies during probing moves, not during the coast or wipe.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
