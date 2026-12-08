# What's New in the INDX Suite Beta

What the INDX Suite beta adds to INDX, one line for each feature, with a link to the section that explains it. The full list against INDX main, change by change, is in [PATCH_NOTES.md](../PATCH_NOTES.md).

## Contents

- [What the Beta Adds](#what-the-beta-adds)
- [Since the Open Beta Opened](#since-the-open-beta-opened)
- [Coming From the Closed Beta](#coming-from-the-closed-beta)
- [Thanks to the Closed Beta Testers](#thanks-to-the-closed-beta-testers)

## What the Beta Adds

- **Startup gate.** For about 5 s after a restart, while INDX restores its saved state, `G28`, `CHANGE_TOOL` and `PARK_TOOL` refuse with "INDX is still starting up". See [After a Restart](../README.md#after-a-restart-indx-is-still-starting-up).
- **Pickups and the seat check.** Signed seat check, over-force and loose-tool stops, a misload stop, the half-seated interlock, no automatic retry, and a latch homing far from its stop is not trusted. See [Tool changes and their checks](../README.md#tool-changes-and-their-checks).
- **Pickup position check (full install).** Every sensed pickup compares where the clamp starts with that dock's recent pickups, and stops before the head moves on when X or Y may have lost steps. See [Pickup position check](pickup-position.md#pickup-position-check-full-install).
- **No probing with a frozen tool, and tip shaping.** A tool whose cold pickup met frozen filament never probes. G28, the print start and `CAL_Z_LOADED` unfreeze it themselves, and the print start and the INDX routines that need a clean Z home first clean a loaded reference tool on the bed (on by default; a G28 you type only homes). `INDX_TIP_SHAPE` forms the tip so the next cold pickup is not frozen; the print end and `LOAD_FILAMENT` run it by default. See [Frozen filament and probing](../README.md#frozen-filament-and-probing).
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

## Since the Open Beta Opened

The first update after the open beta opened on 4 December 2026. *(Run on one printer so far: the stale dock marking, homing with X first, the tip forming after a load, and a typed `G28` that homes without cleaning; tool change time measured the same as before. Everything else below is checked off the printer only.)* Update from the INDX page (Settings, Update INDX) or the update manager in Mainsail or Fluidd, then restart the Klipper service, not only RESTART. A finished setup stays finished.

- **G28 only homes.** A G28 you type no longer heats and primes the reference tool. The print start, the hot clean, `CAL_Z_LOADED` and `INDX_CAL_TRIGGER` ask for that clean themselves, and G28 still cleans right after it unfroze the tool. When the reference tool has filament and is not flagged clean, G28 says so in one line; the new `INDX_REF_CLEAN` cleans it on the bed and homes Z again. See [G28 with a Loaded Reference Tool](tool-change-checks.md#g28-with-a-loaded-reference-tool).
- **The print start cleans the reference tool after the gantry levelling,** on its last Z home before the mesh, not before the levelling. On a gantry that is not levelled, the clean runs at the surface its cold taps found, and its hot tap lowers that by at most 0.10 mm.
- **`PRIME_CLEAN` and the first-layer trim.** Your trim no longer reads as `the bed is <mm> mm lower than Z0 says`, and a negative trim no longer presses the coast and wipe deeper. A tap that measured nothing, or a hot tap that disagrees strongly with the cold one, is tapped again once; a hot tap that still disagrees keeps the cold contact instead of stopping. See [PRIME_CLEAN](prime-clean.md).
- **The print start asks about a homing that is not INDX's.** When `printer.cfg` replaces INDX's `[homing_override]`, a print start asks before anything heats: the full install waits paused with a dialog, INDX Macros stops the start. "Proceed anyway" prints with your homing, and "Remember my choice" keeps that until you turn it off in Settings. See [The Print Start Asks About the Homing](troubleshooting.md#the-print-start-asks-about-the-homing).
- **A print start that stops after a dialog cancels the print.** After the tool mapping or homing dialog, a start that stops no longer leaves a paused print that RESUME would run without its print start: the print is cancelled and RESUME is refused until it ends. See [The Print Start Stopped After a Dialog](troubleshooting.md#the-print-start-stopped-after-a-dialog).
- **X can home before Y.** For machines where Y cannot home until X is at a known place: `INDX_SETTING MACRO=_INDX_HOME_AXIS VAR=order VALUE=xy`. Y first stays the default. With X first and Y not known, G28 moves nothing and asks you to confirm that the head is clear of the docks; in a print it stops instead. A hook of your own runs between the two homes (`_INDX_XY_HOME_BETWEEN`), and the 30 mm move off the stops can be turned off. See [Homing](printer-cfg.md#homing).
- **G28 with an empty head after a park.** The seat check weighs the head against the last park's empty reading (up to 10 minutes old), so load cell drift since the calibration no longer reads as a tool on the head. See [G28 Sees a Tool on an Empty Head](troubleshooting.md#g28-sees-a-tool-on-an-empty-head).
- **A changed `[stepper_y]` marks the docks.** INDX keeps the Y axis each dock was measured with. After a change of `position_endstop` or the homing direction, however it was made, pickups and parks at those docks are refused until they are measured again. The clearance guide gives the `[bed_mesh]`, `[safe_z_home]`, `[quad_gantry_level]` and `[z_tilt]` values in the same message, gives no numbers when the docks disagree in Y, and the load cell step never offers a pickup from a dock measured before the change. See [Saved Y Positions After Shifting the Y Axis](beta-known-issues.md#saved-y-positions-after-shifting-the-y-axis-for-the-clearance-line).
- **A heater model per nozzle kind.** `INDX_CAL_HEATER TOOL=<n>` stores its result for that tool's nozzle kind (CHT or Standard), and every pickup runs on its kind's model. An install with no stored model runs as before. See [One Heater Model per Nozzle Kind](first-startup.md#one-heater-model-per-nozzle-kind).
- **Loading a material without a preset.** `LOAD_FILAMENT` and `INDX_LOAD` take a material that has no preset when you give `TEMP=`, and say in one line what they assumed.
- **A weak hold in a print pauses the print.** When the hold check after a pickup stops in a print, the print pauses instead of being cancelled; RESUME parks the tool and picks it up again.
- **The support bundle opens with a report.** `REPORT.md` in the zip is one page of what the bundle's logs say, counted and sorted by fixed rules: the stops and errors and how often each came, the log's lines around the last stop, parks by time on the head, a row per tool, the prints, setup, the settings changed on the INDX page, Klipper's shutdowns and tracebacks. It gives no cause and no advice, and it holds nothing the bundle's files do not. For an older bundle: `python3 klipper_extras/indx_report.py <the zip>` on any computer with Python 3. See [The Support Report](beta-data.md#the-support-report). *(Checked off the printer only.)*
- **A park whose latch homing finds no stop homes once more** in the dock before it stops. A second stop is not taken as proof: the head is checked for a tool after the exit, as before. See [A Park Whose Unlock Lost Steps](beta-known-issues.md#a-park-whose-unlock-lost-steps).
- **Tip forming keeps the nozzle above the extrusion minimum** while it cools, so its moves no longer stop with `Extrude below minimum temp`. See [Tip Forming](tip-forming.md).
- **Installer.** The closing text lists the two required includes only (the menu include separately, and only with a `[display]`). `install.sh --uninstall` removes what the install added, and `--dry-run` shows it first. See [Uninstalling](beta-install.md#uninstalling).
- **Smaller things.** The cold pull runs without `Malformed command`. The camera step no longer picks the INDX page's own webcam entry and lets you choose between two or more cameras. Unload marked tools on the Filament card. The question after a print explains Blobs and Starving. A pickup position stop after earlier off readings at the same dock names the tool and its dock first. The release by hand records the latch open only when the opening was proven.

After that update *(checked off the printer only)*:

- **A single tool, no dock.** For a printer with one tool and no dock: the tool goes on the head by hand and stays there, the setup counts 6 steps with nothing of the docks or the tool change in it, and a tool change, a park or a print for another tool is refused before anything moves. See [A Single Tool, No Dock](../README.md#a-single-tool-no-dock).
- **Tools with different nozzle sizes in one file.** The preflight compared every tool with the nozzle size of the slicer's first tool, so a file sliced for a 0.25 mm T0 and 0.4 mm tools was refused at every tool but T0 ("T1 has a 0.40 mm nozzle, the file is sliced for 0.25 mm"). It now reads each tool's size from the file's own `nozzle_diameter` line, and the remap does the same.
- **Stop ends a filament load, and a loaded tool is asked about first.** With the full install, `INDX_STOP` from the console, the INDX page's stop button or a screen ends a load that is running: after its pickup, in its heat-up or in its feed. Before, it waited until the load was over. The feed Klipper had already planned, a few seconds, still runs. A load into a tool that has a material recorded no longer starts by itself: `INDX_LOAD` asks (Unload first, or Load anyway) and `LOAD_FILAMENT` refuses unless `RELOAD=1`. A macro of your own that loads into such a tool needs `RELOAD=1` on its `LOAD_FILAMENT` line. See [Loading Filament](using-indx.md#loading-filament).
- **A park whose unlock did not move the latch.** Seen on one printer after a tool had been on the head for most of an hour: the unlock moved nothing, the latch homing in the dock found no stop, the second homing found one further in than it accepted, and the print stopped with `T<n> may still hang on the head` although the tool was in its dock. The second homing now takes such a stop when both searches together fit within the latch travel: the two have opened the latch, the head is probed for a tool after the exit as after any unlock that ran short, and the park goes on when it is empty (with no load cell reading to probe with, the stop stays). Why the unlock moved nothing there is not known yet.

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
