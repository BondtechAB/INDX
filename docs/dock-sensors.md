# Dock Sensors

Part of the INDX extension API. A switch per dock, optional: a printer without `[indx_dock_sensor]` runs on the load cell checks alone. With it, every park and pickup gets a second check next to the load cell, every tool change and print start checks the docks before anything moves, and a print is watched for a docked tool leaving its dock. Co-developed with 3DPrintDemon (Demon Docks). <!-- EL-DOC-207 -->

Files: `klipper_extras/indx_dock_sensor.py` (reads the switches, decides), `macros/indx_ext_docks.cfg` (acts on the decision through the INDX stop path), guarded one-line calls in `_INDX_CHANGE_TOOL`, `_PARK_TOOL_APPLY`, `_PICKUP_TOOL` and `INDX_PRINT_START`, and a hold gate in `_CHANGE_TOOL_APPLY` and `_PICKUP_TOOL`. Tests: `python tools/test_dock_sensor.py`.

## Config

```ini
[mcu docks]
serial: /dev/serial/by-id/usb-Klipper_stm32g0b1xx_...
restart_method: command
is_non_critical: True          # Kalico: the printer runs on when this board drops out

# One gcode_button per dock, no press_gcode / release_gcode needed (INDX reads the state)
[gcode_button DOCK_DETECT_T0]
pin: ^!docks:PA3
press_gcode:
[gcode_button DOCK_DETECT_T1]
pin: ^!docks:PA4
press_gcode:

[indx_dock_sensor]
t0: gcode_button DOCK_DETECT_T0
t1: gcode_button DOCK_DETECT_T1
present_when: pressed
```

Or without gcode_button sections, INDX reads the pins itself:

```ini
[indx_dock_sensor]
pins: ^!docks:PA3, ^!docks:PA4, ^!docks:PB9, ^!docks:PB8    # dock 0 first, - for a dock without a switch
present_when: pressed
```

Options (defaults): `t<n>` an object with a PRESSED/RELEASED state, `t<n>_pin` or `pins` a pin INDX reads, `present_when` (pressed), `mcu` (taken from the pins), `debounce_ms` (50), `stable_ms` (100), `recheck_ms` (500), `read_timeout_ms` (1000), `watch_ms` (1000), `boot_delay_s` (3), `severity_<check>` (pause). The timing options have floors (debounce 10 ms, stable 50 ms, recheck 200 ms, watch 500 ms) so a config cannot make the checks twitchy.

**Switch-lit LEDs** (Demon Docks wiring: common contact to the signal and the LED anode, NC to 5 V, NO to ground and the LED cathode, three wires per dock) work as they are. The switch drives the signal both ways, INDX only reads it. With that wiring the signal is low with a tool in the dock: `^!docks:PA3` and `present_when: pressed`. A broken signal wire floats to the pull-up and reads "no tool", which fails safe. The pin must take 5 V (an FT pin on STM32). Controlled LEDs (color per dock) stay an optional extension on the `dock_state` event.

## Which Docks Are Read

A dock is read when it has a switch, its tool is in the INDX tool library (the dock number is below the tool count) and its switch is on. `INDX_DOCK_SENSORS DOCK=n ENABLE=0` turns a faulty switch off (saved, also after a restart, written to the support log); that dock is then checked by the load cell alone, as without dock sensors. Docks beyond the tool count are ignored. The library is the one truth: a dock in the library that reads empty is reported, never switched off by itself.

**Boot scan**, 3 s after a Klipper start: one console line with every dock's state, and a warning with a notification for each finding: a dock that reads empty while INDX does not have its tool on the head, the dock of the tool on the head reading a tool, a dock MCU that is not connected.

## The Checks

Every check reads a dock only once its switch has held the same state for `stable_ms`. A dock that reads the wrong state is read again `recheck_ms` later. Only two stable wrong readings stop; the message has both readings and the load cell's.

| Check | When | Must read | Without it (load cell only) |
|---|---|---|---|
| `dock_before_print` | INDX_PRINT_START, after the print check, before anything heats | every dock the print uses: tool present; the dock of the tool on the head: empty | not checked |
| `dock_before_change` | _INDX_CHANGE_TOOL (CHANGE_TOOL, T<n>, a print tool change), after any homing, before anything moves | the next tool's dock: present; the dock of the tool on the head: empty (else the park would drive into an occupied dock); every other dock the print uses: present | not checked |
| `dock_park` | end of the park: after the release, the exit, the load cell park check (which stops by itself first when it fails) and the latch homing | the parked tool's dock: present | the load cell park check only |
| `dock_pickup` | end of the pickup, after the seat check passed and the offsets are applied | the picked tool's dock: empty | the load cell seat check only |
| `dock_watch` | during a running print, no tool change, no G28, no INDX hold | a dock that should hold a tool reads empty for `watch_ms`: a tool knocked out | not possible without a switch |

