# Requirements and Preparation

What your printer, its electronics, its software, your tools and your skills need before you install INDX, including the pinout notes and the USB data pin swap.

## Contents

- [Printer Requirements](#printer-requirements)
- [Electrical Requirements](#electrical-requirements)
  - [USB Data Pins Are Swapped](#usb-data-pins-are-swapped)
- [Software Requirements](#software-requirements)
- [Tools Required](#tools-required)
- [Skills Assumed](#skills-assumed)
- [What to Have Ready Before Starting](#what-to-have-ready-before-starting)

If you've built a Voron or a similar CoreXY printer from scratch, you have the skills needed to install INDX. The process involves editing Klipper config files, SSH access to your host computer, and careful mechanical alignment. Nothing beyond what a first-time Voron builder will have already done.

## Printer Requirements

For the Development Kit, your printer must meet these minimum requirements:

- **Motion system:** CoreXY, H-bot, Markforged, Cartesian XY-head, or similar. Supported: any motion system where the toolhead moves in XY and Z is handled by the bed or gantry, that is CoreXY (not cross-gantry), H-bot, Markforged, and independent-axis Cartesian (XY-head, e.g. Ender 5). Not supported as a tool changer: bed-slinger Cartesian (XZ-head), where the bed moves in Y, or Positron-style machines. On a bed slinger or a similar machine INDX can potentially still be used as a single nozzle with quick swap by hand, without automatic tool changes; not on a Positron.
- **Firmware:** Kalico or Klipper with INDX Suite, see [Software Requirements](#software-requirements). INDX also runs on RepRapFirmware (RRF), with the board setup from Duet and the RRF macros of the public INDX repository instead of INDX Suite: [rrf.md](rrf.md).
- **Gantry clearance:** 50mm X, 44mm Y. Total toolhead height is ~152mm including strain relief. Additional clearance is required for umbilical and filament management.
- **Dock mounting area:** Each dock is ~70mm tall, 28.5mm wide (X), and 25mm deep (Y). Minimum tool center-to-center spacing is 34mm bare, or 41mm when using the Bondtech part cooling solutions.
- **Wiring:** 24V from the PSU to the Link Board (AWG18 horseshoe-connector cables included). Host computer to Link Board via USB-C or CAN. Link Board to Smart Head via INDX Link Cable (XT30 2+2, carries 24V, GND, CAN+/−, and shield).
- **Print volume impact:** Depends on printer geometry. Printers with sufficient Y overtravel may lose nothing. With a well-designed integration the worst case is 28.5mm of Y travel; avoid designs that exceed this.

## Electrical Requirements

INDX uses two boards: the **Bondtech INDX PCB** (inside the Smart Head) and the **INDX Link Board**.

**Bondtech INDX PCB**

The Bondtech INDX PCB is the central electronics board inside the Smart Head. It consists of two parts connected internally:

- **INDX VF PCB**: handles induction heating, contactless IR temperature sensing, and the heatsink fan
- **INDX MCU PCB**: handles all processing and communication: extruder motor control, accelerometer, load cell, CAN-FD communication, and the external connectors

All electronics are pre-installed inside the Smart Head; no internal wiring required. The Smart Head connects to the Link Board via a single INDX Link Cable (24V, GND, CAN H/DP+, CAN L/DN−, shield to GND) and exposes the following connectors:

- **Motor**: 4-pin, drives the DX extruder (TMC2240 driver). Pin 1 Coil A+, Pin 2 Coil A−, Pin 3 Coil B+, Pin 4 Coil B−
- **Endstop**: 3-pin, 3.3V logic level. Pin 1 3V3, Pin 2 SIGNAL, Pin 3 GND
- **Fan**: 3-pin, supports tachometer feedback. Pin 1 TACHO, Pin 2 FAN+ (PWM 24V), Pin 3 GND
- **LED**: 3-pin NeoPixel. Pin 1 5V (VBUS), Pin 2 NP OUT, Pin 3 GND
- **USB**: 5-pin, supports accessories such as a camera or Beacon probe scanner. Pin 1 VBUS (5V), Pin 2 DP+, Pin 3 DP−, Pin 4 GND, Pin 5 GND. **The DP+ and DP− labels are swapped relative to the actual signals: see [USB data pins](#usb-data-pins-are-swapped) before wiring anything to this connector**
- **Built-in accelerometer**: for resonance measurement and automatic input shaper calibration in Klipper
- **CAN termination jumper**: fitting the jumper enables the 120 Ω end-of-line termination resistor. Fit only on boards at the physical ends of the CAN bus.
- **CAN reset jumper**: Klipper: short the jumper to enter DFU mode for flashing. RRF: fit the jumper for CAN reset (also resets the CAN address). See the [Duet INDX Toolboard documentation](https://docs.duet3d.com/en/Duet3D_hardware/Duet_3_family/INDX_Toolboard). Under INDX Suite the toolboard is flashed from the INDX Suite interface with the full install (Settings, System, Toolhead firmware) or by hand: see [flashing.md](flashing.md).
- **Status LEDs**: 3V3, VIN, STATUS, ACTIVITY

Induction heating and contactless IR temperature sensing are handled internally by the INDX VF PCB; no additional wiring or configuration needed.

The values, the connector types, the status LEDs and the startup error codes are in [hardware-specs.md](hardware-specs.md#bondtech-indx-pcb).

![The Bondtech INDX PCB (INDX Toolboard) from above with its connectors labeled: the XT30 2+2 input, the motor, endstop, USB, part cooling fan and RGB LED connectors with their pins, the CAN termination and CAN reset jumpers, the CAN to USB switch and the eddy scanner FFC.](img/bondtech-indx-pcb-pinout.jpg)

### USB Data Pins Are Swapped

> **Warning: the DP+ and DP− labels on the USB connector are wrong.** The pin marked **DP+ is electrically DP−**, and the pin marked **DP− is electrically DP+**. This applies to the silkscreen, the pinout image above, and the pin tables in this document. Wire by function, not by label.

So a USB accessory connects like this:

| INDX pin | Marked | Actually is | Connect to |
| -------- | ------ | ----------- | ---------- |
| 1 | VBUS | VBUS (5V) | 5V |
| 2 | DP+ | **DP−** | DATA − |
| 3 | DP− | **DP+** | DATA + |
| 4 | GND | GND | Ground |
| 5 | GND | GND | none |

For a Cartographer V4, whose own wiring guide lists black = Ground, green = DATA +, white = DATA −, that means green goes to the pin marked DP− and white goes to the pin marked DP+. Two users independently found that wiring by the printed labels fails to enumerate and that swapping the pair works.

If a USB accessory isn't detected at all, this is the first thing to check.

**Klipper pin → port mapping** (not exposed in RRF)

| Function | Port(s) |
| -------- | ------- |
| Motor | STEP `PB12` · DIR `PB23` · ENN `PB4` · CS `PA10` · SPI1 SCLK `PA5` / MOSI `PA4` / MISO `PA7` |
| Endstop | `PA9` |
| Part cooling fan | FAN `PA1` · TACHO `PA0` |
| Heatsink fan | FAN0 `PA21` · TACHO `PA20` |
| Neopixel | `PA8` |
| Eddy scanner | ldc_int `PB10` · ldc_clk `PB11` · temp_ldc `PB9` |

INDX Suite's example config uses the board's own pin names (`indxmcu:motor_step`, `indxmcu:motor_dir`, `indxmcu:ldc_int` and so on) instead of these ports: [printer-indx.cfg](../examples/printer-indx.cfg).

**Link Board**

The Link Board is required and bridges your host computer to the Smart Head. For full details on protection features, the communication switch, and USB cable requirements, see [Link Board](hardware-specs.md#link-board) in the Hardware Specifications.

For wiring purposes:

- Requires **24V and GND** from your printer's power supply; connect using the included power cables (AWG18, 330 mm, pre-terminated with horseshoe connectors for screw terminal PSUs)
- Connects to the Smart Head via the INDX Link Cable
- Connects to your host computer via USB on Kalico and Klipper (cable not included, see [Link Board](hardware-specs.md#link-board) for requirements), or to a Duet board via CAN on RepRapFirmware, with no USB
- The communication switch on the Link Board must match the switch on the INDX MCU PCB; both must be set to the same mode

**Power**

- The system runs on **24V**
- The Link Board is powered by a direct 24V/GND connection from your PSU
- Power is then passed through the Link cable (24V, GND, CAN+/D+, CAN−/D-) from the Link Board to the Smart Head; no additional PSU connection needed at the Smart Head

**Mainboard compatibility**

- Works with a Raspberry Pi or a similar host computer running Kalico or Klipper, or with a Duet board running RepRapFirmware
- The Link Board connects to the host via CAN/USB; the host handles CAN/USB communication to the Bondtech INDX PCB

## Software Requirements

INDX Suite needs, as the [README's Requirements](../README.md#requirements) say:

- **Kalico or Klipper, up to date** (update it before installing INDX). The full install needs Kalico; INDX Macros runs on either, on mainline Klipper with the `indx_klipper` module for the INDX board ([Mainline Klipper by Hand](flashing.md#mainline-klipper-by-hand)). On mainline Klipper add `[force_move]` with `enable_force_move: True` to `printer.cfg`. The eddy scanner needs a Kalico from October 2026 or later.
- **The INDX head with its load cell.** Everything else is optional.
- **To build the INDX board's firmware on Kalico:** `make`, `arm-none-eabi-gcc` 10 or newer and its C++ library (`libstdc++-arm-none-eabi-dev`) on the host. Some older OS images install version 8, and some hosts have the compiler without the library: [The Compiler](flashing.md#the-compiler-arm-none-eabi-gcc-10-or-newer).

Which of the two to install, and the step by step install, is in [beta-install.md](beta-install.md). What each of them does and does not have is in [README: Full Install or INDX Macros](../README.md#full-install-recommended-or-indx-macros).

**Slicer:** any slicer with multi-filament or multi-color support. The G-code for PrusaSlicer and OrcaSlicer is in [The G-Code for PrusaSlicer and OrcaSlicer](using-indx.md#the-g-code-for-prusaslicer-and-orcaslicer); with the full install the Print tab of the INDX Suite interface has it too, with every slicer setting.

For a printer on RepRapFirmware: RepRapFirmware **3.7.0-alpha (2026-02-10) or later**, required on both the main board and the Bondtech INDX PCB. INDX Suite does not cover RRF ([rrf.md](rrf.md)).

## Tools Required

| Tool | Use |
| ---- | --- |
| Hex keys | Smart Head, X-carriage adapter, and dock mounting |
| Crimping tool | Optional; only needed if connecting accessories (fan, LED, endstop, or USB devices) to the Bondtech INDX PCB |

## Skills Assumed

- Editing Klipper config files (`.cfg` syntax, adding sections, restarting Klipper)
- SSH access to your host computer (step 1 of [beta-install.md](beta-install.md#1-open-a-terminal-on-the-printer) covers this if you need a refresher)
- Crimping JST and similar connectors

## What to Have Ready Before Starting

- A working printer, homed, printing, and confirmed stable before you begin
- Kalico or Klipper installed, up to date and running on your host computer
- SSH access to your host computer confirmed
- Spool holders and filament routing planned for the number of tools you intend to run

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
