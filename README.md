# INDX Suite (Beta)

INDX Suite is Bondtech's tool changer software for Kalico and Klipper: the INDX macros, the INDX Suite interface, Klipper modules for latch homing, the clog watch and the support log, and a Moonraker component for updates and toolhead firmware. It comes as the full install (recommended) or as INDX Macros, the macros only ([Full Install (Recommended) or INDX Macros](#full-install-recommended-or-indx-macros)). This README is the documentation of INDX Suite, which is in beta. `PATCH_NOTES.md` lists what changed against the current public INDX release.

![The INDX Suite interface in its dark theme, on the Tools tab: the header with Connected, the status line "Connected. Homed. Head empty.", the tabs Tools, Setup, Print, Help and More; the At a Glance card, where Printer, Head and Calibration each show a green dot; Head: by hand folded; and the Tools card with a tile per dock, T0 to T3, each tool docked, named, with its color, a 0.4 mm nozzle, its material (PLA, PETG, PLA, TPU), the filament used so far, Tip clean, and the buttons Pick up, Seated, Load and Unload.](docs/img/page-hero.png)

*The INDX Suite interface, which comes with the full install: the printer's state, the setup, the tools and the help in one place. Here the printer is set up and idle, with every tool in its dock. Example values, not from a printer.*

## Installing