"Should hold a tool": in the library, switch on, not the tool on the head, and not a dock that was already empty when the print started and is not used by it (INDX_PRINT_START sorts those; without it, any dock empty at the start). A change to such a dock still stops in `dock_before_change`. The watch measures `watch_ms` from the later of: the dock going empty, the last tool change or G28 ending, the print starting or resuming, so a tool taken out during a pause stops the print again right after RESUME.

The load cell checks are untouched and run first. The park, seat and lock checks always pause; no setting changes that.

### The Disagreement Rule

1. A reading counts only after the switch held still for `stable_ms` (100 ms). A switch that does not hold still within `read_timeout_ms` (1000 ms) is **unstable**: a warning and a support log line, never a stop. At a park or pickup the load cell decides alone; before a change or a print the switch alone never stops then. Three unstable checks in a row on one dock say "check the switch".
2. A stable wrong reading is read again after `recheck_ms` (500 ms). Right then: carry on, logged as a late switch. Wrong again: **stop**, with both readings and the load cell's in the message.
3. A dock MCU that drops out: its docks fall back to the load cell alone, one notification per dropout, and every check that skipped a dock says so in the support log. After the MCU is back, each of its switches is trusted again once it has changed state (a tool change through that dock) or after a Klipper restart: Klipper's buttons report changes only, so a switch that changed during the dropout may still show its old state.
4. During a print, a switch that changes 10 times in a minute with no tool change running gives one warning (every 10 minutes at most). Bouncing never stops anything on its own.

### What a Stop Does

Severity per check, `pause` (default) or `warn`, set with `severity_<check>: warn` in `[indx_dock_sensor]` or at runtime with `INDX_SET_SEVERITY CHECK=<check> LEVEL=pause|warn` (also during a print). Every change, and every non-default level from the config at start, is written to the support log. Checks: `dock_park`, `dock_pickup`, `dock_before_change`, `dock_before_print`, `dock_watch`. `park`, `seat` and `lock` are refused: they are load cell checks.

- **warn:** a warning in the console, a notification, the support log. The change or print goes on.
- **pause, in a running print, inside a tool change** (before it moves, after the park, after the pickup): held like a failed pickup. Heater off, the print paused (`PAUSE_BASE`, the head stays at the clearance line), motors kept on. The rest of the change does not move. RESUME (through `_INDX_RESUME_HOOK`) runs the tool change again, which checks the docks again first.
- **pause, the watch:** the print's own PAUSE (as a filament runout), then the heater off.
- **pause, anywhere else** (outside a print, the print start check, G28, the print start prime): heater off, stop with an error. At the print start nothing has heated yet; in G28 a stop keeps Z from being probed.

No e-stop severity (M112 loses the tool and latch state).

## Commands

- `INDX_DOCK_SENSORS`: every dock's reading, whether it is used, and the severities. `DOCK=n ENABLE=0|1` turns a switch off or on.
- `INDX_DOCK_SENSORS_TEST SECONDS=60`: live readings while you lift each tool out of its dock and put it back. Nothing moves. When every dock was seen out and back it saves `indx_dock_test=1`, which marks the optional setup step "Dock sensors" done (it shows in INDX_SETUP, INDX_STATUS and the Setup tab, never counted, never the next step on its own).
- `INDX_SET_SEVERITY CHECK= LEVEL=`.

## In the Extension API

- Presence per dock: `printer.indx_api.tools[n].dock_present`: true, false, or null when the dock has no usable switch (no switch, switch off, not in the library, its MCU gone or not trusted yet) or there is no `[indx_dock_sensor]`. It reads `dock_present(n)` of the module (`printer.lookup_object("indx_dock_sensor", None)`); the same list is `printer.indx_dock_sensor.present`.
- Severity: `printer.indx_api.severity` lists every check: `park`, `seat` and `lock` always `pause`, the dock checks as the module has them (`printer.indx_dock_sensor.severity`). There is one `INDX_SET_SEVERITY`, registered by `indx_api.py`; it refuses the load cell checks and routes the dock checks to the module's `set_severity(check, level, source)`, which changes one and logs it. Only on an install without `[indx_api]` does the module register the command itself.
- `dock_state` (DOCK, PRESENT) on every debounced change, through INDX's event delivery (`printer.indx_api` `post()`): to the `indx:dock_state` Python handlers and the `on_dock_state` macros, in order with the other events. The switches are read in a timer, so the event never runs a hook from there: inside a tool change it is held and delivered at the change's next event point, otherwise it is queued on the G-code stream. Nothing is sent when nothing listens. Outside tool changes there is also a console line. Without `[indx_api]` it is the Klipper event `indx:dock_state` directly.
- The last check's result: `printer.indx_dock_sensor.verdict` (check, result ok / stop / unstable / skip, message).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
