# INDX Suite Documentation Index

Every file in this folder, grouped by what you are doing. The main guide is the [README](../README.md); these files hold the detail behind it.

## Installing

Before you start, read [Requirements](../README.md#requirements) (the full install needs Kalico) and [Full Install (Recommended) or INDX Macros](../README.md#full-install-recommended-or-indx-macros). The same install step by step, from opening a terminal on the printer, is in [beta-install.md](beta-install.md).

On the printer (SSH):

1. Clone the INDX repository (`BondtechAB/INDX` on GitHub, its `suite-beta` branch) into the folder `~/INDX-Suite`.
2. Go into that folder.
3. Run the installer: `./install.sh` for the full install, or `./install.sh --macros-only` for INDX Macros. Run one of the two, not both.

```sh
git clone -b suite-beta https://github.com/BondtechAB/INDX.git ~/INDX-Suite
cd ~/INDX-Suite
./install.sh
```

Then follow steps 4 to 6 of [beta-install.md](beta-install.md#4-printercfg): the include lines in `printer.cfg`, the restart and the setup. What the installer does: [What the Installer Does](../README.md#what-the-installer-does).

## About INDX

- [about-indx.md](about-indx.md): What is INDX, what are the Smart Head and the Thin Passive Tools, and how does a tool change go?
- [kits.md](kits.md): What is in the Development Kit, and which tools and accessories do I choose?
- [supported-printers.md](supported-printers.md): Which printers have an INDX integration, and which community builds are there?
- [hardware-specs.md](hardware-specs.md): What are the values and connectors of the Smart Head, the INDX board, the Link Board and the tools, and what do the LEDs and error codes mean?
- [faq.md](faq.md): Short answers: how many tools, wipe tower, mixed nozzle sizes, standby temperatures, RRF and more.

## Building a Printer

In this order, then on to [Getting Started](#getting-started):

- [requirements.md](requirements.md): What do my printer, its electronics and its software need, and what do I need ready before I start?
- [hardware-install.md](hardware-install.md): How do I fit the Smart Head, part cooling and the docks, and wire the head?
- [flashing.md](flashing.md): How does the INDX board get its first firmware by hand, and its updates from the INDX Suite interface?
- [printer-cfg.md](printer-cfg.md): Which sections does printer.cfg need for INDX, and which go in before the INDX software is installed?
- [first-startup.md](first-startup.md): What do I check when the printer first powers up, before the INDX software, and which checks does the setup run for me?
- [beta-install.md](beta-install.md): Then install the INDX software, which adds the include lines to printer.cfg, and run `INDX_SETUP`.
- [rrf.md](rrf.md): What does an INDX printer on RepRapFirmware need?

## Getting Started

- [beta-install.md](beta-install.md): How do I install the beta, step by step?
- [upgrading.md](upgrading.md): How do I move from INDX main, what does the installer do to `indx.cfg`, and how do my PAUSE, RESUME and CANCEL_PRINT macros work with INDX?
- [indx-macros-safe-side.md](indx-macros-safe-side.md): What does INDX Macros do where a check needs the full install?
- [setup-streamline.md](setup-streamline.md): How does the setup guide run, in what order, and what does each routine do?
- [web-page.md](web-page.md): What does the INDX Suite interface show, and how is it installed and updated?

## How To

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

## Look Up

- [commands.md](commands.md): Which commands work by hand, which old command names still work, and where are the other commands?
- [saved-variables.md](saved-variables.md): Where does each measurement go, and what does each variable in `variables.cfg` mean?
- [troubleshooting.md](troubleshooting.md): A tool change or print stopped: what does the message mean and what do I do?
- [troubleshooting-hardware.md](troubleshooting-hardware.md): The board does not connect, the extruder runs the wrong way, the nozzle does not heat or a tool jams: what do I check?
- [beta-known-issues.md](beta-known-issues.md): Is what I see normal in this beta?
- [machine-and-host.md](machine-and-host.md): What are the distances on the head, the speed modes, the firmware notes and the advice for small hosts?
- [accessibility.md](accessibility.md): What does the accessibility checklist for the interface, dialogs, console and display say?
- [credits.md](credits.md): What is INDX built on, and who helped?

## How It Works

- [tool-change-checks.md](tool-change-checks.md): How do latch homing, the latch at rest, the seat check, frozen filament, the park check, the heater soft stop and the return over the infill work?
- [z-reference.md](z-reference.md): How does INDX define Z: true contact, the trigger offset, the first-layer gap and the tool expansion profile?
- [park-cool.md](park-cool.md): How does the part fan cool a parked tool's nozzle?
- [pickup-position.md](pickup-position.md): Where did the pickup position check go?
- [tip-forming.md](tip-forming.md): Why and how is the filament tip shaped before a park?
- [machine-and-host.md](machine-and-host.md): How does INDX run long prints on a small host?

## Designing and Community

- [designing.md](designing.md): How do I design a dock, part cooling or a printer integration, and where are the CAD files?
- [community.md](community.md): Where do I ask for help, and how do I contribute a printer integration?
- [extensions.md](extensions.md): How do I write an extension (a station, event hooks, settings), step by step, and what does each option do?
- [api.md](api.md): What can a touch screen, a tool manager, a Klipper module or a script read from INDX Suite and send to it, and which of it is stable?
- [extension-api-changes.md](extension-api-changes.md): What changed for a tool manager or another extension in each beta, and what do `api` and `api_minor` mean?

## Beta

- [whats-new.md](whats-new.md): What does the beta add, in one line each, and what do I check when I come from the closed beta?
- [beta-known-issues.md](beta-known-issues.md): Which behaviors look like faults but are not?
- [beta-data.md](beta-data.md): What do the print summary, the support log, the support bundle and the feedback questions record?

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
