# Hardware Installation

How to fit the INDX hardware to a printer: the Smart Head on the X carriage, part cooling, the dock, the wiring and the passive tools in the dock.

These are general guidelines, with the hardware Bondtech sells as the example. INDX works on many different CoreXY printers, so the details (screw sizes, adapter geometry, carriage type, dock placement) vary by printer. Printer-specific integration guides are in the [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) repository, in [Supported Printers](supported-printers.md) and in the community resources listed in [Community and Contributing](community.md).

The order: [1. Install the Smart Head](#1-install-the-smart-head), [2. Mount the Dock](#2-mount-the-dock), [3. Wiring](#3-wiring), [4. Flash the Bondtech INDX PCB](#4-flash-the-bondtech-indx-pcb) ([flashing.md](flashing.md)), [5. Load Passive Tools Into the Dock](#5-load-passive-tools-into-the-dock). After that, on Kalico and Klipper: the board's sections of `printer.cfg` without the INDX include lines ([printer-cfg.md](printer-cfg.md)), the first-start checks that need no INDX command ([Before the INDX Software](first-startup.md#before-the-indx-software)), then the INDX software install, which adds the include lines ([beta-install.md](beta-install.md)), and `INDX_SETUP` ([Setup and Calibration](../README.md#setup-and-calibration)). On RepRapFirmware: [rrf.md](rrf.md).

## 1. Install the Smart Head

The Smart Head replaces the printer's toolhead entirely. It mounts to the X-axis carriage in two parts:

1. **X-carriage adapter:** bolts onto your carriage.
2. **Smart Head:** attaches to the X-carriage adapter with 4 bolts.

![Line drawing of the INDX head seen at an angle from the front left, with a tool seated in it. Five numbered markers point to the head, a front cover, the PCB cover, the strain relief on top and the tool, which is drawn in red.](img/head-parts.svg)

1. The head.
2. A front cover.
3. The PCB cover.
4. The strain relief.
5. The tool, in red.

*The Smart Head and its parts, with a tool seated in it.*

### X-Carriage Adapters

| Source | Material | Notes |
|---|---|---|
| Bondtech (shop) | SLS-printed Nylon 12 GF | Common MGN12 carriage options available to purchase |
| GitHub / community | User-printed | Printable MGN12H adapter (6mm belts) in the repo; use the reference STEP to adapt one for other carriages |

If Bondtech's sold options do not cover your carriage, the INDX repository has a printable MGN12H adapter for 6mm belts in [CAD Files and Templates](designing.md#cad-files-and-templates). For anything else, the reference STEP in the same section carries the mounting geometry to design against, and the [officially recognized integrations](supported-printers.md#officially-recognized-integrations) cover some specific printers. Community-made X-carriage designs that meet quality standards are welcome in that repository by pull request.

**Before you start:** remove your existing nozzle assembly, part cooling fan, and any toolhead PCB or wiring mounted on the carriage. The Smart Head replaces all of this.

### Mount the Adapter and the Smart Head

**Step 1: Mount the X-carriage adapter to the carriage.** Route and attach the belts behind the X-carriage, then attach the X-carriage adapter to your carriage block with the screws specified for your adapter. Tighten firmly but do not overtighten.

![Exploded view of the INDX MGN12H X-carriage adapter above an MGN12H rail carriage, with the screws that fasten it to the carriage block.](img/smart-head-mount-rail-1.png)

![The INDX MGN12H X-carriage adapter fastened on the rail carriage, with the belts attached behind it.](img/smart-head-mount-rail-2.png)

**Step 2: Place the Smart Head onto the adapter.** Slide the Smart Head onto the X-carriage adapter so the mounting faces are flush.

![The Smart Head slid onto the X-carriage adapter on the rail, with the mounting faces flush.](img/smart-head-mount-place.jpg)

**Step 3: Secure the Smart Head.** Fasten the Smart Head to the adapter with 4 screws as specified for your adapter. Tighten firmly but do not overtighten.

![Rear view of the Smart Head fastened to the X-carriage adapter with its four screws.](img/smart-head-mount-secure.jpg)

![Front view of the Smart Head fully installed on the X carriage.](img/smart-head-mount-final.png)

The Smart Head is now installed on the carriage.

### Part Cooling

Part cooling solutions snap onto the outside of the Smart Head cowlings. Attach your chosen cooling solution now, before you mount the dock.

The setup asks which part cooling the head has, because the heater model depends on it: see [Part Cooling in the Setup](setup-streamline.md#part-cooling-in-the-setup).

### Installing the Fan Shroud Clip

The clip is the interface between a fan shroud and the Front Cover. There is a left and a right one: [`INDX_Part_Cooling_Interface_left.stl`](../CAD/STL/INDX_Part_Cooling_Interface_left.stl) and [`INDX_Part_Cooling_Interface_right.stl`](../CAD/STL/INDX_Part_Cooling_Interface_right.stl). Print both before starting, and repeat these steps for each side.

1. Loosen the screw that holds the INDX Front Cover.

   ![The screw that holds the INDX Front Cover on the side of the Smart Head, marked to be loosened.](img/fan-shroud-cover-screw.png)

2. Use an M3×8 screw to secure the INDX Front Cover together with the fan shroud clip.

   ![The fan shroud clip fastened to the Front Cover with an M3x8 screw.](img/fan-shroud-clip.png)

3. With the clip installed, attach the fan shroud to the Front Cover. The shroud has an upper tab that locates into a slot at the top of the Front Cover (highlighted in blue). Align the tab with the slot, then rotate the bottom of the shroud inward until it seats in position.

   ![The fan shroud mounted on the Front Cover, its upper tab located in the slot at the top of the cover, highlighted in blue.](img/fan-shroud-mounted.png)

## 2. Mount the Dock

The dock can sit anywhere within the gantry's travel, but the Smart Head must be able to face the docked tools directly to pick them up. The right place depends on your printer's layout.

![Line drawing of a Tool Dock on its own, seen from the side the head comes from. Two numbered markers point to the dock and to the magnet in its magnet holder, which is drawn in red.](img/tool-dock-parts.svg)

1. The Tool Dock.
2. Its magnet, in the magnet holder, in red.

*A Tool Dock seen from the side the head comes from.*

### Frame Requirement

The dock must be mounted to a rigid bar or frame element; the dock hardware alone cannot stand free. Most CoreXY printers have an extrusion or crossbar that works for this. If your printer has no suitable mounting point, add one before you go on.

The dock hardware Bondtech sells is designed for **MakerBeam XL 15×15**.

**A note on fasteners.** MakerBeam XL has an indexing track running down the slot, so although both profiles are 15×15, the two do not take a fastener quite the same way. The MakerBeam XL body still mounts on standard 1515 extrusion, so a ready-made dock or an already-printed MakerBeam XL body is not wasted if that is your frame. Standard T-nuts are the fiddly part: expect to shave a little material off one to clear the track. A printed M3 nut carrier for 1515 is the easier route if you already have that body.

If you print your own, the repository has two dock bodies. The **standard 1515** one suits both profiles, which makes it the easier all-round choice. See [CAD Files and Templates](designing.md#cad-files-and-templates). For any other frame, design the mounting to suit it.

**Important:** the dock has strict positioning requirements that must be met for reliable tool changes. A dock in the wrong place causes failed pickups. Read [Dock Height](#dock-height) before you mount it.

### Dock Options

| Source | Type | Mounting |
|---|---|---|
| Bondtech (shop) | SLS-printed Nylon 12 GF | Designed for MakerBeam XL 15×15 |
| GitHub | Reference design + community designs | Print yourself, or adapt for your frame |

Community-contributed dock designs live in [`community/`](../community) in the INDX repository. There is a [2020 extrusion dock](../community/1_printer_agnostic/2020-dock) there already if your frame is 2020 rather than 15×15, along with a [magnet jig](../community/1_printer_agnostic/magnet-jig) that makes dock assembly much easier. If you design a dock for an unlisted printer or frame, consider submitting it. See [Dock Design](designing.md#dock-design) for the geometry constraints and design requirements before you start.

How far apart the docks must be in X, ooze stoppers and the first approach to a new dock: [docks.md](docks.md).

### Dock Height

The dock must be positioned so that a parked tool sits **2mm higher** than it does when held in the Smart Head. This offset is what lets the Smart Head pick up and deposit tools cleanly.

![Side view of a tool in the dock and the same tool in the Smart Head, with the 2 mm height offset between the docked and the picked-up position marked.](img/dock-height-reference.jpg)

### Setting the Height With the Alignment Jig

Use the printable alignment jig ([`INDX_Dock_calibration_tool.stl`](../CAD/STL/INDX_Dock_calibration_tool.stl)) placed over the nozzle tool in the toolhead to set the height. The printer does not need to be powered on for this: you set the physical dock height by hand.

Tip: the alignment jig also gives exact X alignment of the docks. Move the printhead to the X you want for the dock before the steps below.

1. Place the printed alignment jig over the tool magnets while the tool is in the Smart Head.

   ![The alignment jig fitted over the tool magnets of a tool held in the Smart Head.](img/align1.jpg)

2. Loosen the screws that hold the bar so it can be adjusted up and down. Then slide the Smart Head toward the tool dock and make sure the alignment jig enters the magnet holes smoothly, without the Smart Head nodding from mechanical strain.

   ![The Smart Head with the alignment jig moved up to the dock, the jig entering the magnet holes of the tool holder.](img/align2.jpg)

3. Secure the dock bar at that height.

The dock positions the printer uses are not set here: the setup measures each dock later, with the head slid onto its tool (see [5. Load Passive Tools Into the Dock](#5-load-passive-tools-into-the-dock)).

## 3. Wiring

Do the wiring with the printer switched off and its power supply disconnected from the mains.

The induction coil, the IR temperature sensor and the heatsink fan are all inside the Smart Head, with no external connections. The only cable to the Smart Head is one INDX Link Cable: four wires carrying 24V power and data.

The included **Link Board** is the bridge between your host computer and the Smart Head. The host connects to the Link Board by USB (cable not included; see [Link Board](hardware-specs.md#link-board) for the requirements), the Link Board connects to the Smart Head with the INDX Link Cable, and the Link Board gets 24V from the PSU through the included AWG18 cables. That is the entire wiring run on Kalico and Klipper.

The Link Board's 4A fuse is packed separately in the box. Fit it in the fuse holder on the Link Board before you connect the 24V. Without it neither the Link Board nor the Smart Head gets power.

On RepRapFirmware the Duet board connects to the Link Board by CAN instead, and no USB cable is used: see [rrf.md](rrf.md#hardware-and-wiring) and the [Duet INDX Toolboard documentation](https://docs.duet3d.com/en/Duet3D_hardware/Duet_3_family/INDX_Toolboard). The rest of the wiring is the same.

### Connections

The wiring on Kalico and Klipper, with the host on USB:

```
24V PSU ──────────────────────────────────────────────┐
                                                       │ 24V + GND
Raspberry Pi / host computer                           ▼
    │                                             Link Board
    └── USB ──────────────────────────────────────────►│
                                                       │
                                                       └── Link cable (24V, GND, CAN H/DP+, CAN L/DN−) ──► Bondtech INDX PCB (inside Smart Head)
                                                                                                           │
                                                                                                           ├── Motor (Coil A+, Coil A−, Coil B+, Coil B−)
                                                                                                           ├── Fan (TACHO, FAN+, GND)
                                                                                                           ├── LED (5V, NP OUT, GND)
                                                                                                           ├── Endstop (3V3, SIGNAL, GND)
                                                                                                           └── USB (VBUS, DP+, DP−, GND, GND)
```

### Switch Configuration

Before you connect the Link cable, so while the Smart Head has no power, set the communication mode switches on **both boards** to match: the switch on the INDX MCU PCB inside the Smart Head, and the switch on the Link Board. Both must be set to the same mode, or the connection does not work.

**Never move either switch while the boards have power.** If the printer is already wired, switch it off first.

Set both switches to **CAN** if you use RRF. Set both to **USB** if you use Klipper or Kalico.

![The INDX MCU PCB inside the Smart Head with its communication switch set to the CAN position, marked in orange.](img/indx-pcb-switch-can.jpg)

*Switch set to CAN mode.*

![The INDX MCU PCB inside the Smart Head with its communication switch set to the USB position, marked in orange.](img/indx-pcb-switch-usb.jpg)

*Switch set to USB mode.*

INDX Suite's toolhead firmware update in the INDX Suite interface works over USB only: with the board on CAN it says so and does not flash ([flashing.md](flashing.md)).

## 4. Flash the Bondtech INDX PCB

The Bondtech INDX PCB needs the right firmware before the Smart Head can talk to the printer. The board is flashed in place, wired as in step 3 and with the printer switched on. On Kalico and Klipper the first flash is by hand over SSH; the INDX Suite interface only updates a board that already runs Klipper firmware. How, for Kalico, Klipper and RRF: [flashing.md](flashing.md).

## 5. Load Passive Tools Into the Dock

### Check the Tool Dock Activator

Before you load tools, check that the Tool Dock Activator is installed correctly. It is a small bracket mounted upright on the 15×15 mm aluminium extrusion with an M3×10 screw and an M3 nut. It must stand vertical: it is the part that triggers the INDX latch mechanism during a pickup.

![The Tool Dock Activator bracket mounted upright on the 15x15 mm extrusion with its M3 screw and nut.](img/dock-activator-mounted.png)

Check that it is perpendicular to the extrusion:

![Side view of the Tool Dock Activator, showing it standing perpendicular to the extrusion.](img/dock-activator-vertical.png)

### Load the Tools

One passive tool fits in one dock position. Tools are held by 3×8 mm bar magnets embedded in both the tool and the dock. The magnets guide the tool into the right orientation as you bring it close; follow the magnetic pull to seat it.

![A passive tool seated in its dock position, held by the magnets.](img/dock-tool-loaded.png)

For now, just seat the tools. You do not type in the dock positions: the setup (`INDX_SETUP`) measures each dock when you slide the empty head onto its tool, starting with T0, and saves it ([Docks](../README.md#docks), [The Steps, in Order](../README.md#the-steps-in-order)). Typed positions are only for a printer whose docks are already known ([Tools and Docks](printer-cfg.md#tools-and-docks)).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
