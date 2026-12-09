# Maintenance

What to look at before a print, what to inspect on the head, how often, the checks INDX reminds you of, and how to clear a blocked nozzle with a cold pull.

## Contents

- [A Look Before Every Print](#a-look-before-every-print)
- [Inspecting the Head](#inspecting-the-head)
- [The Health Check Reminder](#the-health-check-reminder)
- [Nozzle Wear After Abrasive Filament](#nozzle-wear-after-abrasive-filament)
- [Cold Pull: Clearing a Blocked Nozzle](#cold-pull-clearing-a-blocked-nozzle)

## A Look Before Every Print

Look at the head before you start a print, and more carefully where the printer stands in a dusty or dirty place. There should be no dirt, dust or debris in or around the extruder: the mechanism is made for a very large number of tool changes, but dirt in it shortens its life. Clean off what you find before printing.

## Inspecting the Head

The head's mechanism is made to run a long time with little upkeep. A regular inspection keeps tool changes reliable and shows wear before it causes trouble.

**How often:** every 500,000 tool cycles; more often does no harm. If you change tools rarely, about every 1,000 print hours instead.

Work through these checks with the printer switched off, or with the head taken off the printer:

- **Play in the opening mechanism and the drive gear assembly.** There should be no noticeable slop. A very slight movement of the pin is normal. Feel the nozzle lever assembly pin to make sure there is no play in the opening mechanism or in the drive gear assembly.
- **The activator moves freely.** With the extruder fully closed, the activator can be pushed slightly up and down easily, without sticking or catching.
- **The magnet activator assembly.** It moves without any friction or resistance.
- **The coil, for nozzle contact.** Check that a crooked nozzle has not struck the coil. The coil area should have no marks left by a nozzle.
- **The gears.** The drive gear assembly is not damaged and the gears are not worn.
- **Grease the gear teeth.** Put fresh grease on the drive gear teeth and the motor gear teeth.

## The Health Check Reminder

Separate from the inspection above, INDX counts tool changes and print hours and reminds you of a short machine check: `INDX_MACHINE_CHECKS` (X and Y endstop accuracy and 10 taps for the probe accuracy) and one round of tool changes (`INDX_CYCLE_TOOLS ROUNDS=1`). It is due every 50,000 tool changes or 500 print hours, whichever comes first (`every_tc` and `every_h` of `INDX_HEALTH`; the INDX Suite interface adds a days limit). A due check is said when a print ends, on the console, the display and as a notification.

| Command | What it does |
|---|---|
| `INDX_HEALTH` | Shows how far each count has come since the last check. |
| `INDX_HEALTH DONE=1` | Marks the check done and starts counting again. The first time, run the two checks, then this, to start the count. |

`INDX_CYCLE_TOOLS` changes tools cold. Many cold tool changes walk the filament out of the gears a little: before the next print, check that the filament of every cycled tool still reaches its gears ([Filament Walks Out After Many Cold Tool Changes](beta-known-issues.md#filament-walks-out-after-many-cold-tool-changes)).

## Nozzle Wear After Abrasive Filament

INDX counts the abrasive filament (carbon or glass filled, glow in the dark, metal filled) each tool has fed. Mark a filament abrasive when you record it (Tool properties on the Tools tab, or `ABRASIVE=1` on `INDX_SET_MATERIAL` or `LOAD_FILAMENT`). After 1000 g since its last inspection (Settings: Abrasive filament before a nozzle check, 100 to 10,000 g), INDX says the tool's nozzle is due for a check.

Look for a worn nozzle: a wider, rounded or scored opening and a shorter tip; in the prints, lines wider than set, softer details and more ooze than the same filament gave before. A worn nozzle means a new nozzle tool. If it looks fine, `INDX_TOOL_INSPECTED TOOL=<n>` (Inspected in the INDX Suite interface) starts the count again.

## Cold Pull: Clearing a Blocked Nozzle

A cold pull clears carbonized plastic, debris, and partial or full clogs from a nozzle. It is the most effective way to bring back a blocked or under-extruding tool. Fresh filament fills the nozzle hot, cools into a plug that takes the dirt with it, and comes out in one piece.

**What you need:** standard PLA, or a nylon cleaning filament. A light color shows the dirt it brings out. Flexible filament does not work: it stretches instead of pulling the plug out, and `INDX_COLD_PULL` refuses it.

`INDX_COLD_PULL TOOL=<n>` runs it (or the Help tab of the INDX Suite interface: Little or nothing comes out of the nozzle, Cold pull). It asks first, then:

1. Picks up the tool. With `LOAD=1` (the default when the tool is recorded empty) it picks the tool up first, then asks you to push the filament in by hand until it stops at the gears, with the tool on the head, and loads it. Keep the filament out of a docked tool until then.
2. Heats the tool over its purge lane slot to the hot temperature and pushes 15 mm of fresh filament through the nozzle. This fills the melt zone and takes the old residue into the new plug.
3. Turns the heater off and cools the nozzle to the pull temperature with the part fan.
4. Pulls the filament out of the gears in one go: a quick 10 mm that breaks the plug free of the nozzle wall, then out of the gears. The extruder's pull is limited, so a plug that is stuck hard may not come out.
5. Records the tool as empty. You pull the filament out by hand.

| Option | What it sets |
|---|---|
| `TYPE=` | The filament in the tool (default: the recorded one, else PLA). It picks both temperatures. |
| `HOT=` | The hot temperature, 150 to 300 °C (default: the material preset's temperature). If the last filament in the tool was hotter, use its temperature, so its leftovers melt. |
| `PULL=` | The pull temperature, from 50 °C to 40 °C under `HOT=` (defaults: PLA 90 °C, PETG 110 °C, ABS and ASA 120 °C, PA 140 °C, PC 150 °C). |

It takes about 5 minutes each time and is refused during a print.

**Check the result.** Look at the tip of the plug. A good pull has the shape of the inside of the nozzle and one color. On a CHT tool it shows three separate thin strands at the tip, the negative of the CHT's inner geometry. Specks, old color, or a blunt, broken or ragged end mean the plug did not come out clean: cut the end off, push the filament back in to the gears and pull again (the dialog's Pull again). Repeat the whole cycle 2 to 3 times so that all carbonized material and debris come out.

If the plug does not come out, or a tool is still blocked after that, change it for a new nozzle tool, and pick New tool in its Tool properties (Tools tab) so its offsets are measured again.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
