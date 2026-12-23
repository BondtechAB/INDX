# The INDX Suite Interface

A phone-first page for INDX setup and calibration, and the nozzle camera on a Pro head. It lives in `web/`: static HTML, CSS and plain JavaScript. There is no build step and nothing is loaded from the internet. The interface talks to Moonraker and to the camera stream, nothing else.

The tabs along the top are Tools, Setup, Print and Help; More opens a second row with Camera, Console and Settings. The status line above them says in one sentence how the printer stands, on every tab. Its green check mark turns like the filament drive gear, live: one turn per `rotation_distance` mm of the extruder position Klipper reports anyway (`motion_report`; one turn per 22.6 mm until the config is read), drawn every frame with its own eased speed so a report never makes it jump. It carries on briefly when a report is late, then eases to rest, turns back on a retraction and stands still when nothing extrudes. It asks the printer for nothing more, and stays upright when the device is set to reduce motion.

The label at the top right says how the connection stands, in words and with a dot: Connected with a green dot only while Moonraker is connected and Klipper reports ready; Klipper stopped, Klipper starting or Waiting for Klipper with an orange dot while Moonraker is connected and Klipper is not ready; Klipper shut down, Klipper error, Connecting, Reconnecting, Connection lost or Not connected with a red dot. After a shutdown or a stop it turns green again only once Klipper reports ready.

