# Installing the INDX Suite Beta

This guide installs the INDX Suite beta from the INDX repository on GitHub. It takes about 15 minutes, and after that everything happens in your browser: the setup, the calibrations and the printing.

You need:

- Your INDX printer running Kalico (for the full install) or Klipper (for INDX Macros), with Mainsail or Fluidd. Update Kalico or Klipper first.
- A computer on the same network as the printer.
- The printer's address (for example `192.168.1.50` or `mainsailos.local`) and the user name and password you log in to the printer with. The address is in your router's device list, or in Mainsail under Machine, System. The user name is often `pi`.
- The printer connected to the internet: it downloads INDX from GitHub.

Which one to install:

- **Full install** (recommended, needs Kalico): everything, including the INDX Suite interface with the guided setup, the safety checks that need INDX's own modules, the support log and the troubleshooter.
- **INDX Macros** (Kalico or Klipper): the INDX macros only, no INDX Suite interface. On Klipper this is the only choice, and it is still a beta within the beta: tell us how it goes.

The steps are the same for both, except in steps 3 and 6.

## If Your Printer Runs Mainline Klipper

Read this only if you want the full install and your printer runs mainline Klipper (for example installed with KIAUH). The full install needs Kalico, and stock mainline Klipper cannot build the INDX toolboard firmware: it has none of INDX's heater code. INDX Macros runs on mainline Klipper with the `indx_klipper` module, which adds that support ([Mainline Klipper by Hand](flashing.md#mainline-klipper-by-hand), [INDX Macros on Mainline Klipper](beta-known-issues.md#indx-macros-on-mainline-klipper)), so skip this section if that is what you install.

