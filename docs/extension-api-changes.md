# Extension API Changes

What a tool manager or another extension sees change in `printer.indx_api`, the INDX events and the tool manager commands, beta by beta. What the beta adds to the rest of INDX Suite is in [whats-new.md](whats-new.md).

## The Version Numbers

`printer.indx_api` reports two numbers:

- `api`: the extension API level. It changes only when something is removed or changes meaning. An extension says which level it was written for with `api:` in its `[indx_extension]` section; INDX refuses one written for a newer level and notes one written for an older level.
- `api_minor`: goes up when something is added (a status field, an event parameter, an event in a case where none was sent). An extension written for `api` 1 keeps working with every `api_minor` of level 1. To use an addition, check `api_minor` is at least the one that brought it.

`api_minor` came with 1.1. Its absence means 1.0.

## 1.4

Comes after open beta update 7. `api` stays 1: what was taken away was marked May change or never did anything, and a config that started before still starts, with a line at start saying what to change.

- **`INDX_RETRACT`.** A station retracts the tool on the head through INDX's latch guard and records how far it is left retracted: `INDX_RETRACT E=<mm> [F=] [TOTAL=] [BASE=] [DONE=1]`. INDX pushes the record back after a purge station. A station no longer writes `t<n>_retracted` itself, though a `SAVE_VARIABLE` of it still works.
- **`INDX_EXT_STOP`.** An extension stops through INDX's stop path: `INDX_EXT_STOP EXT=<name> MSG=<why>`. The message reads `Extension <name>: <why>`, and `stop.source` is `the extension <name>`.
- **A station's readiness in its status.** `printer["indx_station <name>"]` has `ready` and `why`: one rule for every call (`enabled_by` on, `ready_when` holding, both `origin` values saved). A station whose origin is not saved is now skipped from the start of a print instead of stopping it at the first tool change. The prime bucket's print start reads `ready` too: not ready, it says once why it is not used and asks nothing of the print. It also has `services`, what INDX calls it for.
- **An extension's stations.** `printer["indx_extension <name>"]` has `stations`, and the support log's `extension` line has `ext_stations`. `INDX_STATUS` lists each station with its services, and says when one is not ready.
- **Station options.** A station without `extension:`, or naming an `[indx_extension]` that is not there, still starts and runs, listed without an extension, with a line at start saying what to add. `printing_only`, `every` and `z_min` do nothing and leave `printer["indx_station <name>"]`: nothing ever acted on them. A section that sets one still starts, with a line at start saying the line can be removed. Two stations that both offer the tool change purge, the G28 unfreeze or the load spot are refused, naming both.
- **`before_prime`'s `DOCKS` is always text.** `0` or `0,1,2`, also for one dock. A macro hook sees no difference; a Python handler used to get a number for one dock.
- **No tool change inside another.** `INDX_CHANGE_TOOL` and `INDX_PARK_TOOL` refuse, with nothing moved, while either of them runs (whatever its `RETURN`), and when called from a hook inside a tool change or G28. Such a call used to move and then stop INDX through the hook's move check. This includes the `stop` event: a tool manager's `stop` hook that parked with `INDX_PARK_TOOL` is now refused (a stop must not move the head).
- **Settings.** An extension that declares one of INDX's own settings is refused at start, so `printer.indx_api.settings` only carries rules INDX applies. Kept values of an extension's settings are checked at start against the kind, range and choices it declares now: one that no longer fits goes back to its default, with a console line.
- **INDX Macros.** `install.sh --macros-only` takes the extensions out of `indx/ext/`: links to an extension removed, files of your own with extension sections renamed to `<name>.full-install` (a free name when that one is taken), other files and links kept.
- **`api_minor`** in the status, 4.

## Open Beta (no new level)

