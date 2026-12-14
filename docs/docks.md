# Docks: Spacing, Ooze Stoppers, the Careful Approach and the Jog

More on docks than the setup needs. Measuring a dock and the dock commands are in the [README](../README.md#docks).

**Spacing along X.** INDX enforces two distances along the dock row:

- **A dock added at a typed position** (`INDX_TOOL_ADD X= Y=`) must keep a distance to every dock in its row: at least 90 % of the smallest spacing between the docks that are there, or 36 mm while there is only one dock. A position closer than that is refused and nothing is added.
- **A nozzle camera inside the dock row** must be at least 36 mm from every dock in X.

**Ooze stoppers.** A dock can carry an ooze stopper, a silicone pad the parked nozzle sits on. Tell INDX which docks have one: the setup guide asks once after the dock count (optional: press the docks that have one, then Done), the Tool library on the Settings tab has an "ooze stopper" box per dock, or `INDX_DOCK_STOPPER TOOL=n ON=1` (`ON=0` for none, no parameters lists them).

- The flag (`t<n>_ooze_stopper`) belongs to the dock: it stays when another tool goes in, and a removed dock takes it to the archive.
- A stopper dock gets no [park cooling](park-cool.md#park-cooling), and its [park check](tool-change-checks.md#park-check) holds it to the usual limit, like every dock.
- The seat check is not changed: each tool's pass level is 68 % of its own calibrated seat, so a stopper that lowers a dock's seat readings a little stays inside it.
- After fitting a stopper, recalibrate the lock force of that dock's tool (`INDX_CAL_LOCK`, empty tools) so its seat levels follow the dock as it is now.

**A careful first approach.** `INDX_CAL_DOCK_CHECK TOOL=n` goes up, out to Y5, along X, then straight in at 20 % speed to 5 mm before the trigger line. You look whether the pins line up, step in 1 mm at a time, then pick up slowly, or back out.

**Fallback with a jog.** `INDX_JOG AXIS=Y` (buttons, direction in words, only 0.1 mm steps within 3 mm of a dock, no X moves inside the dock row), then `INDX_CAL_DOCK_Y_HERE` or `INDX_CAL_DOCK_X_HERE TOOL=n`.

**A dock that measures outside the axis.** Measure the dock again, with the tool inside the axis. Never widen `position_min` or `position_max` in `[stepper_x]` or `[stepper_y]` to make a measurement fit: those limits are the real travel of the axis, and a wider one lets the head drive past the end of the rail. A dock that really lies outside the travel is a dock that has to move. <!-- EL-UI-046 -->

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
