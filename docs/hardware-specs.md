# Hardware Specifications

The values and connectors of the Smart Head, the part cooling, the Bondtech INDX PCB, the Link Board and the Thin Passive Tools, including the status LEDs and the startup error codes.

*Specifications are preliminary and subject to change.*

## Contents

- [Smart Head](#smart-head)
- [Part Cooling](#part-cooling)
- [Bondtech INDX PCB](#bondtech-indx-pcb)
  - [Electronics](#electronics)
  - [Connectors](#connectors)
  - [Status LEDs](#status-leds)
  - [Startup Error Codes](#startup-error-codes)
  - [Front INDX LED States](#front-indx-led-states)
  - [FFC Cable Warning](#ffc-cable-warning)
- [Link Board](#link-board)
- [Thin Passive Tools](#thin-passive-tools)

## Smart Head

| Specification | Value |
| ------------- | ----- |
| Maximum operating voltage | 24V |
| Maximum nozzle temperature | 300°C |
| Maximum ambient operating temperature | 60°C |
| Flow rate | ~40mm³/s *(a median estimate, measured with a 0.4mm CHT nozzle at 220°C with 25°C ambient. Larger nozzles flow more; smaller nozzles and Standard (non-CHT) nozzles flow less. Other polymers may flow less.)* |
| Nozzle heat-up time | ~4-14 seconds *(depending on the starting and the target temperature)* |
| Tool change time | ~14 seconds *(highly dependent on temperature, priming, and travel distance)* |
| Power consumption | ~60W |
| Tool change mechanism | Maxwell coupling (3-point kinematic) |
| Heater type | Induction coil |
| Temperature sensor | Wireless & contactless IR thermopile |
| Nozzle sensor | Load cell (bi-directional) |
| Extrusion system | Direct Drive |
| Filament pre-tension | Self-adjusting (DX extruder, dual-drive with automatic tensioning) |
| Extruder chassis material | Aluminium |
| Cowling material | SLS-printed PA12 |
| Minimum tool center-to-center distance | 34mm bare; **41mm** with Bondtech part cooling solutions |
| Weight | 345g *(including one tool)* |
| Dimensions | See [reference geometry](designing.md#cad-files-and-templates) |

The distances on the head and the tool that INDX Suite uses (from the nozzle center) are in [machine-and-host.md](machine-and-host.md#machine-geometry-and-clearances).

## Part Cooling

INDX uses a modular part cooling system. Cooling solutions snap onto the outside of the Smart Head cowlings, making it easy to swap between setups without tools. The options are:

| Option | Description |
| ------ | ----------- |
| **Dual 40×10 fans** | Two radial blower fans mounted symmetrically for balanced airflow around the nozzle |
| **CPAP** | High-flow airflow from a remote CPAP blower unit, routed via a flexible tube to the Smart Head, keeping weight off the gantry |

![Line drawing of the INDX head seen at an angle from the front left, with the part cooling adapter for the dual 40x10 radial fans fitted on its side, drawn in red.](img/part-cooling-radial.svg)

*The head with the part cooling adapter for the dual 40×10 radial fans. The adapter is the red part.*

![Line drawing of the INDX head seen at an angle from the front left, with the CPAP part cooling adapter fitted on its side and rising above it, drawn in red.](img/part-cooling-cpap.svg)

*The head with the CPAP part cooling adapter. The adapter is the red part.*

The right choice depends on your materials and print speed requirements. The dual 40×10 connect to the part cooling fan output on the Bondtech INDX PCB. The CPAP blower is a remote unit mounted elsewhere on the printer and connects to your main board instead; only the airflow tube routes to the Smart Head.

Printable ducts for both options are available in [CAD Files and Templates](designing.md#cad-files-and-templates).

INDX Suite asks which part cooling you have, because it sets the heater model's part fan term: see [Part Cooling in the Setup](setup-streamline.md#part-cooling-in-the-setup). How the part fan cools a parked tool is in [park-cool.md](park-cool.md).

## Bondtech INDX PCB

The Bondtech INDX PCB is mounted inside the Smart Head and is the central electronics board for the system.

### Electronics

| Specification | Value |
| ------------- | ----- |
| Stepper driver | TMC2240 |
| Stepper run current | 0.6A |
| Extruder rotation distance | 5.7mm |
| Built-in accelerometer | LIS2DW |
| Built-in rotary encoder | AS5047D (magnetic) |
| Built-in load cell | *(specifications to be confirmed)* |

The TMC2240 run current and the rotation distance are the values in `examples/printer-indx.cfg` (`[tmc2240 extruder]` and `[extruder]`): [printer-indx.cfg](../examples/printer-indx.cfg).

### Connectors

| Connector | Pins | Notes |
| --------- | ---- | ----- |
| Motor | Coil A+, Coil A−, Coil B+, Coil B− | DX extruder stepper motor |
| Fan | TACHO, FAN+, GND | Supports tachometer feedback |
| LED | 5V (VBUS), NP OUT, GND | NeoPixel compatible |
| Endstop | 3V3, SIGNAL, GND | 3.3V logic level |
| USB | VBUS, DP+, DP−, GND, GND | Supports accessories such as camera or Beacon probe scanner. **The DP+/DP− silkscreen is swapped, see [USB data pins](requirements.md#usb-data-pins-are-swapped)** |
| CAN termination jumper | none | Enable/disable CAN bus termination |
| CAN Reset jumper | none | Puts the board into DFU mode for firmware flashing; remove after flashing. Fit and remove it only with the power off |
| Communication switch | CAN / USB | Selects between CAN-FD and USB communication modes; must match the switch position on the Link Board. Move it only with the power off |

The pinout picture below also names the connector types: the input is XT30 2+2 (GND and 24V, CAN H/D+, CAN L/D−), the motor connector is Molex CLIK-Mate 1.5mm, the endstop, part cooling fan and RGB LED connectors are JST PA, the USB connector is JST ZH 1.5mm, and the eddy scanner connects with an FFC. The CAN reset jumper is labeled DFU bootloader and the CAN termination jumper 120 Ω.

![The Bondtech INDX PCB (INDX Toolboard) from above with its connectors labeled: the XT30 2+2 input, the motor, endstop, USB, part cooling fan and RGB LED connectors with their pins, the CAN termination and CAN reset jumpers, the CAN to USB switch and the eddy scanner FFC.](img/bondtech-indx-pcb-pinout.jpg)

*The connector pinout reference of the INDX Toolboard, Rev 1.0 (Duet3D / Bondtech AB). The DP+ and DP− labels on the USB connector are swapped: see [USB Data Pins Are Swapped](requirements.md#usb-data-pins-are-swapped).*

### Status LEDs

| Label | Colour | Meaning |
| ----- | ------ | ------- |
| VIN | Blue | 24V power present |
| 3V3 | Green | 3.3V onboard regulator active |
| ACTIVITY | Green | CAN-FD bus activity (other than regular time-sync messages) |
| STATUS | Red | Flashes at ~1Hz in sync with the main board = CAN time sync OK; rapid continuous flashing = no CAN sync; startup error codes (see table below) |

On first boot or after a failed flash, the STATUS LED may flash a startup error code rather than the normal 1Hz pattern. The pattern is: slow blinks (group 1) pause, then fast blinks (group 2). If this happens, reflash the firmware.

### Startup Error Codes

| Error | Slow blinks | Fast blinks | Description |
| ----- | ----------- | ----------- | ----------- |
| ErrorTempMin | 1 | 1 | Measured temperature too low |
| ErrorTempMax | 1 | 2 | Measured temperature too high |
| ErrorTempAmbientMin | 1 | 3 | Ambient temperature too low |
| ErrorTempAmbientMax | 1 | 4 | Ambient temperature too high |
| ErrorTempDiff | 1 | 5 | Requested temperature differs significantly from measured temperature |
| ErrorHeatMax | 2 | 1 | Heater on at max power for too long |
| ErrorHeatInput | 2 | 2 | Heater enable request active for too long |
| ErrorInternalTemp | 5 | 3 | IR sensor self-test failed at boot |
| ErrorInternalUart | 5 | 4 | Internal UART fault |
| ErrorInternalEnable | 5 | 5 | Internal enable fault |

### Front INDX LED States

The Smart Head uses a NeoPixel-compatible LED array on the front face to communicate its current state during normal operation. The table is for Kalico and Klipper; RepRapFirmware runs its own firmware on the board and is not described here.

| State | Colour | Pattern |
| ----- | ------ | ------- |
| Heating (a target is set and the nozzle is more than 1°C below it) | Red | Breathing at 0.5 Hz |
| At target temperature | Red | Solid |
| Cooling down (heater off, nozzle at 50°C or above) | Red | Breathing at 0.25 Hz |
| Cooled down (the first minute under 50°C after heating) | Blue | Breathing at 0.25 Hz |
| Cold (heater off, under 50°C) | Green | Solid |

`INDX_LED_FORCE_COLOR` sets a colour of your own, and `CLEAR=1` gives the LEDs back to this table.

The firmware does not show the startup error codes on these LEDs: on an error the printer shuts down and the host reports the cause.

In the bootloader (the CAN_RESET jumper fitted, or a board with no firmware yet) the firmware that drives these LEDs is not running, so on Kalico and Klipper the front LEDs stay off. The board shows on the host as a Microchip USB device instead (`lsusb | grep 04d8:e483`).

### FFC Cable Warning

The Smart Head contains two PCBs (INDX VF PCB and INDX MCU PCB) connected by two 20-way FFC (Flexible Flat Cable) cables. Both are the same kind:

- 20-way, 0.5 mm pitch.
- Contacts on opposite sides at the two ends, often sold as Type D.
- Measure the length of your own cable before you order a new one.

If you ever need to disconnect and reconnect them during servicing:

- Insert the cable straight; inserting at an angle is easy to do and will short pins. Powering up with a shorted FFC will likely damage the board.
- The latch direction on the INDX MCU PCB FFCs is counter-intuitive: the latch is **unlocked when up**. After inserting the cable, push the latch **down toward the PCB** to lock it.

## Link Board

![The Bondtech INDX Link Board seen from above at an angle: a small rectangular circuit board with a USB-C connector, a slide switch and several connectors.](img/indx-link-board.jpg)

The Link Board is a required component of every INDX Development Kit setup. It sits between your host computer and the Smart Head, acting as the USB/CAN bridge and providing several protection features that make the connection stable and safe.

**Why the Link Board is required**

The Link Board caps USB communication speed to **12 Mbps (Full Speed)**. While this is lower than the theoretical USB 2.0 maximum, it is intentional: Full Speed USB is more stable in electrically noisy printer environments than High Speed (480 Mbps). In practice this means fewer dropouts and disconnects, and a more reliable connection to the Smart Head.

**Protection features**

| Feature | What it does |
| ------- | ------------ |
| **USB isolator** | Electrically isolates the Smart Head from your host computer. It is there to keep an electrical fault or noise on the printer side from travelling back through the USB cable to your Raspberry Pi or PC. |
| **Reverse polarity protection** | Prevents damage if the 24V power input is connected with reversed polarity. |
| **4A fuse** | Protects the power input. If something goes wrong on the 24V side, the fuse blows before damage can propagate further. |

**Communication switch**

The Link Board has a switch to select between **USB** and **CAN** communication modes. This must match the switch position on the INDX MCU PCB inside the Smart Head: both boards must be set to the same mode, or the connection will not work. Move the switches only with the power off. Reference images showing the correct switch positions on the Smart Head side are in [Switch Configuration](hardware-install.md#switch-configuration) in the hardware installation.

**USB cable (not included)**

A USB cable from the Link Board to your host computer is not included and must be sourced separately. Requirements:

- **Data cable, not a charge-only cable.** Charge-only cables omit the data lines entirely and will not work. Verify the cable is rated for data transfer before using it.
- **Correct impedance.** The cable must meet USB signal integrity requirements. Cheap or poorly made cables can cause dropouts even at Full Speed. Use a cable from a reputable brand.
- **Total USB run ≤ 2 meters.** The combined length of your USB cable (host to Link Board) and your INDX Link cable (Link Board to Smart Head) must not exceed 2 meters. Plan your cable routing and Link cable length selection with this in mind.

**Specifications**

| Specification | Value |
| ------------- | ----- |
| Host connection | USB-C (Kalico and Klipper), or CAN (RepRapFirmware on a Duet board, no USB) |
| Printer-side connection | Link cable to Bondtech INDX PCB |
| Input power | 24V + GND from PSU |
| Included power cables | AWG18, 330mm, horseshoe connectors for PSU screw terminals |
| USB speed | 12 Mbps (Full Speed) |
| Fuse rating | 4A |
| Max total USB run | 2 meters (USB cable + Link cable combined) |

## Thin Passive Tools

All Thin Passive Tools are made of steel, contain no electronics or wiring, and use induction heating via the Smart Head. Two variants are available:

**CHT (Core Heating Technology): standard choice for most materials**

Uses Bondtech's patented CHT internal geometry, which splits filament into three thinner strands for faster melting and higher flow rates. Recommended for PLA, PETG, ABS, ASA, TPU, TPE, PVA, BVOH, HIPS, PC, Nylon, PP, PBT, unfilled PC blends, and other non-abrasive filaments.

Flexible filaments (TPU, TPE) work with CHT, but the Standard tool below is the one we recommend for them: it performs better with flexibles, especially the softer ones.

| Specification | Value |
| ------------- | ----- |
| Available nozzle sizes | 0.4 / 0.5 / 0.6 / 0.8 / 1.0mm |
| Material | Steel |
| Compatible filament diameter | 1.75mm |
| Maximum nozzle temperature | 300°C |
| Electronics | None |
| Weight | 25g |

**Standard (non-CHT): for flexible materials**

Uses a straight-through melt zone with minimal back-pressure, specifically optimized for soft flexible filaments (TPU, TPE). Made of steel as well.

| Specification | Value |
| ------------- | ----- |
| Available nozzle sizes | 0.25 / 0.4mm |
| Material | Steel |
| Compatible filament diameter | 1.75mm |
| Maximum nozzle temperature | 300°C |
| Electronics | None |
| Weight | 25g |

INDX Suite refuses any tool or filament temperature above the extruder's `max_temp`, which the example config sets to 300 °C: see [printer-indx.cfg](../examples/printer-indx.cfg).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