Before you start, read [Requirements](#requirements) (the full install needs Kalico) and [Full Install (Recommended) or INDX Macros](#full-install-recommended-or-indx-macros). The same install step by step, from opening a terminal on the printer, is in [docs/beta-install.md](docs/beta-install.md).

On the printer (SSH):

1. Clone the INDX repository (`BondtechAB/INDX` on GitHub, its `suite-beta` branch) into the folder `~/INDX-Suite`.
2. Go into that folder.
3. Run the installer: `./install.sh` for the full install, or `./install.sh --macros-only` for INDX Macros. Run one of the two, not both.

```sh
git clone -b suite-beta https://github.com/BondtechAB/INDX.git ~/INDX-Suite
cd ~/INDX-Suite
./install.sh
```

Then follow steps 4 to 6 of [docs/beta-install.md](docs/beta-install.md#4-printercfg): the include lines in `printer.cfg`, the restart and the setup. [examples/printer-indx.cfg](examples/printer-indx.cfg) collects every `printer.cfg` section INDX recommends (the extruder, saved variables, part fan, the full install's options and the hardware add-ons), with notes.

What the installer sets up, and the sections only some hardware needs: [What the Installer Does](#what-the-installer-does).

## Where to Start

Known issues and normal behavior in this beta (frozen pickups, high hot taps, the return over the infill, memory on 1 GB hosts, macro reloads, clog warnings, scanner twist map and the service restart): [docs/beta-known-issues.md](docs/beta-known-issues.md).

This documentation can contain errors and may not match your machine. See [About This Documentation](#about-this-documentation).

- New to INDX: what it is ([docs/about-indx.md](docs/about-indx.md)), the kits ([docs/kits.md](docs/kits.md)) and the printers it fits ([docs/supported-printers.md](docs/supported-printers.md)).
- Building an INDX printer, in this order (see [Building an INDX Printer](#building-an-indx-printer)):
    1. [requirements](docs/requirements.md)
    2. [hardware installation](docs/hardware-install.md)
    3. [flashing the INDX board](docs/flashing.md) by hand
    4. the board's sections of [printer.cfg](docs/printer-cfg.md), without the INDX include lines
    5. the [first-startup checks](docs/first-startup.md#before-the-indx-software) that need no INDX command
    6. [installing the INDX software](#installing), which adds the include lines
    7. `INDX_SETUP`
    8. the input shaper, after the setup's first home
- Install: see [Installing](#installing), or step by step in [docs/beta-install.md](docs/beta-install.md).
- First setup: [Setup and Calibration](#setup-and-calibration), then `INDX_SETUP`.
- Slicer setup: with the full install, the Print tab of the INDX Suite interface has the settings and the G-code to paste; with INDX Macros, the G-code is in [docs/using-indx.md](docs/using-indx.md#the-g-code-for-prusaslicer-and-orcaslicer). See [Slicer Setup](#slicer-setup).
- Something stopped or looks wrong: [docs/troubleshooting.md](docs/troubleshooting.md) and [docs/beta-known-issues.md](docs/beta-known-issues.md); the hardware, the connection and the first setup in [docs/troubleshooting-hardware.md](docs/troubleshooting-hardware.md); short answers in [docs/faq.md](docs/faq.md).
- Every topic file in docs/, grouped by what you are doing: [docs/index.md](docs/index.md).

---

## Contents

All documentation: [docs/index.md](docs/index.md).

1. [New in This Beta](#new-in-this-beta)
2. [About INDX and the Kits](#about-indx-and-the-kits)
3. [Building an INDX Printer](#building-an-indx-printer)
4. [Install and Upgrade](#install-and-upgrade)
5. [Essential, Plus and Pro](#essential-plus-and-pro)
6. [Setup and Calibration](#setup-and-calibration)
7. [Tool Changes and Their Checks](#tool-changes-and-their-checks)
8. [Everyday Use and Upkeep](#everyday-use-and-upkeep)
9. [How INDX Defines Z](#how-indx-defines-z)
10. [Print Start](#print-start)
11. [Loading Filament](#loading-filament)
12. [Hot Cleaning and Nozzle Taps](#hot-cleaning-and-nozzle-taps)
13. [PRIME_CLEAN](#prime_clean)
14. [ZERO_Z_ACTIVE_TOOL](#zero_z_active_tool)
15. [Checking a Nozzle Tip Without a Camera](#checking-a-nozzle-tip-without-a-camera)
16. [Bed Mesh, Scanner and XY Sensors](#bed-mesh-scanner-and-xy-sensors)
17. [Machine Geometry and Clearances](#machine-geometry-and-clearances)
18. [Speeds, Forces and Drift](#speeds-forces-and-drift)
19. [Firmware Notes](#firmware-notes)
20. [Long Prints and Small Hosts (Raspberry Pi 3B)](#long-prints-and-small-hosts-raspberry-pi-3b)
21. [Saved Variables](#saved-variables)
22. [Troubleshooting and the Support Log](#troubleshooting-and-the-support-log)
23. [Development Tools](#development-tools)
24. [Designing for INDX and Community](#designing-for-indx-and-community)
25. [About This Documentation](#about-this-documentation)
26. [Credits](#credits)
27. [Documentation index](docs/index.md)

---

## New in This Beta

What the INDX Suite beta adds, one line for each feature with a link to its section, what to check when you come from the closed beta, and thanks to its testers: [docs/whats-new.md](docs/whats-new.md).

## About INDX and the Kits

INDX (INduction Dynamic eXtruder) is Bondtech's automatic tool changer for FDM printers. One Smart Head stays on the gantry and heats the nozzle of the tool it holds with an induction coil; the Thin Passive Tools wait in their docks, each with its own filament path and nozzle and no electronics. What INDX is and how a tool change goes: [docs/about-indx.md](docs/about-indx.md).

![Line drawing of the INDX toolhead seen from the front left and a little below, with a tool seated in it; the tool is drawn in red, the head in the normal line colour, and the nozzle tip is at the bottom.](docs/img/head-and-tool-iso.svg)

*The INDX head with a tool seated in it. The tool is the red part.*

What INDX is, what comes in the Development Kit, which printers it fits and the values of every part. These describe the hardware; the rest of this README is the software that runs it.

- [docs/about-indx.md](docs/about-indx.md): what INDX is, the Smart Head, the Thin Passive Tools and the steps of a tool change.
- [docs/kits.md](docs/kits.md): what is in the Development Kit, and the tools and accessories you choose when you order.
- [docs/supported-printers.md](docs/supported-printers.md): the first-party integrations, the recognized community integrations and the unverified community builds.
- [docs/hardware-specs.md](docs/hardware-specs.md): the values and connectors of the Smart Head, the part cooling, the INDX board, the Link Board and the tools, with the status LEDs and the startup error codes.

## Building an INDX Printer

From a working printer to one running INDX, in this order. Each step needs the one before it: the INDX include lines in `printer.cfg` only resolve once `install.sh` has linked the INDX files, the INDX Suite interface flashes only a board that already runs Klipper firmware, and the direction and heater checks are INDX commands.

1. [docs/requirements.md](docs/requirements.md): what the printer, its electronics, its software and you need before you start, with the USB data pin swap.
2. [docs/hardware-install.md](docs/hardware-install.md): the Smart Head on the X carriage, part cooling, the dock and its height, the wiring and the switches, and the tools in the dock.
3. [docs/flashing.md](docs/flashing.md): flash the INDX board by hand the first time, from the Kalico tree or with `indx_klipper` on mainline Klipper. Later updates can come from the INDX Suite interface.
4. [docs/printer-cfg.md](docs/printer-cfg.md): the board's sections of `printer.cfg` (the INDX board, the extruder, the part fan, the accelerometer, saved variables, respond, the load cell probe), without the INDX include lines yet.
5. [docs/first-startup.md](docs/first-startup.md#before-the-indx-software): the checks that need no INDX command: the toolboard connects, the part fan spins, the accelerometer answers.
6. Install the INDX software ([Installing](#installing), step by step in [docs/beta-install.md](docs/beta-install.md)). Its step 4 adds the include lines to `printer.cfg`.
7. Run `INDX_SETUP` ([Setup and Calibration](#setup-and-calibration)): the extruder direction, the load cell, the first home, the docks, the heater model and the rest ([In the Setup Guide](docs/first-startup.md#in-the-setup-guide)).
8. Calibrate the input shaper, optional, after the setup's first home ([Input Shaper Calibration](docs/first-startup.md#6-input-shaper-calibration)).

On RepRapFirmware: [docs/rrf.md](docs/rrf.md), which INDX Suite does not cover.

## Install and Upgrade

The install commands are in [Installing](#installing), and the install step by step in [docs/beta-install.md](docs/beta-install.md). The sections below are the reference.

### Requirements

- **Kalico or Klipper, up to date** (update it before installing INDX). The full install needs Kalico; INDX Macros runs on either, on mainline Klipper with the `indx_klipper` module for the INDX board ([Mainline Klipper by Hand](docs/flashing.md#mainline-klipper-by-hand)). On mainline Klipper add `[force_move]` with `enable_force_move: True` to `printer.cfg` (G28 uses `SET_KINEMATIC_POSITION`; Kalico has it without the section). The eddy scanner needs a Kalico from October 2026 or later. <!-- EL-DOC-002 -->
- **The INDX head with its load cell.** Everything else is optional.

### Full Install (Recommended) or INDX Macros

INDX Suite comes as the full install (recommended) or as INDX Macros, the macros only.

**The full install is recommended for every INDX printer.** It needs Kalico. It installs the macros, the INDX Klipper modules, the INDX Suite interface (setup, troubleshooting, at a glance, the nozzle camera) with its Moonraker component, and the KlipperScreen menu. `install.sh` links everything from a git checkout, and Moonraker's update manager keeps it up to date; installed from a zip, as in the beta, INDX is updated with the next zip. The table below lists what only the full install has.

**INDX Macros** (`install.sh --macros-only`) runs the INDX macros on stock Kalico or Klipper with none of INDX's own Python: no INDX Klipper module, no INDX Moonraker component, so no INDX Suite interface. Kalico's own modules (its load cell, `gcode_shell_command`) work as on any printer.

- Every calibration, tool change and recovery works, from the console, Mainsail's or Fluidd's macro buttons and dialogs, KlipperScreen or the LCD menu.
- The macros that need INDX's Python are in the full install's own files (`indx_suite*.cfg`, `indx_ext*.cfg`, `indx_heat_watch*.cfg`), which INDX Macros does not install. The menus do not show them, and every INDX macro that would call one skips it.
- At every Klipper start and print start the console says in one line what is off and how to switch to the full install, and a dialog says it once per start until you choose **Do not show this again**.

Where a safety check needs the full install, INDX Macros takes the safe side instead of skipping it: frozen filament, the PAUSE park, the capped Z home, and M104 and M109. The rules are in [docs/indx-macros-safe-side.md](docs/indx-macros-safe-side.md).

| INDX Macros has | Only the full install has |
|---|---|
| setup steps and every calibration, with dialogs | the guided INDX Suite interface, at a glance, the troubleshooter |
| T-commands for the docks in indx.cfg (T0 to T3; add one per extra dock) | T-commands that follow the docks added from the interface |
| `INDX_PRINT_CHECK`: tools against the materials and nozzle sizes the slicer passes | preflight from the file's metadata, Spoolman remaining filament |
| notifications on the display, the console and Mobileraker | the interface's bell, Moonraker's notifier (Telegram, Discord, ntfy...) |
| load cell refinement (you type the result into printer.cfg) | applying it with one press, the calibration with a known weight (`INDX_CAL_LOADCELL_WEIGHT`) |
| a fixed latch lock; a tool with filament is pushed past the release, hot, before it probes | latch homing, the force lock with frozen filament detection, `INDX_CAL_LATCH`, `INDX_CAL_LOCK`, `INDX_TIP_GAP`, the misload check |
| Klipper's own heater check (it shuts Klipper down on a heater fault) | the heater soft stop (pauses the print first) |
| the setup asks once where your PAUSE parks | the PAUSE park guard at every PAUSE |
| | clog watch and `INDX_CLOG_TEST`, nozzle taps, the support log and the feedback questions, wear trends, tool change timings, faster tool changes, errors printed once, the return over the infill after a tool change, skipping a running soak, the extras |
| | extensions (tool managers, dock sensors, stations): [docs/extensions.md](docs/extensions.md) |
| | the eddy scanner's Z seek, mesh and twist calibration, the inductive XY sensor, sensorless CoreXY homing (their modules) |
| | nozzle camera XY (its image processing runs in the interface) |
| | toolhead firmware updates and one-press repairs from the interface |

### What the Installer Does

The installer also adds `[update_manager indx]` to moonraker.conf (and `[indx]` with the full install), following the branch that is checked out, so Moonraker's update manager keeps it current. Your own `indx.cfg` is copied from the template only when there is none; an existing one is brought up to the template (see [Upgrading from INDX main](docs/upgrading.md#upgrading-from-indx-main)). `--macros-only` links the core macros and the KlipperScreen menu, with `indx_macros_only.cfg` in place of the full install's files, and no Klipper module or Moonraker component. It removes those links when an earlier full install made them (then also remove their sections from `printer.cfg` and `[indx]` from moonraker.conf). Run the installer again after an update, because a new macro file needs its link. To move to the full install later, run `./install.sh`.

With the full install, `indx_includes.cfg` also loads the INDX modules (`indx_suite.cfg`: `[indx_api]`, `[indx_clog]`, `[indx_preflight]`, `[tmc_sg_log]`, `[indx_heat_watch]`) and the macros that need them (`indx_suite_*.cfg`), so `printer.cfg` needs no section for them.

- A new macro file of the full install that an update brings needs its link (the INDX Suite interface's Repair, or `install.sh`). Until then homing and tool changes refuse and the console says so.
- Options go into printer.cfg under the same section name, and Klipper merges the two: for example `[indx_clog]` with `mode: pause`, or `tc_fast: False` there to turn off the faster tool changes.
- Sections an older install put into printer.cfg can stay.

Only where the hardware fits, with the full install: `[xy_dual_stall]` (sensorless CoreXY homing, `COREXY_MOTOR_HOME`), `[scanner_z_seek]` (the INDX eddy scanner, [docs/scanner.md](docs/scanner.md)), `[indx_tool_align]` (an inductive XY sensor, [docs/tool-align.md](docs/tool-align.md)) and `[indx_dock_sensor]` (dock switches). The INDX Suite interface is at `/server/indx/web/` on the printer's address and in Mainsail's sidebar; see [docs/web-page.md](docs/web-page.md).

### Upgrading From INDX main

Six steps:

1. Run `install.sh`.
2. Replace the old INDX includes in printer.cfg with the two include lines in [step 4 of the install guide](docs/beta-install.md#4-printercfg).
3. Check your RESUME, CANCEL_PRINT and PAUSE.
4. Remember that old command names keep working.
5. Move a non-zero T0 Z offset with `INDX_REF_Z_ZERO`.
6. Run `INDX_SETUP`.

The steps, [What the Installer Does to indx.cfg](docs/upgrading.md#what-the-installer-does-to-indxcfg) and [Your PAUSE, RESUME and CANCEL_PRINT Macros](docs/upgrading.md#your-pause-resume-and-cancel_print-macros) are in [docs/upgrading.md](docs/upgrading.md).

### Files to Include

See [Installing](#installing) and [What the Installer Does](#what-the-installer-does). `indx.cfg` is yours and never updated; everything else updates with INDX.

## Essential, Plus and Pro

| Tier | Sensors | What you get |
|---|---|---|
| **Essential** | the INDX load cell (every INDX head) | Z homing, true-contact Z, the seat and park checks, print start prime and re-zero, tip checks, overlap force checks, load cell bed mesh, nozzle taps |
| **Plus** | Essential plus the INDX eddy current scanner | fast scanner meshes, a contactless first approach before the Z home ([docs/scanner.md](docs/scanner.md)) |
| **Pro** | Plus plus a nozzle camera | XY offsets on the camera, tip inspection |

Essential is complete on its own: everything in [Setup and Calibration](#setup-and-calibration) to [PRIME_CLEAN](#prime_clean) works with the load cell alone.

**Add-on, any tier: inductive XY sensor.** A fixed inductive sensor measures every tool's XY offset automatically ([docs/tool-align.md](docs/tool-align.md)).

## Setup and Calibration

Run `INDX_SETUP`. It shows what is done, what is next and why. Its Start button runs the guide: the steps follow one another by themselves, and a result that passes its checks is saved. The guide stops only:

- where a hand is needed (slide the head onto a tool, push the filament in: a button or 3 taps on the nozzle)
- where a check failed (Save anyway, Measure again, Discard)
- at a `SAVE_CONFIG` restart (see [After a SAVE_CONFIG restart](docs/setup-streamline.md#after-a-save_config-restart))
- at the choices only you can make (the latch direction, and the plan after the last dock: part cooling, ooze stoppers, XY method and filament, in one dialog)

In the INDX Suite interface (full install) the Setup tab is the same guide. Before the setup starts it shows how long it takes and what to prepare:

![The Setup tab of the INDX Suite interface before the setup has started: how long the setup takes and how much of it at the printer, the list Before you start (the head is empty, every tool sits in its dock with no filament in it, the bed is clear, filament for each tool is within reach), and the button Start the setup.](docs/img/page-setup-start.png)

*What the Setup tab shows first on a new install, for four tools.*

`INDX_STATUS` prints the whole picture; `INDX_STATUS DETAIL=1` adds the tool offsets. Every step also runs on its own from the console, in any order, with its own dialogs, without running on to the next. Each checks what it needs before anything moves.

INDX notes which release the setup was made with. When a release changes what a setup has to contain, INDX says so at the start, in `INDX_STATUS` and at the print start, and asks you to run the setup steps again. Confirm with `INDX_SETUP_REDONE` when that is done. Nothing is refused or erased meanwhile.

### Where You Can Do It

| Where | How |
|---|---|
| Console (Mainsail, Fluidd, KlipperScreen, SSH) | Type the command. Lines start with `INDX ok`, `INDX >` (you need to act) or `INDX !` (warning). |
| Dialogs | Mainsail, Fluidd and KlipperScreen show INDX dialogs (action:prompt) with buttons. Each button says what happens, and the console lists the same choices as commands. |
| Printer display | Optional `indx_menu.cfg`: an INDX menu with every step. Destructive actions need a worded "Yes" one level down. Alerts show as `M117` lines starting with `!` or `>`. |
| INDX Suite interface | `web/`, served by Moonraker at `/server/indx/web/` (no nginx setup; in Mainsail's sidebar). Status, next step, dialogs, offsets, troubleshooter, console, and the nozzle camera. See [docs/web-page.md](docs/web-page.md). |
| Scripts, Home Assistant, apps | Moonraker: run commands with `printer.gcode.script`, read the result from the object `gcode_macro _INDX_STATE` (rows, steps, next step). |

### The Steps, in Order

A step is something you do: an answer, a slide of the head, a press, a choice, filament pushed in. Everything else runs inside the step as routines, one after the other, without asking; a dialog appears only when a check fails. `INDX_SETUP` counts 8 steps with two tools or more, 6 with one tool once the docks are counted. The routines keep their own ok, todo, redo and stop marks under each step for troubleshooting: `INDX_STATUS` prints them indented, the Setup tab groups them under step headers.

![The Setup tab of the INDX Suite interface halfway through a first setup: Step 5 of 8 with a progress bar, the next step "Choose the plan for the rest" with "Hands at the printer, about 3 min" and its Start button; below, the Steps list with steps 1 to 4 ticked, step 5 open with its two routines and a Start button each, and steps 6 to 8 and the optional bed soak step still to come, each with its time.](docs/img/page-setup-steps.png)

*The Setup tab during a first setup, after step 4. Example values, not from a printer.*

| # | Step (what you do) | Routines inside it ([details](docs/setup-streamline.md#the-routines-inside-in-order)) |
|---|---|---|
| 1 | Watch the latch and answer | the latch wave (cw, cw, ccw?) (`hw`) |
| 2 | Slide the head onto T0 in its dock | load cell calibrated from the slide, the T0 dock measured, `SAVE_CONFIG` and a restart (`lc`) |
| 3 | Confirm the first home after the restart | `G28` with T0 and the X/Y endstop check (`home`, `homing`) |
| 4 | Slide the head onto each other tool | the docks back to back: T0 goes into its dock by hand, then after each saved dock the head goes in front of the next one by itself and you slide it on (`INDX_DOCK_ADD`, `docks`); where there is no dock, "No dock there: that was the last dock" (`INDX_DOCK_DONE`) ends the count; the clearance line (`clearance`) |
| 5 | Choose the plan for the rest | one dialog: the part cooling, the ooze stoppers, the XY method and the filament per tool; Start confirms the tools are empty and the bed is clear (`INDX_SETUP_PLAN`, `plan`); with the inductive XY sensor chosen, you hold the nozzle over the sensor once (`xyfind`) |
| 6 | INDX calibrates by itself | the probe check (`probe`) and the trigger offset (`trigger`) first, before anything else taps the bed, then the heater model on the reference tool, which `INDX_CALIBRATE` heats in the air over a spare purge lane slot (`heater`), the tool change test (`test`), latch homing (`latch`), the lock force (`lock`), the hot clean of every tool, which also cleans what the heater model brought out of a used tip (`clean`), the trigger offset again, the Z offsets (`z`) |
| 7 | XY offsets by the method you chose | the XY sensor runs by itself; the camera and typed values need you; print and measure comes after the filament, with a test print (`xy`) |
| 8 | Push the filament into each tool | the loads with tip forming (`filament`), the final `SAVE_CONFIG` |
| | Bed soak time and part fan tuning, optional, not counted | `INDX_CAL_SOAK` (`soak`) |

- Steps 4 and 7 exist only with two tools or more; with one tool step 6 is the dock test and tip clean of T0, running by itself after the plan.
- A step is marked with the worst of its routines (stop, redo, todo, ok); a measured soak counts as a step of its own.
- Visits to the printer: the first runs from Start to the plan's Start (with the XY sensor, its find too); the calibration then runs by itself for about half an hour or more; the second visit is the XY offsets by camera or typed values, and the filament. With the XY sensor that is two visits in all; print and measure adds a third, for the test print.
- A four-tool first setup asks for about 15 presses, counted separately: Start in the overview, the latch answer, "head is empty" before the latch opens, the slide onto T0, "Home and check" after the first restart, the slide of T0 into its dock, the slide onto each other tool (3), "No dock there", the plan (part cooling, XY method, filament, Start: 4) and "Filament is in". Finding the XY sensor adds about 3; the camera and typed offsets add their own.
- Before the docks are counted, the setup shows the presses and times for 4 tools, and the time each further tool adds. The times are estimates until setups have been timed; the support log records each step's time and the dock count.

### A Single Tool, No Dock

For a printer with one tool and no dock, turn on **Single tool, no dock**: the button "No dock: set up a single tool" in the setup's first dialog and in the load cell step, "Set up a single tool" on the Setup tab of the INDX Suite interface before the setup starts, the Settings row under Docks and tool change, or `INDX_SINGLE_TOOL ON=1`. *(Checked off the printer only; not yet run on a printer.)*

- **The tool goes on the head by hand and stays there.** INDX makes no tool change and drives to no dock. `T<n>` for the tool on the head passes and changes nothing. `T<n>` for another tool, `PARK_TOOL` and the routines made for docks are refused before anything moves, each with a line that says why. The print end leaves the tool on the head whatever `end_park` says.
- **The setup counts 6 steps:** the latch answer, the load cell with the tool put on the head by hand, the first home, the plan (part cooling and filament), the calibration that runs by itself (probe check, trigger offset, heater model, hot clean), and the filament. The docks, the clearance line, the tool change test, latch homing, the lock force and the tool offsets are left out.
- **G28's seat check is unchanged.** A G28 that homes Z with the head empty moves nothing and names the command that locks the tool on by hand (`INDX_SEAT_TOOL_BY_HAND`).
- **A print that needs another tool stops at its start,** before anything heats.
- **Changing the tool by hand.** `INDX_RELEASE_TOOL_BY_HAND` opens the latch, with a magnet on the head's activation button as for any release away from a dock ([Taking a Tool Off by Hand](docs/by-hand.md#taking-a-tool-off-by-hand)), and `INDX_SEAT_TOOL_BY_HAND TOOL=0` locks the next tool on.
- **Only with one tool counted.** With more docks counted the setting is refused. `INDX_SINGLE_TOOL ON=0`, or the Settings row, turns it off: tool changes and the dock steps come back, and nothing measured is lost. It cannot be changed while a print runs or is paused.

### The Routines Inside, in Order

Each step runs its routines one after the other. The routines, with the command, what each needs and what it moves, are in [The Routines Inside, in Order](docs/setup-streamline.md#the-routines-inside-in-order) in [docs/setup-streamline.md](docs/setup-streamline.md).

Also there: [One Slide for the Reference Tool](docs/setup-streamline.md#one-slide-for-the-reference-tool), [Starting Over With a Tool on the Head](docs/setup-streamline.md#starting-over-with-a-tool-on-the-head), [After a SAVE_CONFIG Restart](docs/setup-streamline.md#after-a-save_config-restart), [Heat and Filament in the Setup](docs/setup-streamline.md#heat-and-filament-in-the-setup), [The Soak Is Optional](docs/setup-streamline.md#the-soak-is-optional), [Hardware Checks](docs/setup-streamline.md#hardware-checks), [Part Cooling in the Setup](docs/setup-streamline.md#part-cooling-in-the-setup), [Without a Part Cooling Fan](docs/setup-streamline.md#without-a-part-cooling-fan), [Calibrating With a Known Weight (Beta)](docs/setup-streamline.md#calibrating-with-a-known-weight-beta) and [Load Cell Refined by the Lock Force](docs/setup-streamline.md#load-cell-refined-by-the-lock-force).

By hand, in [docs/by-hand.md](docs/by-hand.md): [Taking a Tool Off by Hand](docs/by-hand.md#taking-a-tool-off-by-hand), [A Tool on the Head, Not Confirmed](docs/by-hand.md#a-tool-on-the-head-not-confirmed) and [When the Latch Is Not Where INDX Says It Is](docs/by-hand.md#when-the-latch-is-not-where-indx-says-it-is).

### Measured Values Are Saved, Never Pasted

Each measurement is checked. One that passes is saved by itself; one that fails waits in a dialog with Save anyway, Measure again and Discard.

![The dialog "CAL_Z: Save the Z Offsets?" in the INDX Suite interface: the new Z offset of T1, T2 and T3 with the old value of each, the line "One or more changed by more than 0.1 mm: check the nozzles are clean and empty.", and the buttons "Save anyway: the check above failed", "Measure again" and "Discard, keep the old value".](docs/img/page-save-dialog.png)

*A Z offset that moved more than its check allows waits for your choice. Example values.*

Where each result goes (docks, dock count, clearance line, trigger offset, soak time, Z and XY offsets): [Measured Values Are Saved, Never Pasted](docs/saved-variables.md#measured-values-are-saved-never-pasted) in [docs/saved-variables.md](docs/saved-variables.md).

### Docks

`INDX_CAL_DOCK TOOL=n` measures a dock:

1. It empties the head (a tool on it is parked when its dock is measured and the printer homed, otherwise you take it off), opens the latch and turns the motors off. After a tool comes off by hand, nothing moves until you press Go on in the Hands Away From the Head dialog. When the printer is homed, the empty head first goes slowly (20 % speed) in front of the dock, at the clearance line, but only when INDX knows where the dock is: its saved position, or an estimate from a measured dock. With no dock measured yet it stays where it is and you slide it from there. While the dock count is not complete it stops 40 mm in front of the clearance line instead (never closer to the docks than the line, inside the Y travel): the line comes only from the docks measured so far, and a dock still to come can sit further out. In the setup, the reference tool on the head goes into its dock by hand the first time, see below. <!-- EL-SET-066 -->
2. You slide the empty head over the tool in its dock until it sits fully on it, as at a pickup.
3. It homes X and Y from there (`COREXY_MOTOR_HOME` with sensorless CoreXY, else `INDX_DOCK_MEASURE`). The tool stays in its dock.
4. The result is checked against the other docks, the axis limits and what `clearance_y` then needs. A dock closer than 34 mm in X to another dock, or more than 3 mm off the others in Y, is a warning ("wrong tool or wrong dock?"); Save stays possible.

**The reference tool's first time into its dock.** At the setup's dock step the reference tool is still on the head from the load cell step, and its dock was measured by that step's slide, before the first home and the machine checks. INDX does not drive it into that dock the first time:

1. The head with the tool goes slowly (20 % speed) in front of its dock, 40 mm in front of the clearance line. X and Y turn off, Z holds. A hot nozzle cools under 70 °C first.
2. You slide the head by hand into the empty dock until the tool sits fully in it, and hold it while X and Y switch on.
3. INDX opens the latch in the dock as a park does, backs the empty head out a few mm to check on the load cell that the tool stayed in its dock, goes back onto the tool and homes X and Y from there. That measures the reference tool's dock again, now after the homing checks.
4. The step goes on with the empty head to the next dock.

The load cell reading of that release never stops the setup. When it does not show that the tool stayed in its dock (a small change, or no reading), a dialog asks you to look: the tool is in its dock and the head empty (the step goes on), or the tool is still on the head (INDX records it there, switches X and Y off and shows the by-hand choices; with the tool in its dock by hand, `INDX_CAL_DOCK TOOL=n` goes on with the empty head). The same goes for the latch: when its homing in the dock does not confirm it open, a dialog asks you to look instead of stopping. <!-- EL-SET-063, EL-SET-064 -->

If the tool will not go in, pull the head back out and press Cancel: the tool stays on the head and nothing is saved; home (`G28`) before anything else moves. Outside the setup, or once the reference tool's dock has had a pickup or park, a tool on the head is parked as before.

Once the result is shown the step no longer counts as interrupted: after Save, Discard or Measure again, `INDX_SETUP` shows the dock step normally. On a printer display (`indx_menu.cfg`): Measure dock, T*n*: 1 Empty, motor off (`INDX_CAL_DOCK TOOL=n STEP=off`), 2 On T*n*: measure, pressed while you hold the head on the tool (`STEP=hold`: X and Y switch on, let go at the click), 3 Save result.

**How many docks.** INDX assumes none: the setup counts them, from the reference tool alone up to 64 docks.

| Command | What it does |
|---|---|
| `INDX_DOCK_ADD` | Adds the next dock, T*n* after the last, with the same slide; the empty head first goes slowly (20 % speed) in front of where INDX expects the dock, one dock spacing on from the last measured dock. The dock (the count, a new tool in it, or a library tool with `NAME=`) is added only when its measurement is saved: a discarded result adds nothing. In the setup guide it follows each saved dock by itself, until you answer No dock there. |
| `INDX_DOCK_DONE` | That was the last dock: the count is complete and the setup goes on with the plan. In the setup it is the slide dialog's "No dock there: that was the last dock". |
| `INDX_DOCKS` | The dialog with both, the count so far and "Remove the last dock" (`INDX_TOOL_REMOVE`). The setup guide shows it after a discarded dock and at 64 docks. |
| `INDX_TOOL_ADD X= Y=` | A dock at a typed position. Refuses when the previous dock in the sequence is not measured yet. |

The Tool library (Settings) and the Tools tab use the same commands. On the printer display: Measure dock, Next dock T*n* (1 Add, motors off; 2 On it: measure; 3 Save: dock added) and Last dock: done.

More on docks, in [docs/docks.md](docs/docks.md): the X spacing rules, ooze stoppers, a careful first approach and the jog fallback.

### First Layer: One Knob

`INDX_FIRST_LAYER` shows the gap at Z0 (from `z_offset` and the trigger offset) and your trim, with buttons.

| Parameter | What it does |
|---|---|
| `ADJUST=` or `SET=` | An unsaved change to the trim only (+ = higher). |
| `SAVE=1` | Applies and saves it (in `global_z_offset`, with `ADJUST=` or `SET=` at once). |
| `DISCARD=1` | Drops it. |
| `BAKE=1` | Moves the saved trim into `[load_cell_probe] z_offset` (then `SAVE_CONFIG`). Refuses while a change waits for Save. |

The print start re-zero (`zero_z_shift`) is never touched; `Z_OFFSET_APPLY_PROBE` leaves the re-zero shift out by itself. A live babystep counts as trim. It is folded in and announced on Save instead of being saved silently at the next tool change. A trim over 1 mm is refused. Check `z_offset` and the trigger offset instead.

### By Hand and Recovery

The commands that record or change what INDX knows about the head (`INDX_SEAT_TOOL_BY_HAND`, `INDX_RELEASE_TOOL_BY_HAND`, `INDX_FORGET_TOOL`, `INDX_LATCH_BY_HAND` and the others) are listed in [By Hand and Recovery](docs/commands.md#by-hand-and-recovery) in [docs/commands.md](docs/commands.md). The by-hand steps themselves are in [docs/by-hand.md](docs/by-hand.md).

### Renamed Commands

The old names still work. The table of old and new names is in [Renamed Commands](docs/commands.md#renamed-commands) in [docs/commands.md](docs/commands.md).

### Nozzle Camera (Add-On)

The route goes up, out to Y5, along X and straight in; Z never goes below the bed + 0.2 mm, and a camera inside the dock row must be at least 36 mm from every dock in X. The reference is always taken with the reference tool. Homing and levelling come first, with the camera off the bed: a gantry level and a Z home cross the bed lower than most cameras are tall. INDX asks for the camera once that is done. <!-- EL-CAL-025 --> The first time, `INDX_XY_LOCATE WHAT=cam` finds the camera:

1. It homes, levels the gantry and asks you to put the camera on the bed. Then it raises Z, and lets you raise it further if your camera stands higher than the nozzle.
2. It turns X and Y off while you hold the nozzle over the camera.
3. It brings the tool back over the camera at the height you held it at. INDX never lowers it there by itself: you bring the nozzle into focus with the dialog's Z buttons. <!-- EL-SET-055 -->

Stand the camera well away from the Z homing spot, and take it off the bed when you are done: INDX notes it as on the bed from the camera step until `INDX_CAM_OFF_BED`, and a Z home that would come down within 40 mm of it, a clean, prime, load or Z tap anywhere on the bed, or a gantry level or Z home lower than the camera is tall, stops first ([Camera On The Bed?](docs/troubleshooting.md#camera-on-the-bed)). <!-- EL-CAL-023 --> The interface finds the nozzle center itself and computes the offset; from the console use `INDX_CAM_START`, `INDX_CAM_ON_BED`, `INDX_CAM_GOTO TOOL=n`, `INDX_CAM_NUDGE`, `INDX_CAM_SET_REF` and `INDX_CAM_SAVE_TOOL`. The easiest way is the interface: its Camera tab leads through all of it [step by step](docs/web-page.md#camera-xy-step-by-step). <!-- EL-UI-051 -->

**Was the camera moved?** Press "Camera moved" on the Camera tab. It finds T0's new spot, and the tool offsets stay. Another camera may be taller than the old one, so find it by hand: `INDX_XY_LOCATE WHAT=cam`. From the console, for the same camera: `INDX_CAM_GOTO TOOL=0 HIGH=1` (your reference tool) stops above the old spot, `INDX_CAM_SHIFT DX= DY=` goes sideways, `INDX_CAM_Z DZ=` lowers the tool step by step, and `INDX_CAM_SET_REF MOVED=1` saves the new spot once the nozzle is sharp and in the middle of the image. <!-- EL-CAL-028 -->

### Nozzle Temperature

The INDX nozzle is rated for 300 °C. Set `max_temp: 300` in `[extruder]`; INDX refuses any tool or filament temperature above it (CHANGE_TOOL, LOAD_FILAMENT, the filament presets, the INDX Suite interface).

## Tool Changes and Their Checks

Every tool change goes through `CHANGE_TOOL` (the `T<n>` macros and the slicer's `PRINT_TOOLCHANGE` call it) and `PARK_TOOL`.

**These checks are safety stops. When one fires, look at the head and the dock before anything moves, then use the command the message names. Never turn a check off to get past it.**

**The dock approach.** The head travels fast to 0.5 mm before the dock's activation magnet (the magnet touches the head 9 mm in front of the dock), takes its load cell reading there, then touches the magnet slowly, and the unlock dance starts at the magnet, in every speed mode. A pickup opens a closed latch before that point, well before 6 mm in front of the dock, from where a closed latch could crash into the tool. The peel goes 10 mm out.

![Side view of the head with its tool, a little way back from a dock. The head is seen from outside, with the nozzle tip at the bottom. The dock is drawn quiet, with its magnet holder and magnet in red, on the side that faces the head.](docs/img/dock-approach-side.svg)

*The head a little way before a dock, the way a pickup and a park come in. The red parts are the dock's magnet.*

**A clacking sound at the dock means the magnet was hit during the fast travel: the dock Y is off by more than 0.5 mm, so measure that dock again** (`INDX_CAL_DOCK`).

### After a Restart: "INDX Is Still Starting Up"

INDX restores its saved state 5 s after a restart (`INIT_STATE`): the latch state, the speed mode, the trigger offset, the guard of an interrupted lock and the docks. Until then `G28`, `CHANGE_TOOL` and `PARK_TOOL` refuse with `INDX is still starting up (it restores its saved state 5 s after a restart). Try again in a few seconds.` Nothing has moved: send the command again. If it keeps refusing, `INIT_STATE` failed; its error is above in the console.

### Latch Homing (Full Install)

At every park the latch is homed against its opening stop, in the dock, right after it has opened and before the head leaves, so the next pickup knows where it starts. The settings, and what a late stop means: [Latch Homing (Full Install)](docs/tool-change-checks.md#latch-homing-full-install). A park that leaves a tool hanging on the head: [A Tool Left Hanging on the Head](docs/troubleshooting.md#a-tool-left-hanging-on-the-head).

### The Latch at Rest (Full Install)

With no tool on the head and the printer idle, INDX closes the latch where the head stands, so the spring rests. When it does and does not, and the settings: [The Latch at Rest (Full Install)](docs/tool-change-checks.md#the-latch-at-rest-full-install).

### MCU Latch Stop (Optional, Full Install)

An optional latch stop on the load cell's MCU, for the sensed latch moves of a pickup. It is off by default. The commands: [MCU Latch Stop (Optional, Full Install)](docs/tool-change-checks.md#mcu-latch-stop-optional-full-install).

### The Pickup and the Seat Check

A pickup locks the latch on the tool in its dock and pulls it out; then the seat check weighs it. When the check fails, what INDX does and what to do is in [A Pickup Fails the Seat Check](docs/troubleshooting.md#a-pickup-fails-the-seat-check) in [docs/troubleshooting.md](docs/troubleshooting.md), with [The Half-Seated Interlock](docs/troubleshooting.md#the-half-seated-interlock) and [No Automatic Retry](docs/troubleshooting.md#no-automatic-retry). How the check works: [The Pickup and the Seat Check](docs/tool-change-checks.md#the-pickup-and-the-seat-check).

The seat check needs the load cell for a tool with a saved lock force. So once this printer's tools have lock forces saved (the lock force step, full install), a load cell missing from `printer.cfg` or not calibrated stops every tool change before anything moves: `T<n>: tool change refused, nothing moved. The load cell ... ` with what to do. A park is not refused. `INDX_PRINT_START` refuses such a print before anything heats or moves (`Print refused, nothing heated or moved. ...`), unless the print uses the reference tool alone, it is already on the head and `home_check_seat` is off, so nothing needs the seat check. The way back is the calibration by hand with an empty head (`INDX_CAL_LOADCELL CONFIRM=1`, then `SAVE_CONFIG`): the calibration from a dock needs a tool change, so it waits for the load cell too, and its dialog offers by hand first. Without a usable load cell the park check says once, until Klipper restarts, that it could not weigh the park. <!-- EL-TC-129 -->

### Misload (Full Install)

Filament pushed into a docked tool only as far as its drive gears turns with the latch and pushes against the clamp before the clamp starts. When a loading pickup feels more than 130 g of such a push (`misload_push_g`), INDX notes it and goes on: the tool closes as a loaded tool (sensed lock, frozen detection), possibly frozen. If that pickup then fails its seat check, the stop asks whether you were loading filament and offers the way on (the filament out, then load it properly, or the tool back into its dock). <!-- EL-TC-085 -->

Every loading pickup (`INDX_LOAD`, `INDX_LOAD_ALL`, `LOAD_FILAMENT`, `INDX_COLD_PULL`) closes the latch as for a loaded tool, also when the tool is still recorded empty: the sensed lock with its frozen detection, never a blind close to full travel. <!-- EL-TC-086 --> That is how `INDX_LOAD_ALL` loads tools with the filament pushed in to the gears in their docks.

**What to do:** push the filament in until it stops at the gears, not past them.

### Frozen Filament and Probing

A tool with cold filament in its nozzle can stop the lock short of the release: `INDX > lock: the filament met its plug at <mm> mm ...: frozen, the latch stays short of the release until the first heated prime`.

**Rule: Z probing only with a fully locked tool.** G28 Z, `TOOL_Z_MEASURE`, `CAL_Z`, the calibrations and taps you run by hand all check it first. A tool short of the release stops there with a dialog: `T<n> is not fully locked`. Nothing is heated or pushed by itself. **Unfreeze T<n> now** runs `INDX_TIP_SHAPE TOOL=<n>` (heat over its purge lane slot, push until the latch is past the release, shape the tip). Then run the step again.

Why a lock stops short and how it clears: [Why a Lock Stops Short](docs/tool-change-checks.md#why-a-lock-stops-short) and [Unfreezing at the Print Start](docs/tool-change-checks.md#unfreezing-at-the-print-start). What G28 does with a frozen reference tool: [G28 with a Frozen Reference Tool](docs/troubleshooting.md#g28-with-a-frozen-reference-tool). Shaping the tip so the next pickup is not frozen: [Tip Shaping](docs/tip-forming.md#tip-shaping).

### A Tool Change Before Homing

<!-- EL-TC-153 -->
A pickup, park or tool change on a printer that is not homed (`T<n>`, `CHANGE_TOOL`, `PARK_TOOL`, or Pick up and Park in the INDX Suite interface) homes only X and Y (`G28 X Y`), never Z, and never levels the gantry. The docks are reached in X and Y, and Z homes with the load cell, which needs a tool on the head, so the pickup comes first. Before any dock, with Z not homed, INDX makes the check G28 Z makes ([Homing Seat Check](#homing-seat-check-home_check_seat)): the load cell must agree with the tool INDX has on the head. The tool change then runs at the height Z is at, after the blind hop the X/Y home makes once while Z is unknown: no Z hop, no drop back, and the tool's Z offset is set without a move. `G28` (or the print start) homes Z afterwards, with the reference tool as always. INDX routines that need Z after their tool change (a filament load, heating a tool at the cleaning spot, a prime test or a Z check from a screen) home all axes first, as before.

### Homing Seat Check (`home_check_seat`)

Homing Z with an empty head drives the head into the bed, so before G28 Z probes INDX makes sure the recorded tool is on the head. A tool change or park with Z not homed makes the same check before any dock ([A Tool Change Before Homing](#a-tool-change-before-homing)).

| Setting | What happens |
|---|---|
| `variable_home_check_seat: True` (the default in a new `indx.cfg`) | The load cell is asked whether a tool is seated and must agree with the recorded tool. When they disagree, INDX first pushes the tool's filament against its cold plug (full install) and accepts the tool if the load cell feels that; otherwise it refuses with what to run. |
| `False` | The recorded tool answers, as for every other tool change. |

- The check weighs only once the load cell is calibrated; before that the recorded tool answers, and G28 says so in one console line (`INDX > G28 Z seat check: the load cell is not calibrated, so it answered from the record: ...`). Once this printer's tools have lock forces saved (the lock force step, full install), a load cell missing from `printer.cfg` or not calibrated stops G28 Z before anything moves, with `Cannot home Z: ...` and what to do. <!-- EL-HOM-037 --> With the eddy scanner and `home_z_cmd: "LOAD_CELL_Z_HOME"` the capped Z home checks the seat by geometry instead (no touch, or a touch far from the usual height, lifts and stops).
- Turn it on or off as you like once the load cell is calibrated: Settings, Machine, Homing and Z, "Check the tool is seated before Z homing" in the INDX Suite interface, or `variable_home_check_seat: True` in `indx.cfg` and `RESTART`. Write `True`, capitalised.
- An `indx.cfg` upgraded from INDX main keeps `home_check_seat: True`, and gets INDX Suite's default (check on) where it had main's (off). Its `home_min_force_g` always becomes INDX Suite's 590 g, as in INDX Suite it also judges every pickup. An INDX Suite `indx.cfg` keeps both as you set them.

- The load cell's zero drifts with temperature. Within 10 minutes of a park that saw its tool leave, G28 also weighs against that park's empty head: with no tool recorded it is the zero, with a tool recorded it can only make the check stricter (seated against the calibration but not against it: the push decides). With no tool recorded and a tool-like reading against the calibration, look at the head; if it is empty, `INDX_CONFIRM_EMPTY` makes the next seat check trust that once (within 10 minutes, nothing stored). See [G28 Sees a Tool on an Empty Head](docs/troubleshooting.md#g28-sees-a-tool-on-an-empty-head). <!-- EL-HOM-044 EL-HOM-048 EL-HOM-049 -->

**An unverified tool must be proven.** Either way, a tool that a stop kept recorded on the head without proof (`tool_unverified`: a park check, a loose or ambiguous seat, race mode pickups) must be proven before the next G28 Z, and before a tool change or park with Z not homed: the push test, or `INDX_CONFIRM_TOOL TOOL=<n>` after you have looked. A passed seat check clears it. The load cell alone does not prove it, however much it reads, since its zero drifts; and with the tool's last lock short of the release (frozen filament, or a race mode lock, which cannot feel it) the push cannot run, so after a restart such a tool needs the confirmation. See [A Tool on the Head Is Not Confirmed](docs/troubleshooting.md#a-tool-on-the-head-is-not-confirmed). <!-- EL-TC-156 -->

### Park Cooling

The part fan blows on a parked tool's nozzle so it stops oozing in its dock. It is on by default. More detail: [docs/park-cool.md](docs/park-cool.md).

### Park Check

After a park the load cell must show the tool's preload gone. If it does not, INDX stops with the heater off and keeps the tool recorded on the head. Without a calibrated load cell the check cannot weigh: one console line per park says so (`INDX > T<n> park check: ...`), and the park goes on. <!-- EL-HOM-037 --> The limits, and docks with an ooze stopper: [Park Check](docs/tool-change-checks.md#park-check).

### Heater Soft Stop

Klipper's own heater check (`verify_heater`) shuts Klipper down when a heater that has reached its target cannot hold it; the INDX heater in Kalico does the same when its heater model runs more than 50 °C above the measured nozzle temperature (`max_model_error`; "Modeled nozzle temperature ... exceeds measured temperature"). The print is then lost and Klipper needs a `FIRMWARE_RESTART`.

With the full install, INDX watches the same heaters (every nozzle heater, and the bed unless turned off) once a second and pauses the print first, through INDX's safe pause (never a park in the dock zone). You see one console line starting `INDX heat watch:` (heater, temperature, target, model temperature, deviation), a notification and an event in the support log. When the heater model expects the nozzle hotter than it reads while the nozzle holds its target, the model does not fit the filament or the part fan: run `LOAD_FILAMENT TOOL=<n> MEASURE=1` for the tool on the head and, when the message names it, `INDX_CAL_FAN`; with the part fan on and a measured fan term under the plausibility floor it names `INDX_CAL_FAN CONFIRM=1` with the duct fitted first, and with the part fan off it never names the fan ([what to do](docs/troubleshooting.md#the-heater-soft-stop-the-heater-model-expects-the-nozzle-hotter)). Otherwise check the heater, its thermistor and the tool's coupling before `RESUME` (it reheats). `INDX_HEAT_WATCH` shows each heater's state, its `verify_heater` settings and the race against them.

When it pauses and what happens after: [When It Pauses](docs/tool-change-checks.md#when-it-pauses) and [After the Pause](docs/tool-change-checks.md#after-the-pause).

### Tool Change Retraction and the Park Retraction

One set of slicer filament and printer settings works with a purge station, the slicer's wipe tower, or neither. Only the wipe tower print setting differs, and the tool change G-code tells INDX about it (`TOWER=1` or `0` on the `PRINT_TOOLCHANGE` line, from PrusaSlicer's `wipe_tower` or OrcaSlicer's `enable_prime_tower`).

**The slicer's tool change retraction stays short, about 0.8 mm** (PrusaSlicer: Retraction when tool is disabled; OrcaSlicer: Retraction when switching material). The slicer retracts the old tool by it before the change and deretracts the returning tool by it at its first print move; a long deretract there refills a deep retraction over the print, which starts the tool starved and then with a blob.

**The park retraction.** A parked tool needs more so it does not ooze in its dock. On the Z hop at the start of the park, before its heater turns off, INDX retracts the old tool up to its park retraction, the total a parked tool is retracted by (`park_retract_mm`, Settings, Machine, Docks and tool change, 5 mm by default, 0 to 15). It adds only the difference: with the slicer at 0.8 mm it adds 4.2 mm, with the slicer at 5 mm nothing. A tool that has not moved 2 mm forward since its lock is not retracted (the retraction guard). `t<n>_retracted` records the total, so the next pickup refills exactly that.

- A tool can have its own total (Tool properties on the Tools tab, or the Tool library on the Settings tab: Retraction when parked; empty: the one in Settings).
- `INDX_REFILL_TUNE PARK=<mm>` (with `TOOL=<n>` for one tool) tries a value in a running print from the next tool change; `SAVE=1` keeps it.
- The print end leaves the last tool retracted by at least its park total too.

What happens by way of printing (a purge station, the first use of a tool, a wipe tower, neither): [Retraction by Way of Printing](docs/tool-change-checks.md#retraction-by-way-of-printing).

### The End of a Tool Change in a Print: Back Over the Infill

A returning tool comes back retracted, and refilling it lets the hot nozzle ooze for a moment. Above the first layer the head therefore travels to the incoming tool's own infill line and refills there. How it finds the spot, the refill and the settings: [The End of a Tool Change in a Print: Back Over the Infill](docs/tool-change-checks.md#the-end-of-a-tool-change-in-a-print-back-over-the-infill).

## Everyday Use and Upkeep

Once the setup is done: loading, the slicer, temperatures and speeds, looking after the head and the tools, and the calibration steps you can run yourself.

- [docs/using-indx.md](docs/using-indx.md): loading filament, the filament path and PTFE tubes, tool changes from the console, priming and the slicer.
- [docs/temperature-and-speed.md](docs/temperature-and-speed.md): temperatures with induction heating, why there is no standby temperature, and the tool change speed modes.
- [docs/maintenance.md](docs/maintenance.md): inspecting the head, the health check reminder, nozzle wear after abrasive filament and the cold pull.
- [docs/calibration-by-hand.md](docs/calibration-by-hand.md): the load cell, the docks, a first tool change, the tool offsets and the Z offsets from the console.

## How INDX Defines Z

G28 sets Z where the load cell trigger fires, some distance past true contact: the trigger offset. The first-layer gap and the reference tool's Z offset of 0 follow from it. In [docs/z-reference.md](docs/z-reference.md): [A Level Gantry Outside a Print](docs/z-reference.md#a-level-gantry-outside-a-print), [True Contact](docs/z-reference.md#true-contact), [The Trigger Offset](docs/z-reference.md#the-trigger-offset), [The First-Layer Gap](docs/z-reference.md#the-first-layer-gap), [The Reference Tool's Z Offset Is 0](docs/z-reference.md#the-reference-tools-z-offset-is-0) and [Tool Expansion Profile](docs/z-reference.md#tool-expansion-profile).

## Print Start

INDX ships its own print start and end, `INDX_PRINT_START` and `INDX_PRINT_END` (`macros/indx_print.cfg`), named `INDX_` so they never clash with a `PRINT_START` of your own. Call them straight from the slicer, or from your own `PRINT_START` / `PRINT_END` if you have more to do there.

**What runs, in order:**

```ini
INDX_PREFLIGHT / INDX_PRINT_CHECK   ; the file against the tools, before anything heats
ZERO_Z_CLEAR, BED_MESH_CLEAR, SET_GCODE_OFFSET Z=0
M190 S{bed}                         ; never turns the bed off or lowers it
G4 P{soak}                          ; soak before homing (skipped when the bed was already hot)
G28                                 ; Z homes with the reference tool (T0 unless changed)
QUAD_GANTRY_LEVEL or Z_TILT_ADJUST  ; whichever your printer has, then G28 Z again
BED_MESH_CALIBRATE ADAPTIVE=1       ; nozzles still cold
PRIME_GRID TOOLS={tools} FIRST={tool} TEMP={nozzle}
```

### Slicer Setup

For PrusaSlicer and OrcaSlicer, the Print tab of the INDX Suite interface has every setting and the start, tool change and end G-code to paste, with this printer's tool count, bed and tools filled in (full install). Its content is in one file, `web/js/slicer-content.js`. Change slicer advice there. The same G-code, for INDX Macros and for reference: [The G-Code for PrusaSlicer and OrcaSlicer](docs/using-indx.md#the-g-code-for-prusaslicer-and-orcaslicer).

### Setting Up the Print Start for Your Printer

Choose what differs between printers once with `INDX_PRINT_SETUP` (or the Print Start card on the Print tab, [pictured](docs/web-page.md#print-start)). It is saved in `variables.cfg` as `indx_print`; `INDX_PRINT_SETUP` alone shows it. Without a setup the defaults work on any INDX printer.

| Setting | Choices | Default |
|---|---|---|
| `LEVEL=` | `auto` (QGL with `[quad_gantry_level]`, Z tilt with `[z_tilt]` or `[z_tilt_ng]`, else none; `auto` skips levelling when the gantry was already levelled since the motors were last enabled), `none`, `qgl`, `z_tilt`, `custom` with `LEVEL_CMD=` | `auto` |
| `LEVEL_ARGS=` | extra parameters, for example `SAMPLES=1` | none |
| `REHOME_Z=` | `1` homes Z again after leveling | `1` |
| `MESH=` | `adaptive` (`BED_MESH_CALIBRATE ADAPTIVE=1`), `full`, `none`, `scanner` (`INDX_SCANNER_MESH`, Kalico's rapid scan with the scanner twist map (without one it scans with a warning), or a scan saved at the same bed temperature, see [Scanner bed mesh](docs/scanner.md#scanner-bed-mesh)), `custom` with `MESH_CMD=` | `adaptive` |
| `MESH_ARGS=` | extra parameters for the mesh command | none |
| `SOAK=` | `auto` (the time `INDX_CAL_SOAK` measured for that bed temperature, else 10 min) or minutes | `auto` |
| `SOAK_WHEN_HOT=` | `skip`: a bed already at the print temperature counts as soaked, so your own heat soak is kept; `full` | `skip` |
| `BEFORE_HOME=`, `AFTER_MESH=` | one command each, for example a nozzle brush or chamber macro of yours | none |
| `END_PARK=` | `1` parks the tool at the print end, `0` leaves it on the head. With the head empty at the end, the latch then closes ([the latch at rest](docs/tool-change-checks.md#the-latch-at-rest-full-install)) | `0` |
| `END_TIP=` | tip shaping at the print end, so the next G28 does not meet a frozen reference tool: `ref` (the reference tool), `used` (every tool of the print), `off`. The print start primes frozen tools itself | `ref` |

For example, with a quad gantry and an eddy scanner: `INDX_PRINT_SETUP LEVEL=qgl LEVEL_ARGS=SAMPLES=1 MESH=scanner`. `examples/voron-2.4/print_start_end.cfg` is the same print start written out as a macro, for reference.

### Per-Print Options

| Option on `INDX_PRINT_START` | What it does |
|---|---|
| `SOAK=<minutes>`, `LEVEL=`, `MESH=` | Replace the setup's value for this print. |
| `PRIME=0` | No prime for this print, see [Using Your Own Purge Instead](docs/print-start.md#using-your-own-purge-instead). |
| `GRID_CORNER=<corner>` | The purge lane's corner for this print (instead of `prime_corner`). |
| `Z_ADJUST=<mm>` | A Z offset for this print only, for every tool (+ is higher, -0.5 to +0.5): a material's or a plate's. Never saved, never applied in another print. See [A Z Offset for One Print](docs/print-start.md#a-z-offset-for-one-print). |
| `DRY=1` | Lists every step it would run, in order, without running any. Use it after changing the setup. |
| `MATERIALS=`, `NOZZLES=` | With INDX Macros the slicer passes them so `INDX_PRINT_CHECK` can compare the tools with the file before anything heats. With the full install the preflight module reads the file on every print and `INDX_PRINT_CHECK` steps aside. |
| `WIPE_TOWER=` | Whether the slicer's wipe tower is on, for a tool change G-code without `TOWER=`. See [The Prime Bucket](docs/print-start.md#the-prime-bucket). |

The Print tab has the full line.

### Priming the Tools

`TOOLS=` lists every tool the print uses, and `PRIME_GRID` primes each of them in its own slot. What each tool gets by default, and with **Clean and Z check every tool at print start** on: [Priming the Tools](docs/print-start.md#priming-the-tools) in [docs/print-start.md](docs/print-start.md).

### When the Print Start Holds

If a tool fails its prime or Z check (dirty tip, not extruding, something on the bed, a pickup that did not seat), the print start holds: the head goes up (it stays in the dock when the pickup found no tool there), and the console says why and what to do.

- `RESUME` restarts the prime from that tool in a free slot. It needs `_INDX_RESUME_HOOK` (wired for Mainsail and Fluidd, see [Upgrading from INDX main](docs/upgrading.md#upgrading-from-indx-main)); `INDX_RESUME` works whatever RESUME does.
- If the problem comes back, or the redo stops on an error (a probe error, for example), the print stays held at that tool, and the next `RESUME` redoes it.
- A hold keeps the motors on. If the printer still lost its homing during a held tool change, RESUME refuses and the print has to be cancelled.

<!-- EL-PRI-064 -->
A print start that stops after a dialog (the tool mapping or the homing question) cancels the print: the file is already past its print start line, so RESUME would print it cold and unhomed. Fix what the console says and start the print again ([The Print Start Stopped After a Dialog](docs/troubleshooting.md#the-print-start-stopped-after-a-dialog)).

### When the Homing Is Not INDX's

<!-- EL-HOM-039 -->
When `printer.cfg` replaces INDX's `[homing_override]`, the print start asks before anything heats: its G28 would run that homing with none of INDX's checks. The full install holds the print paused with the question; INDX Macros stops the print start. The fix is INDX's homing ([Homing](docs/printer-cfg.md#homing)). **Proceed anyway** runs the print with your homing, and **Remember my choice** keeps that until Settings, Machine, Homing and Z turns it off. `DRY=1` lists the question as a step.

### With a Purge Station

When a purge station extension is installed, ready and also takes the first layer's tool changes, only the reference tool primes, cleans and re-zeroes on the bed. [With a Purge Station](docs/print-start.md#with-a-purge-station).

### Cold Z Check on the XY Sensor

With the inductive XY sensor installed, `CAL_Z` also reads every cold tool on the sensor right after its pickup and saves its height against the reference tool's. [Cold Z Check on the XY Sensor](docs/print-start.md#cold-z-check-on-the-xy-sensor).

### Where the Purge Goes

The purge happens in a lane of slots, one per tool of the print, filled from the corner along the edge. The slots, the purge lane settings in `indx.cfg` and what happens when the slots run out: [Where the Purge Goes](docs/print-start.md#where-the-purge-goes).

### Using Your Own Purge Instead

Set `variable_prime_enabled: False` (or `INDX_PRINT_START ... PRIME=0` for one print) to use your own purge, such as a slicer purge line or a wipe tower. What you lose: [Using Your Own Purge Instead](docs/print-start.md#using-your-own-purge-instead).

### The Prime Bucket

The prime bucket, the first INDX extension, is an example purge station on the dock rail. How it takes the tool changes, its checks and the slicer setting: [The Prime Bucket](docs/print-start.md#the-prime-bucket). What to print and how the station is built, with a drawing, the install, the calibration and everything else about it: the extension's [README](extensions/prime_bucket/README.md). To write an extension of your own: [docs/extensions.md](docs/extensions.md).

### Soak the Bed Before Homing

Home Z only once the bed has soaked at print temperature. <!-- EL-DOC-005 --> A heated bed keeps growing for minutes after the heater reports it at temperature: the plate, the sheet and the frame warm up more slowly than the heater sensor. Homed then, Z is off by what the bed still grows: every tool's Z check after priming reads high by that much, a dirty-tip threshold can no longer tell residue from growth, and the first layer drifts during the print. INDX does not correct for it in software. Soak instead.

#### How Long to Soak

- `INDX_PRINT_START ... SOAK=<minutes>` waits that long at temperature before homing; without it, the measured time, else 10 minutes. A bed already at the print temperature counts as soaked (`SOAK_WHEN_HOT=skip`, the default), so nothing is waited twice.
- How long is enough depends on the bed, the sheet, the enclosure and the temperature. Measure it once per bed temperature with `INDX_CAL_SOAK BED=<C>` (or `SOAK_CURVE TARGET=<bed C>`; load cell only; start cold with Z homed and a clean, cold tool on the head). It taps the Z homing spot about once a minute, reports when the contact moves less than 0.002 mm over two minutes, and saves the result for that bed temperature.
- The default of 10 minutes is a starting point for a bed around 80 °C. A hotter bed needs its own measurement. <!-- EL-DOC-005 -->

#### Skipping a Running Soak

| From | How |
|---|---|
| The INDX Suite interface (At a glance), or the INDX dashboard card in Mainsail or Fluidd | They show the minutes left and a **Skip soak** button. |
| KlipperScreen | Skip soak in the INDX menu while printing. |
| A script | `POST /server/indx/soak/skip` (JSON-RPC `server.indx.soak.skip`). |

The print start then goes on to homing within a few seconds; the console gives the minutes left every minute. A typed `INDX_SOAK_SKIP` does not help during the print start (Klipper runs typed commands only after the running macro has finished), so it says so instead. Skipping needs the full install; with INDX Macros the soak runs to its end.

Why the print start runs in this order: [Why This Order](docs/print-start.md#why-this-order).

### Tool Mapping and Spool Join (Full Install)

Before anything heats, INDX compares the filament each slicer tool needs with what is loaded, and the print waits with a dialog when the tools fit in another order. Spool join lets another tool with the same filament take over a spool that runs out mid-print. Details and setup: [docs/remap.md](docs/remap.md).

## Loading Filament

Load by detection: `INDX_LOAD_ALL` for one tool or several (recommended), or `INDX_LOAD TOOL=<n>` (material buttons) or INDX's `LOAD_FILAMENT` for one at a time. Do not load by a fixed feed length (for example "feed 40 mm"). The length needed depends on how far the filament was pushed in by hand, and a few millimetres short leaves the nozzle starved. It then heats, taps and checks like a full nozzle but extrudes little or nothing. `PRIME_CLEAN`'s flow check catches that at print start and feeds more; loading by detection avoids it.

### Several Tools at Once

```
INDX_LOAD_ALL [TOOLS=1,2,3 TYPE=PLA | TYPES=PLA,PETG,PLA] [COLORS=ffffff,000000,d71920]
```

1. Push the filament into each tool in its dock by hand until it stops at the extruder gears. Do not force it past them.
2. Run `INDX_LOAD_ALL` (without parameters it asks which tools and which material in dialogs), or use Load Several Tools on the Filament card: the empty tools come marked; choose the material of each, then Load marked tools.

![Load Several Tools on the Filament card of the INDX Suite interface: a short text on how to load, a row per tool (T0 to T3) with a tick box, the material and its temperature, and the color; T1 and T3, which are empty, are ticked with PETG and TPU chosen; below, the buttons Load marked tools and Unload marked tools.](docs/img/page-load-several.png)

*Load Several Tools after T1 and T3 were unloaded for new spools. Example values.*

The other tools load first and the reference tool last, so it ends on the head. For each tool INDX picks it up, goes to the spot in front of that tool's own dock (or a purge station's load spot), heats, feeds until the filament reaches the melt zone, primes and shapes the tip. Each tool leaves its own blob in front of its own dock: remove them before the next print (see [Where the Load Purges](docs/using-indx.md#where-the-load-purges)). With the filament already in its gears, the pickup may lock short of the release (frozen, see [Frozen Filament and Probing](#frozen-filament-and-probing)): that is expected, and the heated feed carries the latch past. The misload check stays on: a pickup whose lock also falls short of its force target still stops in the dock (see [Misload](#misload-full-install)).

The setup's filament step does the same: after the material for each tool, it asks you to push the filament into every tool, and offers one at a time instead.

### One Tool at a Time

```
LOAD_FILAMENT TOOL=<n> TEMP=<load temperature>
```

1. Run `INDX_LOAD TOOL=<n>` and pick the material. It picks up the tool (the misload check armed) and asks you to push the filament in.
2. Push the filament in by hand until it stops at the extruder gears, if it is not in yet (filament pushed in to the gears in the dock is fine).
3. Press Load, or run `LOAD_FILAMENT` with the tool already on the head.

The load heats and feeds until the thermal model sees the filament arrive in the melt zone (the heater suddenly needs more power to melt it); the console reports how far it fed. It then primes 5 mm (`LOAD_FILAMENT` `prime_length`; the firmware's own loop feeds some more while it stops), shapes the tip and retracts the filament (`INDX_TIP_SHAPE`, 10 mm by default), so the tool is not frozen at its next cold pickup (see [Frozen Filament and Probing](#frozen-filament-and-probing)). The next prime refills it.

A load is for an empty tool: when the tool has a material recorded, `INDX_LOAD` asks first (Unload first, or Load anyway) and `LOAD_FILAMENT` refuses unless `RELOAD=1`. With the full install `INDX_STOP` ends a load that is running. Both are in [Loading Filament](docs/using-indx.md#loading-filament).

`TYPE=<material>` instead of `TEMP=` also sets the tool's filament profile from a preset; leave it out to keep a measured profile. With the full install, 3 quick taps on the nozzle answer the interface's "Push the filament in" (asked after you confirm, material already chosen) with "the filament is in, start", so you need not go back to the screen with filament in hand. See [nozzle taps](#hot-cleaning-and-nozzle-taps).

## Hot Cleaning and Nozzle Taps

**Nozzle taps are an experimental feature.** They do not work reliably yet. Everything a tap does also has a button or a command ([Without tapping](#how-to-tap)). Use those when a tap does not register, or instead of tapping.

`INDX_CLEAN_TOOL TOOL=<n>` brings one tool to the cleaning spot and heats it to 170 °C so you can clean the nozzle by hand with a brass brush; `INDX_CLEAN_DONE` turns the heater off. For every tool in one go:

```
INDX_CLEAN_ALL [TOOLS=0,1,2] [TEMP=170] [THEN=<command, ~ for spaces>]
```

`TOOLS=` defaults to every tool with heating. Each tool in turn is picked up cold, brought to the cleaning spot and heated. When you are done with it, tap the nozzle with a tool handle, not with a finger (the nozzle is at 170 °C or more):

| Taps | What happens |
|---|---|
| 2 | 20 °C more on this tool, up to 250 °C (and never over the heater's `max_temp`). The next tool starts at `TEMP=` again |
| 3 | This tool is done: heater off, the part fan cools it to 120 °C, it is parked, the next tool comes to the cleaning spot and heats. On the last tool, 3 taps finish |
| 4 | Cleaning done: heater off, the part fan runs until the nozzle is under 60 °C, then stops. The tool stays on the head where it is. Then `THEN=` runs (for example `THEN=CAL_Z`) |

Taps need the full install (`[indx_clog]`, it reads the load cell). With INDX Macros `INDX_CLEAN_ALL` works with `INDX_CLEAN_NEXT` and `INDX_CLEAN_DONE` and says so.

### How to Tap

Tap quickly and evenly, about 2 to 5 taps a second, short and firm (over 150 g), then keep your hands off for a second. Before the first tap the nozzle must have been left alone for a moment (0.8 s). Brushing, wiping and pressing never count: a contact longer than 350 ms, or taps out of rhythm, start the count again.

Every recognized pattern is acknowledged without a screen: the console and the printer display say what happens, and the head flashes once per tap on its front LEDs (`[neopixel indx]`; another `[neopixel]` or `[led]` name, or none, in `variable_led` of `_INDX_TAP_ACK`), else short beeps if the printer has an `M300` macro, else blips the part fan for 0.3 s. After 3 or 4 taps the part fan also starts at once for the cooldown.

**Without tapping:**

- `INDX_CLEAN_NEXT` (same as 3 taps) and `INDX_CLEAN_DONE` (same as 4 taps).
- Next tool and Done in the INDX Suite interface (Tools tab, Upkeep, Hot cleaning), which also shows which tool is on and what to tap.
- On KlipperScreen, Hot cleaning (with Clean all tools in its tool list) and Clean: next tool.
- In the printer display menu, Clean all tools and Clean: next tool.

**When the taps are not watched**

- Taps count only during a session, with the tool standing at the cleaning spot, never while the head moves.
- The watch turns off when the head is moved, the tool changes, a print starts or any command fails (the console says so; `INDX_CLEAN_NEXT` and `INDX_CLEAN_DONE` still work).
- After 15 minutes without a tap or a command the session ends by itself: heater off, part fan until under 60 °C, `THEN=` not run. `INDX_STOP` ends it too.

### Taps in Other Hand Steps

In the dialogs that wait for you to do something at the printer, 3 taps on the nozzle do what the dialog's main button does. This is experimental too, and the buttons keep working. The list of dialogs: [Taps in Other Hand Steps](docs/hot-clean.md#taps-in-other-hand-steps) in [docs/hot-clean.md](docs/hot-clean.md).

### Tuning

`INDX_TAP_WATCH` shows the tap settings and the last contacts the load cell saw; `INDX_TAP_SET` changes the settings. The table of settings: [Tuning](docs/hot-clean.md#tuning) in [docs/hot-clean.md](docs/hot-clean.md).

## PRIME_CLEAN

```
PRIME_CLEAN TEMP=<print temp> [X=<x>] [Y=<y>] [E=5.0] [L=4] [COAST=80] [COAST_TEMP=160] [PROBE_TEMP=70]
```

The values are set for PETG at 240 °C, bed 80 °C. Other materials may need other values.

- `X=` and `Y=` are where the line starts. Without them `PRIME_CLEAN` uses the purge lane slot of the tool on the head, and stops and says so when the lane has not been laid out yet (right after a restart).
- `INDX_PRIME_TEST`, a prime test by hand, lays the lane out and runs `PRIME_CLEAN` in the tool's own slot at its filament's temperature (`TEMP=` for another).
- The whole line, from 12 mm before `X` to `X` + `L` + `COAST` + 17 (an empty tool's sweep only to `X` + 62), has to lie inside the axis limits. If not, `PRIME_CLEAN` stops before it levels, heats, taps or moves, and says which limit it passes and how long `COAST=` can be.
- A lane slot is laid out for `COAST=20`, which the print start, the hot clean, the prime test and `PRIME_CLEAN` in the tool's own slot (without `X=` and `Y=`) use. The default `COAST=80` is for a line you place by hand.

The steps, the soft wipe range, the prime line tune and the scraping risk are in [docs/prime-clean.md](docs/prime-clean.md): [What PRIME_CLEAN Does](docs/prime-clean.md#what-prime_clean-does), [The Soft Wipe Range](docs/prime-clean.md#the-soft-wipe-range), [Why It Wipes and Taps the Strip](docs/prime-clean.md#why-it-wipes-and-taps-the-strip), [The Prime Line Tune](docs/prime-clean.md#the-prime-line-tune) and [Scraping Risk](docs/prime-clean.md#scraping-risk).

## ZERO_Z_ACTIVE_TOOL

Taps the bed at the Z homing spot with the active tool and corrects Z so that tool's contact lands at its offset from the reference tool: the same result as G28 Z with the reference tool, but measured with the freshly cleaned print tool. It refuses with no tool recorded on the head (so does `TOOL_Z_MEASURE`).

- It is **global**, like G28 Z: every tool works relative to the corrected Z through its own offset.
- It taps 3 times (`SAMPLES=`) and uses the mean; with one tap (`SAMPLES=1`) it only reports. It corrects only beyond a noise band: 5.2 times the tap's standard deviation of that mean, the deviation taken from the setup's probe accuracy check together with these 3 taps, at its upper 95 % bound. <!-- EL-DOC-213 --> Inside the band it reports the difference and leaves Z as G28 set it.
- The correction goes into the INDX global Z offset (`global_z_offset`), which every tool change applies. It never moves the Z frame itself (no `SET_KINEMATIC_POSITION`).
- It is stored separately as `zero_z_shift`, so a first-layer trim you set yourself stays untouched. `ZERO_Z_CLEAR` takes the shift out again, and `INDX_PRINT_START`, `INDX_PRINT_END` and every G28 take it out too: the shift only holds for the G28 it was measured against. `Z_OFFSET_APPLY_PROBE` and `INDX_FIRST_LAYER BAKE=1` leave it out of the load cell `z_offset` by themselves.
- It resets the `z_thermal_adjust` reference temperature, as homing does.
- It is only as accurate as the active tool's CAL_Z offset: a wrong offset puts every tool off by the same amount.
- With an [expansion profile](docs/z-reference.md#tool-expansion-profile) of the tool, each tap is first put onto the tool's cold reference (the print start taps at about 70 °C).

## Checking a Nozzle Tip Without a Camera

With the load cell only: tap the tool under test, then a cold clean reference tool, at the same XY spot in the same Z frame. The difference should equal the difference of their CAL_Z offsets; anything above that is residue on the tip. In [docs/z-reference.md](docs/z-reference.md): [Residue Check Against a Cold Clean Tool](docs/z-reference.md#residue-check-against-a-cold-clean-tool), [Squash or Spring: 35 g, 250 g, 35 g](docs/z-reference.md#squash-or-spring-35-g-250-g-35-g) and [Overlap Stiffness](docs/z-reference.md#overlap-stiffness).

## Bed Mesh, Scanner and XY Sensors

With the INDX eddy current scanner, see [docs/scanner.md](docs/scanner.md): configuration, the twist map, calibration, scanner meshes (`INDX_SCANNER_MESH`), the print start, the safer Z home and troubleshooting. Z always comes from the load cell; the scanner gives only the bed's shape. A summary and the scanner bed mesh: [Bed Mesh, Scanner and XY Sensors](docs/scanner.md#bed-mesh-scanner-and-xy-sensors) and [Scanner Bed Mesh](docs/scanner.md#scanner-bed-mesh).

Tool XY offsets with an inductive sensor: [docs/tool-align.md](docs/tool-align.md).

## Machine Geometry and Clearances

Distances from the nozzle center for the tool, the head and the scanner, and what they mean for passing the docks: [docs/machine-and-host.md](docs/machine-and-host.md#machine-geometry-and-clearances).

## Speeds, Forces and Drift

VFA, extrusion force, load cell drift and load cell stick, and the tool change speed modes (Stealth, Normal, Sport, Race): [docs/machine-and-host.md](docs/machine-and-host.md#speeds-forces-and-drift). In it: [Load Cell Stick](docs/machine-and-host.md#load-cell-stick), [Tool Change Speed Modes](docs/machine-and-host.md#tool-change-speed-modes) and [Race Mode](docs/machine-and-host.md#race-mode).

## Firmware Notes

Notes on the INDX MCU temperature, errors printing once, `[angle indx]`, the temperature graph scale, `CANCEL_PRINT` wrappers, the Z offset and tool changes, and Python modules: [docs/machine-and-host.md](docs/machine-and-host.md#firmware-notes).

## Long Prints and Small Hosts (Raspberry Pi 3B)

INDX is made to run prints of any length on a Raspberry Pi 3B (1 GB of memory). Never reload the macros during a print: [Never Reload the Macros During a Print](docs/machine-and-host.md#never-reload-the-macros-during-a-print). The rest, in [docs/machine-and-host.md](docs/machine-and-host.md#long-prints-and-small-hosts-raspberry-pi-3b): [Recommendations for a 1 GB Host](docs/machine-and-host.md#recommendations-for-a-1-gb-host), [What INDX Keeps in Memory](docs/machine-and-host.md#what-indx-keeps-in-memory), [Stalls Are Recorded](docs/machine-and-host.md#stalls-are-recorded), [The Configuration Web Pages Read (Full Install)](docs/machine-and-host.md#the-configuration-web-pages-read-full-install) and [Garbage Collector and Logging](docs/machine-and-host.md#garbage-collector-and-logging).

## Saved Variables

INDX keeps its calibration results and state in Klipper's `variables.cfg` (`[save_variables]`); do not edit it by hand. The table of every variable, who sets it and what it is: [docs/saved-variables.md](docs/saved-variables.md#saved-variables).

## Troubleshooting and the Support Log

Stop messages and what to do for each, in the order a tool change meets them, are in [docs/troubleshooting.md](docs/troubleshooting.md): [A Pickup Fails the Seat Check](docs/troubleshooting.md#a-pickup-fails-the-seat-check), [The Half-Seated Interlock](docs/troubleshooting.md#the-half-seated-interlock), [No Automatic Retry](docs/troubleshooting.md#no-automatic-retry), [A Tool Left Hanging on the Head](docs/troubleshooting.md#a-tool-left-hanging-on-the-head), [G28 with a Frozen Reference Tool](docs/troubleshooting.md#g28-with-a-frozen-reference-tool), [First Layer Too High After the Print Start](docs/troubleshooting.md#first-layer-too-high-after-the-print-start), [Re-Zero Shift Is Large](docs/troubleshooting.md#re-zero-shift-is-large) and [Cancel Does Not Stop the Print](docs/troubleshooting.md#cancel-does-not-stop-the-print).

For a message that may be normal in this beta, see [docs/beta-known-issues.md](docs/beta-known-issues.md).

Hardware, connection and first setup problems (a board that does not connect, the extruder direction, a nozzle that does not heat, a jam): [docs/troubleshooting-hardware.md](docs/troubleshooting-hardware.md). Short answers to common questions: [docs/faq.md](docs/faq.md).

The support log, the print summary, the support bundle and the feedback questions are in [docs/beta-data.md](docs/beta-data.md): [The Support Log](docs/beta-data.md#the-support-log), [Print Summary and Support Bundle](docs/beta-data.md#print-summary-and-support-bundle), [Little Extras](docs/beta-data.md#little-extras-1) and [Feedback After Prints (Beta)](docs/beta-data.md#feedback-after-prints-beta).

## Development Tools

`tools/` holds host-side scripts used to develop INDX; they are not for users. The one exception is `tools/indx_migrate.py`, the `indx.cfg` upgrade that `install.sh` and the INDX Suite interface's Repair run (see [Upgrading from INDX main](docs/upgrading.md#upgrading-from-indx-main)). See `tools/README.md`.

## Designing for INDX and Community

For those who design their own parts or integrations, and where to find help.

- [docs/designing.md](docs/designing.md): the dock geometry, part cooling against the published interface, and the CAD files and printable parts.
- [docs/community.md](docs/community.md): the Discord, official support, and what a printer integration needs to be merged.
- [docs/extensions.md](docs/extensions.md): how to write an extension (a station, event hooks, settings), step by step, with every option.
- [docs/api.md](docs/api.md): what a touch screen, a tool manager, a Klipper module or a script can read and send, and which of it is stable.
- [docs/credits.md](docs/credits.md): what INDX is built on, and who helped.

## About This Documentation

INDX Suite is in beta, and this documentation is written and corrected as the software and the hardware change. It can contain errors, and a figure, a step or a picture may not match your machine. Read each step before you do it, and stop if what you see does not match what is described. Specifications are preliminary and can change. A warning at a step still stands by itself: this note does not replace it. Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).

Every file in docs/ ends with a line that points here.

## Credits

Built on Klipper, Kalico, Moonraker, KlipperScreen, Mainsail and Fluidd; the purge station, the prime line tune, special thanks, contributors and code notices: [docs/credits.md](docs/credits.md). The same credits are in the INDX Suite interface under Settings, Credits.
