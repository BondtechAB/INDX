# Troubleshooting: Hardware, Connection and Setup Problems

Problems with the hardware, the connection to the INDX board and the first setup, each with what to check, in the order they usually turn up. Stop messages from a tool change are in [troubleshooting.md](troubleshooting.md), things that look like faults but are normal in this beta in [beta-known-issues.md](beta-known-issues.md), and the Help tab of the INDX Suite interface walks through 23 problems step by step.

## Contents

- [The INDX Board (indxmcu) Does Not Connect](#the-indx-board-indxmcu-does-not-connect)
- [MCU Protocol Error After a Kalico Update](#mcu-protocol-error-after-a-kalico-update)
- [The Link Board Is Not Found on a Raspberry Pi 3](#the-link-board-is-not-found-on-a-raspberry-pi-3)
- [The Heatsink Fan Runs All the Time at Start](#the-heatsink-fan-runs-all-the-time-at-start)
- [The Heatsink Fan Never Stops and Reports 0 rpm](#the-heatsink-fan-never-stops-and-reports-0-rpm)
- [The Accelerometer Does Not Respond](#the-accelerometer-does-not-respond)
- [The Extruder Feeds the Wrong Way](#the-extruder-feeds-the-wrong-way)
- ["Extrude Below Minimum Temp"](#extrude-below-minimum-temp)
- [The Head Hits the Docks When Homing](#the-head-hits-the-docks-when-homing)
- [A Tool Does Not Pick Up Reliably](#a-tool-does-not-pick-up-reliably)
- [INDX Has the Wrong Idea of Which Tool Is on the Head](#indx-has-the-wrong-idea-of-which-tool-is-on-the-head)
- [The Nozzle Does Not Reach Temperature, or Overheats](#the-nozzle-does-not-reach-temperature-or-overheats)
- [Filament Jammed in a Tool](#filament-jammed-in-a-tool)
- [The Extruder Does Not Open or Close Right After a Crash](#the-extruder-does-not-open-or-close-right-after-a-crash)
- [A PTFE Tube Knocks a Tool Out of Its Dock](#a-ptfe-tube-knocks-a-tool-out-of-its-dock)
- [The Slicer Does Not Change Tools Right](#the-slicer-does-not-change-tools-right)

## The INDX Board (indxmcu) Does Not Connect

Klipper reports a timeout or cannot find `indxmcu` at start. Check, in this order:

- **Firmware not flashed.** The most likely cause on a first start. If the INDX board has not been flashed, or the flash did not finish, the board does not appear. Flash it by hand as in [By Hand Over SSH](flashing.md#by-hand-over-ssh): the INDX Suite interface (Settings, System, Toolhead firmware) only updates a board that already runs Klipper firmware ([flashing.md](flashing.md)). Both boards need firmware built from the same Kalico or Klipper; after a Kalico update an older board firmware gives [MCU Protocol Error After a Kalico Update](#mcu-protocol-error-after-a-kalico-update).
- **Wrong `serial` path.** The path in `[mcu indxmcu]` must match exactly. On the printer (SSH), run `ls /dev/serial/by-id/` to find it (the INDX toolboard's name starts with `usb-Bondtech_INDX`), put it in the config and restart Klipper.
- **The communication mode switch.** The switch on the INDX board and the one on the Link Board must both be on USB for Kalico and Klipper. The pictures in [Switch Configuration](hardware-install.md#switch-configuration) show it.
- **The Link Board's fuse not fitted.** The fuse is packed separately in the box. Without it neither the Link Board nor the INDX board gets power ([Wiring](hardware-install.md#3-wiring)).
- **The INDX Link Cable not fully seated.** Check both ends of the cable, at the Link Board and at the INDX board. A good USB cable between the Link Board and the host matters too: one that meets the USB specification, shielded, not a thin charging cable, no longer than it needs to be.

**Recovery: the CAN_RESET jumper.** When the board has firmware that does not work and cannot be reached normally, the CAN_RESET jumper on the INDX board starts it in its bootloader. On Kalico and Klipper:

1. Power the printer down.
2. Fit the CAN_RESET jumper on the board.
3. Power up. The board starts in its bootloader and shows on the host as a Microchip USB device (`lsusb | grep 04d8:e483`).
4. Flash it as in [The Bootloader](flashing.md#the-bootloader).
5. Power down, take the CAN_RESET jumper off, and power up again.

On RepRapFirmware, the bootloader started with the jumper resets the CAN address to the default (121), then fetches and installs new firmware, even when firmware is already there.

## MCU Protocol Error After a Kalico Update

**What you see.** After a Kalico update Klipper does not start. It shows `MCU Protocol error` with a line `Unknown command: ...` (for example `Unknown command: indx_set_bracket_temp`), and lists `indxmcu` under the MCUs which should be updated.

**Why.** The updated Kalico on the host sends a command that the INDX board's firmware does not know: the board still runs firmware built from an older Kalico. Klipper checks this when it connects and stops before anything moves. The command it names depends on the update.

**What to do.**

1. Build and flash the INDX board from the updated Kalico: [Kalico by Hand](flashing.md#kalico-by-hand), or with the full install **Update the toolhead firmware** in the INDX Suite interface ([From the INDX Suite Interface](flashing.md#from-the-indx-suite-interface-full-install)). When the main board is listed too, flash it as after any Kalico update.
2. If the build stops with an error about `-std=c++20` or a missing `numbers` file, the compiler on the host is too old: [The Compiler: arm-none-eabi-gcc 10 or Newer](flashing.md#the-compiler-arm-none-eabi-gcc-10-or-newer). Do not change the build flags to get past it ([Leave Kalico's Build Flags as They Are](flashing.md#leave-kalicos-build-flags-as-they-are)).
3. If the compiler is 10 or newer and the C++ files in `src/indx/` still do not build, for example because another C++ header such as `cstdint` or `optional` is missing, the compiler's C++ library is not installed: `sudo apt install libstdc++-arm-none-eabi-dev`, then build again ([The Compiler](flashing.md#the-compiler-arm-none-eabi-gcc-10-or-newer)).
4. After the flash, restart the Klipper service and check that the error is gone.

## The Link Board Is Not Found on a Raspberry Pi 3

On a **Raspberry Pi 3**, the Link Board may not show as a USB device although the cable is connected and the board has power. A known kernel bug in USB device detection on the Pi 3 can cause it.

**What you see:** `ls /dev/serial/by-id/` returns nothing, or the Link Board disappears after a reboot, though the board has power.

**Fix:**

1. On the Raspberry Pi (SSH), open the boot configuration:

   ```bash
   sudo nano /boot/firmware/config.txt
   ```

2. Scroll to the very end of the file with the arrow keys and add this on its own line (the whole entry on one line, no line breaks):

   ```
   dtoverlay=dwc2
   ```

3. Save the file: press **Ctrl+O**, then **Enter** to confirm.
4. Leave nano: press **Ctrl+X**.
5. Check that the line is there before you reboot:

   ```bash
   grep "dtoverlay=dwc2" /boot/firmware/config.txt
   ```

   It should print `dtoverlay=dwc2`. If it prints nothing, open the file again and repeat from step 2.

6. Reboot the Raspberry Pi:

   ```bash
   sudo reboot
   ```

After the reboot, `ls /dev/serial/by-id/` should show the Link Board. Then go on with the Klipper configuration. Background: the upstream kernel issue [raspberrypi/linux#6100](https://github.com/raspberrypi/linux/issues/6100).

## The Heatsink Fan Runs All the Time at Start

The heatsink fan runs all the time when the INDX board has no firmware, and while its firmware is being updated. If the fan runs without stopping and Klipper cannot connect to `indxmcu`, flash the firmware ([The INDX Board (indxmcu) Does Not Connect](#the-indx-board-indxmcu-does-not-connect)).

If Klipper connects and the fan still never stops, see [The Heatsink Fan Never Stops and Reports 0 rpm](#the-heatsink-fan-never-stops-and-reports-0-rpm).

## The Heatsink Fan Never Stops and Reports 0 rpm

**What you see.** Klipper connects to `indxmcu`, but the heatsink fan runs from power-on, never stops and reports 0 rpm. About 5 seconds after the extruder motor is enabled, Klipper shuts down with `INDX Heatsink fan block detected`.

**Why.** One of the two flat cables between the boards in the Smart Head may not be fully seated. Klipper shuts down with this message when the fan should run and reads under 1000 rpm for about 5 seconds, so it also comes when the fan turns but its speed does not reach the board.

**What to do.**

1. Power the printer off.
2. Read the [FFC Cable Warning](hardware-specs.md#ffc-cable-warning), then check both flat cables. Reseat a cable that is not all the way in, straight, and lock its latch.
3. Power on. Once Klipper has started, the fan should stand still while the nozzle is under 40 °C with its heater and the extruder motor off, and report its speed when it runs.

## The Accelerometer Does Not Respond

If `ACCELEROMETER_QUERY` returns an error, check that the `[lis2dw]` section in your config has the right `i2c_mcu` and `i2c_bus`:

```ini
[lis2dw]
i2c_mcu: indxmcu
i2c_bus: sercom3
```

If the values are right and it still does not respond, check that `indxmcu` itself is connected: without the board, no sensor on it can be read.

## The Extruder Feeds the Wrong Way

The setup's first step finds this: the latch wave drives the latch cw, cw, ccw, and you answer whether it moved that way ([Latch Direction](setup-streamline.md#1-latch-direction-hw)). The same motor drives the latch and the filament, so a wrong direction shows there before any filament moves. Filament that moves back out of the nozzle when you extrude is the same fault.

Fix it with `!` on the `dir_pin` line of `[extruder]` in `printer.cfg`, then restart Klipper:

```ini
dir_pin: !indxmcu:motor_dir
```

The setup's "It is the other way" explains this edit and runs the wave again after the restart.

## "Extrude Below Minimum Temp"

Klipper does not move the extruder below a minimum temperature, to protect against cold extrusion. It shows when you extrude by hand with a cold nozzle. Heat the nozzle first (`M109 S<temperature>`), then extrude, only with a tool locked on the head: with the head empty an extrude by hand moves the latch, and INDX then no longer knows where it is ([When the Latch Is Not Where INDX Says It Is](by-hand.md#when-the-latch-is-not-where-indx-says-it-is)). Leave `min_extrude_temp` at Klipper's default (170).

At the end of a load or an unload (the tip forming, with the part fan on) it came from the nozzle cooling faster than INDX's once-a-second temperature waits on a strong fan; the tip forming now keeps the heater on just over the minimum extrude temperature and waits for the nozzle before each move. If it still shows there, send a support bundle. After you change the part fan or its duct, run `INDX_CAL_FAN` again: the heater model's fan term is measured for the fan you have. <!-- EL-TC-140 -->

Tool changes are not affected: the latch moves of a pickup and a park go past the cold check (`INDX_EXTRUDER_MOVE`, from the INDX board's module), and INDX's own filament moves wait for heat. INDX's direction check is the latch wave, which needs no heat.

## The Head Hits the Docks When Homing

INDX's `[homing_override]` (in `indx/homing.cfg`, brought in by `indx_includes.cfg`) homes Y before X, and X from the clearance line when the head is on the dock side, so the head does not travel along X past the docks. Klipper alone homes X before Y: with the head near the docks, a full speed X move can drive it into them.

- If INDX says at the start that the homing in use is not its own, a `[homing_override]` or `[safe_z_home]` in your `printer.cfg` replaces INDX's. Remove it: [INDX Says the Homing in Use Is Not Its Own](beta-known-issues.md#indx-says-the-homing-in-use-is-not-its-own).
- After any crash, home again before anything else moves: the motors may have lost steps, and the position the interface shows is then wrong.

## A Tool Does Not Pick Up Reliably

When a pickup fails, INDX stops with a message: what it means and what to do is in [A Pickup Fails the Seat Check](troubleshooting.md#a-pickup-fails-the-seat-check), and the Help tab of the INDX Suite interface has "A pickup or park fails, or the seat check warns". The causes outside the software, in order:

- **The dock position is off.** The most common cause: even a small X or Y error makes pickups fail or vary. Home first (`G28`), check the approach slowly with `INDX_CAL_DOCK_CHECK TOOL=<n>`, then measure the dock again (`INDX_CAL_DOCK TOOL=<n>`). See [Docks](../README.md#docks).
- **Lost steps after a crash.** After the head has hit a dock or a tool, the motors may have lost steps, and the position the interface shows no longer matches the head. Positions saved before the crash may be wrong. Home again and measure the docks of the tools involved again.
- **A dock that is not rigid.** A dock that has shifted, or flexes as the head comes in, no longer matches its measured position. Push on it: nothing should move. Tighten its fasteners, then measure it again. `INDX_DOCK_CHECK` shows per dock whether it pushes on its tool.
- **Dirt.** Filament strings, a blob on the nozzle or a crumb in the dock stop the tool from seating. A torn or plastic-caked silicone sock can catch in the dock or on the head.

## INDX Has the Wrong Idea of Which Tool Is on the Head

After a power cut in the middle of a tool change, a crash, or a tool taken off by hand, the saved state can disagree with the head: INDX believes a tool is locked on when the head is empty, or the head empty when a tool is on it. Signs: a tool change that refuses to run, a `G28 Z` that stops on the load cell seat check, or `INDX_STATUS` showing a tool you know is not there. A tool change that was cut off is noticed by itself: G28, `CHANGE_TOOL` and `PARK_TOOL` refuse with "A tool change was cut off" and name the commands. With the full install that includes a tool change that a Klipper error ended in its motion (for example a move Klipper refused), since the head may then stand in a dock with the tool still recorded on it. A `PARK_TOOL` run on its own is not covered: after a Klipper error in it, look at the head before the next command. <!-- [EL-TC-176] -->

Look at the head first, then:

| You see | Run | What it does |
|---|---|---|
| A tool on the head that INDX does not know about, or one you put there by hand | `INDX_SEAT_TOOL_BY_HAND TOOL=<n>` | Locks the latch on the tool and records it as tool `n`. Hold the tool in place while it locks. `LOCKED=1` records a tool that is already locked on, if the load cell agrees. This is also how T0 gets on before the first `G28` when the docks are not measured yet. |
| A tool on the head that you want off | `INDX_RELEASE_TOOL_BY_HAND` | Opens the latch and records the head empty. The tool is released as the latch opens: hold it. Away from a dock a magnet must be on the activation button. A hot nozzle is cooled to 70 °C first. |
| An empty head that INDX thinks holds a tool | `INDX_FORGET_TOOL` | Records the head empty without moving anything, and asks whether the latch is open or closed. It changes only what INDX believes: run it with a tool still locked on and the record and the head are further apart than before. |
| An empty head with the latch not where INDX says | `INDX_LATCH_BY_HAND STATE=locked` (or `open`) | Records the latch as you see it, without moving. |

The steps by hand, the magnet and the latch record: [by-hand.md](by-hand.md). All the commands: [By Hand and Recovery](commands.md#by-hand-and-recovery). In INDX main they were `MANUAL_TOOL_SEAT`, `MANUAL_TOOL_REMOVE` and `MANUAL_TOOLHEAD_RESET`.

Then change tools normally with `T<n>`, and the state is right again from there. If the latch itself will not move, do not force it: see [The Extruder Does Not Open or Close Right After a Crash](#the-extruder-does-not-open-or-close-right-after-a-crash), and the Help tab's "The tool will not come off the head".

## The Nozzle Does Not Reach Temperature, or Overheats

The induction coil is fast and strong: it can heat the nozzle far past its target within seconds. If the nozzle reads lower than it really is, or overheats, the most likely cause is a tool that is not fully seated or sits crooked on the head.

When the nozzle is not where it should be inside the coil, the IR sensor reads its temperature from a poor angle and reports less than the real temperature. The heater then keeps heating to make up for it, and the nozzle overheats beyond its target.

> **Warning.** Keep paper, wiring and anything else that burns away from the induction coil. Keep the firmware up to date: a wrong firmware version may not limit the heating correctly.

**The nozzle does not reach temperature:**

- Check that the tool is fully picked up and seated: it clicks into the Maxwell coupling and does not sit crooked. The load cell line of the tool on the head (INDX Suite interface) shows the seat.
- Check that the tool is not bent or damaged in a way that changes where it sits in the coil.
- Check that the firmware is up to date (INDX Suite interface, Settings, System, Toolhead firmware).
- Check that the filament recorded for the tool matches what is in it: the heater model uses it.
- After a new nozzle tool, a new sock or a change to the head, measure the heater model again (`INDX_CAL_HEATER`).

**The nozzle overheats:**

- Cancel the print or the heating command at once.
- Look at the tool for misalignment or damage.
- Do not use the tool again until you know the cause.

Klipper's heater check, and with the full install the heater soft stop, stop a heater that does not follow its target: [Heater Soft Stop](../README.md#heater-soft-stop).

## Filament Jammed in a Tool

A jam in a passive tool is cleared like any FDM nozzle jam:

1. Heat the nozzle to the printing temperature of the material that is stuck. `INDX_UNLOAD TOOL=<n>` picks the tool up, heats it over its purge lane slot, shapes the tip and pulls the filament out of the gears; then you pull it out by hand.
2. If the filament does not move, heat a little higher and try again (`INDX_UNLOAD TOOL=<n> TEMP=<C>`).
3. If the filament has broken inside the tool, take the tool off (`INDX_RELEASE_TOOL_BY_HAND`, or out of its dock) and clear the jam from the top of the filament path with a thin wire, or push the remnant out with fresh filament.
4. Look at the PTFE tube inside the tool: replace it if heat has damaged or deformed it.
5. Check the nozzle for a partial or full clog; clean or replace it.

A clog or partial blockage that survives these steps: [Cold Pull: Clearing a Blocked Nozzle](maintenance.md#cold-pull-clearing-a-blocked-nozzle).

## The Extruder Does Not Open or Close Right After a Crash

If the head has crashed into a dock, a tool or the printer frame, the extruder mechanism may be damaged. Signs:

- The extruder no longer grips the filament properly.
- The extruder arm does not open or close as it should when a tool is picked up or parked.
- Uneven extrusion, or grinding sounds while extruding.

**What to do:** look at the head for visible damage: bent parts, broken clips, anything out of place. Do not force the mechanism open or closed if it is stuck.

If you find or suspect damage, contact Bondtech support at [bondtech.se/contact](https://www.bondtech.se/contact/) before you use the system again. Running with a damaged extruder can spoil prints and cause more damage.

## A PTFE Tube Knocks a Tool Out of Its Dock

If a docked tool moves during a print, a loose PTFE tube is the most likely cause. With four or more tools, loose tubes swing as the head moves and can hit docked tools hard enough to push them out.

Clip the tubes together so they move as one, or fix them along the top of the frame inside the printer ([The Filament Path](using-indx.md#the-filament-path)). If a tool has been knocked out, cancel the print, put the tool back in its dock, and add the tube management before you go on.

## The Slicer Does Not Change Tools Right

If tools are not changed during a print, or the tool change G-code is wrong:

- **PrusaSlicer and SuperSlicer:** turn **Single Extruder Multi Material** off (Printer settings, General, Capabilities). That mode is for filament switchers, one nozzle fed with several filaments, and writes the wrong G-code for a tool changer: with it on, the slicer does not send the standard `T0`, `T1`... commands. OrcaSlicer has the same option (Printer settings, Multimaterial).
- **Every slicer:** paste the tool change G-code from the Print tab of the INDX Suite interface (full install) or from [The G-Code for PrusaSlicer and OrcaSlicer](using-indx.md#the-g-code-for-prusaslicer-and-orcaslicer). Without it the slicer may pause or stop at tool changes instead of running INDX's. See [Slicer Setup](using-indx.md#slicer-setup).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
