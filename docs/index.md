# INDX Suite Documentation Index

Every file in this folder, grouped by what you are doing. The main guide is the [README](../README.md); these files hold the detail behind it.

## About INDX

- [about-indx.md](about-indx.md): What is INDX, what are the Smart Head and the Thin Passive Tools, and how does a tool change go?
- [kits.md](kits.md): What is in the Development Kit, and which tools and accessories do I choose?
- [supported-printers.md](supported-printers.md): Which printers have an INDX integration, and which community builds are there?
- [hardware-specs.md](hardware-specs.md): What are the values and connectors of the Smart Head, the INDX board, the Link Board and the tools, and what do the LEDs and error codes mean?
- [faq.md](faq.md): Short answers: how many tools, wipe tower, mixed nozzle sizes, standby temperatures, RRF and more.

## Building a printer

In this order, then on to [Getting started](#getting-started):

- [requirements.md](requirements.md): What do my printer, its electronics and its software need, and what do I need ready before I start?
- [hardware-install.md](hardware-install.md): How do I fit the Smart Head, part cooling and the docks, and wire the head?
- [flashing.md](flashing.md): How does the INDX board get its first firmware by hand, and its updates from the INDX Suite interface?
- [printer-cfg.md](printer-cfg.md): Which sections does printer.cfg need for INDX, and which go in before the INDX software is installed?
- [first-startup.md](first-startup.md): What do I check when the printer first powers up, before the INDX software, and which checks does the setup run for me?
- [beta-install.md](beta-install.md): Then install the INDX software, which adds the include lines to printer.cfg, and run `INDX_SETUP`.
- [rrf.md](rrf.md): What does an INDX printer on RepRapFirmware need?

## Getting started

- [beta-install.md](beta-install.md): How do I install the beta, step by step?
- [upgrading.md](upgrading.md): How do I move from INDX main, what does the installer do to `indx.cfg`, and how do my PAUSE, RESUME and CANCEL_PRINT macros work with INDX?
- [indx-macros-safe-side.md](indx-macros-safe-side.md): What does INDX Macros do where a check needs the full install?
- [setup-streamline.md](setup-streamline.md): How does the setup guide run, in what order, and what does each routine do?
- [web-page.md](web-page.md): What does the INDX Suite interface show, and how is it installed and updated?

## How to

- [print-start.md](print-start.md): How does the print start prime the tools, lay out the purge lane and use a purge station or the prime bucket?
- [extensions/prime_bucket/README.md](../extensions/prime_bucket/README.md) (outside this folder, next to the extension): What is the prime bucket station, what do I print for it and where does it go, and how is it installed, calibrated and set?
- [prime-clean.md](prime-clean.md): What does `PRIME_CLEAN` do step by step, and how do I tune the prime line?
- [hot-clean.md](hot-clean.md): How do the nozzle taps work in other steps, and how do I tune them?
- [by-hand.md](by-hand.md): How do I take a tool off by hand, and set the latch record when it is wrong?
- [docks.md](docks.md): What else is there to know about docks: spacing, ooze stoppers, the careful approach and the jog?
- [dock-sensors.md](dock-sensors.md): How do I add switches that tell INDX whether a dock holds a tool?
- [remap.md](remap.md): How do tool mapping and spool join work?
- [scanner.md](scanner.md): How do I set up and use the eddy current scanner, Beacon or Cartographer for meshes and the Z home?
- [tool-align.md](tool-align.md): How do I measure the tools' XY offsets with an inductive sensor?
- [tip-forming.md](tip-forming.md): How is a tip formed short and blunt, and how do I tune it per material?
- [using-indx.md](using-indx.md): How do I load filament, manage the filament path, change tools from the console and set up the slicer?
- [temperature-and-speed.md](temperature-and-speed.md): How do temperatures work with induction heating, and how do the tool change speed modes scale?
- [maintenance.md](maintenance.md): What do I inspect on the head, when is the health check due, and how do I do a cold pull?
- [calibration-by-hand.md](calibration-by-hand.md): How do I run or check a calibration step myself from the console?

## Look up

- [commands.md](commands.md): Which commands work by hand, which old command names still work, and where are the other commands?
- [saved-variables.md](saved-variables.md): Where does each measurement go, and what does each variable in `variables.cfg` mean?
- [troubleshooting.md](troubleshooting.md): A tool change or print stopped: what does the message mean and what do I do?
- [troubleshooting-hardware.md](troubleshooting-hardware.md): The board does not connect, the extruder runs the wrong way, the nozzle does not heat or a tool jams: what do I check?
- [beta-known-issues.md](beta-known-issues.md): Is what I see normal in this beta?
- [machine-and-host.md](machine-and-host.md): What are the distances on the head, the speed modes, the firmware notes and the advice for small hosts?
- [accessibility.md](accessibility.md): What does the accessibility checklist for the interface, dialogs, console and display say?
- [credits.md](credits.md): What is INDX built on, and who helped?

## How it works

- [tool-change-checks.md](tool-change-checks.md): How do latch homing, the latch at rest, the seat check, frozen filament, the park check, the heater soft stop and the return over the infill work?
- [z-reference.md](z-reference.md): How does INDX define Z: true contact, the trigger offset, the first-layer gap and the tool expansion profile?
- [park-cool.md](park-cool.md): How does the part fan cool a parked tool's nozzle?
- [pickup-position.md](pickup-position.md): How does INDX notice lost X or Y steps at a pickup?
- [tip-forming.md](tip-forming.md): Why and how is the filament tip shaped before a park?
- [machine-and-host.md](machine-and-host.md): How does INDX run long prints on a small host?

## Designing and community

- [designing.md](designing.md): How do I design a dock, part cooling or a printer integration, and where are the CAD files?
- [community.md](community.md): Where do I ask for help, and how do I contribute a printer integration?
- [extension-api-changes.md](extension-api-changes.md): What changed for a tool manager or another extension in each beta, and what do `api` and `api_minor` mean?

## Beta

- [whats-new.md](whats-new.md): What does the beta add, in one line each, and what do I check when I come from the closed beta?
- [beta-known-issues.md](beta-known-issues.md): Which behaviors look like faults but are not?
- [beta-data.md](beta-data.md): What do the print summary, the support log, the support bundle and the feedback questions record?

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
