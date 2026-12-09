# Designing for INDX: Docks, Part Cooling and CAD Files

How to design a custom dock, part cooling solution, mount or printer integration for INDX: the geometry constraints, the reference files and the printable parts.

This section is for users who want to design custom mounts, docks, or printer integrations for INDX.

## Contents

- [Dock Design](#dock-design)
- [Part Cooling](#part-cooling)
- [CAD Files and Templates](#cad-files-and-templates)

## Dock Design

The dock holds passive tools in precise, repeatable positions so the Smart Head can pick them up reliably. There are strict geometry requirements; a dock that doesn't meet them will cause failed or inconsistent tool changes.

The reference dock design is available on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX). Use it as the starting point for any custom design.

![Line drawing of a Tool Dock on its own, seen from the side the head comes from. Two numbered markers point to the dock and to the magnet in its magnet holder, which is drawn in red.](img/tool-dock-parts.svg)

1. The Tool Dock.
2. Its magnet, in the magnet holder, in red.

*A Tool Dock seen from the side the head comes from.*

**Key design constraints**

Each dock is approximately **70mm tall, 28.5mm wide (X), and 25mm deep (Y)**. Minimum tool center-to-center spacing is **34mm** bare, or **41mm** when using the Bondtech part cooling solutions. The design must achieve a pickup repeatability of **within 0.2mm**.

INDX Suite checks the spacing when it measures docks: a dock closer than 34 mm in X to another dock is a warning ([README: Docks](../README.md#docks)), and a dock added from the interface must be at least 90 % of the usual dock spacing from its neighbors ([docks.md](docks.md)). How INDX Suite notices lost steps at a pickup is in [pickup-position.md](pickup-position.md). Ooze stoppers on a dock are in [docks.md](docks.md).

**Material recommendations**

Bondtech's sold docks use SLS-printed Nylon 12 GF. For self-printed docks, use a material that is dimensionally stable at elevated temperatures; the dock sits near the print area and will experience heat cycles. ASA or ABS are common choices. Avoid PLA.

**Community designs**

Community dock designs for specific printers and frames are collected in [`community/`](../community). The [2020 extrusion dock](../community/1_printer_agnostic/2020-dock) there is a good worked example of adapting the reference geometry: it keeps the same hardware and the same dimensions on every other axis, and only the body changed. If you design a dock for an unlisted setup, submit it via pull request.

## Part Cooling

INDX's modular part cooling system is designed to be extended by the community. The cooling solution snaps onto the outside of the Smart Head cowlings, and the interface geometry is published, so you have everything you need to design against it.

What a shroud actually attaches to is the fan shroud clip, [`INDX_Part_Cooling_Interface_left.stl`](../CAD/STL/INDX_Part_Cooling_Interface_left.stl) and [`INDX_Part_Cooling_Interface_right.stl`](../CAD/STL/INDX_Part_Cooling_Interface_right.stl). The cowlings those clip to are [`INDX_Front_cover_left.stl`](../CAD/STL/INDX_Front_cover_left.stl) and [`INDX_Front_cover_right.stl`](../CAD/STL/INDX_Front_cover_right.stl). All of it is in the reference STEP model as well, which is the better starting point for CAD work. See [CAD Files and Templates](#cad-files-and-templates).

Bondtech's own ducts are in the repository too and are worth reading as worked examples of the same interface: the dual 40×10 blower ducts and the CPAP ducts, including its top manifold.

Two constraints to design within. Minimum tool centre-to-centre spacing goes from 34 mm bare to **41 mm** with the Bondtech cooling solutions fitted, so anything wider than those eats into dock spacing. And the tools cool passively while docked, so a shroud that blocks airflow around a parked tool works against the system rather than with it. INDX Suite also cools a parked tool's nozzle with the part fan: [park-cool.md](park-cool.md).

If you design a custom part cooling solution, we'd love to see it. Community-contributed cooling designs are welcome in [`community/`](../community); submit yours via pull request.

The options and the part fan term in the setup are in [hardware-specs.md](hardware-specs.md#part-cooling).

## CAD Files and Templates

All official CAD files are hosted on **Bondtech's GitHub**: [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX)

**Reference geometry (STEP)**

The STEP file is the master reference model; it contains the geometry of every printable part listed below, so use it as the starting point for designing custom mounts, adapters, or cooling solutions.

| File | Format | Description |
| ---- | ------ | ----------- |
| [`INDX_simplified_1.19.step`](../CAD/INDX_simplified_1.19.step) | STEP | Simplified reference model of the full INDX assembly. Includes the open nozzle front, so you can modify it and print your own |
| [`INDX_Link_simplified_1.0.step`](../CAD/INDX_Link_simplified_1.0.step) | STEP | Simplified reference model of the Link Board, for designing a mount or enclosure for it |

**Printable parts (STL)**

These are print-ready STLs of the individual parts. They are all derived from the reference STEP above.

**Which Tool Dock body to print.** The dock body comes in two variants because the two 15×15 profiles do not take the same fastener: MakerBeam XL has an indexing track running down the slot that a standard 1515 T-nut will not clear.

Print the **standard extrusion** body unless you have a reason not to. It suits both standard 1515 and MakerBeam XL, so it is the easier all-round choice and it keeps the dock usable if you ever move it to a different frame. The **MakerBeam XL** body is the original, and it is the geometry Bondtech's ready-made docks use; it mounts on standard 1515 as well, given a fastener that suits. Print one or the other, not both. The spring lid and magnet holder are the same either way.

[Mount the Dock](hardware-install.md#2-mount-the-dock) in the hardware installation says what the dock mounts to.

| File | Part | Description |
| ---- | ---- | ----------- |
| [`INDX_MGN12H_X-carriage.stl`](../CAD/STL/INDX_MGN12H_X-carriage.stl) | X-carriage adapter | Mounts the Smart Head to MGN12H linear rails (6mm belts) |
| [`INDX_Front_cover_left.stl`](../CAD/STL/INDX_Front_cover_left.stl) | Smart Head cover | Front cover, left half |
| [`INDX_Front_cover_right.stl`](../CAD/STL/INDX_Front_cover_right.stl) | Smart Head cover | Front cover, right half |
| [`INDX_PCB_Cover.stl`](../CAD/STL/INDX_PCB_Cover.stl) | PCB cover | Protective cover for the Bondtech INDX PCB |
| [`INDX_Part_Cooling_Interface_left.stl`](../CAD/STL/INDX_Part_Cooling_Interface_left.stl) | Part cooling mount | Fan shroud clip, left. Attaches a fan shroud to the left Front Cover; see [Installing the Fan Shroud Clip](hardware-install.md#installing-the-fan-shroud-clip) in the hardware installation |
| [`INDX_Part_Cooling_Interface_right.stl`](../CAD/STL/INDX_Part_Cooling_Interface_right.stl) | Part cooling mount | Fan shroud clip, right. Attaches a fan shroud to the right Front Cover |
| [`INDX_4010_Duct_Left.stl`](../CAD/STL/INDX_4010_Duct_Left.stl) | Part cooling (4010) | Dual 40×10 blower duct, left half |
| [`INDX_4010_Duct_Right.stl`](../CAD/STL/INDX_4010_Duct_Right.stl) | Part cooling (4010) | Dual 40×10 blower duct, right half |
| [`INDX_CPAP_Duct_Left.stl`](../CAD/STL/INDX_CPAP_Duct_Left.stl) | Part cooling (CPAP) | CPAP duct, left half |
| [`INDX_CPAP_Duct_Right.stl`](../CAD/STL/INDX_CPAP_Duct_Right.stl) | Part cooling (CPAP) | CPAP duct, right half |
| [`INDX_CPAP_Duct_Top.stl`](../CAD/STL/INDX_CPAP_Duct_Top.stl) | Part cooling (CPAP) | CPAP duct, top manifold |
| [`INDX_Beacon_Cartographer_Mount.stl`](../CAD/STL/INDX_Beacon_Cartographer_Mount.stl) | Probe mount | Mount for a Beacon / Cartographer scanning probe |
| [`INDX Tool Dock 1515 Standard extrusion.stl`](../CAD/STL/INDX%20Tool%20Dock%201515%20Standard%20extrusion.stl) | Tool Dock body | Dock main body, one per dock. Suits standard 1515 **and** MakerBeam XL; print this one unless you have a reason not to |
| [`INDX Tool Dock 1515 MakerbeamXL.stl`](../CAD/STL/INDX%20Tool%20Dock%201515%20MakerbeamXL.stl) | Tool Dock body | Dock main body, one per dock. Matches Bondtech's ready-made docks. Mounts on standard 1515 too; see the fastener note in [Frame Requirement](hardware-install.md#frame-requirement) in the hardware installation |
| [`INDX Tool Dock 1515 Spring lid.stl`](../CAD/STL/INDX%20Tool%20Dock%201515%20Spring%20lid.stl) | Tool Dock part | Spring lid, common to both dock bodies |
| [`INDX Tool Dock 1515 Magnet holder.STL`](../CAD/STL/INDX%20Tool%20Dock%201515%20Magnet%20holder.STL) | Tool Dock part | Magnet holder slider, common to both dock bodies |
| [`INDX_Dock_calibration_tool.stl`](../CAD/STL/INDX_Dock_calibration_tool.stl) | Dock calibration tool | Printed jig for calibrating dock position during initial setup; see [Docks](../README.md#docks) for how INDX Suite measures a dock |


The repository is licensed under **GPL-3.0**.

More files (additional X-carriage adapters, tool body templates) will be added as the project develops. Community contributions are welcome via pull request.

**Prime Bucket Extension**

The prime bucket's two CAD files come with INDX Suite, in the extension's own folder. What to print and what else the station needs: [The Hardware](../extensions/prime_bucket/README.md#the-hardware) in the extension's README.

| File | Format | Description |
| ---- | ------ | ----------- |
| [`INDX_Prime_bucket_body.stl`](../extensions/prime_bucket/cad/INDX_Prime_bucket_body.stl) | STL | The printed base of the prime bucket (the bucket body), ready to print |
| [`Dev_Kit-Prusa_INDX_wiper_base.step`](../extensions/prime_bucket/cad/Dev_Kit-Prusa_INDX_wiper_base.step) | STEP | Reference geometry of the station: the base with the two silicone parts in place, for fitting it to a printer or changing it |

The wiper base and the bucket body (the STEP and STL files of the extension) are derived from Prusa Research's geometry of the CORE One INDX nozzle cleaner, with Prusa's permission. The two silicone parts are not printed: they are Prusa's and can only be obtained from Prusa. Credits: [Purge Station](credits.md#purge-station).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
