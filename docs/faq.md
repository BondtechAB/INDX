# Frequently Asked Questions

Short answers to common questions about INDX, with links to the sections that have the detail.

## How Many Tools Can I Run?

On the Development Kit there is no fixed limit from the hardware: as many tools as your printer has room for in the dock row. INDX Suite counts the docks during the setup, from the reference tool alone up to 64 ([Docks](../README.md#docks)). The Prusa CORE One / CORE One L kit supports up to 8 tools, the most that fit in the Prusa enclosure.

## Does Each Tool Need Its Own Spool?

Yes. Each passive tool has its own filament feed. There is no shared filament path.

## Do I Need a Wipe Tower?

It depends on how you print. Above the first layer a returning tool needs somewhere to prime: the slicer's wipe tower, or a purge station such as the prime bucket. Without either, its first ooze lands on the part. So keep the wipe tower on unless the printer has a purge station, and keep its purge small: each tool has its own nozzle, so there is no color to flush, and the tower only primes the returning tool. The Print tab of the INDX Suite interface says which applies to your printer ([Slicer Setup](../README.md#slicer-setup)).

## Will It Work With My Printer?

If your printer is CoreXY with open firmware, it is likely compatible. INDX Suite runs on Kalico or Klipper ([Requirements](../README.md#requirements)). The printers with an integration are in [Supported Printers](supported-printers.md); community configurations and integration guides are on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX). If your printer is not listed, you can contribute an integration ([Contributing a Printer Integration](community.md#contributing-a-printer-integration)).

## Can I Mix Nozzle Sizes?

On the hardware side, yes: there is no restriction on mixing nozzle sizes across tools. Each Thin Passive Tool carries its own nozzle, so for example two 0.4 mm, one 0.6 mm and one 0.8 mm tool is a valid setup. Whether your slicer can give each extruder its own nozzle diameter is a question for the slicer, not a limit of INDX.

Record each tool's nozzle size in its Tool properties in the INDX Suite interface, or from the console with `INDX_SET_NOZZLE TOOL=<n> SIZE=<mm>` (INDX Macros has no INDX Suite interface), and set the same nozzle diameter per extruder in the slicer: the print check stops a print made for another nozzle size.

What the Prusa kit for the CORE One and the CORE One L contains, and which tools can be ordered with it, is set by Prusa Research: see [prusa3d.com](https://www.prusa3d.com/applications/prusa-3d-printers-with-bondtech-indx_243519/).

## What Happens If a Tool Change Fails in the Middle of a Print?

A failed pickup in a print pauses the print with the heater off. Once you have dealt with it, `RESUME` runs the tool change again. INDX does not retry by itself, since a second attempt could drive into a tool the first one pulled partly out of its dock. See [A Pickup Fails the Seat Check](troubleshooting.md#a-pickup-fails-the-seat-check) and [No Automatic Retry](troubleshooting.md#no-automatic-retry). A failed pickup inside G28 (the reference tool fetch) always stops, so a print start stops with it.

## Is the Induction Heating Safe? Any RF Interference?

In normal use, yes. INDX has been tested and approved in accordance with Swedish law and the guidelines of **Elsäkerhetsverket** (the Swedish National Electrical Safety Board), the authority responsible for electrical safety and electromagnetic compatibility (EMC) in Sweden. Elsäkerhetsverket enforces the EU Low Voltage Directive (LVD, 2014/35/EU) and the EMC Directive (2014/30/EU), which together require that electrical products are safe to use and neither cause nor are affected by electromagnetic interference.

The induction coil in the head works at close range and low power, and makes a magnetic field local to the nozzle. It is not a transmitter: it does not send RF energy across the room. EMC testing found no interference with 3D printers, Wi-Fi networks or other common equipment in the same space.

The heater is strong and fast, so the checks that watch it must stay on: do not raise or turn off the heater model limit or the heater checks ([First heat-up and the heater model](first-startup.md#5-first-heat-up-and-the-heater-model)).

## Can I Add More Tools After the First Setup?

Yes. More Thin Passive Tools can be bought and added at any time, from Bondtech and from Prusa. Add the dock with the INDX Suite interface's Tool library (Settings) or `INDX_DOCK_ADD`, which measures it ([Docks](../README.md#docks)), then measure the new tool's offsets (`INDX_CAL_Z TOOLS=<n>`, and its XY offset).

On the Development Kit the limit is the room in the dock row. On the Prusa CORE One / CORE One L kit both printers take at most 8 tools: you can buy tools beyond those in your kit, but not have more than 8 installed on the printer.

## Does INDX Work With Marlin?

No. The INDX hardware needs Klipper, Kalico or RepRapFirmware (RRF); Marlin is not supported. INDX Suite, the software this documentation describes, runs on Kalico or Klipper.

## Can I Set Standby or Preheat Temperatures for Parked Tools?

No. A passive tool has no electronics, so a tool in its dock cannot be heated. Do not set standby temperatures for the tools in the slicer: INDX ignores a temperature for a tool that is not on the head, so they do nothing. See [No Preheat, No Standby Temperatures](temperature-and-speed.md#no-preheat-no-standby-temperatures).

## Is RepRapFirmware (RRF) Supported?

The INDX hardware runs on RRF with the Duet INDX Toolboard: see the [Duet INDX Toolboard documentation](https://docs.duet3d.com/en/Duet3D_hardware/Duet_3_family/INDX_Toolboard) for flashing and configuration. INDX Suite (its macros, the INDX Suite interface and its modules) is for Kalico and Klipper only: [rrf.md](rrf.md). Ask on the [Bondtech Discord](https://discord.gg/XDX9jDXN6e) if you need help.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