- **`stop_pickup_pos` is no longer produced.** The pickup position check is gone, so `screen.error` never has `type` `stop_pickup_pos` now. The value stays part of the API: a screen that handles it needs no change, and one written now need not. The pickup's `onset_mm` stays in the support log, not in the API.
- **A seat check stop pauses less often.** `stop_seat` still comes from a seat check that stops; the hold after the peel no longer pauses a print on its own, so fewer prints pause with it.
- **`load`'s `confirmed` command refuses a tool with a material recorded.** `LOAD_FILAMENT TOOL={tool} TYPE={type}` now stops before anything moves when the tool's `material` in `tools` is set: a load is for an empty tool. `cmd` (`INDX_LOAD`) asks INDX's own question instead (unload first, or load anyway). A screen that asks its user that question itself appends ` RELOAD=1` to the confirmed line. `allowed` stays true for such a tool.
- **`INDX_STOP` ends a running filament load** when it comes through Moonraker's `printer.gcode.script`, as a screen sends it: after the pickup, in the heat-up or in the feed. Nothing changes in how it is sent. `printer.indx_load_stop` (`tool`, `phase`, `asked`, `chain`, `feed`, `stopped`) is INDX's own state for it and not part of the extension API.

## Beta 14 (no new level)

- **`release_by_hand` asks first when a tool is locked on.** Its `confirmed` command is still `INDX_RELEASE_TOOL_BY_HAND CONFIRM=1`. With a tool on the head or the latch recorded locked it now opens INDX's own question with the magnet step (a locked latch opens only with a magnet on the activation button) instead of opening at once, and nothing moves until that question's button is pressed. With the full install the head is recorded empty only after the latch homing found it open. A screen that shows Klipper's prompts shows the question; one that does not should tell its user to hold a magnet and send `INDX_RELEASE_TOOL_BY_HAND CONFIRM=1 MAGNET=1`.

## 1.3

Comes after Beta 12.