![The top of the INDX Suite interface in its dark theme: the INDX Suite logo with Connected, the support bundle button and the notification bell on the right; the status line "Connected. Homed. Head empty."; the tabs Tools, Setup, Print, Help and More; and the Tools tab's At a Glance card with the rows Printer, Head and Calibration, each with a green dot, and the buttons Park the tool and Home all axes.](img/page-overview.png)

*The top of the interface on the Tools tab, on a printer that is set up and idle with every tool in its dock. Example values, not from a printer.*

What it does:

- **Tools**: At a Glance, Head: by hand (with Confirm the tool on the head while a tool is held without proof, see [by-hand.md](by-hand.md#a-tool-on-the-head-not-confirmed)), the Upkeep routines, a tile per dock with its tool, the first-layer trim, the machine map, temperatures and load cell, Tool Change Speed and the Filament card. The machine map draws the head where Klipper reports it (`motion_report` `live_position`, about four reports a second), smoothly between the reports and about 0.3 s behind the real head: one report interval and the network's lateness. A late report is waited for and caught up, never jumped over.
- **Setup**: where the setup stands (step n of N and a bar), the next action in one sentence with what it needs ("Hands at the printer, about 5 min", "Runs by itself, about 35 min") and one button; on a fresh install the checklist of what to prepare and how long it takes comes first. Below, one row per step (a tap opens its routines, each with its Start button), a line for Head: by hand, a Details fold (the time estimate, the command, Refresh status, the status rows, the load cell rating) and a fold "Type values in by hand" with the value editors. <!-- EL-UI-018 --> The Start buttons of the tool change test, the heater model and the hot clean stay off until you tick their two prerequisites, such as every tool empty and the bed clear; the ticks last until the interface is loaded again. <!-- EL-UI-042 --> When you set the XY or Z offsets yourself and every tool has them saved, that step's row offers "Offsets already set: mark done" (`INDX_SETUP_MARK_DONE STEP=xy` or `STEP=z`, which asks first). <!-- EL-SET-067 --> The hot clean's row offers "Tools already clean: mark done" while it is still to do (`INDX_SETUP_MARK_DONE STEP=clean`, which asks first: only for new tools). A step marked this way shows "Marked by hand", never as measured or cleaned. The mark buttons are off while a setup step runs. <!-- EL-SET-074 -->
- **Print**: the Print Start card (below), then PrusaSlicer or OrcaSlicer setup for INDX: where each setting is, the start, tool change and end G-code with a copy button each, and the printer's tool count, bed, tool records, priming station and macros filled in from Moonraker. OrcaSlicer is marked as not yet tested on a printer.
- **Help**: What Is Wrong?, the guided troubleshooter; What the Log Shows (full install); Still Stuck?, with the support log and the support bundle.
- **Camera** (under More): the XY offsets of every tool step by step, "Camera moved" for a camera that was moved, the camera image with arrows that move the head, and under "Single Calibrations and by Hand" each part on its own.
- **Console** (under More): send commands, read the replies.
- **Settings** (under More): see below.
- **Dialogs**: not a tab. The INDX dialogs (action:prompt), the same ones Mainsail, Fluidd and KlipperScreen show, open over whichever tab is shown, with the command under each button when Show commands is on.

## Progress of a Running Step

A dialog button that starts a long routine (a dock measurement, `INDX_FIRST_HOME`, the `INDX_CAL_*` steps, `INDX_UNLOAD` and the like) does not close the dialog. It stays open as a progress view:

- the step's name, the latest `INDX >` lines as they arrive (the last six, newest at the bottom, read out politely by screen readers), and a bar. The bar shows a real count when the macro prints one ("tool 2 of 4"); otherwise it moves without a percentage, next to the time it has run.
- **Hide** closes the view while the step keeps running; an error or the next dialog brings it back. Escape does the same.
- **Stop the calibration, heater off** sends `INDX_STOP`: it ends a run that works in rounds (CAL_Z, the soak curve) and a filament load that is running (in its pickup, heat-up or feed; the feed Klipper had already planned still runs). **Emergency stop** sends M112 through Moonraker (`printer.emergency_stop`), which acts at once even while a macro runs; afterwards the printer needs `FIRMWARE_RESTART` and homing. Neither has focus when the view opens: focus goes to the step name.
- **When it ends**, the dialog the macro shows next (the result, Save, Measure again) takes over in the same window. If none follows within 1.5 s, it says Done, with Close.
- **On an error** it says Stopped, keeps what it did above the error (`role="alert"`), and offers Close, Try again (the button you pressed, when there was one) and Open the Console tab. It never closes by itself on an error.

How the interface knows: a step starts when you press a dialog button, or when the macros mark one with `_INDX_RUNNING STEP="<name>"` (`save_variables` `indx_cal.running`), so steps started from a Setup button, the console or the display show too. It ends when the command has returned and the mark is cleared (`STEP=none`). An error is a failed command (`action_raise_error`), a `!!` line, or Klipper leaving the ready state (shutdown, disconnect). A mark left over from an earlier run that stopped does not hold a new one open, and a mark already set when the interface loads is not shown. Close and Cancel buttons (`_INDX_PROMPT_END`) still close at once.

## Print Start

The Print Start card at the top of the Print tab sets what `INDX_PRINT_START` and `INDX_PRINT_END` do on this printer, the same settings as `INDX_PRINT_SETUP` (README, Print start). It reads `indx_print` from `save_variables` over the defaults in `gcode_macro _INDX_PRINT_DEFAULTS` (`cfg`), and shows what Automatic finds: `QUAD_GANTRY_LEVEL` with `[quad_gantry_level]`, `Z_TILT_ADJUST` with `[z_tilt]` or `[z_tilt_ng]`, else none, and a note when there is no `[bed_mesh]`.

![The Print Start card: Leveling set to Automatic, with the line "Automatic on this printer: none" under it; Bed mesh set to "Adaptive: only where the print is"; Bed soak before homing set to "Automatic: the measured time, else 10 min"; When the bed is already at the print temperature set to "Skip the soak: it counts as soaked"; Park the tool at the print end, not ticked; a folded More marked Expert; and the buttons Save, Back to the defaults and Show the steps.](img/page-print-start.png)

*The Print Start card with the defaults, on a printer without a gantry to level. Example values.*

- Shown to everyone: leveling (Automatic, None, quad gantry, Z tilt, My own command), bed mesh (adaptive, full bed, none, My own command), bed soak (automatic or minutes), what to do when the bed is already at the print temperature (skip the soak or soak in full), and whether the print end parks the tool. A My own command choice shows its command field.
- Under More (marked Expert, open when Settings shows Expert): extra leveling and mesh parameters, home Z again after leveling, a command before homing and a command after the mesh.
- **Save** sends one `INDX_PRINT_SETUP` with only the changed settings, for example `INDX_PRINT_SETUP LEVEL_ARGS="SAMPLES=1 RETRIES=5" END_PARK=1`, and shows the printer's reply. A value with a space is quoted; `"`, `'`, `;`, `#` and `*` are refused because Klipper would cut or misread the line. **Back to the defaults** sends `INDX_PRINT_SETUP RESET=1`.
- **Show the steps** sends `INDX_PRINT_START BED=60 EXTRUDER=210 TOOL=0 TOOLS=0 DRY=1` and lists the steps it prints. Nothing runs; 60 and 210 °C are example temperatures.

## Settings

The Settings tab has seven sections, shown one at a time as tabs (arrow keys move between them, like the main tabs): **Printing** (print preflight, clog watch, filament presets), **Machine** (the INDX settings from `indx.cfg`: the groups Purge lane and print start, Park cooling, Part cooling fan, Docks and tool change, Latch at rest, Filament and spools, Safety watches, Homing and Z, Load cell, Console and extras and Hardware connections, and the Tool library: every dock and the tool in it, the tools out of a dock, the archive and nozzle types. Everything the Tools tab edits for a tool in a dock is edited there too, and the other way round (one shared field list, `web/js/tooledit.js`): name, note, ooze stopper, kind, dock position, nozzle, offsets, spool, extra purge, refill adjustment, park retraction, material, temperature, color and abrasive. Swapping the tool in a dock and making a tool the reference stay on the Tools tab; its Add the next dock and Remove the last dock are the setup guide's `INDX_DOCK_ADD` and `INDX_TOOL_REMOVE`), **Alerts** (phone notifications, health check), **System** (updates, toolhead firmware, backup, support log, connection to the printer), **This page** (theme, cards, temperatures shown), **About** and **Credits**.

**Basic or Expert**, at the top: Basic shows what you change in everyday use. Expert adds tuning values, calibration limits, diagnostics and hooks, each marked Expert. Basic is the default. The level and the last section are remembered in this browser only.

| Basic | Expert adds |
|---|---|
| Print preflight, clog watch, filament presets | |
| Purge lane and print start: purge lane on or off, its corner, clean and Z check every tool, reuse a scanner mesh | Purge lane margin, rows of slots, cold sensor Z check limit |
| Park cooling: on or off, fan speed, blast time | The rest of the park cooling settings, including where the tool cools |
| Part cooling fan: print start prime without a part fan | Part fan name |
| Docks and tool change: retraction of a parked tool, wipe the nozzle over the infill | The wipe height and line, dock side, tool clearance depth, Z hop, refill loss |
| Latch at rest: on or off (closes the empty latch when the printer is idle) | Its idle time |
| Filament and spools: spool tracker (off, Spoolman, hook macro) | Spool tracker macro, abrasive filament before a nozzle check, unloading (push first, pull back) |
| Safety watches: pause on a heater fault, watch the bed too | Deviation that pauses, time over the deviation |
| Homing and Z: level the gantry, clean the reference tool before homing Z, let a print start with a homing that is not INDX's | Tool expansion limits, clearances, speeds, Z homing spot, seat check, endstop check touches |
| | Load cell: the force limits and the values shown in the interface |
| Console and extras: detailed console, questions after prints and stops, easter eggs, the prime line tune, dated tunes | Tune octave |
| | Hardware connections: camera power device, Z homing and load cell tare commands |
| Phone notifications, health check, updates, firmware, backup, support log, connection, this page, about | |

In Machine, the Jump to list at the top links to each group (Basic lists only the groups with a Basic row) and opens the group it goes to. A group's name is a button that folds it. The open and folded groups are remembered in this browser; on a narrow screen only the first group starts open. Find a setting looks in the label, the help text and the setting's name, shows the matching rows and opens the groups that have one; Escape in the box clears it. Show only changed keeps the rows saved over `indx.cfg`. A row with an unsaved edit always stays, and a line under the box says how many settings show. Each group name carries "N changed" and "N not saved" when there are some. A row that matters only while another setting is on is dimmed, stays editable and says why ("Used when ... is on"). A long help text is cut to its first sentence, and a More information button next to it opens the rest in a dialog.

![The Machine Settings card in Settings, Machine: Jump to with a link per group (Purge lane and print start, Park cooling, Part cooling fan, Docks and tool change, Latch at rest, Filament and spools, Safety watches, Homing and Z, Console and extras), the Find a setting box with Show only changed next to it, and the first group, Purge lane and print start, open with its first setting, Prime and clean tools in the purge lane, set to On.](img/page-settings-machine.png)

*Settings, Machine: Jump to, Find a setting and the first group. Example values.*

Changes in Machine are saved together with its Save button. A link elsewhere in the interface that points into Settings (a notification, At a glance, a Help step) opens the right section, and Expert when the setting is an Expert one.

Everything the interface does is also a command, so the console, the dialogs and the printer display (`indx_menu.cfg`) can do the same, except the automatic nozzle finding.

## Install

The INDX Suite interface is part of the full install, which is recommended for every INDX printer (see the README, [Full Install (Recommended) or INDX Macros](../README.md#full-install-recommended-or-indx-macros)). `install.sh` links it and Moonraker's update manager keeps it current. There is nothing to set up for the interface itself: the INDX Moonraker extension serves it, through the nginx that already serves Mainsail or Fluidd (every stock setup passes `/server/` to Moonraker), so it is on the same address as Moonraker and the camera (no CORS setup needed).

- Open `http://<printer>/server/indx/web/` on a phone or computer.
- In Mainsail, INDX is in the left sidebar: `install.sh` (and the Updates card's repair) adds an INDX entry to `~/printer_data/config/.theme/navi.json`, Mainsail's own custom navigation, next to any entries you have there.
- A small INDX card on the dashboard: `install.sh` (and the repair) adds a webcam named INDX of the type iframe, showing `web/card.html`, so Mainsail's (2.19 and newer) and Fluidd's webcam panel can show it: what is on the head, what needs attention, each tool (color, name, material, empty, frozen), change tool and park (with a confirmation in the card, not while printing), and a link to the full page. Pick INDX in the webcam panel, or give it its own place in the layout. `card.html?theme=light` for a light theme.
- Fluidd has no custom sidebar links yet: bookmark the address. KlipperScreen has its own INDX menu (below).

Optional, a shorter address (`http://<printer>/indx/`): add a location to the Mainsail or Fluidd server block, usually `/etc/nginx/sites-available/mainsail` (or `fluidd`), inside `server { ... }`, then `sudo nginx -t && sudo systemctl reload nginx`:

```nginx
location = /indx {
    return 301 /indx/;
}

location /indx/ {
    alias /home/pi/INDX-Suite/web/;
    index index.html;
}
```

Change `/home/pi` to your home folder. nginx needs to read that folder the same way it reads `~/mainsail`.

### Updates Through Moonraker

`install.sh` adds `[update_manager indx]` to moonraker.conf, following the branch that was checked out when it ran, with `managed_services: klipper moonraker`, so an update restarts Klipper and Moonraker (because the macros change too). Your own `indx.cfg` stays in `~/printer_data/config/indx/` next to the linked macro files, and an update never replaces it.

### Another Address

The interface can also run from elsewhere (a computer, another nginx). Open Settings and enter the Moonraker address, for example `http://<printer>:7125`. Moonraker then has to allow the interface's address in `cors_domains` under `[authorization]`. The address is stored in that browser only. You can also pass it once in the address bar: `index.html?moonraker=http://<printer>:7125`.

## The Camera

The interface lists the cameras Moonraker knows (`[webcam]` sections or the Mainsail / Fluidd camera settings) and picks one whose name contains "nozzle" or "tip" first. Webcams of the type iframe, and the INDX card the installer adds to the webcam panel, are web pages and not cameras: they are left out. With no camera left the step says so and how to add one (a webcam with an MJPEG stream address in Mainsail or Fluidd, or type the stream address), and with more than one the calibration dialog has a camera choice. You can also type a stream address. A jog click while the head is still moving is kept and added to the next nudge, within the 1 mm limit of one nudge. <!-- EL-UI-045 -->

With `cam_power_device` set in `indx.cfg`, the camera is only on while in use: INDX switches it on when a tool goes to the camera for a view or a calibration, and off when the head leaves, so a dark camera between uses is normal. Without it, INDX never switches the camera. <!-- EL-UI-042 -->

- MJPEG streams (crowsnest / ustreamer) show live: a camera whose service in the Mainsail or Fluidd camera settings is MJPEG-Streamer (or Adaptive MJPEG-Streamer), or a stream address with `action=stream`. Any other stream type, or a stream that does not load, shows snapshots instead: the next one is fetched as soon as the last has arrived, up to four a second, and the status line under the view says why. When one image takes more than about 1.5 s to arrive it says that too: a lower camera resolution and a single viewer help. <!-- EL-UI-038 -->
- **Live or paused.** Pause for a still image; with "reduce motion" set on the device the view starts paused. "Take a snapshot" gets a new still.
- **Rotation, flip, zoom.** Display only: every measurement stays in the camera's own pixels. The Zoom buttons, the + and - keys and the mouse wheel zoom; "Center the view" (or the C key) puts the crosshair back in the middle. The scale measurement turns the view by itself so that X + is to the right and Y + is up.
- **Nozzle found.** The detection ring (a dashed circle with a dot, labeled "Nozzle found") shows while an automatic run works and for a few seconds after Find the nozzle or Read the offset. A head move clears it, and moving the head by hand never draws it.
- **Crosshair.** It marks the middle of the camera's image and cannot be moved: every tool is measured with its nozzle there. The orange arrows on the image and the arrow keys move the head.

Reading the camera pixels needs the image from the same address as the interface, or a camera server that allows CORS. Through the usual nginx `/webcam/` path this is the case. When it is not, the interface says so; the view still works, and you can center the nozzle by hand.

### Camera XY, Step by Step

The card at the top of the Camera tab measures the XY offset of every tool, one step at a time. Each step has its own button, and nothing moves until you press it. <!-- EL-UI-051 -->

1. **Home and level.** Take the camera off the bed. The printer homes and levels the gantry, then lifts the head out of the way.
2. **The camera on the bed.** Put it on the bed, lens up. The step lists the places to keep clear, with positions from your own printer: the dock row, the Z home spot and the levelling points. With a saved camera position it also says where the camera stood.
3. **The reference tool over the camera.** The step asks once: is this the same camera as last time? The same one: T0 goes over the place where it stood, at the height that camera needs, and stops above it. **Another one may be taller, and the nozzle would hit its side.** So with another camera, or when you are not sure, you move T0 over it by hand: dialogs lead through it, and you set Z above the camera before anything moves sideways. The first time goes the same way. <!-- EL-CAL-032 -->
4. **Down until the tip shows.** Lower T0 with Down, one press for one step of 1 or 0.2 mm. **INDX cannot feel the camera: watch the gap.** Down works only while the camera sends new images: without one within 2 s, or with a stream that stands still (every image exactly the same), it is refused and says so. The focus asks for the same, at every step. <!-- EL-UI-054 --> More than 1 mm below the last focus height it asks first. Is T0 not right above the lens? The X and Y buttons move it sideways; it goes up for that and stays up.
5. **Focus.** Sweeps from 0.5 mm below to 0.5 mm above the height where you pressed it, and goes to the sharpest one. Sharper higher up: it goes on upward by itself. Sharper lower down: it asks you to look at the gap first.
6. **Center and save the camera position.** INDX centers T0, measures how long one mm is in the image, and saves the camera position.
7. **Measure the tools.** INDX picks up each tool in turn and measures it, with T0 again in between. A tool is saved as soon as the next reading of T0 agrees, so a run that stops early keeps the tools it has saved. A tool that is not found keeps its old offset, and its row has "Try again", "By hand" and "Leave it".
8. **The camera off the bed.** The head leaves the camera. Take the camera off and press the button.

"Stop here for now" closes the steps. Reload the page or open it on another device, and "Go on" takes them up where they were. Use them on one device at a time. When the printer was homed again, restarted, or the head left the camera, the steps go back as far as needed; saved tools stay saved.

When a step fails, its reason stands under the button, and the same button starts that step again. After a lost connection nothing is sent again by itself.

### Camera Moved

When the camera was moved, or is another one, press "Camera moved". With another one, choose "Another one, or not sure" in step 3. It finds T0's new spot with the same steps, and **the tool offsets stay as they are**: each is a difference from T0 at the same camera. A camera up to 12 mm from its old spot is reached with the X and Y buttons in step 4; one that shows in the image but off the middle is reached by itself. Farther away, use "Move T0 by hand". Then you can check one tool: the measured offset, the saved one and the difference stand side by side, and "Save this offset" saves it only if you want. <!-- EL-UI-052 -->

### Single Calibrations and by Hand

Under "Single Calibrations and by Hand" each part runs on its own. Each one first homes and levels when needed and asks for the camera (`INDX_CAM_START`): answer the dialog, then start it again. <!-- EL-CAL-025 -->

- **Calibrate the camera (reference tool)** focuses, centers T0 and measures the scale: the head moves 0.5 mm each way in X and Y. The result is the mm per pixel, the camera's rotation and how well the start position repeats. Save stores it as the camera position.
- **Calibrate all tools** and **Calibrate this tool** show the offsets with the old ones next to them. Nothing is saved until you press Save.
- **By hand:** "Go to the camera" takes a tool there, the arrows on the image move the head until the nozzle sits on the cross, and "Read the offset" shows what it becomes.

### In the Setup Dialogs

The camera XY dialogs of the setup ("Camera XY offsets" and "Center Tn in the crosshair") show the nozzle camera inside the dialog in this interface, with the crosshair, the head position and the offset so far. The first choice is "Calibrate every tool automatically" (or "One tool automatically"): it runs the Camera tab's automatic calibration (the camera scale first when it is not measured yet), shows its progress in the dialog and ends with each tool's offset against T0. When every result passes its checks (T0 moved at most 0.02 mm between its two visits, every offset within 3 mm, every bore within 0.04 mm of its face center) the offsets save by themselves; a failed check saves nothing and names the tool. "Step by step on the Camera tab" goes to the steps above instead. The automatic choices sit above the image. By hand, the orange arrows on the image move the head 0.1 or 0.02 mm per press (the step toggle right below the image, next to "Find the nozzle and center it"), then "Centered: save". If the camera is switched off, the dialog says so and offers to switch it on. Mainsail and KlipperScreen show the same dialogs as text, with the nudges as an X row and a Y row.

The camera settings (camera, rotation, flip, zoom, scale, how the nozzle hole looks) are stored in Moonraker's database, namespace `indx`, key `camera`, so every phone and computer sees the same; the steps in progress are under the key `cam_wizard`. The reference position itself is a machine position in `variables.cfg` (`cam_pos_x`, `cam_pos_y`, `cam_pos_z`).

## Install and Update

INDX updates itself when it is a git checkout linked into place:

```
git clone -b suite-beta https://github.com/BondtechAB/INDX.git ~/INDX-Suite
~/INDX-Suite/install.sh
```

`install.sh` links (never copies) the macros (not your own `indx.cfg`, which it copies from the template only when there is none) into `~/printer_data/config/indx/`, the Klipper modules into `klippy/plugins/` (Kalico, so its git tree stays clean; `klippy/extras/` on Klipper) and the Moonraker extension into Moonraker's components, and adds `[indx]` and `[update_manager indx]` to moonraker.conf. An existing `indx.cfg` is brought up to the INDX Suite template with its values kept, after a backup (`tools/indx_migrate.py`). printer.cfg then needs `[include indx/indx.cfg]` and `[include indx/indx_includes.cfg]` (updates add new macro files to that one). With the full install, `indx_includes.cfg` also loads the INDX modules (`indx_suite.cfg`: `[indx_api]`, `[indx_clog]`, `[indx_preflight]`, `[tmc_sg_log]`, `[indx_heat_watch]`), so printer.cfg needs no section for them; options go into printer.cfg under the same section name, and sections an older install put there can stay ([What the Installer Does](../README.md#what-the-installer-does)). Run it again any time; it only fixes what is missing.

Settings, System, INDX updates shows the version and the changes waiting. **Check for updates** asks Moonraker's update manager to fetch INDX's repository (`machine.update.refresh`), which can take a minute on a slow network: until it has really finished the card says "checking for updates" and the button is off with a turning ring, then it says "up to date, checked just now" or lists the updates; a check that fails, or does not finish within 2 minutes, says so. **Update INDX** runs Moonraker's update (Klipper and Moonraker restart) and links any new file afterwards. **Repair** shows when something is missing or `indx.cfg` needs the upgrade: it links the missing parts, brings `indx.cfg` up to the template (with a backup) and restarts Klipper only when Klipper is idle; otherwise it says a restart is still needed. An update also shows in Mainsail and Fluidd with the rest, and as a notification in this interface.

## Optional Parts

- **Preflight and notifications** (`klipper_extras/indx_preflight.py`, linked by `install.sh`): loaded by `indx_includes.cfg` with the full install (`[indx_preflight]` in `indx_suite.cfg`). The preflight then checks every print. `INDX_PRINT_START` runs `INDX_PREFLIGHT` first when the module is loaded (a `PRINT_START` of your own: call `INDX_PREFLIGHT TOOL={tool}` first, or call `INDX_PRINT_START`).
- **Toolhead firmware** (`moonraker_extras/indx.py`, linked by `install.sh`, which also adds `[indx]` to moonraker.conf). It refuses while Klipper is busy (printing, a tool change, a calibration), and needs `make`, `gcc-arm-none-eabi` with `libstdc++-arm-none-eabi-dev`, and the toolboard on USB; `GET /server/indx/flash/check` says what is missing ([The Compiler](flashing.md#the-compiler-arm-none-eabi-gcc-10-or-newer)). The board config is `firmware/bondtech_indx_usb.config`.
- **Phone notifications**: install the Mobileraker companion, or add a `[notifier name]` section to moonraker.conf with `events: remote_action` (and any others you want).

## KlipperScreen

`install.sh` links `klipperscreen/indx.conf` as `~/printer_data/config/indx/KlipperScreen-indx.conf` and puts `[include indx/KlipperScreen-indx.conf]` at the top of `KlipperScreen.conf` (above KlipperScreen's own generated section, which it rewrites). The main menu then has INDX: status, change tool, park, load, unload, first layer, hot cleaning (one tool, or all tools in turn), heater off, clean: next tool, machine checks, cycle tools, and Troubleshoot and Setup sub-menus; the print screen has first layer, clog watch and status. Actions that need a tool open a dialog with a button per dock (`INDX_SCREEN_TOOLS ACTION=change|load|unload|clean|coldpull|prime|zcheck|dockcheck`), so the menu follows the docks and tool names; INDX's own dialogs (what will move, which material) show on the screen as they do in Mainsail.

## The Support Log

The printer always keeps a log in `~/printer_data/logs/indx_log.jsonl`: a summary of every print, every setup step that runs, and events (each Klipper start with the Klipper and INDX versions, shutdowns with their message, error messages and INDX notifications). One line each, written when it ends. Download it from Help (Still Stuck?) or Settings, Support log, and share it where you ask for help: on the Bondtech Discord or with a support ticket. INDX itself sends it nowhere. What is in it, and what is not, is listed there.

It keeps itself small: over 2 MB (`log_max_kb` in `[indx_clog]`) it is condensed while the printer is idle. The newest 100 prints keep every detail, older ones keep their totals, the oldest are summed per month, and errors are kept longest. A print that runs for days never waits for that: each time the log passes twice that size it is split, the first part (the log before the print and its start) and the newest part stay beside the live log, the parts between them go and the print's line counts their lines. The parts are joined again once the printer is idle; until then the download is the live log and a support bundle holds them all. A small file beside it, `indx_log_kept.jsonl`, holds copies of the errors, stops and print starts, so a failure of the first day of a long print is still there after the middle of the log went; a support bundle adds it as its own file. `INDX_SUPPORT_LOG` shows the sizes, `INDX_SUPPORT_LOG CLEAR=1` empties the log, its parts and that file.

Make a support bundle (the box button in the header and Support bundle in the footer on every tab, Help, Still Stuck?, and Settings, Support log) runs `INDX_SUPPORT_BUNDLE`: one zip in the printer's logs folder with the support log, the wear trends, the INDX settings and the end of klippy.log and moonraker.log, network and personal values taken out, and `REPORT.md`, one page of what those files say, counted by fixed rules (docs/beta-data.md). The newest bundle is offered for download next to the button. The button is off during a print. Nothing is uploaded.

![The Support Bundle panel open under the interface's header: a short text that says the file holds the support log, the INDX settings and the end of the Klipper and Moonraker logs, with network and personal values taken out, and that nothing is sent anywhere by itself; the button Make a support bundle; and Close.](img/page-support-bundle.png)

*The panel the box button in the header opens.*

The Help tab's card What the Log Shows (full install) lists the stops in the INDX log, newest first, with how often each came and the tools it names; a row opens the problem its message points to. The printer counts them by the support report's fixed rules (`INDX_SUPPORT_REPORT`, when the tab is opened and the printer is idle, never during a print) and the interface only draws the result. Copy the report, under Still Stuck?, puts the same counts in short on the clipboard with the steps you have tried, to paste where you ask for help. No cause and no advice: see [What the Log Shows, on the INDX Suite Interface](beta-data.md#what-the-log-shows-on-the-indx-suite-interface).

## For Scripts

The interface uses only public Moonraker calls: `printer.objects.subscribe`, `printer.gcode.script`, `server.database.get_item` / `post_item` and `server.webcams.list`. Scripts can do the same. The setup state is in the object `gcode_macro _INDX_STATE` after `INDX_STATUS QUIET=1`:

- `rows`: `[state, text]` per status line, state one of `ok`, `todo`, `redo`, `stop`, `new`, `info`
- `steps`: `[key, state]` per setup step, `done` and `total`
- `next`, `next_text`, `next_cmd`: the next step and the command that starts it

`gcode_macro _INDX_STEPS` lists the steps with what each needs and moves.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
