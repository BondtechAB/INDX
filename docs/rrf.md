# INDX on RepRapFirmware

What an INDX printer on RepRapFirmware (RRF) needs: the board setup from Duet and the RRF macros of the public INDX repository; INDX Suite, with its macros, its modules and the INDX Suite interface, is for Kalico and Klipper only, so of this documentation only the [hardware installation](hardware-install.md) applies to RRF.

## Contents

- [Hardware and Wiring](#hardware-and-wiring)
- [Flashing and Configuring the Board](#flashing-and-configuring-the-board)
- [The RRF Macros](#the-rrf-macros)
- [Settings](#settings)

## Hardware and Wiring

The hardware is the same as on Kalico and Klipper: [hardware-install.md](hardware-install.md). Two differences. The Duet board connects to the Link Board by CAN, not by USB: no USB cable is used, and where that guide says the host connects by USB, connect CAN as the [Duet INDX Toolboard documentation](https://docs.duet3d.com/en/Duet3D_hardware/Duet_3_family/INDX_Toolboard) shows. And set the communication mode switches on both boards, the INDX MCU PCB inside the Smart Head and the Link Board, to **CAN** for RRF ([Switch Configuration](hardware-install.md#switch-configuration)).

## Flashing and Configuring the Board

Flash and configure the Bondtech INDX PCB in RRF following the [Duet INDX Toolboard documentation](https://docs.duet3d.com/en/Duet3D_hardware/Duet_3_family/INDX_Toolboard).

## The RRF Macros

The RRF tool change and calibration macros are in [`macros/RRF/`](../macros/RRF) in the public INDX repository, the RRF counterpart of that repository's Klipper `.cfg` files. They cover:

- **Tool changes:** `tpreN.g`, `tpostN.g` and `tfreeN.g` for each tool, calling `INDX_TC_PRE.g`, `INDX_TC_POST.g` and `INDX_TC_FREE.g`, with `INDX_UNLOCK_DANCE.g` releasing a docked tool and `INDX_TC_REPORT.g` logging each check.
- **The latch:** `INDX_OPEN.g`, `INDX_CLOSE.g`, `INDX_CLOSE_CAL.g`, `INDX_LATCH_ENGAGE.g`, `INDX_LATCH_MOVE.g`.
- **Load cell calibration, taring and readings:** `INDX_LC_CALIBRATE.g`, `INDX_LC_CAL.g`, `INDX_LC_RETARE.g`, `INDX_TARE.g`, `INDX_LC_RAW.g`, `INDX_LC_SPEED_SWEEP.g`.
- **The check that a tool is on before the nozzle probes:** `INDX_TOOL_CHECK.g`.
- **State persistence:** `INDX_WRITE_STATE.g`.
- **Z homing, bed levelling and meshing against the load cell:** `homez.g`, `bed.g`, `mesh.g`.
- **Pause, stop and power-loss resume:** `pause.g`, `stop.g`, `resurrect-prologue.g`.
- **A test:** `INDX_TC_TEST.g` cycles every tool and checks each drop-off and pickup. It goes in `0:/macros`.

## Settings

Settings live in [`INDX_variables.g`](../macros/RRF/INDX_variables.g), the RRF equivalent of the Klipper `indx.cfg` and the file to edit. Call it from `config.g` with `M98 P"INDX_variables.g"` **after** the hardware configuration, including after the `M558`/`G31` that create the load-cell probe.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
