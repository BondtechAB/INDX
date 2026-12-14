# Pickup Position Check: Removed

The pickup position check is gone from the INDX Suite. It compared where the latch's clamp started at each pickup with that dock's recent pickups, to notice a head that had lost X or Y steps. <!-- EL-TC-167 -->

## Why It Went

In the beta it stopped or parked and picked up again far more often for a tool sitting a little differently in its dock, a dock that holds its tool in one of two positions, or the head landing a little differently after an X/Y home, than for a head that had really lost steps. Each of those cost a park and a second pickup, or a held print, on a healthy printer. The checks that remain see a head that is badly off in other ways: the seat check weighs every pickup, the park check and the latch homing after a park see a tool left on the head, and a dock sensor (when fitted) sees the tool in its dock.

## What No Longer Catches Lost X or Y Steps

Nothing checks the head's X and Y position at a pickup now. A head that is off by less than the dock's capture range still picks up its tool and goes on: the print is shifted by that much, and the next docks are approached off by the same amount. Only a loss large enough that the tool does not seat is caught, by the seat check, or by the park check and the latch homing after a park. If a print comes out shifted after a tool change, home X and Y (`G28 X Y`) before the next print and look for what made the head lose steps (a belt, a pulley, a crash).

## What Is Left

- **The clamp onset is still logged.** Every sensed pickup's support log line keeps where the clamp started (`onset_mm`, latch mm from the homed stop), as data only. Nothing decides on it.
- **The saved history goes.** The per-dock history (`t<n>_pos_hist` in `variables.cfg`) is dropped from memory at the first start after the update and leaves the file with the next save that runs anyway. Nothing to do by hand.
- **`[indx_pickup_pos]` still loads.** A `printer.cfg` that has the section, with or without its old options, starts as before; the section does nothing now and can be removed. `INDX_PICKUP_POS` is no longer a command.
- **`G28` with X homed first.** On a printer set to home X first, a pickup no longer marks Y as unknown, so `G28` asks whether the head is clear of the docks only after a start or with the motors off, as before.
- **INDX Macros** never had this check (it needs the full install's sensed lock); nothing changes there.

## TMC Driver Status for X and Y

Read at no cost: Klipper's own periodic `DRV_STATUS` read is in each driver's status (`drv_status`). It is not a check of its own: Klipper already shuts down on the real driver faults, a stall that has passed does not stay in `DRV_STATUS` (the stallGuard flag is live only), and the driver's microstep counter follows the step pulses, not the rotor, so a mechanical slip leaves no trace in the driver.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
