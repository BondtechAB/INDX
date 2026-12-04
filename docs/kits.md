# Kits and What's in the Box

What the INDX Development Kit contains, which tools and accessories you choose when you order, and what you must integrate yourself.

## Contents

- [Development Kit](#development-kit)
- [What's in the Box](#whats-in-the-box)
- [Tools](#tools)
- [Accessories](#accessories)

## Development Kit

The INDX Development Kit comes as a **base kit** (the core hardware you need to get started) plus **tools** and **accessories** you choose to match your printer and setup.

## What's in the Box

Every Development Kit includes:

| Component | Description |
| --------- | ----------- |
| **Bondtech INDX Smart Head** | The active unit: induction coil, contactless IR temperature sensor, DX extruder, and all electronics. One per printer. **Does not include a Thin Passive Tool**; tools are ordered separately. |
| **Bondtech INDX Link Board** | USB/CAN bridge between your host computer and the Smart Head. Includes 330 mm AWG18 power cables with horseshoe connectors for PSU screw terminals. A USB cable from the Link Board to your host is not included; see [Link Board](hardware-specs.md#link-board) for requirements. |
| **Crimp & connector kit** | Crimps and connectors for terminating accessories to the Bondtech INDX PCB: part cooling fan, LED, endstop, and USB devices. |

## Tools

Thin Passive Tools are the interchangeable tool heads that do the actual printing. Choose quantity, nozzle type, and nozzle size when ordering. You need at least one tool to print, and one per material or color you want to run simultaneously.

| Option | Nozzle sizes | Best for |
| ------ | ------------ | -------- |
| **CHT (Core Heating Technology)** | 0.4 / 0.5 / 0.6 / 0.8 / 1.0mm | Most materials: PLA, PETG, ABS, ASA, TPU, TPE, PVA, BVOH, HIPS, PC, Nylon, PP, PBT, unfilled PC blends, and other non-abrasive filaments |
| **Standard (non-CHT)** | 0.25 / 0.4mm | Flexible filaments (TPU, TPE): they work with CHT too, but Standard performs better with them, especially the softer ones |

See [Thin Passive Tools](hardware-specs.md#thin-passive-tools) in the hardware specifications for full details on each variant.

## Accessories

Select the accessories that match your printer when ordering:

| Accessory | Options | Notes |
| --------- | ------- | ----- |
| **Bondtech INDX Link Cable** | Choose length | XT30 2+2 cable (24V, GND, CAN+, CAN−) with a shield connected to GND on the Link Board, from the Link Board to the Smart Head. Red/black wires carry power, yellow/white carry CAN H/L. Choose the length that fits your wiring run. See note below. |
| **Tool Dock** | Pre-made SLS hardware or STL/STEP files | Bondtech's ready-made docks are designed for MakerBeam XL 15×15. Or download the files and print your own; the standard 1515 body suits both profiles. |
| **X-Carriage adapter** | MGN12H option for 6mm belts, or download files | Required to mount the Smart Head to your carriage. Available for common CoreXY standards; check the shop or download from GitHub. |

> **What is CAN bus?** CAN bus is a communication standard that lets multiple devices share a single cable. You don't need to understand the protocol in depth; the Link Board handles it for you. In practice it means the Smart Head connects to the Link Board via just one 4-wire cable (carrying both power and data) instead of the bundle of wires a conventional toolhead needs. CAN is currently only supported on RRF; USB is used for Klipper/Kalico.
>
> **Choosing cable length:** Measure the wiring run from your Link Board mounting location to the Smart Head along the actual path the cable will travel (over the gantry, not straight-line). Add some slack. When in doubt, order longer. A cable that is too short cannot be extended, and excess length can be coiled and managed.

> **Integration note:** The Development Kit does not include a pre-configured printer profile or plug-and-play setup. You are responsible for integrating INDX with your printer's firmware and mechanics. The community provides configs and guides for common platforms; see [Supported Printers](supported-printers.md) and [Community and Contributing](community.md).

The files for the dock and the X-carriage adapter are listed in [CAD Files and Templates](designing.md#cad-files-and-templates). The wiring and the Link Board are in [requirements.md](requirements.md#electrical-requirements).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