To see which one you have, open a terminal as in step 1 and type (use `~/kalico` instead of `~/klipper` if that is the folder's name):

```bash
git -C ~/klipper describe --tags --always
```

A Kalico version starts with the year, like `v2026.11.00` (a few more characters follow when it is a later commit). A mainline Klipper version starts with `v0.`.

To switch the existing folder to Kalico, keep a copy of the old one and clone Kalico in its place. This is the first method on Kalico's own page, "Migrating from Klipper" at docs.kalico.gg, which has the other methods too:

```bash
mv ~/klipper ~/klipper_old
git clone https://github.com/KalicoCrew/kalico.git ~/klipper
```

Your printer configuration in `~/printer_data` is not touched, but make a copy of it first. Add-on modules you installed into Klipper (Beacon support, led-effect and the like) have to be installed again afterwards.

Mainline Klipper's Python environment lacks some packages Kalico needs, so install them into it before Klipper starts:

```bash
~/klippy-env/bin/pip install -r ~/klipper/scripts/klippy-requirements.txt
sudo systemctl restart klipper
```

If Mainsail or Fluidd still says "Moonraker can't connect to Klipper", look at the end of the Klipper service's log:

```bash
journalctl -u klipper -n 40 --no-pager
```

A `ModuleNotFoundError` there means the first line above did not run, or ran in another environment. The same problem is in [beta-known-issues.md](beta-known-issues.md).

In `moonraker.conf`, Kalico's page asks for this, so that Moonraker follows Kalico's updates:

```ini
[update_manager klipper]
channel: dev
```

Restart Moonraker after saving it.

Both boards need firmware built from the same Kalico. The main board: build and flash it the way you did before, with your usual `make menuconfig` settings, now from the Kalico folder. The INDX toolboard: once the full install is done (step 3), open the INDX Suite interface, Settings, System, Toolhead firmware, which builds and flashes it for you. To do it by hand instead, with the toolboard connected by USB (find its name with `ls /dev/serial/by-id/`, it starts with `usb-Bondtech_INDX`), type the following, with that name in the last command. The copy of the config keeps the file in the INDX folder as it is, and Klipper is stopped for the flash:

```bash
cd ~/klipper
cp ~/INDX-Suite/firmware/bondtech_indx_usb.config ~/indx_toolboard.config
make KCONFIG_CONFIG="$HOME/indx_toolboard.config" OUT="$HOME/indx_out/" olddefconfig
make KCONFIG_CONFIG="$HOME/indx_toolboard.config" OUT="$HOME/indx_out/" -j2
sudo systemctl stop klipper
make KCONFIG_CONFIG="$HOME/indx_toolboard.config" OUT="$HOME/indx_out/" flash FLASH_DEVICE="/dev/serial/by-id/usb-Bondtech_INDX..."
sudo systemctl start klipper
```

Every way to flash the toolboard, the bootloader and the firmware that must match Klipper: [flashing.md](flashing.md).

Then go on with step 1.

## 1. Open a Terminal on the Printer

**Windows:** open PowerShell (press Start, type PowerShell) and type, with your user and address:

```powershell
ssh pi@192.168.1.50
```

Answer `yes` the first time and enter your password (nothing shows while you type it).

**macOS or Linux:** the same `ssh` command in a terminal.

The prompt changes to something like `pi@mainsailos:~ $`. Every command below is typed there.

## 2. Download INDX

Make sure the printer is not printing. Then type:

```bash
git clone -b suite-beta https://github.com/BondtechAB/INDX.git ~/INDX-Suite
```

If it says `git: command not found`, install it once with `sudo apt install -y git` and run the line again.

If it says the folder already exists, INDX Suite is already downloaded: see [Updating](#updating).

The folder is named `INDX-Suite` so that a copy of the INDX repository you may already have in `~/INDX`, with the earlier macros, stays as it is.

## 3. Install

Run one of the two commands below, not both: they are alternatives, and INDX Macros removes what the full install adds.

Either the **full install** (recommended):

```bash
bash ~/INDX-Suite/install.sh
```

Or, instead, **INDX Macros**:

```bash
bash ~/INDX-Suite/install.sh --macros-only
```

If a full install is already there, `--macros-only` stops and changes nothing. It says what going down would remove, and the sections in `printer.cfg` that would then stop Klipper. Going down on purpose takes `bash ~/INDX-Suite/install.sh --macros-only --downgrade`, and you then remove those sections yourself before Klipper starts. The extensions in `indx/ext/` are taken out of the way for you: each link to an extension is removed, each file of your own with an extension section gets `.full-install` added to its name, and your other files and links stay ([extensions.md](extensions.md#installing-and-removing)).

The installer detects your Klipper or Kalico folder from the running service or the common installation names (`~/klipper`, `~/kalico`, `~/kalico-*`). If it finds more than one, it stops and asks. Set `KLIPPER_DIR` before the command to point it at the right one, for example `KLIPPER_DIR=~/kalico bash ~/INDX-Suite/install.sh`.

The installer prints what it links and ends with "Done". It never deletes your own files: a file of yours in its way is kept with `.before-indx-link` added to its name. If you had an earlier INDX installed, your `indx.cfg` is brought up to date with your values kept, and the old one is saved next to it first.

## 4. printer.cfg

In Mainsail or Fluidd, open the configuration files, open `printer.cfg` and add these lines near the top:

```ini
[include indx/indx.cfg]
[include indx/indx_includes.cfg]
```

Only if your printer has an LCD display (`[display]` in printer.cfg), add this one as well:

```ini
[include indx/indx_menu.cfg]
```

If you had an earlier INDX installed, remove its old include lines (for example `indx-tc-macros.cfg`, `indx-cal.cfg` and `homing.cfg` one by one); the two lines above replace them. The old ones go first and are never loaded beside the new ones: [Old Macros Go First](upgrading.md#old-macros-go-first).

<!-- EL-HOM-034 -->
INDX brings its own `[homing_override]` (in `indx/homing.cfg`): G28 homes Y, then X, then Z with the reference tool, with INDX's checks. If your `printer.cfg` has a `[homing_override]` of its own, remove it: Klipper uses only one, and yours replaces INDX's. INDX's checks at the Z home then do not run, and a tool change or park on a printer that is not homed stops instead of homing. A `[safe_z_home]` has to go too (Klipper does not start with both). At every start INDX says in the console when the homing in use is not its own, and a print start asks before anything heats ([The Print Start Asks About the Homing](troubleshooting.md#the-print-start-asks-about-the-homing)).

<!-- EL-SET-081 -->
The same goes for a macro with the name of one of INDX's, for example a `LOAD_FILAMENT` or `PRIME_LINE` of your own: Klipper merges the two and runs the commands of the one it reads last, with no error. Rename or remove yours. INDX checks for it at every start and says so in `INDX_STATUS` and in the setup; `INDX_MACRO_CHECK` lists them: [A Macro of Your Own Has an INDX Macro's Name](troubleshooting.md#a-macro-of-your-own-has-an-indx-macros-name).

<!-- EL-SET-056 -->
A Beacon or a Cartographer works as the scanner beside INDX's load cell with `register_as_probe: false` in its section and its own homing options left unset: [scanner.md](scanner.md#beacon-and-cartographer) has the lines.

Sensorless homing settings do not need an override of your own: the StallGuard threshold, home current and acceleration per axis are INDX settings (`INDX_SETTING MACRO=_INDX_HOME_AXIS`), and driver changes go in your own `_INDX_XY_HOME_BEGIN` and `_INDX_XY_HOME_END` macros in `printer.cfg`, after the INDX includes (the comments at those two macros in `indx/homing.cfg` have an example). A machine that has to home X before Y, or move an axis between the two, needs no override either: `_INDX_XY_HOME_BETWEEN` runs between the two axes, and the homing order is a setting ([Homing Order](printer-cfg.md#homing)).

Only on mainline Klipper (INDX Macros; Kalico needs nothing here), add this as well, unless your `printer.cfg` already has it:

```ini
[force_move]
enable_force_move: True
```

INDX's homing uses `SET_KINEMATIC_POSITION`, which Klipper only has with this setting. Without it INDX says so in the console at every start.

Save.

## 5. Restart

Restart the Moonraker and Klipper services. In Mainsail or Fluidd, use the power menu: under Services, restart **Moonraker**, wait until it is back, then restart **Klipper**. The **Restart** and **Firmware Restart** entries for Klipper are not enough after an update: they keep INDX's Klipper modules as they were loaded. Or in the terminal:

```bash
sudo systemctl restart moonraker klipper
```

If Klipper then stays shut down with "Can not update MCU 'mcu' config as it is shutdown", run `FIRMWARE_RESTART` in the console (a known issue of the current Kalico).

Give it about 10 seconds after Klipper says ready: INDX restores its saved state then. A command before that answers "INDX is still starting up"; just try again.

## 6. Set Up

**Full install:** open the INDX Suite interface, `http://192.168.1.50/server/indx/web/` with your address, or **INDX** in Mainsail's sidebar. Its Setup tab walks you through every step in order and tells you when your hands are needed. Most steps continue by themselves.

**INDX Macros:** type `INDX_SETUP` in the console. It shows the next step and the command for it.

The console tells you at every start which INDX it runs.

## Updating

**Full install:** in the INDX Suite interface, Settings, System, INDX updates shows the version and the changes waiting. **Update INDX** runs the update, restarts Klipper and Moonraker and links any new file. The update also shows in Mainsail's and Fluidd's update manager.

**INDX Macros, or by hand:** with the printer idle, open a terminal as in step 1 and type:

```bash
cd ~/INDX-Suite
git pull
bash ~/INDX-Suite/install.sh
```

Use `install.sh --macros-only` instead (not as well) if you run INDX Macros. Then restart as in step 5. Your settings, calibrations and `indx.cfg` are not in that folder and are kept.

What the beta adds is in [whats-new.md](whats-new.md).

## Coming From the Closed Beta

The closed beta came as a zip that unpacked into the folder `~/INDX_V1`. To move to this install, with the printer idle, open a terminal as in step 1 and type:

```bash
rm -rf ~/INDX_V1
git clone -b suite-beta https://github.com/BondtechAB/INDX.git ~/INDX-Suite
bash ~/INDX-Suite/install.sh
```

Use `install.sh --macros-only` instead (not as well) if you run INDX Macros. Then restart as in step 5. Your settings, calibrations and `indx.cfg` are not in that folder and are kept, and the setup does not start over. An extension you installed from the old folder (the prime bucket) is linked from the new one by the installer.

If `moonraker.conf` has an `[update_manager indx]` section from an earlier git install, remove it before you run the installer: the installer then adds one for the new folder.

What to check after the move: [Coming From the Closed Beta](whats-new.md#coming-from-the-closed-beta) in whats-new.md.

## Starting the Setup Over

After you moved docks or changed an axis, or to run the setup again with nothing left from earlier runs, type `INDX_SETUP_FRESH`, or in the INDX Suite interface open the Setup tab and press **Start the setup over** at the bottom. Do not edit the variables file by hand: Klipper rewrites the whole file at every tool change, so an edit is lost or leaves INDX's record of the head wrong.

Before it: no print, the heaters off, and the head empty with every tool in its dock. A tool on the head comes off first: `PARK_TOOL` when its dock has not moved; when the docks moved, take it off by hand (Head: by hand in the INDX Suite interface) and put it in its dock. With `docks_calibrated: True` in `indx.cfg` it refuses: set it to `False` and restart first, or the docks in `indx.cfg` would count as measured.

It asks first. Then it writes a copy of the whole variables file next to it, named `<file>.<date>-<time>.before-fresh.txt` (for example `variables.cfg.20261116-143005.before-fresh.txt`), reads the copy back, and only then sets aside what the setup measured and decided: the docks and the dock count, the clearance line, the tool offsets, latch homing, the lock forces, the trigger offset, the machine check results, the camera and prime bucket references, what the pickup and park checks learned at each dock, the tool expansion profiles, the bed soak times and the step marks. Klipper restarts and the setup opens at its first step. Nothing moves until you press a button.

Kept: the tool on the head and the latch state, the filament in each tool, tool names and the tool library, counters and history, the interface settings, the reference tool and the first-layer trim. `printer.cfg` is not changed: the load cell calibration and the heater model stay. Their steps can be run again (`INDX_CAL_LOADCELL`, `INDX_CAL_HEATER`).

To get the old setup back, `INDX_SETUP_FRESH LIST=1` lists the copies and `INDX_SETUP_FRESH RESTORE=<copy>` puts the setup values of one back. Everything else stays as it is now, a copy of the file as it is now is kept first (`.before-restore.txt`), and Klipper restarts. By hand: stop Klipper, copy the dated file over the variables file (it is the whole file as it was), start Klipper. Do that only with the head and the tools as they were when the copy was made.

INDX Macros cannot remove saved values, so there the command shows the steps by hand: stop Klipper (Mainsail or Fluidd: the power menu), copy the variables file to a dated `.txt` name as above, delete the lines below and nothing else, start Klipper, then `INDX_SETUP`. The lines: `indx_setup_rev`, `indx_src`, `indx_pending`, `indx_homing_check`, `indx_probe_check`, `tool_count`, `indx_clearance`, `lc_trigger_offset`, `latch_sg_stop`, `latch_sg_band`, `lock_motion_v`, `lock_motion_a`, `sensor_ref_z`, `cam_pos_x`, `cam_pos_y`, `cam_pos_z`, `cam_clear_z`, `bucket_x`, `bucket_y`, `bucket_layout`, `bucket_line_dy`, `bucket_wall_dy`, `bucket_purge_dx`, `bucket_purge_dy`, `indx_dock_test`, `pause_park_ok`, and for each tool `t<n>_dock_x`, `t<n>_dock_y`, `t<n>_dock_y_meas`, `t<n>_dock_new`, `t<n>_offset_x`, `t<n>_offset_y`, `t<n>_offset_z`, `t<n>_sensor_dz`, `t<n>_lock_g`, `t<n>_pass_g`, `t<n>_lock_clamp_g`, `t<n>_seat_g`, `t<n>_confirm_g`, `t<n>_seat_weak`, `t<n>_close_peak_g`, `t<n>_park_g`, `t<n>_pos_hist`, `t<n>_expansion`. Replace the `indx_cal` line with `indx_cal = {}`, or with only its `heater_pc` and `fan_assumed` entries when it has them (they describe the heater model in `printer.cfg`), for example `indx_cal = {'heater_pc': 'indx_radial', 'fan_assumed': 'indx_radial'}`. When the setup is done, `INDX_SETUP_REDONE` stamps it as made with this release.

## When Something Goes Wrong

- **Full install:** in the INDX Suite interface, press the box button in the header (or Support bundle in the footer), then **Make a support bundle**, and send us the zip it downloads. It holds the support log, the INDX settings and the end of the Klipper and Moonraker logs, made on your printer, and `REPORT.md`, one page of what those logs say: the stops and errors and how often each came, parks and pickups per tool, the prints. In the Discord you can post the report alone. Nothing is sent anywhere by itself.
- **INDX Macros:** send us `klippy.log` (in Mainsail or Fluidd under the logs) and your `printer.cfg` and `indx/indx.cfg`.
- Tell us what you did and what you saw: a photo or a short video helps a lot.
- Known issues and their workarounds are in [beta-known-issues.md](beta-known-issues.md).
- What the beta adds is in [whats-new.md](whats-new.md).

## Uninstalling

Remove INDX's lines from `printer.cfg` first: the two `[include indx/...]` lines (and `[include indx/indx_menu.cfg]` if you added it), and the INDX module sections you added, for example `[indx_clog]`, `[indx_preflight]`, `[scanner_z_seek]`, `[indx_tool_align]`, `[xy_dual_stall]`, `[indx_dock_sensor]` and `[tmc_sg_log]`, and `[force_move]` if you added it only for INDX. Then, in the terminal:

```bash
bash ~/INDX-Suite/install.sh --uninstall
```

If `printer.cfg` still includes `indx/...`, the command prints those lines and stops before it removes anything: without INDX's links Klipper would not start. Remove the lines and run it again. `bash ~/INDX-Suite/install.sh --uninstall --dry-run` only lists what it would remove.

It removes exactly what the installer added: the links into the Klipper and Moonraker folders and the config folder, `[indx]` and `[update_manager indx]` from `moonraker.conf` (saved first as `moonraker.conf.before-uninstall-<date>`), INDX in Mainsail's sidebar, the INDX line in `KlipperScreen.conf` and the INDX webcam (Moonraker must be running for that one; if it is not, delete the webcam under Settings, Webcams in Mainsail or Fluidd). It prints what it removed and what it left, and running it again changes nothing.

It never touches `printer.cfg`, your `indx.cfg`, your saved variables and calibration, or your own files, and it does not delete the `~/INDX-Suite` folder: delete that yourself if you want it gone. Then restart as in step 5.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
