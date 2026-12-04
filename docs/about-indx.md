# About INDX: What It Is and How It Works

What INDX (INduction Dynamic eXtruder) is, what the Smart Head and the Thin Passive Tools are, and the steps of a tool change in short.

## Contents

- [What Is INDX?](#what-is-indx)
- [How It Works](#how-it-works)
  - [Smart Head](#smart-head)
  - [Thin Passive Tools](#thin-passive-tools)
  - [Tool Change Sequence](#tool-change-sequence)

## What Is INDX?

INDX (INduction Dynamic eXtruder) is Bondtech's automatic tool changer for FDM 3D printers. It is an induction-based tool changer for open-platform XY-head 3D printers. It prints with several materials, colors or nozzle sizes in a single print, and a tool change takes around 14 seconds. How many tools you can run depends on the space for docks in your build space.

Each tool carries its own filament directly. There is no shared filament path and no purge block is required.

INDX heats the nozzle of the mounted tool wirelessly with an induction coil in the head, so the passive tools contain no wires, no heaters, no thermistors and no electronics. That keeps each tool simple.

INDX is sold by Bondtech as a **Development Kit** for open CoreXY printers. Prusa Research has built an official first-party integration for the **CORE One** and **CORE One L**, sold directly through Prusa.

| | INDX Development Kit | Prusa CORE One / CORE One L |
|---|---|---|
| **Sold by** | Bondtech ([bondtech.se](https://www.bondtech.se)) | Prusa Research ([prusa3d.com](https://www.prusa3d.com)) |
| **For** | Most CoreXY printers with open firmware | Prusa CORE One / CORE One L |
| **Setup** | Self-managed (community-supported) | Plug-and-play |
| **Smart Head** | See [bondtech.se](https://www.bondtech.se) | See [prusa3d.com](https://www.prusa3d.com/applications/prusa-3d-printers-with-bondtech-indx_243519/) |
| **Passive Tools** | See [bondtech.se](https://www.bondtech.se) | See [prusa3d.com](https://www.prusa3d.com/applications/prusa-3d-printers-with-bondtech-indx_243519/) |

This documentation focuses on the **INDX Development Kit** and community integrations. For the Prusa integration, refer to [Prusa's documentation](https://www.prusa3d.com/applications/prusa-3d-printers-with-bondtech-indx_243519/).

What the kit contains is in [kits.md](kits.md), the printers it fits in [supported-printers.md](supported-printers.md), and the INDX Suite software that runs it in the [README](../README.md).

## How It Works

INDX is built around two components: a single active **Smart Head** that stays on the gantry, and a set of interchangeable **Thin Passive Tools** parked in a dock.

### Smart Head

The single active unit that travels on the gantry. It contains all the active components:

- **Induction coil (IN)**: wirelessly heats the nozzle of whichever passive tool is currently mounted on the Smart Head.
- **IR thermopile sensor**: reads nozzle temperature without physical contact. Also reports ambient temperature and nozzle surround temperature for monitoring.
- **Dynamic eXtruder (DX)**: self-adjusting dual-drive extruder with automatic tension mechanism.
- **Load cell**: used for sensing tool/nozzle touch.
- All wiring, electronics and motion stay here; nothing transfers to the passive tools.

![Line drawing of the INDX head seen at an angle from the front left, with a tool seated in it. Five numbered markers point to the head, a front cover, the PCB cover, the strain relief on top and the tool, which is drawn in red.](img/head-parts.svg)

1. The head.
2. A front cover.
3. The PCB cover.
4. The strain relief.
5. The tool, in red.

*The Smart Head and its parts, with a tool seated in it.*

The full list of values is in [hardware-specs.md](hardware-specs.md#smart-head).

### Thin Passive Tools

Interchangeable tools parked in a dock within reach of the gantry. Each tool contains a filament path and a specially designed nozzle, and nothing else. No wires, no heaters, no thermistors, no electronics. Heat is delivered wirelessly by the Smart Head's induction coil when the tool is picked up; the tool cools passively when deposited back in the dock.

Two variants are available, both made of steel:

- **CHT (Core Heating Technology)**: splits filament into three strands internally for faster melting and higher flow rates. The standard choice for most materials except abrasive materials. Available in common sizes.
- **Standard (non-CHT)**: straight-through melt zone with lower back-pressure, optimized for soft flexible filaments (TPU, TPE).

Tools are held in the Smart Head by a **Maxwell coupling**, a 3-point kinematic coupling that self-aligns the tool to the same position every time it is picked up.

The sizes and values of each variant are in [hardware-specs.md](hardware-specs.md#thin-passive-tools).

### Tool Change Sequence

![Line drawing of the INDX head seen at an angle from the front left, with its tool drawn in red, a little way in front of a Tool Dock drawn in quiet grey.](img/dock-approach-iso.svg)

*The head with its tool a little way in front of a dock. The tool is the red part.*

1. Smart Head moves to the dock and deposits the current tool
2. Smart Head picks up the next tool
3. Induction coil heats the new nozzle to printing temperature (about 4 to 14 seconds, depending on the starting and the target temperature)
4. Printing resumes

**Total tool change time: about 14 seconds**, depending on temperature delta, priming and travel distance.

This is the short version. INDX Suite checks each pickup and each park (the latch, the seat check, the park check) and may take another route past the docks: see [tool-change-checks.md](tool-change-checks.md) and [machine-and-host.md](machine-and-host.md#tool-change-speed-modes).

Every material runs in its own dedicated nozzle, so materials do not mix in a nozzle. The only material used after a tool change is a small **prime** at the start of printing: when a nozzle heats up, the filament in the melt zone re-melts and pressure needs to be rebuilt before extrusion is consistent. Priming pushes a small amount of filament through to establish that pressure, so that the first line of print is correctly extruded. Each tool also cools passively when it is separated from the Smart Head. How INDX Suite primes the tools at the print start and where the purge goes: [print-start.md](print-start.md).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
