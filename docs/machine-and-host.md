# Machine and Host: Geometry, Speeds, Firmware Notes and Long Prints

Distances on the head and the tool, speeds, forces and drift, the tool change speed modes, firmware notes, and running long prints on a small host.

## Machine Geometry and Clearances

From Bondtech CAD, distances from the nozzle center (front = toward the docks):

| Feature | Distance |
|---|---|
| Tool front plate / head front face | 15.1 mm in front |
| Locating pin tips | 20.1 mm in front |
| Tool body rear | 2.4 to 5.4 mm behind |
| Tool heatsink fins (rearmost) | 10.0 mm behind, about 36 mm above the tip |
| Scanner coil center | 34.47 mm behind, X offset 0 |
| Scanner PCB underside | 2.56 mm above the tip |
| Scanner mounting screw heads (lowest point behind the nozzle; not drawn in the CAD views) | **about 0.89 mm above the tip**, 51.3 mm behind |

Consequences:

- **Passing in front of the docks.** A head carrying a tool clears a docked tool with its nozzle at Y >= about -8 (front plate against fins) up to -3 (pins against fins). With margin, Y0 is the limit in front of the docks. Tool changes start from Y5 or further back.
- **Travel past the docks** goes out to the clearance line in Y, then along X, then straight in Y. Never diagonally.
- **Homing X** moves the head along the whole X axis, so G28 homes Y first and moves out to the clearance line before X homes. A machine that must home X first can, as a setting; then, until Y is known, G28 asks you to confirm the head is clear of the docks ([Homing Order](printer-cfg.md#homing)).
- **Dock Y is the Y minimum.** Beyond it the head hits the frame.
- **The scanner screw heads** stick out as far as the lowest feature in the CAD and catch anything more than about 0.9 mm above the current layer: curled overhangs, warped corners, blobs. The PCB itself clears 2.56 mm. During a tool pickup the screw heads are over Y16 to Y18 at the dock X positions: keep prime blobs out of that area (the purge lane skips it).

The clearance line from above, with the docks in a row and a head on the line:

![Top view of the dock side. A row of three docks in a quiet grey. In front of them, a dashed line runs across, and the head with its tool in red stands on it. A double-headed arrow at the left edge spans the gap between the dashed line and the place of a nozzle in a dock. Four numbered markers point to a dock, the dashed line, the arrow and the head.](img/clearance.svg)

1. A dock.
2. The clearance line: a straight line across in front of the docks, along X. The head goes out to it, travels along it between docks, and goes straight in to the next dock.
3. The clearance depth (`tool_clearance_depth`): from where the nozzle is when a tool sits in the dock to the clearance line.
4. The head with a tool, with the nozzle on the clearance line.

*The clearance line and its depth. Where the line is set, and how it follows the docks, is in [Measured Values Are Saved, Never Pasted](saved-variables.md#measured-values-are-saved-never-pasted).*

## Speeds, Forces and Drift

- **VFA.** The XY motors resonate at a frequency of their own, excited by microstep harmonics, so what matters is each motor's speed. On CoreXY the motors run at the head's X speed plus or minus its Y speed, so the bad head speeds depend on the direction. At 45 degrees one motor runs at about 1.41 times the head speed and the other stands still, so the bad head speeds there are about 1.41 times lower than along X or Y. They are motor specific: find yours with outer walls printed at a range of speeds. <!-- EL-DOC-008 -->
- **Extrusion force.** CHT nozzles see up to 4.5 kg of extrusion force in normal printing. That is not a clog.
- **Load cell drift.** The reading drifts with temperature, reversibly, plus slow creep. <!-- EL-DOC-215 --> So it tares before every tap, and the seat check compares with an empty-head reading taken seconds before. Absolute readings are not stable over minutes: compare readings taken seconds apart. G28's seat check (does the load cell agree with the recorded tool before Z homes?) has no fresh empty head to compare with: it counts from the load cell calibration's zero, or, with no tool recorded, from the empty head a park weighed in the last 10 minutes when that park saw its tool leave and no tool was picked up or recorded since. <!-- EL-HOM-044 --> See [G28 Sees a Tool on an Empty Head](troubleshooting.md#g28-sees-a-tool-on-an-empty-head).
- **Load cell hysteresis and stick.** After a load the reading stays a little off for a while with nothing touching. <!-- EL-DOC-215 --> It can also stick: see [Load Cell Stick](#load-cell-stick).

### Load Cell Stick

A stuck reading is a shift of several tens of grams that stays for many tool changes and goes away later, for example after a restart. A spread measured within one session does not show it. <!-- EL-TC-073 --> It shows against a fresh empty head too (a seated tool weighs tens of grams more or less from session to session).

- The fixed levels of the seat check, the park check, the latch moves and the taps leave hundreds of grams of room for it. The loose level and G28's empty-head band carry a fixed 80 g for it (`lc_stick_seat_g` in `_INDX_CONSTANTS`), which `lc_stick_g` does not change.
- The check against a learned history (the wear trends) allows `lc_stick_g` (`indx.cfg`, 140 g; Settings, Machine, Load cell) on top of their measured spread. 140 g is the median of the 99th percentile shift measured at parks on 7 printers, beta 10 to 13 (70 to 341 g each). <!-- EL-TC-134 -->
- The support log measures it from readings the checks take anyway (no extra wait). A pickup record has the empty-head reading it weighed against (`empty_g`, against the load cell calibration; `relax_g` when it took its own, the shift from the last good park's). A park record has the empty head after the park (`empty_g`) and its shift from the one the same tool's pickup weighed against (`stick_g`, `stick_s` seconds apart, from the pickup's seat check). How long the tool had been on the head is `head_s`, from its lock; it is absent after a restart and for a tool recorded on the head by hand as already locked.

### Tool Change Speed Modes

The speed mode sets the head's travel speed during a tool change, as a share of `max_velocity` and `max_accel` in `printer.cfg`. Pick it in the INDX Suite interface (Tools tab, Tool change speed) or from the console; it is saved in `tc_mode` and kept after a restart. While a print runs or is paused, race mode cannot be turned on and stealth cannot be switched to or from; normal and sport can be picked. <!-- [EL-SET-061] --> Moves into and out of the dock and the latch moves keep their own fixed speeds in every mode.

| Mode | Command | Travel speed and acceleration | Checks |
|---|---|---|---|
| Stealth | `MODE_STEALTH` | 20 %, X/Y drivers in StealthChop (quiet) | all |
| Normal (recommended, *lagom*: Swedish for just right) | `MODE_NORMAL` | 70 % | all |
| Sport | `MODE_SPORT` | 100 % | all |
| Race | `MODE_RACE` | 100 % | the slow safety checks off, see below |

- Sport and race drop back to normal by themselves when a pickup fails; race also when any stop fires during one of its tool changes, or a change never reached its end. They say so on the console and the display and stay normal (also after a restart) until you choose the mode again.
- Race also drops to normal at the first Klipper start after a heater model shutdown (`Modelled nozzle temperature ... exceeds measured temperature ...`) that came while race mode was on (full install). The support log records each shutdown with the speed mode at that moment, and the start reads the newest one from the scan of the log's end it makes anyway. The console names the tool that was on the head; a tool that is not fully seated can be one cause, and race mode does not check the seat, so look at that tool and its dock first. That tool stays recorded on the head but as not confirmed, never forgotten: look at the head before anything moves. `G28` or the next tool change checks it first, and if the load cell cannot tell, asks you to confirm it (`INDX_CONFIRM_TOOL TOOL=<n>`) or to record the head empty (`INDX_FORGET_TOOL`). When you turn race mode on again before that tool has seated in a pickup with the seat check, `MODE_RACE` says so (`race_dropped`); it is a sentence, not a hold. A shutdown the log could not record (power lost at that moment) drops nothing. <!-- [EL-TC-152] [EL-TC-158] [EL-TC-160] -->
- After raising `max_velocity`, `max_accel` or the speed mode, run `INDX_CAL_LOCK` (all tools empty). The sign: locks that suddenly reach the travel limit or read frozen with empty tools.

#### Race Mode

> **Warning.** Race mode turns off the checks that make a tool change slow. A tool that did not seat, a tool left on the head or a tool left in its dock is not noticed, and the head or a tool can crash into a dock or into the print. Use it only on a tuned machine whose tool changes have run many times without a fault, with docks, latch and load cell calibrated. `MODE_RACE` asks every time you turn it on (the INDX Suite interface does too); `MODE_RACE CONFIRM=1` turns it on after the warning. `INDX_STATUS` warns while it is on. `MODE_SPORT` or `MODE_NORMAL` turns it off.

Off in race mode:

- the seat check after a pickup, and the pause or stop when a tool did not seat (a race pickup is recorded as not proven, so the next G28 Z checks the tool first)
- the park check (did the tool leave the head?) and its load cell readings
- latch homing at every park: the latch moves to its open position without homing
- the sensed lock: the lock runs a fixed distance at the standard lock speed instead of feeling for the clamp, so it does not stop at frozen filament either
- the load cell re-zero after a pickup (the next G28 or normal pickup does it; every probe tares itself)

**Tools that did not seat every time** <!-- [EL-TC-151] -->. With the full install, every pickup with the seat check (normal, sport and stealth mode) adds one letter to that tool's record of its last 8 (`race_history`): seated, seated after a lock that stopped short, or not seated. Race pickups have no seat check and add nothing, and the record is saved with the next save that runs anyway, so a tool change gets no slower. When `MODE_RACE` turns race mode on, after a restart in race mode and at every print start in race mode, INDX names each tool with a pickup that did not seat or locked short in its last 8, and the tool that may be half seated (`seat_suspect`), and says what to do: run tool changes in normal mode until those tools seat every time, and look at each tool and its dock (the coupling, the dock position, filament frozen in the nozzle). It is a warning and stops nothing: in the support logs of 21 printers, tools that went on printing well had up to 3 of 8 pickups not seated, and some tools lock short at most pickups, so no count tells a tool that needs looking at from a healthy one with the margin a stop needs. It also names each tool with fewer than 3 pickups with the seat check, none included, and asks you to run each of them through at least 3 tool changes in normal mode first: race mode has no record of how those tools seat. At a print start only the print's tools are counted, so an unused dock is not named every time. Why 3: the tools that needed looking at missed 4 or 5 of their last 8 in those logs, and at that rate 3 checked pickups show at least one miss about 9 times in 10, 1 only half the time. With nothing to name it says how many pickups of each tool it looked at. <!-- [EL-TC-159] -->

**The tool is recorded and heated once the head is at it** <!-- [EL-TC-157] -->. Klipper reads the G-code of a tool change up to about 2 s ahead of the motion. In normal mode the seat check waits for the motion; a race pickup has nothing that waits, so it used to record the new tool on the head and start its heater while the head was still on its way to the dock. With the heater on and no tool on the head, Kalico's heater model shut Klipper down, and the restart found a tool recorded that was never picked up. With the full install, a race pickup now holds its G-code at the start of its lock until the head is there, while the lock moves run: the tool is recorded and heated only then, and the way out of the dock is queued behind the lock, so the motion does not stop for it. INDX Macros has no way to wait for one point in the queued moves, so its race pickup waits for all of them (`M400`) once the head is in the dock, before the lock: the tool is recorded and heated at the same point, but the head stands in the dock while Klipper starts its move queue again. By Klipper's own code (not measured) that adds 0.25 to 0.35 s to each race pickup on INDX Macros; the alternative is the shutdown. <!-- [EL-TC-161] -->

Kept: the travel routes (out to the clearance line straight in Y, then X, then straight in Y) and the dock and clearance checks; the heater off before the dock, the unlock dance, the retraction guard after a lock; latch homing in the dock whenever the latch position is unknown (after a restart, a G28, a tool taken off by hand); the slow first contact with a newly measured dock (that change runs with every check).

Every tool change follows the mode, including print tool changes, `INDX_CYCLE_TOOLS` and maintenance steps that only change tools (unload, cold pull, clog watch test, heater calibration, soak curve). The slow, careful ones always run with every check, also in race mode: G28 and its fetch of the reference tool, slow tool changes (`SLOW=1`, a newly measured dock), `INDX_TEST_ALL_TOOLS` (it proves the docks) and every calibration that measures (`INDX_CAL_*`, `CAL_Z`, `INDX_DOCK_CHECK`, `INDX_CAL_LOADCELL_REFINE`, the XY and dock steps). The console says so at each such tool change.

## Firmware Notes

- **INDX MCU temperature reads about 100 °C** in Mainsail and Fluidd: a known conversion error for the toolboard's SAMD51 chip in Kalico, not overheating and not a fault. No action is needed; the nozzle temperatures are not affected.
- **Errors print once (full install).** Klipper prints an error once per macro level it passes through, so a stop deep inside INDX's nested macros can print the same line up to 9 times. With `[indx_clog]` loaded it prints once.
- **`[angle indx]`** (an AS5047D extruder encoder on the INDX PCB) is an optional addon, not part of a standard setup, and the INDX Suite does not use it. Its bus is `sercom5`, not the load cell's `sercom1`: [Part Fan, LEDs, Endstop, Accelerometer and Encoder](printer-cfg.md#part-fan-leds-endstop-accelerometer-and-encoder).
- **Temperature graph scale.** Mainsail scales the temperature graph to the highest `max_temp` of any sensor. Keep custom sensors (thermal model, pressure advance) at the extruder's `max_temp`: lower risks a shutdown if one ever reads above its limit.
- **`CANCEL_PRINT` wrappers** must call the renamed base command by its exact name (`rename_existing:`). A mismatch makes Cancel do nothing.
- **Z offset and tool changes.** A tool change carries only your babystep (the live Z offset minus what INDX applied) into the global Z offset. On the full install a first-layer trim saved while the print is paused is kept through RESUME; on INDX Macros set it again after RESUME. <!-- [EL-TC-123] --> A live offset that moved more than 0.5 mm, or was reset to exactly 0, is reported and not saved. After a Klipper restart the live offset starts at 0 with the tool still on the head, until a tool change or a print start applies the tool's offset: until then only what you added since the restart counts as a babystep, in `INDX_FIRST_LAYER`, `SYNC_GLOBAL_Z` and the next tool change alike. <!-- [EL-TC-175] --> Use `INDX_FIRST_LAYER` for the first layer rather than setting the gcode Z offset by hand.
- **A slicer's Z offset for one print.** A babystep is saved, so a `SET_GCODE_OFFSET Z_ADJUST=` in the slicer's start G-code is saved at the next tool change and the next print adds it again. Give a per-material or per-plate offset on the print start line instead: `INDX_PRINT_START ... Z_ADJUST=-0.05`. It applies to every tool for that print only, is never saved, and never applies in another print, whatever ended this one. In a filament's start G-code, `INDX_PRINT_Z_ADJUST Z_ADJUST=<mm>` sets it per material at each tool change. See [Print Start](print-start.md#a-z-offset-for-one-print). <!-- [EL-TC-171] -->
- **Python modules.** A plain `RESTART` does not reload them. After changing a module, restart the Klipper service.

## Long Prints and Small Hosts (Raspberry Pi 3B)

INDX runs inside Klipper on the printer's host and is made to run prints of any length on a Raspberry Pi 3B (1 GB of memory). Memory decides whether a long print survives there: once the host runs out and swaps, Klipper itself can stall long enough for the MCUs to shut down with `Timer too close`.

### Recommendations for a 1 GB Host

- **Keep at least 200 MB available** during a print (`INDX_MEM`, or `free -m`). KlipperScreen with its X server takes about 270 MB on a 1 GB Pi: on a Pi 3B run it on another device (a phone or a tablet) or not at all during long prints, and keep to one webcam stream at a modest resolution.
- **Slow storage.** INDX writes the marker of a tool change in progress to the variables file at the start of every change and waits up to 10 s for it. When the storage or the host is too slow for that (seen once on an NVMe drive, so not only worn SD cards), or the write fails, the console shows `!! INDX: the variables file is slow to write` (or `writing the variables file failed`) and the print goes on: the value is in memory and the write stays queued. Treat the line as a warning about the host: check the drive (worn, full or failing), and what else writes on the host during a print (backups, timelapse rendering, updates). <!-- EL-PY-039 -->
- **Use compressed swap in memory (zram),** not a swap file on the SD card: swapping to the card is what turns a short memory shortage into a stall. A small swap (100 to 200 MB) that is full is a sign the host is short of memory, not a fix.
- **Use a good SD card or an SSD,** and leave the host alone during a print (no updates, builds or big copies).

### What INDX Keeps in Memory

Nothing that grows with print length or tool changes:

- The clog watch's last 2 minutes of load cell samples (`record_s`, 120), in fixed-size arrays: about 2 MB at 500 samples a second.
- The running print's support log summary: extrusion force by speed and temperature, at most 2000 tool change rows and 200 seat readings per tool, written as one line when the print ends and then cleared.
- The compact print summary (indx_data): at most 200 change rows of 13 values, read once a second from macro variables, written as one line at the end. The support bundle is made in a background thread a line at a time and is refused during a print.
- The last 20 clog findings and the last 20 wear notes.

**CPU.** The clog watch reads the load cell's samples in batches of 0.1 s and the extruder's motion once per batch, not per sample.

`INDX_MEM` shows Klipper's memory (resident and in swap), the host's available memory and swap, what INDX keeps and the host stalls it saw. Run it now and then during a long print to see the trend.

### Stalls Are Recorded

When Klipper's main loop is held up for 1.5 s or more (`stall_late_s` in `[indx_clog]`), INDX notes when, how long, and the host's available memory, swap and Klipper's own memory then: one line in klippy.log and the support log, the last 20 in `INDX_MEM`, a count in the print's support log line. At print start, a host with less than 150 MB available (`stall_mem_min_mb`) or more than 80 % of its swap used (`stall_swap_max`) gives one warning in the console and as a notification, with the [advice above](#recommendations-for-a-1-gb-host). `INDX_MEM TYPES=1` also counts Python's objects by type; it pauses Klipper for a moment, so it is refused during a print.

### After a Long Stall, Nothing Moves for a While (Full Install)

Klipper asks each board for its clock about once a second and works out from the answers when a move has to start. When Klipper's main loop was held up for longer than a board's clock takes to wrap around (10.7 s on a 400 MHz main board, 8.3 s at 520 MHz), it loses count. Its idea of that clock is then wrong for about 5 minutes, and a move in that time can stop the printer with `Timer too close`, also long after the stall: the worst moment is about a minute after it.

So after a stall of 5 s or more, INDX refuses the commands you start by hand that move the head in the setup, the calibrations, the camera steps, `INDX_JOG` and the tool tests. The console shows `Klipper was held up 10.2 s (12 s ago), and the machine's clocks need to settle before anything moves. Wait 288 s more, or run FIRMWARE_RESTART. Nothing moved.` The wait is 60 s, and 300 s when the stall was long enough for a clock to wrap. `FIRMWARE_RESTART` reads the clocks anew, so it ends the wait at once; home again after it.

- Nothing is refused while a print runs or is paused, and never a tool change, a park, `G28`, a load or unload, a heater command or `INDX_STOP`. After a long stall outside a print, run `FIRMWARE_RESTART` before you use those too.
- A routine that is already running is not stopped half way by this.
- In the first minute after a start, only a stall long enough for a clock to wrap counts. Reading the configuration at a start does not: the boards' clocks are read after it.
- `hold_stall_s` (5), `hold_s` (60) and `hold_wrap_s` (300) under `[indx_clog]` in printer.cfg change the times. Restart Klipper after changing them.

### The Configuration Web Pages Read (Full Install)

Klipper keeps the whole configuration in its status twice, and Mainsail asks for it; every time another page connects, Moonraker asks for it again. Klipper writes that answer out in its main loop, and a long one in a homing or probing move ends in `Timer too close`. At start the full install leaves the G-code text of INDX's hidden macros (descriptions starting `Inner - `) out of that status, which halves it: each reads `# In INDX's macro files, left out of Klipper's status`, with its description and variables kept. klippy.log says how many macros and KB. The macros run and `SAVE_CONFIG` writes as before; your own macros and INDX's public ones keep their text, except a copy of an INDX hidden macro that kept its `Inner - ` description, whose text is left out too (it runs as written). `trim_macro_text: False` under `[indx_api]` in printer.cfg keeps it all; restart Klipper after changing it. INDX Macros has no INDX Python and keeps the full size.

Even trimmed, the whole status takes Klipper long enough to write out that it can still end a homing or probing move. So while a homing or probing move runs, the full install holds back an answer that large (the configuration, or more than 100 of Klipper's objects, as a page asks for when it connects) until the move ends, however long it runs. A page opened in the middle of a `G28` or a probe shows its data a moment later. A page's small requests and the updates of open pages are answered at once. With Mainsail open, Moonraker sends Klipper one subscription for every page, so any page that connects during such a move waits for the move to end, the INDX Suite interface included. Tool changes are not slowed. `hold_status_in_homing: False` under `[indx_api]` turns it off; restart Klipper after changing it.

### Never Reload the Macros During a Print

Change macros between prints and reload or restart then. Kalico's `RELOAD_GCODE_MACROS` reads the whole configuration again and compiles every macro anew in Klipper's main thread: with the INDX macros as long as a Klipper start, about 20 s of CPU on a Raspberry Pi 3B, with nothing else running. The head stops, Klipper switches the heaters off after 5 s, and the print ends on a heater error such as `Heater extruder not heating at expected rate`.

- INDX (full install) refuses `RELOAD_GCODE_MACROS` while a print runs or is paused, and with a heater on unless `FORCE=1`. While printing it is refused whatever `FORCE` says. Outside a print the refusal is an error, so a script sees the reload did not happen.
- A command sent from the console during a tool change runs when the change is done, so a reload typed mid-print would hit at the next tool change.
- A move right after a reload can end in `Timer too close`, outside a print too: the reload holds Klipper long enough to lose count of a board's clock ([above](#after-a-long-stall-nothing-moves-for-a-while-full-install)). When a reload held Klipper for 5 s or more, INDX says so once it is done. Run `FIRMWARE_RESTART` before anything moves. It reads the changed macros as well, so outside a print you can run it instead of the reload. An add-on that sends `RELOAD_GCODE_MACROS` by itself holds Klipper up the same way.

If a macro change cannot wait for the end of the print, reload it in a pause with every heater off, so nothing can trip a heater check while Klipper stands:

1. `PAUSE` and wait until the head is parked.
2. `M140 S0` (and `M104 S0` if the pause left the nozzle heating; also any generic heater, such as a chamber).
3. Wait until every heater's target reads 0 (the temperatures need not have dropped).
4. `RELOAD_GCODE_MACROS FORCE=1`. INDX warns that Klipper stalls about 20 s and that the resume reheats; the console is silent meanwhile. Paused with any heater target above 0 it is refused, `FORCE=1` or not.
5. Reheat the bed: `M190 S<bed temperature>`, and wait 5 minutes from the reload before anything moves. `FIRMWARE_RESTART` would end the print here.
6. `RESUME`. The resume reheats the nozzle; if you turned it off by hand with `M104 S0` and your RESUME does not heat it, run `M109 S<print temperature>` first.

### Garbage Collector and Logging

**Python's garbage collector.** Kalico runs it from its main loop when idle. A full collection walks every object Klipper holds, and on a host that swaps that pulls old memory back from the SD card. With `gc_freeze: True` (the default in `[indx_clog]`), once Klipper is ready and idle, INDX moves everything built at the start out of the collector's reach, so collections only walk what was made since. A restart undoes it first, so nothing is kept from the old session. `gc_freeze: False` turns it off.

**Logging.** INDX writes one line per latch move to klippy.log. The full readings of each latch move (about 4 kB) are only logged with `log_samples: True` in `[tmc_sg_log]`, and the results show in the console only with `verbose: True` there. Most of klippy.log on a printing INDX printer is Kalico's own: a statistics line every second (about 1 kB, close to 90 MB a day of printing), the whole configuration at every start (about 1 MB with the INDX macros) and a line for every speed limit and pressure advance change. Kalico's `[danger_options]` can turn the last two off without losing anything support needs:

```
[danger_options]
log_velocity_limit_changes: False
log_pressure_advance_changes: False
```

Keep the statistics line (`log_statistics`) on: it is the record of what the host and the MCUs were doing when a print stops with `Timer too close`.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
