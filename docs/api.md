# Interfaces for Other Software

What a touch screen, a tool manager, a Klipper module, a script or a dashboard can read from INDX Suite and send to it. How to write an extension (stations, hooks, settings) is in [extensions.md](extensions.md). What changed in each beta is in [extension-api-changes.md](extension-api-changes.md).

Each interface carries one of three marks:

- **Stable**: meant for others to use. It follows the extension API level: `api` changes only when something is removed or changes meaning, `api_minor` goes up when something is added ([The Version Numbers](extension-api-changes.md#the-version-numbers)).
- **May change**: usable now, but it may change during the beta.
- **Internal**: INDX's own. Do not build on it: it can change in any update without a note.

## Where to Start

- **Read the state** from `printer.indx_api` ([The Status Object](#the-status-object-printerindx_api)). Subscribe to it through Moonraker like any Klipper object.
- **Send commands** through Moonraker's `printer.gcode.script`, as the console does. Use the commands marked Stable or May change below.
- **A touch screen** reads `printer.indx_api.screen` and sends only the command lines it names ([For a Touch Screen](#for-a-touch-screen)).
- **A Klipper module** listens to `indx:<event>` ([Events](#events)).
- **Never** write INDX's macro variables or saved variables, and never call a command whose name starts with an underscore.

`printer.indx_api`, the events, extensions and the tool manager commands exist only on **the full install**. INDX Macros has none of them ([INDX Macros](#indx-macros)).

## The Status Object: `printer.indx_api`

Built when a key is read: subscribe to the keys you need, not the whole object. A value INDX cannot read is null, never a guessed value.

| Key | Mark | What it is |
|---|---|---|
| `api` | Stable | The extension API level, 1. |
| `api_minor` | Stable | Additions within the level, 4 now. Missing means 0. |
| `active_tool` | Stable | The tool on the head, -1 empty, null unknown (before INDX has restored its state after a restart, or after a tool change a restart or an error in its motion cut off). |
| `changing` | Stable | True while a tool change runs. |
| `tool_count` | Stable | The number of docks. |
| `no_heat_tools` | Stable | The tools INDX never heats. |
| `clearance_y` | Stable | The dock clearance line, a carriage Y in mm. Null until it is resolved. |
| `dock_dir` | Stable | The side the docks are on: -1 toward Y min, 1 toward Y max. Null when not set. |
| `nozzle_max_temp` | Stable | The nozzle's temperature rating in C. Null when not set. |
| `tools` | Stable | One entry per dock ([Each Tool](#each-tool)). |
| `latch_guard` | Stable | After a lock: `left_mm` (forward extruder motion still needed before a retraction is allowed; 0 clear or no lock; null unknown), `clear_mm`, `enforced` (true when INDX holds a retraction back itself). |
| `stop` | Stable | The last stop: `reason`, `source`, `check`, `tool`, `time` (seconds since the epoch). Null when none since the start. |
| `modes` | Stable | Who owns what: `tool_commands` (`indx`, `tool_manager`), `temp_commands` (`indx`, `tool_manager`, `printer_cfg`), `change_tool` (`indx`, `other`), `spoolman` (`indx`, `off`). |
| `tool_manager` | Stable | The registered tool manager's name, or null. |
| `filament_presets` | Stable | INDX's filament preset names, sorted. |
| `extensions` | Stable | Each registered extension: `name`, `version`, `api`, `role`, `hooks`, `settings_tab`, `settings_note`, `settings`. Its stations are in `printer["indx_extension <name>"]`. |
| `settings` | Stable | The extension settings `INDX_SETTING` takes: `"MACRO.var"` to its rule. |
| `screen` | Stable | What a touch screen reads and sends ([For a Touch Screen](#for-a-touch-screen)). |
| `last_park` | May change | The last park check: `tool`, `change_g`, `ok`. |
| `last_pickup` | May change | The last checked pickup: `tool`, `ok`, `seat_g`, `lock_g`, `lock_short`, `ambiguous`, `frozen`, `reason`. |
| `severity` | May change | Each check's severity, `pause` or `warn`. The load cell checks (`park`, `seat`, `lock`) are always `pause`. |
| `dock_sensors` | May change | True with an `[indx_dock_sensor]` section. |
| `return_none` | May change | True while an `INDX_CHANGE_TOOL RETURN=none` runs. |
| `latch_sync` | May change | True when latch moves unsync the steppers synced to the extruder (with a tool manager). |
| `commands` | May change | The tool manager commands and the API level each one follows. |
| `hooked` | May change | True when anything listens to an INDX event. |
| `events` | May change | The event names. |
| `pause_park`, `tc_spot`, `error` | Internal | INDX's own working state. |

### Each Tool

`printer.indx_api.tools[n]`, n being INDX's tool number (the dock):

| Field | Mark | What it is |
|---|---|---|
| `state` | Stable | `docked`, `on_head`, `heating`, `ready` (within 5 C of the target), `frozen` (the lock stopped short of the release) or `attention` (may be half on the head, or the tool of a cut-off change). |
| `loaded` | Stable | True when a material or a filament density is recorded. |
| `material` | Stable | The recorded material, or null. |
| `color` | Stable | The recorded color, six hex digits, or null. |
| `nozzle` | Stable | The nozzle size in mm, or null. |
| `dock_present` | Stable | The dock switch: true, false, or null without one. |
| `spool_id` | Stable | The spool `INDX_SET_SPOOL` recorded, or null for none. |
| `spool` | Stable | `{tracker, id}`: `id` as a string, `tracker` `spoolman` while INDX tells Spoolman the active spool, else null. Null without a spool. Look the spool up in Spoolman only when `tracker` is `spoolman`. |

### For a Touch Screen

**Stable.** A screen reads `printer.indx_api.screen` with `active_tool`, `tool_count`, `tools`, `changing` and `filament_presets`, and sends only the command lines `screen.actions` names. It never reads INDX's macro variables or saved variables. Every field, action, placeholder and reason code is listed in [extension-api-changes.md](extension-api-changes.md) under 1.2 and 1.3.

- `allowed` and `why` are hints for the clear cases. The command checks for itself and refuses with its own message: show that message.
- Each `why` has a `code`. A code never changes once shipped. Translate by code and fall back to `why`.
- INDX asks its questions as Klipper action prompts (`action:prompt_begin` and the rest), as Mainsail and Fluidd show them.

### Other Status Objects

| Object | Mark | What it is |
|---|---|---|
| `printer["indx_extension <name>"]` | Stable | One extension's registration: `name`, `version`, `api`, `url`, `role`, `description`, `setup`, `saved`, `hooks`, the tool manager options, `settings_tab`, `settings_note`, `settings`, `stations` (its `[indx_station]` names). |
| `printer["indx_station <name>"]` | Stable | One station's options, as in [Station Options](extensions.md#station-options), `services` (what INDX calls it for), `ready` and `why` (the readiness INDX goes by, and what is missing). |
| `printer.indx_dock_sensor` | May change | The dock switches ([dock-sensors.md](dock-sensors.md)). |
| `printer.indx_remap` | May change | The tool mapping of the running print (`map`, `plan`). |
| `printer.indx_tc_fast` | May change | The faster tool changes' state, such as `pa_want` and `pa_gate`. |
| `printer["gcode_macro <INDX macro>"]` | Internal | INDX's macro variables. Their names change between releases. |
| `printer.indx_vars`, `printer.indx_load_stop`, `printer.indx_clog`, `printer.indx_data` | Internal | INDX's own modules. |

## Events

**Stable.** INDX sends each event as the Klipper event `indx:<event>` with a dict of read-only parameters, then to the `on_<event>` macros of the extensions. The full table, with when each is sent and its parameters, is in [Events and Hooks](extensions.md#events-and-hooks).

- A Python module registers with `printer.register_event_handler("indx:<event>", handler)` at its start. Add an `[indx_extension]` section for it, so INDX lists it.
- The handler must return quickly, never wait for moves and never run G-code.
- A hook inside a tool change, G28 or the `stop` event must not move: `INDX_CHANGE_TOOL` and `INDX_PARK_TOOL` from it are refused before anything moves, so a tool manager's `stop` hook cannot park the tool.
- An exception in a handler stops INDX through its stop path.

## Commands

### For People and Scripts

| Command | Mark | Parameters | What it does |
|---|---|---|---|
| `T<n>` | Stable | none | The slicer's tool change to dock n (from your `indx.cfg`; with the full install also for each dock added in the interface). |
| `CHANGE_TOOL` | Stable | `TOOL=<n>` `[TEMP=]` `[HOME=all]` | Park the tool on the head, pick up n, apply its offsets, heat to `TEMP`. A tool manager may own this name (`modes.change_tool` `other`). |
| `PARK_TOOL` | Stable | `[ZHOP=<mm>]` | Park the tool on the head in its dock. |
| `PRINT_TOOLCHANGE` | May change | `NEXT=<n>` `TEMP=` `RETRACT=` and more | The tool change line of INDX's slicer setup ([using-indx.md](using-indx.md)). |
| `INDX_PRINT_START` | May change | `BED=` `EXTRUDER=` `TOOL=` `TOOLS=` `TEMPS=` `MATERIALS=` `NOZZLES=` and more, `DOCKS=` with a tool manager that owns `T<n>`, `DRY=1` lists what it would do | The print start ([print-start.md](print-start.md)). |
| `INDX_PRINT_END` | May change | `RETRACT=` `RETRACTED=` | The print end. |
| `INDX_SET_TEMP` | Stable | `TARGET=<C>` `[TOOL=<n>]` `[WAIT=1]` | Set the nozzle target with every INDX heat rule: nothing heats with an empty head, a parked tool or a tool without heating. INDX's `M104` and `M109` run through it. |
| `INDX_LOAD` | May change | `TOOL=<n>` `[TYPE=]` | Load filament with INDX's questions. |
| `LOAD_FILAMENT` | May change | `TOOL=<n>` `TYPE=` `[TEMP=]` | Load at once, the filament already pushed in to the gears. Refuses a tool with a material recorded unless `RELOAD=1`. |
| `INDX_UNLOAD` | May change | `TOOL=<n>` or `TOOLS=`, `CONFIRM=1` | Unload. |
| `INDX_SET_MATERIAL` | Stable | `TOOL=<n>` `TYPE=` `[COLOR=]` `[TEMP=]` `[ABRASIVE=1]` `[MODEL=1]` | Record what is in a tool without loading it. |
| `INDX_SET_SPOOL` | Stable | `TOOL=<n>` `ID=<spool, 0 none>` | Record which spool feeds a tool. |
| `INDX_SEAT_TOOL_BY_HAND` | Stable | `TOOL=<n>` `[LOCKED=1]` | Lock onto a tool placed on the head by hand and record it. |
| `INDX_RELEASE_TOOL_BY_HAND` | Stable | `[CONFIRM=1]` `[MAGNET=1]` | Open the latch so a tool can be taken off by hand, and record the head empty. |
| `INDX_FORGET_TOOL` | Stable | `[CONFIRM=1]` `[LATCH=locked]` | Record the head as empty without moving. Only for a head that really is empty. |
| `INDX_STOP` | Stable | none | Stop a running INDX calibration loop and turn the nozzle off. On the full install it also ends a running filament load. Send it through Moonraker, not from the printer's own display menu. |
| `INDX_STATUS` | Stable | `[BRIEF=1]` `[DETAIL=1]` | What is set up and calibrated, and the state of the head. Text for people: do not parse it. |
| `INDX_SETUP` | Stable | `[STEP=<key>]` | The guided setup, all dialogs. |
| `INDX_SETTING` | Stable | `MACRO=` `VAR=` `VALUE=`, or `RESET=1`, or `RESET_ALL=1` | Change one setting and keep it across restarts. Only the settings INDX allows and the ones extensions declare. |
| `INDX_SUPPORT_BUNDLE` | Stable | none | Write one zip with the support log and the other files support needs to `~/printer_data/logs`. Not during a print. Nothing is uploaded. |
| `INDX_SET_SEVERITY` | May change | `CHECK=` `LEVEL=pause\|warn`, none for the list | A dock sensor check's severity. The load cell checks always pause. |
| `INDX_NOTIFY` | May change | `TITLE=` `MSG=` `LEVEL=` | A notification for the INDX Suite interface, Mobileraker and Moonraker's notifier. |
| `MODE_NORMAL`, `MODE_STEALTH`, `MODE_SPORT`, `MODE_RACE` | May change | `[CONFIRM=1]` | The tool change speed mode. |

More commands for people are in [commands.md](commands.md) and [calibration-by-hand.md](calibration-by-hand.md): those are for people at the console, not for software.

### Tool Manager Commands

**Stable** (`printer.indx_api.commands` gives each one's API level). They refuse with a message unless an `[indx_extension]` with `role: tool_manager` is registered, and they are left out of the console's command list until then. `INDX_TOOL_MANAGER` exists only while a tool manager is registered.

| Command | Parameters | What it does |
|---|---|---|
| `INDX_CHANGE_TOOL` | `TOOL=<n>` `[TEMP=]` `[RETURN=print\|none]` | A full tool change with every INDX check. Refused, with nothing moved, when no tool manager is registered, when X, Y or Z is not homed, during G28, while another `INDX_CHANGE_TOOL` or `INDX_PARK_TOOL` runs (whatever its `RETURN`), from an extension hook inside a tool change or G28, for a dock that does not exist or another `RETURN`. INDX never homes from here. `RETURN=none` leaves the head at the clearance line at the hop height and sets the new tool's offsets without a move. A failure raises an error to the caller. In a print file that error ends the print, as any error does. Sent from outside the file while it prints (the console, your own timer), a failure also turns the heater off and pauses the print. A pickup that INDX holds pauses the print either way. No station runs. |
| `INDX_PARK_TOOL` | none | Park the tool on the head, Z cleared by the hop first; the head is left empty at the clearance line. Refused like `INDX_CHANGE_TOOL`. |
| `INDX_SET_TEMP` | `TARGET=` `[TOOL=]` `[WAIT=1]` | As above. A tool manager's own `M104`/`M109` call it. |
| `INDX_FILAMENT_STATE` | `TOOL=<n>` `LOADED=0\|1` `[TYPE=]` | A tool was loaded or unloaded outside INDX. |
| `INDX_SET_TOOL_MATERIAL` | `TOOL=<n>` `TYPE=<preset>` | The material in a tool changed outside INDX. No pickup, no prime, no heating. |

After `INDX_CHANGE_TOOL ... RETURN=none` the new tool's offsets replace the old ones as one absolute offset. Save your print position in G-code coordinates before the call and move back to it after, XY first, then Z. Never apply an offset yourself, and never restore a G-code state saved before the change.

### Extension Commands

**Stable.** For an extension's own macros, as [extensions.md](extensions.md#station-commands) describes them.

| Command | Parameters | What it does |
|---|---|---|
| `INDX_RETRACT` | `E=<mm>` `[F=]` `[TOTAL=]` `[BASE=]` `[DONE=1]` | A station's retraction through INDX's latch guard, and the record of how far the tool is left retracted, which INDX pushes back after a purge station. |
| `INDX_EXT_STOP` | `EXT=<name>` `MSG=<why>` | Stop through INDX's stop path, the extension named in the message and as the stop's `source` ([Stopping From an Extension](extensions.md#stopping-from-an-extension)). |

### Inner Commands

**Internal.** A command whose name starts with an underscore (`_INDX_EVENT`, `_INDX_RAISE`, `_INDX_CHANGE_TOOL` and every other) is INDX's own. So are the commands whose description starts with "Inner". Their names and parameters change without a note.

## Settings

**Stable.** `INDX_SETTING` changes INDX's own settings and the ones extensions declare. A change is kept in `indx_settings` (variables.cfg) and applied again after each restart; your `indx.cfg` and an extension's cfg stay the defaults. While a print runs or is paused some settings are locked. `printer.indx_api.settings` lists the extension settings and the rule `INDX_SETTING` checks each one against. An extension cannot declare one of INDX's own settings, so every rule there is the one INDX applies. [Settings Options](extensions.md#settings-options) has the details.

## Saved Variables

**May change.** INDX keeps its state and calibration in Klipper's `variables.cfg`. Software may read these, never write them. Prefer `printer.indx_api`, which is Stable and gives most of the same values.

| Variable | What it is | In `printer.indx_api` |
|---|---|---|
| `active_tool` | The tool on the head, -1 none | `active_tool` |
| `tool_count` | The number of docks | `tool_count` |
| `ref_tool` | The reference tool. Missing means T0. | no |
| `t<n>_material`, `t<n>_color`, `t<n>_nozzle` | What is in tool n, its color, its nozzle size | `tools[n]` |
| `t<n>_spool` | The spool `INDX_SET_SPOOL` recorded | `tools[n].spool_id` |
| `t<n>_offset_x`, `t<n>_offset_y`, `t<n>_offset_z` | Tool n's offsets to the reference tool, mm | `screen.offsets` |
| `global_z_offset` | The first-layer trim for every tool, mm | `screen.global_z_offset` |
| `toolchange_count` | Tool changes so far | `screen.toolchange_count` |
| `tc_mode` | The tool change speed mode | `screen.speed_mode` |

What every variable means is in [saved-variables.md](saved-variables.md#saved-variables). The rest is **Internal**.

## The Support Log

**May change.** INDX writes its support log to `~/printer_data/logs/indx_log.jsonl`, one JSON object per line. It stays on the printer: INDX sends it nowhere. While a long print runs the log may be rotated into `indx_log.0.jsonl` and `indx_log.1.jsonl` beside it, and condensed again once the printer is idle. What it records and why is in [beta-data.md](beta-data.md#the-support-log).

Every line has `type`, `v` (the format version of that line kind) and `id` (a random install id).

| `type` | What the line is |
|---|---|
| `settings` | The printer's settings when they changed: hardware sections, INDX settings, calibration, versions. Goes before the next `print` line. |
| `print` | One print, written when it ends: per tool the extrusion, the pickups and their readings, findings, material and nozzle. |
| `step` | A setup step that ended: how long, errors, progress after. |
| `event` | Something that happened, with `at` (seconds since the epoch), `kind`, `level`, `text`, `state` (the print state), `tool` and `ver` (the INDX version). |
| `rollup` | Old prints summed per month, once the log was condensed. |

Some `event` kinds: `start`, `shutdown`, `error`, `notify`, `park`, `pickup`, `extension` (each registered extension at every start, with `ext`, `ext_version`, `ext_api` and `ext_stations`), `tool_manager`. The list grows with INDX: ignore a kind or a field you do not know.

The support bundle (`INDX_SUPPORT_BUNDLE`) is a zip of this log and other files for support. Its layout is **Internal**.

## HTTP and the INDX Suite Interface

The INDX Suite interface is a web page served by INDX's Moonraker component at `/server/indx/web/`. It talks to Moonraker's own API: `printer.objects.subscribe` and `printer.objects.query` for the state, `printer.gcode.script` for commands. Software can do the same.

The component's own endpoints (`/server/indx/update/...`, `/server/indx/flash/...`, `/server/indx/soak/skip`) serve the interface's update, firmware and soak buttons. They are **Internal**.

## INDX Macros

INDX Macros is the INDX macros without INDX's Klipper modules and Moonraker component. There:

- `printer.indx_api`, the events, the tool manager commands, extensions and stations do not exist. Klipper does not start with an `[indx_extension]` or `[indx_station]` section.
- `T<n>`, `CHANGE_TOOL`, `PARK_TOOL`, `M104`, `M109`, `INDX_SET_TEMP`, the by-hand commands, `INDX_STATUS`, `INDX_SETUP` and `INDX_SETTING` (for INDX's own settings) work.
- `INDX_SUPPORT_BUNDLE`, `INDX_NOTIFY` and the support log are full install only.
- Software can read only Klipper's own objects and the saved variables there.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
