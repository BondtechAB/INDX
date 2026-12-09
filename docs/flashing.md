# Flashing the Bondtech INDX PCB

How the Bondtech INDX PCB in the Smart Head (the INDX toolboard) gets its firmware: from the INDX Suite interface with the full install, by hand over SSH on Kalico or mainline Klipper, or the Duet way on RepRapFirmware.

The board needs the right firmware before the Smart Head can talk to the printer. On Kalico and Klipper the first flash is by hand over SSH, before the INDX software is installed ([By Hand Over SSH](#by-hand-over-ssh)). The INDX Suite interface needs the full install and a board that already runs Klipper firmware, so it updates the firmware later, for example after a Kalico update. The way differs with your firmware and with what you installed of INDX:

| You run | How |
|---|---|
| Kalico with the full install | The first time [by hand](#kalico-by-hand). After that [From the INDX Suite Interface](#from-the-indx-suite-interface-full-install): one button builds and flashes it; by hand works too. |
| Kalico with INDX Macros | [By hand](#kalico-by-hand). |
| Mainline Klipper (INDX Macros only) | [By hand with indx_klipper](#mainline-klipper-by-hand). |
| RepRapFirmware | [The Duet documentation](#reprapfirmware). |

## The Firmware Must Match Klipper

The toolboard runs firmware built from Klipper's own source, like any Klipper MCU. A toolboard built from another Klipper or Kalico version can refuse to connect after an update. So after you update Kalico or Klipper, build and flash the toolboard again from the same checkout, as you do for the main board.

With the full install the INDX Suite interface compares the two: when the toolboard's firmware version differs from Klipper's, the bell shows "Toolhead firmware update" with the two versions, and Settings, System, Toolhead firmware brings them together.

## From the INDX Suite Interface (Full Install)

This updates a board that already runs Klipper firmware: the card looks for the toolboard by its Klipper USB name (`usb-Bondtech_INDX...`), which a board without Klipper firmware does not have, and the INDX Suite interface itself comes with the full install. The first flash is by hand ([By Hand Over SSH](#by-hand-over-ssh)).

In the INDX Suite interface, Settings, System, **Toolhead firmware**: **Update the toolhead firmware** builds the firmware for the INDX toolboard from this printer's own Klipper or Kalico checkout and flashes it over USB. It asks first. Klipper is stopped for about a minute, and the printer must be idle. Do not power off or unplug the toolboard until it says Done.

What it does, in order (`moonraker_extras/indx.py`, a Moonraker component, because flashing needs Klipper stopped):

1. Checks that everything it needs is there (below), and that Klipper is idle: not printing, no tool change, no calibration.
2. Builds the firmware with the board config `firmware/bondtech_indx_usb.config` from the INDX folder (Kalico's own `board_configs/bondtech_indx_usb.config` when that one is missing), in a temporary folder, so neither file is changed.
3. Checks again that Klipper is idle, stops the Klipper service and flashes with Klipper's own `make flash`, with the toolboard's serial device. Klipper's flasher asks the running board for its bootloader itself, so no jumper is needed.
4. Starts the Klipper service again and waits for the toolboard to report its new version.

The card shows only when the printer has all of this:

- a Klipper or Kalico checkout whose flasher knows SAME5x boards (update Klipper or Kalico if it says it does not)
- `make` and `arm-none-eabi-gcc` (`sudo apt install make gcc-arm-none-eabi`)
- exactly one INDX toolboard on USB (`/dev/serial/by-id/usb-Bondtech_INDX...`), the one `[mcu indxmcu]` uses; a toolboard on CAN is not flashed from here
- passwordless `sudo` (Klipper's flasher runs `sudo dfu-util` for this board)

`GET /server/indx/flash/check` on the printer's address says which of these is missing. The component is linked by `install.sh`, which also adds `[indx]` to `moonraker.conf`; [web-page.md](web-page.md#optional-parts) has its options.

The procedure follows [one published by wouldja](https://gist.github.com/wouldja/cdded5c8384a68f8835b0e6c56b84a9c).

## By Hand Over SSH

Flashing by hand is done over SSH from your computer into the Raspberry Pi (or other host computer) that runs Kalico or Klipper.

### What You Need

- **An SSH client.** On Windows, PowerShell has `ssh` built in ([beta-install.md](beta-install.md#1-open-a-terminal-on-the-printer) shows it). PuTTY works too: download it from [its official site at chiark.greenend.org.uk](https://www.chiark.greenend.org.uk/~sgtatham/putty/latest.html), Simon Tatham's own page. `putty.org` is not affiliated with the project.
- **Your printer's IP address:** find it in your router's device list, or on the host's display if it shows one. You can also use the hostname (for example `mainsailos.local` or `fluidd.local`) if your network supports it.

### Connect to Your Printer via SSH

With PuTTY:

1. Open PuTTY.
2. Enter your printer's IP address (or hostname) in the **Host Name** field.
3. Make sure **Port** is set to `22` and **Connection type** is `SSH`.
4. Click **Open**.
5. Log in with your printer host's credentials. The default user name on most Klipper distributions is `pi` (MainsailOS, FluiddPI), with the password you set during setup.

You now have a terminal prompt on your printer's host computer.

### Finding the Toolboard

With the toolboard running Klipper firmware and connected by USB:

```bash
ls /dev/serial/by-id/
```

Its name starts with `usb-Bondtech_INDX`. The same path goes into `[mcu indxmcu]` ([printer-cfg.md](printer-cfg.md#the-indx-board)). A board that has no Klipper firmware yet does not show there: flash it through its bootloader ([The Bootloader](#the-bootloader)).

### Kalico by Hand

Kalico has INDX support built in: the host module and the MCU firmware are part of the Kalico source tree, so there is nothing extra to install. The INDX folder carries the board config, `firmware/bondtech_indx_usb.config`. It preselects the SAME51 MCU, USB communication and the INDX heater feature, so you do not need `make menuconfig`. Kalico has the same file as `board_configs/bondtech_indx_usb.config`.

From your Kalico folder (usually `~/klipper`), with the toolboard's name from [Finding the Toolboard](#finding-the-toolboard) in the last command. The copy of the config keeps the file in the INDX folder as it is, and Klipper is stopped for the flash:

```bash
cd ~/klipper
cp ~/INDX-Suite/firmware/bondtech_indx_usb.config ~/indx_toolboard.config
make KCONFIG_CONFIG="$HOME/indx_toolboard.config" OUT="$HOME/indx_out/" olddefconfig
make KCONFIG_CONFIG="$HOME/indx_toolboard.config" OUT="$HOME/indx_out/" -j2
sudo systemctl stop klipper
make KCONFIG_CONFIG="$HOME/indx_toolboard.config" OUT="$HOME/indx_out/" flash FLASH_DEVICE="/dev/serial/by-id/usb-Bondtech_INDX..."
sudo systemctl start klipper
```

The same procedure, with the move from mainline Klipper to Kalico before it: [If Your Printer Runs Mainline Klipper](beta-install.md#if-your-printer-runs-mainline-klipper).

### The Bootloader

With the serial device as `FLASH_DEVICE`, as above, Klipper's flasher asks the running board for its bootloader itself. Flashing with the board's USB vendor and product instead needs the board in bootloader mode first. If the board already has firmware, put it into the bootloader with the **CAN RESET jumper** on the INDX MCU PCB: switch the power to the board off, fit the jumper, then switch the power on again. **Never fit or remove the jumper while the board has power.** In bootloader mode the board shows on the host as a Microchip USB device (vendor `04d8`, product `e483`), named **"INDX Toolboard Bootloader"** by Bondtech AB. Check that it is there with:

```bash
lsusb | grep 04d8:e483
```

Then build and flash with the vendor and product as the device, from your Kalico folder:

```bash
cd ~/klipper
KCONFIG_CONFIG=board_configs/bondtech_indx_usb.config make
KCONFIG_CONFIG=board_configs/bondtech_indx_usb.config make flash FLASH_DEVICE=04d8:e483
```

### Mainline Klipper by Hand

Mainline Klipper does not include INDX support: it has none of INDX's heater code, so the full install needs Kalico. INDX Macros runs on mainline Klipper with the INDX toolboard support from the [`indx_klipper`](https://github.com/BondtechAB/indx_klipper) module, which adds the same host-side support to a stock Klipper install. This is a beta feature not yet tested outside Bondtech ([INDX Macros on Mainline Klipper](beta-known-issues.md#indx-macros-on-mainline-klipper)). Add the module, then build and flash:

```bash
git clone https://github.com/BondtechAB/indx_klipper.git
cd indx_klipper
./install.sh /home/pi/klipper        # adjust the path to your Klipper install
make
make flash FLASH_DEVICE=04d8:e483
```

On mainline Klipper `printer.cfg` also needs `[force_move]` ([printer-cfg.md](printer-cfg.md#the-indx-include-lines)).

### After Flashing

Switch the power to the Smart Head off, remove the CAN RESET jumper if you fitted one, and switch the power on again. Then go on with the `printer.cfg` sections ([printer-cfg.md](printer-cfg.md)).

## RepRapFirmware

For RRF, flash and configure the Bondtech INDX PCB following the [Duet INDX Toolboard documentation](https://docs.duet3d.com/en/Duet3D_hardware/Duet_3_family/INDX_Toolboard). The rest for RRF: [rrf.md](rrf.md).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
