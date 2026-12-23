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
- `make`, `arm-none-eabi-gcc` 10 or newer and its C++ library (`sudo apt install make gcc-arm-none-eabi libstdc++-arm-none-eabi-dev`). The card checks that the compiler and the library are installed, not the compiler's version: with an older one the build fails ([The Compiler](#the-compiler-arm-none-eabi-gcc-10-or-newer))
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

### The Compiler: arm-none-eabi-gcc 10 or Newer

The INDX board's firmware code in Kalico (`src/indx/`) is C++, and Kalico builds it as C++20. That needs `arm-none-eabi-gcc` **10 or newer**, for a build by hand and for **Update the toolhead firmware** in the INDX Suite interface alike. Check it on the printer before you build:

```bash
arm-none-eabi-gcc --version
```

The first line gives the GCC version, for example `12.2.1`. 10 or higher builds the board; 8 or 9 does not. When the command is not found, install it with `sudo apt install gcc-arm-none-eabi libstdc++-arm-none-eabi-dev` and check again.

**The C++ library is a package of its own,** `libstdc++-arm-none-eabi-dev`. `gcc-arm-none-eabi` does not depend on it: apt adds it only by way of recommended packages, so a host that installs packages without the recommended ones has the compiler but not the library. It looks like this: the compiler is found and new enough, but the C++ files in `src/indx/` (`ir_sensor` and others) do not build. Install it with `sudo apt install libstdc++-arm-none-eabi-dev` and build again.

**What an older compiler does.** The build stops at the first file of `src/indx/`. GCC 8 and 9 do not know the option `-std=c++20` (they call it `-std=c++2a`) and report it as an unrecognized command line option. Past that, their C++ library has no `<numbers>` header, which the board's status LED code uses, so the build would end with a fatal error that the file `numbers` is not found. The board then keeps its old firmware, and after the next Kalico update Klipper can stop with an MCU protocol error ([After a Kalico Update](troubleshooting-hardware.md#mcu-protocol-error-after-a-kalico-update)).

**Which version your OS installs.** `sudo apt install gcc-arm-none-eabi libstdc++-arm-none-eabi-dev` installs the compiler of your OS release and the C++ library that goes with it. `cat /etc/os-release` names the release.

| OS release | `gcc-arm-none-eabi` |
|---|---|
| Debian 11 (bullseye), Raspberry Pi OS based on bullseye | 8: too old |
| Debian 12 (bookworm), Raspberry Pi OS based on bookworm | 12.2 |
| Debian 13 (trixie), Raspberry Pi OS based on trixie | 14.2 |
| Ubuntu 22.04 | 10.3 |
| Ubuntu 24.04 | 13.2 |

Some vendor images and older OS images are based on Debian 11 (bullseye). Bullseye has no newer package, not in its backports either. `libstdc++-arm-none-eabi-dev` is in every release in the table except bullseye, where the install line above stops without installing anything.

**Getting a newer compiler,** the least risky way first:

1. **Your OS release's own package**, where the table above shows 10 or newer: `sudo apt update`, then `sudo apt install gcc-arm-none-eabi libstdc++-arm-none-eabi-dev`, then `arm-none-eabi-gcc --version` again.
2. **Arm's GNU Toolchain in a folder of its own**, used for the build only. It leaves the OS's packages as they are, and deleting the folder removes it. Arm builds it for 64-bit Linux hosts: x86_64 and AArch64 (arm64). There is none for a 32-bit Arm OS (armhf). Check which one the printer's OS is:

   ```bash
   dpkg --print-architecture
   ```

   `arm64` takes the `aarch64` file below, `amd64` the `x86_64` file, and `armhf` neither (see the 32-bit note below). Arm lists its releases on [Arm GNU Toolchain Downloads](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads) and gives the download links in its [install guide](https://learn.arm.com/install-guides/gcc/arm-gnu/). With release 15.3.rel1 on an `arm64` OS, in your home folder:

   ```bash
   cd ~
   curl -LO https://gitlab.arm.com/api/v4/projects/10698/packages/generic/gnu-toolchain/15.3.rel1/arm-gnu-toolchain-15.3.rel1-aarch64-arm-none-eabi.tar.xz
   tar xJf arm-gnu-toolchain-15.3.rel1-aarch64-arm-none-eabi.tar.xz
   export PATH="$HOME/arm-gnu-toolchain-15.3.rel1-aarch64-arm-none-eabi/bin:$PATH"
   arm-none-eabi-gcc --version
   ```

   On an `amd64` OS, put `x86_64` in place of `aarch64` in the three names. A newer release works the same way with its own name. The `export` puts the new compiler **first** on the PATH, for this SSH session only: run the build of [Kalico by Hand](#kalico-by-hand) in the same session. (Arm's guide adds the folder at the end of the PATH instead, where an older `arm-none-eabi-gcc` from the OS is still found first.) The INDX Suite interface's **Update the toolhead firmware** builds from Moonraker and does not see the PATH of your session, so with this toolchain flash by hand.

After a build that failed with the old compiler, remove its output folder before you build again: `rm -rf ~/indx_out`.

**On a 32-bit OS (armhf)** the OS release's package is the only choice: a newer OS image (32-bit images based on Debian 12 bookworm or later have 12.2) or a 64-bit OS image. Either means setting the host up again; for a vendor image, ask its maker which newer image they support. Do not add the package sources of a newer Debian release to an older image to get the compiler: packages from two releases mixed can break other software on the host, Klipper's Python included.

### Leave Kalico's Build Flags as They Are

Kalico's `Makefile` builds the C++ files with `CXXFLAGS := -std=c++20 -fno-rtti -fno-exceptions`. Do not pass `CXXFLAGS=...` to `make` to get past a build error:

- A variable given on the `make` command line replaces the Makefile's own whole. `make CXXFLAGS=-std=c++17` also drops `-fno-rtti` and `-fno-exceptions`, which keep C++ runtime type information and exception handling out of the board's firmware.
- An older standard does not make an old compiler work. The INDX code uses `std::numbers` from C++20 (and `<optional>`), which the C++ library of GCC 8 and 9 does not have under any `-std=` option; with `-std=c++11` or `-std=c++17` the build fails on those instead.

The fix is a compiler of version 10 or newer ([The Compiler](#the-compiler-arm-none-eabi-gcc-10-or-newer)), with the build commands below as they are.

### Kalico by Hand

Kalico has INDX support built in: the host module and the MCU firmware are part of the Kalico source tree, so there is nothing extra to install. The INDX folder carries the board config, `firmware/bondtech_indx_usb.config`. It preselects the SAME51 MCU, USB communication and the INDX heater feature, so you do not need `make menuconfig`. Kalico has the same file as `board_configs/bondtech_indx_usb.config`.

From your Kalico folder (usually `~/klipper`), with the toolboard's name from [Finding the Toolboard](#finding-the-toolboard) in the last command. The copy of the config keeps the file in the INDX folder as it is, and Klipper is stopped for the flash. Check the compiler first ([The Compiler](#the-compiler-arm-none-eabi-gcc-10-or-newer)):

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
