# What's New in the INDX Suite Beta

What the INDX Suite beta adds to INDX, one line for each feature, with a link to the section that explains it. The full list against INDX main, change by change, is in [PATCH_NOTES.md](../PATCH_NOTES.md).

## Contents

- [What the Beta Adds](#what-the-beta-adds)
- [Coming From the Closed Beta](#coming-from-the-closed-beta)
- [Thanks to the Closed Beta Testers](#thanks-to-the-closed-beta-testers)

## What the Beta Adds

- **Startup gate.** For about 5 s after a restart, while INDX restores its saved state, `G28`, `CHANGE_TOOL` and `PARK_TOOL` refuse with "INDX is still starting up". See [After a Restart](../README.md#after-a-restart-indx-is-still-starting-up).
- **Pickups and the seat check.** Signed seat check, over-force and loose-tool stops, a misload stop, the half-seated interlock, no automatic retry, and a latch homing far from its stop is not trusted. See [Tool changes and their checks](../README.md#tool-changes-and-their-checks).
- **Pickup position check (full install).** Every sensed pickup compares where the clamp starts with that dock's recent pickups, and stops before the head moves on when X or Y may have lost steps. See [Pickup position check](pickup-position.md#pickup-position-check-full-install).
- **No probing with a frozen tool, and tip shaping.** A tool whose cold pickup met frozen filament never probes. G28, the print start and `CAL_Z_LOADED` unfreeze it themselves, and G28 first cleans a loaded reference tool on the bed (on by default). `INDX_TIP_SHAPE` forms the tip so the next cold pickup is not frozen; the print end and `LOAD_FILAMENT` run it by default. See [Frozen filament and probing](../README.md#frozen-filament-and-probing).
- **Homing seat check on by default** (`home_check_seat: True` in a new `indx.cfg`). See [Homing seat check](../README.md#homing-seat-check-home_check_seat).
- **Purge lane.** `prime_area` keeps the lane inside a rectangle, `prime_near_print` puts it next to the print, and a prime on an old purge line moves to a spare slot. See [Where the purge goes](print-start.md#where-the-purge-goes).
- **Upgrade from INDX main.** `install.sh` and the INDX page's Repair bring your `indx.cfg` up to the INDX Suite template, and Mainsail's and Fluidd's RESUME and CANCEL_PRINT run INDX's hooks without a hand edit. See [Upgrading from INDX main](upgrading.md#upgrading-from-indx-main).
- **Support log download** on the Help tab, with a note on what is in it. See [The support log](beta-data.md#the-support-log).
- **Print summary and support bundle (beta data).** One compact summary line per print in the support log (each tool change's purge station visit, frozen lock, park cooling and infill return; the print's Z homes, scanner mesh quality and host memory). Make a support bundle: one zip with the support log, the settings and the Klipper and Moonraker log tails, network and personal values taken out, never uploaded. See [Print summary and support bundle](beta-data.md#print-summary-and-support-bundle).
- **Feedback (beta).** One-click questions once the printer is idle, after a print and after a stop, a failed setup step or troubleshooting; the answers go into the support log. See [Feedback after prints](beta-data.md#feedback-after-prints-beta).
- **Errors print once.** With the full install, an error raised deep inside nested macros prints once in the console instead of once per macro level.
- **Heater soft stop** (full install). A heater that drifts from its target pauses the print before Klipper's heater check would shut Klipper down. See [Heater soft stop](../README.md#heater-soft-stop).
- **Scanner bed mesh.** `INDX_SCANNER_MESH` runs Kalico's rapid scan with the eddy scanner, zeroed where the load cell set Z; the print start's `MESH=scanner` reuses a scan made at the same bed temperature. See [Scanner bed mesh](scanner.md#scanner-bed-mesh).
- **Tool expansion profile** (optional). `INDX_CAL_TOOL_EXPANSION` measures how far each empty tool's nozzle grows from cold to 250 °C, and every warm or hot tap of that tool is corrected for it. See [Tool expansion profile](z-reference.md#tool-expansion-profile).
- **Inductive XY alignment** with a fixed inductive sensor: [docs/tool-align.md](tool-align.md).
- **Scanner Z seek**, a contactless first approach before the load cell Z home: [docs/scanner.md](scanner.md#safer-z-home-full-install).
- **Z offsets.** A tool change carries only your babystep into the global Z offset (a jump over 0.5 mm is reported, not saved). G28 drops a print start re-zero left by an earlier print. The reference tool's Z offset is always 0 (`INDX_REF_Z_ZERO` fixes an old config once).

## Coming From the Closed Beta

The move itself, from the zip's folder to this install, is in [beta-install.md](beta-install.md#coming-from-the-closed-beta). After it:

- **Restart the Klipper service, not only RESTART.** INDX's Klipper modules load once per start of the service: in Mainsail or Fluidd, the power menu, Services, restart Klipper, or in the terminal `sudo systemctl restart moonraker klipper`.
- **From beta 7 or later, nothing has to be calibrated or set up again.** A finished setup stays finished.
- **From beta 6 or earlier:** unload every tool and run the lock force step again from the Setup tab (`INDX_CAL_LOCK CONFIRM=1`). From beta 3 or earlier with the eddy scanner, also measure the twist map once ([Twist Map](scanner.md#twist-map)).
- **Look at the console after the restart.** A warning that `printer.cfg` has its own macro with an INDX macro's name means that macro has been running in place of INDX's: [A Macro of Your Own Has an INDX Macro's Name](troubleshooting.md#a-macro-of-your-own-has-an-indx-macros-name) has the steps.
- **Check `[extruder]` in `printer.cfg` for `max_extrude_cross_section: 50.0`.** Without it Klipper shows one INDX warning line at its start and the print start stops before it heats, with the line to add.
- **After a camera step, tell INDX when the camera is off the bed:** `INDX_CAM_OFF_BED`, or the button in the "Camera On The Bed?" dialog. Until then a Z home near where the camera stood stops and asks.
- **If the setup asked you to shift the Y axis and you have not changed `[stepper_y]`:** run `INDX_CLEARANCE_GUIDE` again. Docks at their nominal place now pass. If you made the change and measured the docks again, leave it: it is right as it is.
- **A tool loaded as PLA before beta 14.1 keeps the old preset** until it is loaded again. To give it the new one now: `SET_TOOL_FILAMENT TOOL=<n> DENSITY=1.24 HEAT_CAPACITY=2.40`.

## Thanks to the Closed Beta Testers

INDX Suite went through fifteen closed betas before it came here. These testers ran them on their own printers and sent the reports, support bundles and ideas behind many of the fixes and features above. By their Discord names:

**Brian Ehlers**, **Codur**, **fawwood**, **Gepstra**, **hartk**, **HVFDesigns**, **Ivo97**, **jos**, **kevinwhitcom**, **Mistermaker**, **Nero3D**, **onewordFOURWORDS**, **steviemcwonder**, **sympathikus**, **thunderkeys**, **Xeroxd**, **YourBuddyDinec**.

The contributions credited one by one are in [credits.md](credits.md#contributors).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
