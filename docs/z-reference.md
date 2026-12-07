# How INDX Defines Z

How INDX defines Z: true contact, the trigger offset, the first-layer gap, the reference tool's Z offset and the tool expansion profile; and how to check a nozzle tip without a camera.

![Line drawing of a nozzle tip in red, pointing down at a straight line below it. Two numbered markers point to the tip and to the line.](img/nozzle-z.svg)

1. The nozzle tip.
2. The bed.

*The nozzle tip above the bed. The gap in the picture is only to make room, it is not to scale.*

## Contents

- [A Level Gantry Outside a Print](#a-level-gantry-outside-a-print)
- [True Contact](#true-contact)
- [The Trigger Offset](#the-trigger-offset)
- [The First-Layer Gap](#the-first-layer-gap)
- [The Reference Tool's Z Offset Is 0](#the-reference-tools-z-offset-is-0)
- [Tool Expansion Profile](#tool-expansion-profile)
- [Checking a Nozzle Tip Without a Camera](#checking-a-nozzle-tip-without-a-camera)

## A Level Gantry Outside a Print

G28 only homes, as on any Klipper printer: it cleans the reference tool on the bed only when an INDX routine asks for it (see [G28 with a Loaded Reference Tool](tool-change-checks.md#g28-with-a-loaded-reference-tool)). In a print, the print start levels the gantry (`LEVEL=`, see [Print Start](../README.md#print-start)), or your own `PRINT_START` or G32 does.

Outside a print, a gantry that racked while the Z motors were off is level only where Z homed: elsewhere the bed reads up to 1 mm off. So before its own work over the bed (the hot clean, the loaded Z offsets, the part fan term, the scanner twist and mesh, `CAL_Z` away from the Z homing spot, the camera, `PRIME_CLEAN` and a `PRIME_LINE` run by hand), INDX levels it with `QUAD_GANTRY_LEVEL` or `Z_TILT_ADJUST` (`[quad_gantry_level]`, `[z_tilt]` or `[z_tilt_ng]`), only when it is not levelled since the motors were last off. Z then homes again, and the tool that was on the head goes back on.

A levelling point past the dock clearance line skips the levelling with a message: move the points onto the print side. Off: `INDX_SETTING MACRO=_INDX_LEVEL VAR=enabled VALUE=0`, or Settings, Machine, Homing and Z.

## True Contact

**True contact** is the nozzle height at which the face first touches the bed, with zero force. The load cell finds it by tap analysis: during a tap, force is flat while the nozzle is in the air and rises after contact, and the analysis fits the knee of that curve. It does not depend on how hard you press. <!-- EL-DOC-213 -->

`PROBE` reports this tap-analysis contact.

## The Trigger Offset

G28 does not use the tap analysis. It sets Z where the load cell trigger fires, some distance past true contact, mostly because the probe keeps moving while the trigger is detected. That distance is the **trigger offset**. <!-- EL-DOC-003 -->

The value is signed: negative means the trigger fires below true contact, which is the usual case. The default, -0.055 mm, is the median measured on ten printers with a tap at 150 g and 2 mm/s (they ranged from -0.130 to -0.034 mm). `INDX_CAL_TRIGGER` measures yours (G28 Z with the reference tool, then five taps at the same spot) and saves it as `lc_trigger_offset`, which replaces the default in `_LOADCELL_TRUE`:

```ini
[gcode_macro _LOADCELL_TRUE]
variable_trigger_offset: -0.055
gcode:
```

A value typed in by hand (`INDX_SET_TRIGGER VALUE=<mm>`) is refused outside -0.6 to +0.3 mm, and one outside the usual -0.30 to +0.05 mm is saved with a note to check it.

## The First-Layer Gap

The trigger height is defined as `[load_cell_probe] z_offset`. So in gcode Z:

- true contact = `z_offset - trigger_offset`
- gcode Z0 = `trigger_offset - z_offset` above true contact. This is the **first-layer gap**.

Example: with `z_offset: -0.15` true contact is at gcode Z -0.08 and Z0 sits 0.08 mm above the bed. Tune the first layer with `INDX_FIRST_LAYER` (the trim), or move the trim into `z_offset` with `INDX_FIRST_LAYER BAKE=1`. A `z_offset` equal to the trigger offset puts Z0 at true contact.

## The Reference Tool's Z Offset Is 0

Every tool's Z offset is measured against the reference tool, and G28 with the reference tool applies only the global Z offset. So the reference tool's own Z offset is always 0: nothing sets it, and `CAL_Z` folds an old non-zero value into the global offset when it saves. `INDX_SET_REFERENCE TOOL=n` makes another tool the reference and re-bases the others the same way.

## Tool Expansion Profile

A nozzle grows as it heats: hot, it reaches further down than cold, so a hot or warm tap reads the bed higher than a cold one. The tool expansion profile measures that per tool, once, so INDX can compare a tap at any temperature with one at any other. It is optional: without a profile every tap runs uncorrected.

### Measuring a Profile

`INDX_CAL_TOOL_EXPANSION TOOL=n` (or `TOOL=all`, every tool in turn) asks first. It needs the load cell calibrated and Z homed.

> **Warning: the hot taps can mark the bed surface.** The nozzle taps the Z homing spot at up to 250 °C (`MAX=`), and a nozzle that hot can leave a mark on the sheet. Run it on a sheet where a mark at that spot does not matter, or lower `MAX=`.

1. **Picks the tool up cold.** It must be empty: no material recorded (`NONE` or nothing), filament density 0, no misload mark. A loaded tool is refused before anything moves (unload it first); a lock that met filament or is short of the release stops the run before anything heats.
2. **Taps the Z homing spot cold** 3 times (`SAMPLES=`), first cooling a warm nozzle under 40 °C.
3. **Heats and taps** every 25 °C (`STEP=`) from 50 °C up to 250 °C (`MAX=`, also in Settings as Top temperature of the tool expansion calibration; never above the heater's `max_temp` less 15 °C), holding each 45 s (`SOAK=`), then 3 taps.
4. **Taps cold again:** heater off, lifts to 15 mm, cools under 40 °C with the part fan (without one, by itself and slower), waits 30 s, taps 3 times. These closing taps show hysteresis or drift.
5. **Fits** contact Z against temperature over the whole range: a quadratic, or the step means joined linearly where the taps bend away from it (a step mean off the quadratic by more than 5.2 sigma). It reports every reading, the profile, each step's residual and where the closing taps land.
6. **Saves** `t<n>_expansion`: the profile points (temperature, mm longer than at the cold reference), the cold reference temperature, the fit and its coefficients, its 5.2 sigma error, the residuals, the closing taps, the bed temperature and the date.

About 25 minutes per tool with the defaults (9 temperatures). `INDX_STOP` stops it between temperatures (heater off, nothing saved for the tool in progress).

Each hot tap starts from the same held state: nozzle within 2 °C of the temperature, heater off (its power moves the load cell reading), load cell settled 0.8 s. It runs at 100 g, the force of INDX's empty-tool hot taps; its temperature is the mean of the readings at heater off and right after the touch. Between taps the nozzle lifts to 5 mm. The bed stays at whatever temperature you have it.

### When a Profile Is Used

A profile is used only when what it gives between two temperatures is known to 0.02 mm at 5.2 sigma (Settings, Machine, Homing and Z: Largest error of a tool expansion profile, `max_err_mm`) and its closing cold taps land within that of it; otherwise it is saved with the reason and not used. It is read between its points, never beyond: a temperature more than 2 °C outside the measured range gets no correction and a note. `INDX_TOOL_EXPANSION TOOL=n FROM=<C> TO=<C>` shows what it gives (`FROM=now`, `TO=cold`).

Where INDX uses it (without a profile, G28, `PRIME_CLEAN` and `ZERO_Z_ACTIVE_TOOL` take the readings as they are):

- **G28** with a warm, clean reference tool: Z moved to what a cold home gives (see [Frozen filament and probing](../README.md#frozen-filament-and-probing)).
- **`PRIME_CLEAN`**: the hot tap is compared with the cold taps before it at their temperature (a bead under the nozzle lowers the coast and wipe even when the grown nozzle hides it), and the cold check tap after the wipe with the hot contact at the check's temperature, so growth is not taken for a bead or a clean tip.
- **`INDX_HOT_CLEAN`**: the nozzle growth between its hot tap and its cold Z check comes from the profile, not the measured difference of two bed spots (capped at `hot_growth_max_mm`).
- **`TOOL_Z_MEASURE`** (the print start Z check and re-zero, hot cleaning's check): each tap is put onto the tool's cold reference, the frame of G28 and of the cold `CAL_Z` offsets. The console line names the growth taken out.
- **`CAL_Z_LOADED`** (tools held at 70 °C) and **`CAL_Z NOZZLE_TEMP=`**: when a tool and the reference tool both have a profile, the tool's offset is the cold one.

## Checking a Nozzle Tip Without a Camera

Load cell only.

### Residue Check Against a Cold Clean Tool

Tap the tool under test, then a cold clean reference tool, at **the same XY spot in the same Z frame**. The difference should equal the difference of their CAL_Z offsets. Anything above that is residue on the tip under test.

Do **not** compare the load cell with the scanner right after a prime: the hot nozzle warms the scanner, and that shifts the comparison enough to make a clean tip look dirty. <!-- EL-DOC-007 -->

### Squash or Spring: 35 g, 250 g, 35 g

Three taps at one spot:

- **squash** = first 35 g minus last 35 g. Positive means the hard tap pushed residue in for good (soft plastic).
- **spring** = last 35 g minus the 250 g tap. Positive means something compressed under load and sprang back.

On a clean tip both stay at the level of the tap noise (the very first tap at a spot reads slightly high). <!-- EL-DOC-213 --> Residue that does neither is rigid, like the flattened coast film [above](prime-clean.md#why-it-wipes-and-taps-the-strip).

### Overlap Stiffness

From a baseline 0.3 mm above contact, step the nozzle to contact and below it, and read `printer.load_cell_probe.force_g` at each step. This gives how many grams a given overlap costs on your machine (see [Scraping Risk](prime-clean.md#scraping-risk)).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
