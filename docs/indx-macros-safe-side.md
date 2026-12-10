# INDX Macros: Where a Check Needs the Full Install

What INDX Macros does in place of a safety check that needs INDX's own Python, so it takes the safe side. The choice between the full install and INDX Macros is in the [README](../README.md#full-install-recommended-or-indx-macros).

Where a safety check needs the full install, INDX Macros takes the safe side instead of skipping it: <!-- EL-DOC-212 -->

- **Frozen filament.** The lock is not sensed, so it cannot feel filament frozen in a cold nozzle, which holds the latch short of the release. A tool picked up with filament in it is taken as up to 2 mm short and is not probed (G28, taps, Z checks) until a heated push has carried the latch past. G28 heats and pushes it in the air over its purge lane slot, the print start's prime pushes before its first tap, and anything else stops and asks. A G28 with a loaded reference tool on the head heats and pushes it first. On the full install the same holds for race mode locks and a tool recorded locked by hand (`INDX_SEAT_TOOL_BY_HAND LOCKED=1`).
- **PAUSE park.** The setup asks once, right after the first home, where your PAUSE macro parks. Mainsail's and Fluidd's PAUSE is read (`_CLIENT_VARIABLE`) once the docks are measured: a park in the dock zone or less than 30 mm from it stops the print start, and the message names the `variable_custom_park_y` to set. Another PAUSE macro cannot be read from a macro: you confirm that it parks on the bed side, and it is asked again only when the macro changes. Until then the print start warns and goes on.
- **Race mode pickups.** The full install holds a race pickup's G-code until the head reaches the lock, without stopping the motion, so the tool is recorded and its heater started only with the tool there. INDX Macros waits for all the queued moves instead (`M400`) once the head is in the dock: the same point, but the head stands in the dock 0.25 to 0.35 s longer per race pickup (read from Klipper's code, not measured) while Klipper starts its move queue again. Without the wait the heater started with no tool on the head, and Kalico's heater model shut Klipper down. See [Race Mode](machine-and-host.md#race-mode). <!-- EL-TC-161 -->
- **Capped Z home.** `home_z_cmd: "LOAD_CELL_Z_HOME"` needs the scanner module: G28 refuses before anything moves instead of falling back to `G28 Z`.
- **M104 and M109** come from `indx_macros_only.cfg` with INDX's heat rules, so a slicer's `M104 T<n>` for a parked tool is ignored as with the full install. A `[gcode_macro M104]` or `M109` of your own replaces them: make it call `INDX_SET_TEMP TARGET=<S> WAIT=<0 or 1> SRC=<M104 or M109>`.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