- **A `code` next to every `why`.** Wherever `screen` gives a `why` (an action, an entry of its `tools`, an entry of `speed`'s `modes`), it now also gives `code`: a short snake_case name for the reason, null when `why` is null. A screen can show its own text, in its own language, for a code, and fall back to `why` (English) for a code it does not know. A code never changes once shipped; a new reason gets a new code. The table below lists every code; the same names are the `type` of `screen.error`.
- **Each tool's spool.** Each entry of `tools` has `spool_id` (the spool id `INDX_SET_SPOOL` recorded for that tool, a whole number, null when none or 0) and `spool` (`{"tracker", "id"}`, `id` the same number as a string, null without a spool). `tracker` is `spoolman` while INDX tells Spoolman which spool feeds (the spool tracker link set to Spoolman, and no tool manager that owns Spoolman, see `modes.spoolman`); otherwise it is null and the id is still the one recorded, but INDX hands it to no Spoolman (the link is off, a tracker macro takes it, or a tool manager keeps its own spools). A screen looks a spool up in Spoolman only when `tracker` is `spoolman`. Read from the saved values the status already reads: it adds no lookup to a tool change.
- **`set_spool` in `screen.actions`.** `INDX_SET_SPOOL TOOL={tool} ID={spool_id}` records which spool feeds a tool (`{spool_id}` a whole number, 0 for none). `confirmed` is the same line: INDX asks nothing. Per tool: a tool without heating is not allowed (code `no_heat`), it takes no filament. It records only, in a print too; with the tool on the head INDX tells the spool tracker at once.
- **`set_material` in `screen.actions`.** `INDX_SET_MATERIAL TOOL={tool} TYPE={type} COLOR={color}` records what is in a tool without loading it: `{type}` a name from `filament_presets`, or `NONE` for empty; `{color}` six hex digits without `#`. `confirmed` is the same line. Per tool: a tool without heating is not allowed (code `no_heat`). The command keeps a heater model filament value that was measured; a screen that wants the preset's value instead appends `MODEL=1`. It also takes `TEMP=` (°C, the preset's by default) and `ABRASIVE=1`. `TYPE=NONE` on a tool with a material recorded is refused while a print runs (it works in a paused print): that is the command's own refusal, not a hint.
- **`screen.error`.** One fault a screen shows, always `{"active", "message", "type"}` with every key there: `active` false, `message` and `type` null when there is none. When several are true at once, the most urgent: first `seat_suspect` (a tool may be half on the head after a failed pickup or park), then `change_cut` (a tool change a restart cut off), then a print an INDX stop paused (`type` from the stop: `stop_seat`, `stop_pickup_pos`, `stop_dock`, `stop_prime`, or `stop` for any other; `message` the stop's reason, at most 300 characters). The stop fault is there only while that very pause lasts: Klipper's `pause_resume` is paused with the state that pause saved, `print_stats` is `paused`, and no RESUME is redoing INDX's hold. A RESUME, a CANCEL_PRINT, a new print and any later pause end it, whether or not a screen read in between; a stop that did not pause the print never shows. `stop` in the status still keeps the last stop as before.
- **`screen.running` and `screen.last_result`.** A long action reports itself: `running` is `{"action", "since"}` while it runs (`action` its name in `screen.actions`, `since` when it started, in seconds since the epoch like `stop.time`), else null. `last_result` is `{"action", "ok", "message", "time"}` for the last one that ended, null until one has: `ok` true at its own end, false when a command error ended it (`message` the error's text) or Klipper stopped while it ran. It is running from the moment it really starts (after its question, so `cmd` alone shows INDX's dialog and nothing runs yet) to its end, and a step that starts the next one after it (the setup guide) never takes its result. Two actions report now: `heater_cal` and `fan_cal`. Both are in memory: a restart clears them.
- **`api_minor`** in the status, 3.

The codes:

| Code | Means |
|---|---|
| `starting_up` | INDX is still starting up. |
| `change_cut` | A tool change was cut off: check the head first. |
| `seat_suspect` | A tool may be half on the head: check the head first. |
| `changing` | A tool change is running. |
| `dock_unmeasured` | That tool's dock is not measured yet. |
| `docks_unmeasured` | Not every dock is measured yet. |
| `no_tool` | No tool on the head. |
| `no_heat` | A tool without heating. |
| `printing` | Not while a print runs: pause it first. |
| `in_print` | Not while a print runs or is paused. |
| `other_tool_on_head` | Another tool is recorded on the head: release it first. |
| `no_fan` | No part cooling fan to measure. |
| `bundle_busy` | A support bundle is being made. |
| `speed_race_locked` | Locked while a print runs: race mode turns the safety checks off. |
| `speed_stealth_locked` | Locked while a print runs: stealth changes the motor mode. |
| `speed_leave_stealth_locked` | Locked while a print runs: leaving stealth changes the motor mode. |
| `stop` | `screen.error` only: INDX stopped and paused the print. |
| `stop_seat` | `screen.error` only: a pickup did not seat its tool, the print is paused. |
| `stop_pickup_pos` | `screen.error` only: X or Y may have lost steps at a pickup, the print is paused. No longer produced since the open beta (the check is gone). |
| `stop_dock` | `screen.error` only: a dock sensor check paused the print. |
| `stop_prime` | `screen.error` only: the print start prime paused the print. |

## 1.2

Comes after Beta 12.

- **`screen` in the status, for a touch screen.** A touch screen (HelixScreen, KlipperScreen) or a tool manager's own page reads `printer.indx_api.screen` and sends the commands it names, so it never reads INDX's macro variables and never sends an old command name. It is built from its own few reads when it is read, never from the whole status, so a screen can subscribe to it (with `active_tool`, `tool_count`, `tools`, `changing` and `filament_presets` for the rest). Nothing in it grows with tool changes or print time: its lists are per tool, at most 64. Anything INDX cannot read is null, never a guessed value. Only on the full install, as all of `printer.indx_api`.
- **`screen` fields.** `seat_suspect`: the tool that may be half seated or loose on the head after a failed pickup or park, -1 none. `docks_calibrated`: true when every dock has a position INDX drives into (measured, or `docks_calibrated: True` in indx.cfg with the dock's position there). `latch`: `locked` or `open`, null before INDX has restored it after a restart. `speed_mode`: the tool change speed mode (`stealth`, `normal`, `sport` or `race`), and `speed_modes` the ones this install has. `toolchange_count`: tool changes so far. `offsets`: one entry per tool, `{x, y, z}` in mm, each null when that offset was never saved (never 0 for a missing one). `global_z_offset`: mm, null when not saved. `homed`: X, Y and Z are homed. `printing`: a print is running or paused.
- **`screen.actions`.** Each action a screen offers, by name: `cmd` (the G-code line to send, with `{tool}`, `{type}`, `{temp}` or `{mode}` to fill in), `confirmed` (the line that runs at once without INDX's own question, for a screen that has asked the user itself; the same as `cmd` when INDX asks nothing; null when there is no such line, then send `cmd` and show INDX's dialog), `params` (the placeholders), `allowed`, `why` (one short sentence when not allowed, else null) and `per_tool`. A per tool action has `tools`: only the tools whose `allowed` differs, by tool number as a string, each `{allowed, why}`. `speed` has `modes`: only the modes whose `allowed` differs. An action this install cannot run is left out.
- **The actions and their commands.** `{tool}` is always INDX's tool number, the index in `tools`. `change` (`T{tool}`, as a slicer's change runs it; INDX's own change by tool number, `_INDX_CHANGE_TOOL TOOL={tool}`, when a tool has no `T<n>` or a tool manager owns `T<n>`, whose numbers are its own; never `CHANGE_TOOL`, which a tool manager may own), `park` (`PARK_TOOL`), `load` (`INDX_LOAD TOOL={tool} TYPE={type}`: INDX picks the tool up and asks for the filament to be pushed in; confirmed `LOAD_FILAMENT TOOL={tool} TYPE={type}` loads at once, the filament already pushed in to the gears; `{type}` is a name from `filament_presets`), `unload` (`INDX_UNLOAD TOOL={tool}`, confirmed with `CONFIRM=1`), `seat_by_hand` (`INDX_SEAT_TOOL_BY_HAND TOOL={tool}`, no confirmed line: what it asks depends on the latch and the load cell), `release_by_hand` (`INDX_RELEASE_TOOL_BY_HAND`, confirmed with `CONFIRM=1`), `test_all_tools` (`INDX_TEST_ALL_TOOLS`), `heater_cal` (`INDX_CAL_HEATER`, confirmed with `CONFIRM=1`), `fan_cal` (`INDX_CAL_FAN`, confirmed with `CONFIRM=1`), `speed` (`MODE_{mode}`, confirmed `MODE_{mode} CONFIRM=1`, which only race mode reads), `heat` (`INDX_SET_TEMP TARGET={temp}`: the nozzle of the tool on the head, with every INDX heat rule, as INDX's own M104), `support_bundle` (`INDX_SUPPORT_BUNDLE`), `setup` (`INDX_SETUP`, the guided setup, all dialogs) and `status` (`INDX_STATUS`).
- **`allowed` and `why` are hints.** They come from the state the status reads, for the clear cases only: a print running or paused for a command that refuses in a print, a tool change running, a tool that may be half on the head, a tool change a restart cut off, INDX still starting up, a dock not measured, no tool on the head (park, heat), a tool without heating (load, unload, heat), another tool recorded on the head (seat by hand), a support bundle already being made, no part cooling fan (fan calibration). Not homed is never a hint: these commands home first. A hint can be wrong: the command checks for itself and refuses with its own message, which is the answer to show.
- **Questions and results reach a screen as action prompts.** Even a `confirmed` line can bring a dialog INDX always shows (a hot nozzle cools before the latch opens, a result, the next step). A screen that shows Klipper's `action:prompt` dialogs (as Mainsail and Fluidd do) sees them; INDX's dialogs are made for that.
- **`api_minor`** in the status, 2.

## 1.1

Comes after Beta 12.

- **`resume` says when INDX redid a held change.** When a pickup inside a tool change holds the print (inside a tool manager's `INDX_CHANGE_TOOL`, or the print's own tool change), RESUME makes INDX redo that change before the print goes on, as before. The `resume` event now carries `REDONE`: 1 when this RESUME redid a held change, else 0. With `REDONE=1` it also carries `FROM` (the tool on the head when the redo started, -1 empty) and `TO` (the tool on the head after the redo got through), with the same meaning as on `before_change` and `change_done`. A resume with nothing redone carries `TOOL`, `REASON` when there is one, and `REDONE=0`, nothing else. The redo stays INDX's: it is not optional. A print start prime restarted by RESUME is not a redone change (`REDONE=0`); its tool changes send their own events.
- **A failed change ends with one true `tool_state`.** A tool change that dies on a plain command error (a Klipper error, not INDX's own stop) still drops the state events it held, so stale events never arrive at the next change. Listeners of `tool_state` then get one `tool_state` built from the saved state at that moment: `ACTIVE` the tool recorded on the head (-1 empty), `TOOL` that tool, or with an empty head the tool the change started from (else the one it was going to), and `STATE` that tool's state. Python handlers get it at once; `on_tool_state` macros get it at the next event or right after the failed command has finished, whichever comes first, never in the middle of Klipper's error handling. No such event on INDX's own stop path (`stop` follows the held events there and carries `TOOL`), nor when no change was in progress, nor when a hook's own error stops INDX. A Python handler of `indx:tool_state` must not run G-code: it can be called while Klipper handles the error.
- **`latch_guard` in the status.** After a lock a retraction is not allowed until the extruder has moved forward far enough to take the latch out of mesh. `latch_guard` says how far is left: `left_mm` (mm of forward extruder motion still needed; 0 when clear or no tool is locked; null when it cannot be known, such as after a restart before INDX has restored its state), `clear_mm` (the distance in force since the lock), and `enforced` (true when INDX's retraction guard holds a retraction back itself, on the full install; false when it does not, and the extension must not retract while `left_mm` is above 0). It uses the same rule and the same values as INDX's retraction guard.
- **`api_minor`** in the status, 1.

## Beta 12

No change for extensions (checked in the code).

## Beta 11

No change for extensions (checked in the code).

## Beta 10

- A tool change, `PARK_TOOL` and so `INDX_PARK_TOOL` end with a bare `G1 F` that puts the feedrate of the call back (from the changelog).
- A full status asked for during a homing or probing move (Moonraker's object queries and subscriptions) is answered when the move ends, on the full install. A Python module calling `get_status()` is not held (checked in the code).

## Beta 9

- `INDX_CHANGE_TOOL`, `INDX_PARK_TOOL`, `INDX_FILAMENT_STATE` and `INDX_SET_TOOL_MATERIAL` are left out of the console's command list until a tool manager is registered. They stay registered and refuse in words without one (checked in the code).
- `printer.indx_api` is built key by key when a key is read. A Python caller and Moonraker get the same values as before (checked in the code).

## Beta 8

No change for extensions (checked in the code).

## Beta 7

- `filament_presets` in the status: the preset names `INDX_FILAMENT_STATE TYPE=` takes, sorted (checked in the code).
- The command `INDX_TOOL_MANAGER` exists only while a tool manager is registered, so a screen menu that sees command names can test for one (checked in the code).
- With a tool manager registered INDX leaves runouts to it: no pause and no spool join from INDX (from the changelog).

## Beta 6

- `dock_dir` and `nozzle_max_temp` in the status, so an extension need not read INDX's macros (checked in the code).

## Beta 5

No change in the extension API module (checked in the code). Three changes a tool manager may have noticed first in Beta 5 were already in the Beta 4 package: they are listed under Beta 4.

## Beta 4

Checked in the code at the Beta 4 tag:

- A command error during a tool change drops the state events held during it, so they never arrive at the next change. Until 1.1 nothing replaced them.
- The dock sensor holds and pauses send `stop` (and `pause`), with the check's name in `CHECK`.
- `TEMP=` above the nozzle's rating is refused before a tool change moves.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
