# Writing an Extension

An extension adds to INDX Suite without changing its files. It is a Klipper config file of its own, and it can register a station, react to INDX's events, add settings to the INDX Suite interface and add an optional setup step. INDX keeps every safety job: its latch, its load cell checks, its record of which tool is on the head and its dock motion.

This page shows how to write one, step by step, then lists every option. The interfaces other software can read and call are in [api.md](api.md). What changed for extensions in each beta is in [extension-api-changes.md](extension-api-changes.md). The prime bucket ([its README](../extensions/prime_bucket/README.md)) is a full worked example.

Each part below carries one of three marks:

- **Stable**: meant for others to use. It follows the extension API level (`api`): it changes only with a new level.
- **May change**: usable now, but it may change during the beta. Check [extension-api-changes.md](extension-api-changes.md) after each update.
- **Internal**: INDX's own. Do not build on it.

## What You Need to Know First

- Extensions need **the full install**. INDX Macros has no INDX Klipper modules, so Klipper does not know the `[indx_extension]` and `[indx_station]` sections there.
- An extension adds, it never removes. No option turns an INDX check off or makes it weaker.
- **Never make a park or a pickup slower.** A hook runs inside the tool change: keep it short, and never wait or move there.
- **Never move without INDX's checks.** Move the head only in a station, which INDX checks before and after each call, or between tool changes where you are sure of the path. Never move toward a dock past its activation line.
- **G28 only homes.** Do not add work to `G28`, `T<n>`, `M104`, `M109` or other standard commands.
- **Never write INDX's state.** Do not `SET_GCODE_VARIABLE` INDX's macros or `SAVE_VARIABLE` INDX's saved variables. Read the state from `printer.indx_api` ([api.md](api.md)). A purge station records its retraction through `INDX_RETRACT` ([Station Commands](#station-commands)), not by writing it.
- Names with a leading underscore (`_INDX_RAISE`, `_INDX_STATIONS`, `_TOOLCHANGE_VARS`) are **Internal**.

## Your First Extension: A Wipe Pad Station

This example is invented. It is a wiping pad on the dock rail, where the nozzle brushes it at the height the tools ride. After each tool change in a print, the new tool heats, wipes over the pad and goes back to the dock clearance line. It has one setting (how many strokes) and one hook (a console line after each tool change).

Change the pad's size and the speeds to your own part. Nothing here depends on the size of your printer.

### 1. Make the File

1. Open the folder `~/printer_data/config/indx/ext/` on the printer. The installer made it.
2. Create the file `wipe_pad.cfg` there.

INDX's `indx_includes.cfg` includes every `ext/*.cfg`, so `printer.cfg` needs no new line. An INDX update leaves your own files in `ext/` alone. Going down to INDX Macros is the exception: see [Installing and Removing](#installing-and-removing).

### 2. Register It

Add the registration. Every extension needs one.

```ini
[indx_extension wipe_pad]
version: 0.1.0
api: 1
description: Wipe pad station (example)
```

`api: 1` says which extension API the file was written for. INDX refuses a file written for a newer API and notes one written for an older API.

### 3. Add the Settings Macro and One Setting

A setting is a variable of one of your own macros. INDX checks it against the kind and range you declare, keeps a change across restarts and shows it in the INDX Suite interface.

1. Add a macro that holds the values:

    ```ini
    [gcode_macro _WIPE_PAD]
    description: Wipe pad values (INDX_SETTING MACRO=_WIPE_PAD)
    variable_enabled: True
    variable_passes: 3
    variable_stroke: 10.0
    gcode:
    ```

2. Add these lines to the `[indx_extension wipe_pad]` section:

    ```ini
    settings_macro: _WIPE_PAD
    setting_passes: Wipe strokes | int | 1 | 10 | Back-and-forth strokes over the pad after each pickup in a print.
    ```

`passes` now shows on a card in the Extensions tab of the INDX Suite interface's Settings. `INDX_SETTING MACRO=_WIPE_PAD VAR=passes VALUE=5` changes it from the console.

### 4. Add the Station

1. Add the station section:

    ```ini
    [indx_station wipe_pad]
    extension: wipe_pad
    when: after_pickup
    command: WIPE_PAD
    purge: True
    moves_z: False
    enabled_by: _WIPE_PAD.enabled
    ready_when: wipe_pad_y
    origin: wipe_pad_x, wipe_pad_y
    zone: -15, -3, 15, 3
    return: clearance
    ```

2. Add the station's command. INDX calls it with the new tool locked and checked, the head at the dock clearance line and the nozzle cold:

    ```ini
    [gcode_macro WIPE_PAD]
    description: Wipe pad station: heat, wipe over the pad, back to the dock clearance line
    gcode:
        {% set sv = printer.save_variables.variables %}
        {% set cfg = printer["gcode_macro _WIPE_PAD"] %}
        {% set clr = printer.indx_api.clearance_y %}
        {% if clr is none %}
            {action_raise_error("WIPE_PAD: the dock clearance line is not known yet. Nothing moved.")}
        {% endif %}
        {% set x = sv.wipe_pad_x|float %}
        {% set y = sv.wipe_pad_y|float %}
        {% set w = cfg.stroke|float %}
        {% set back = clr|float - printer.gcode_move.homing_origin.y|float %}
        {% if params.TEMP|default(0)|float > 0 %}
            M109 S{params.TEMP|float}
        {% endif %}
        SAVE_GCODE_STATE NAME=wipe_pad
        G90
        G1 X{x} F6000
        G1 Y{y} F3000
        {% for i in range(cfg.passes|int) %}
            G1 X{x - w} F3000
            G1 X{x + w} F3000
        {% endfor %}
        G1 X{x} F3000
        G1 Y{back} F3000
        RESTORE_GCODE_STATE NAME=wipe_pad
    ```

3. Add the command that saves where the pad is:

    ```ini
    [gcode_macro WIPE_PAD_SET]
    description: Save the middle of the wipe pad: the nozzle of the tool on the head over it, X and Y homed
    gcode:
        {% if "xy" not in printer.toolhead.homed_axes %}
            {action_raise_error("WIPE_PAD_SET: home X and Y first. Nothing saved.")}
        {% endif %}
        {% set p = printer.gcode_move.gcode_position %}
        SAVE_VARIABLE VARIABLE=wipe_pad_x VALUE={"%.2f" % p.x}
        SAVE_VARIABLE VARIABLE=wipe_pad_y VALUE={"%.2f" % p.y}
        RESPOND MSG="Wipe pad saved at X{"%.2f" % p.x} Y{"%.2f" % p.y}"
    ```

4. Name the saved variables the extension owns, in the `[indx_extension wipe_pad]` section:

    ```ini
    saved: wipe_pad_x, wipe_pad_y
    ```

What this does:

- `purge: True` makes INDX call the station at each tool change of a print above the first layer, in place of its own handling there.
- `origin` and `zone` say where the nozzle goes: up to 15 mm either side of the saved middle in X, 3 mm in Y. Before each call INDX checks that this zone lies inside the axis limits and keeps clear of every dock. A pad in the dock row must keep 22 mm in X from every dock where it reaches past the dock's activation line.
- `ready_when: wipe_pad_y` keeps the station off until `WIPE_PAD_SET` has saved the pad. `enabled_by` switches it with `_WIPE_PAD.enabled`. The station is also off until both `origin` values are saved. `INDX_STATUS` says when it is not ready, and why.
- The command moves along the clearance line to the pad's X, then straight in Y to the pad, wipes, and comes back the same way. The zone covers the pad. The way in runs at the pad's X, which the zone check has cleared of docks.
- `return: clearance`: after the call INDX checks that the head is back on the dock clearance line. `printer.indx_api.clearance_y` is a carriage position, so the command takes the tool's G-code offset off before it moves there.

### 5. Add the Hook

A hook is a macro INDX calls on one of its events. This one prints a line after each tool change.

1. Add the hook's macro:

    ```ini
    [gcode_macro _WIPE_PAD_DONE]
    description: Wipe pad: a console line after each tool change (on_change_done hook; never moves)
    gcode:
        RESPOND MSG="Wipe pad: T{params.FROM|default(-1)} to T{params.TO|default(-1)} took {params.SECONDS|default(0)} s"
    ```

2. Add this line to the `[indx_extension wipe_pad]` section:

    ```ini
    on_change_done: _WIPE_PAD_DONE
    ```

`change_done` is sent inside the tool change. The hook must not move the head or the extruder there, and INDX stops if it does.

### 6. Install and Restart

1. Save the file.
2. Restart Klipper (`FIRMWARE_RESTART` or the restart button).
3. Check the console. A mistake in a `setting_` or `[indx_station]` line stops Klipper at start with the option named.
4. Run `INDX_STATUS`. Its Extensions row lists `wipe_pad 0.1.0`.

### 7. Set It Up and Try It

1. Home, and pick up a tool. Leave the nozzle cold.
2. Jog the nozzle over the middle of the pad: out on the clearance line first, then straight in Y.
3. Run `WIPE_PAD_SET`.
4. Jog straight back out in Y to the clearance line.
5. Run `WIPE_PAD` once from the console, cold (no `TEMP=`), and watch it. INDX does not check the zone for a call you make yourself.
6. Start a print with tool changes. Watch the first tool changes above the first layer.

### The Whole File

```ini
[indx_extension wipe_pad]
version: 0.1.0
api: 1
description: Wipe pad station (example)
saved: wipe_pad_x, wipe_pad_y
settings_macro: _WIPE_PAD
setting_passes: Wipe strokes | int | 1 | 10 | Back-and-forth strokes over the pad after each pickup in a print.
on_change_done: _WIPE_PAD_DONE

[indx_station wipe_pad]
extension: wipe_pad
when: after_pickup
command: WIPE_PAD
purge: True
moves_z: False
enabled_by: _WIPE_PAD.enabled
ready_when: wipe_pad_y
origin: wipe_pad_x, wipe_pad_y
zone: -15, -3, 15, 3
return: clearance

[gcode_macro _WIPE_PAD]
description: Wipe pad values (INDX_SETTING MACRO=_WIPE_PAD)
variable_enabled: True
variable_passes: 3
variable_stroke: 10.0
gcode:

[gcode_macro WIPE_PAD]
description: Wipe pad station: heat, wipe over the pad, back to the dock clearance line
gcode:
    {% set sv = printer.save_variables.variables %}
    {% set cfg = printer["gcode_macro _WIPE_PAD"] %}
    {% set clr = printer.indx_api.clearance_y %}
    {% if clr is none %}
        {action_raise_error("WIPE_PAD: the dock clearance line is not known yet. Nothing moved.")}
    {% endif %}
    {% set x = sv.wipe_pad_x|float %}
    {% set y = sv.wipe_pad_y|float %}
    {% set w = cfg.stroke|float %}
    {% set back = clr|float - printer.gcode_move.homing_origin.y|float %}
    {% if params.TEMP|default(0)|float > 0 %}
        M109 S{params.TEMP|float}
    {% endif %}
    SAVE_GCODE_STATE NAME=wipe_pad
    G90
    G1 X{x} F6000
    G1 Y{y} F3000
    {% for i in range(cfg.passes|int) %}
        G1 X{x - w} F3000
        G1 X{x + w} F3000
    {% endfor %}
    G1 X{x} F3000
    G1 Y{back} F3000
    RESTORE_GCODE_STATE NAME=wipe_pad

[gcode_macro WIPE_PAD_SET]
description: Save the middle of the wipe pad: the nozzle of the tool on the head over it, X and Y homed
gcode:
    {% if "xy" not in printer.toolhead.homed_axes %}
        {action_raise_error("WIPE_PAD_SET: home X and Y first. Nothing saved.")}
    {% endif %}
    {% set p = printer.gcode_move.gcode_position %}
    SAVE_VARIABLE VARIABLE=wipe_pad_x VALUE={"%.2f" % p.x}
    SAVE_VARIABLE VARIABLE=wipe_pad_y VALUE={"%.2f" % p.y}
    RESPOND MSG="Wipe pad saved at X{"%.2f" % p.x} Y{"%.2f" % p.y}"

[gcode_macro _WIPE_PAD_DONE]
description: Wipe pad: a console line after each tool change (on_change_done hook; never moves)
gcode:
    RESPOND MSG="Wipe pad: T{params.FROM|default(-1)} to T{params.TO|default(-1)} took {params.SECONDS|default(0)} s"
```

## Installing and Removing

- **Install:** put the extension's cfg in `~/printer_data/config/indx/ext/`, as a file or a link to your own checkout, then restart Klipper. The prime bucket's `install.sh` makes such a link.
- **Remove:** delete the file or the link, then restart Klipper.
- **INDX Macros:** INDX Macros has no INDX modules, so Klipper does not start with an `[indx_extension]` or `[indx_station]` section. `install.sh --macros-only` clears `ext/` of them and says what it did: it removes each link to an INDX extension or to a file with such a section (what the link pointed at stays), renames each file of your own that has such a section to `<name>.full-install` (`<name>.full-install.2` and on when that name is taken, keeping the one there), and leaves your other files and links alone. After going back to the full install, link the extensions again and rename your files back.
- **Settings after removal:** the values changed in the interface stay in `indx_settings` (variables.cfg). At start INDX skips them with one console line. They apply again when the extension comes back.
- **Settings after an update:** at every start INDX checks each kept value against the kind, range and choices your extension declares now. A value that no longer fits goes back to the macro's default, is no longer kept, and the console says so in one line. To let old values through a narrower list of choices, keep them with the `~` form.
- **Where to publish:** an extension lives in its own repository. Tell users to link its cfg into `ext/`.

## Reference: `[indx_extension <name>]`

One section per extension. The name is the part after `indx_extension`. **Stable**, except where marked.

### Registration Options

| Option | Default | What it does |
|---|---|---|
| `version` | required | Your extension's version, shown in `INDX_STATUS`, the INDX Suite interface and the support log. |
| `api` | 1 | The extension API level the file was written for. Newer than INDX's: Klipper does not start. Older: a console note at each start. |
| `url` | empty | Where the extension comes from. |
| `description` | empty | One line. |
| `role` | `extension` | `extension`, or `tool_manager` for a project that drives INDX from above ([Tool Manager Options](#tool-manager-options)). Any other word runs as `extension`, with a console note. |
| `saved` | empty | The saved variables the extension owns, comma separated. Shown with it in its status. |
| `on_<event>` | none | A macro INDX calls on that event ([Events and Hooks](#events-and-hooks)). A name that is not an INDX event gets a console line at start and is never called. |

At every Klipper start INDX writes each extension's name, version, API level and stations to the support log (an `extension` event line). `INDX_STATUS` lists each extension with its stations and what INDX calls each one for.

### Setup Step Options

One optional step in INDX's setup guide. It shows in `INDX_SETUP`, `INDX_STATUS` and the Setup tab of the INDX Suite interface. It is optional: it is never counted as missing setup and never offered as the next step on its own.

| Option | What it does |
|---|---|
| `setup_key` | The step's key. Required for a step. A key already in the setup steps (INDX's or another extension's) is ignored with an error line. |
| `setup_label` | The step's title. Required for a step. |
| `setup_cmd` | The command that starts it. Required for a step. |
| `setup_needs` | What it needs, shown with the step. |
| `setup_moves` | What moves. |
| `setup_time` | How long it takes. |
| `setup_hand` | What the user does by hand. |
| `setup_done` | The saved variable that marks it done: `var=value`, or `var` alone (done when it exists). |
| `setup_todo` | The status line while it is not done. Default: the label, "not done (optional, ...)" and the command. |

### Settings Options

| Option | What it does |
|---|---|
| `settings_macro` | The `[gcode_macro]` whose variables the settings change. Required with `setting_` lines. |
| `settings_tab` | The card's title in Settings, Extensions. Default: the extension's name with spaces for underscores and a capital first letter. |
| `settings_note` | One short line under the card's title, for example where the extension comes from and its credits. |
| `setting_<var>` | One setting: `<label> \| <kind> \| <min> \| <max> \| <help>` ([Setting Kinds](#setting-kinds)). |

How settings work:

- `variable_<var>` must exist in the settings macro, and its configured value must fit the kind and the range. Otherwise Klipper does not start, with the option named.
- `settings_macro`, `settings_tab` and `settings_note` need at least one `setting_` line.
- The interface lists the settings in the order written.
- A change is applied at once with `INDX_SETTING MACRO=<settings_macro> VAR=<var> VALUE=<value>` and kept in `indx_settings` (variables.cfg). `RESET=1` goes back to your cfg's value. `RESET_ALL=1` covers them too. Your cfg stays the default and is never rewritten.
- Use the `settings_macro` name exactly as written in `INDX_SETTING`. `VAR` is not case sensitive.
- Two extensions cannot declare the same setting: Klipper does not start.
- A setting INDX itself offers cannot be declared by an extension: Klipper does not start, and the error names the setting and the extension.
- Fields after the fifth join the help text. `#` and `;` start a comment in a Klipper config, so they cannot appear in a label or help text. Put the unit in the label.
- The interface shows the value the macro holds now, so read the variable each time your macro runs.

### Setting Kinds

| Kind | Min and max | The variable holds | The interface shows |
|---|---|---|---|
| `number` | required | any number | a number field |
| `int` | required | a whole number | a number field, steps of 1 |
| `bool` | leave empty | `True` or `False` | On or Off |
| `percent` | in %, default 0 and 100 | 0 to 1 | 0 to 100 %. `INDX_SETTING` takes the value as 0 to 1. |
| `choice:a,b,c` | leave empty | one of the values | a list |

An old choice that is no longer offered: write it with a `~` in front (`choice:normal,mirrored,~turned`). A configured or kept old value is still taken, the list no longer offers it, and the interface shows it as "no longer offered". Use this when a new version drops a value, so a value a user kept does not stop working.

### Tool Manager Options

**May change.** A tool manager is a project that sits above INDX and decides when tools change, for example a filament system with its own lanes. At most one can be registered: Klipper does not start with two. Only a tool manager may set these options; a plain extension that sets one does not start.

| Option | Default | What it does |
|---|---|---|
| `owns_tool_commands` | False | True: INDX's stock `T<n>` refuse (the manager defines `T<n>`), INDX does not set the `T<n>` active flags, and `INDX_PRINT_START` needs `DOCKS=<n,n,...>`. |
| `owns_temp_commands` | False | True: INDX does not register `M104`/`M109`. The manager's own call `INDX_SET_TEMP`. |
| `spoolman_link` | `on` | `off`: INDX never sets Spoolman's active spool. |

The commands a tool manager calls (`INDX_CHANGE_TOOL`, `INDX_PARK_TOOL`, `INDX_SET_TEMP`, `INDX_FILAMENT_STATE`, `INDX_SET_TOOL_MATERIAL`) are in [api.md](api.md#tool-manager-commands). With a tool manager registered, INDX unsyncs every stepper synced to the extruder before each latch move and syncs it back after.

## Reference: `[indx_station <name>]`

A station is a place INDX calls at a defined point of its own flow. Only what the prime bucket needed is built: one point (`after_pickup`), one return (`clearance`). More may be added; what is here stays.

**Stable:** the options below, the readiness rule, the zone check, the return check and which call has which: Klipper checks a station against them at start, and tests hold INDX's calls to them. **May change:** what a purge station must do, below.

### Station Options

> **EXPERIMENTAL: `rotation_by` 90 and 270 (the prime bucket's `rotation`) have never run on a printer.** A station turned 90 or 270 stands at an X end at nozzle height, and the known collision risks are listed in the prime bucket's [warning](../extensions/prime_bucket/README.md#turned-90-or-270-degrees): the xy_dual_stall reference touch and its retry, a station on the machine with its guards off, fixed positions not checked against its X band, a head left beside it after a restart, and a skirt or brim outside the objects. Watch the first runs at low speed, with a hand on the emergency stop. Without `rotation_by` or at 0 nothing changes.

| Option | Default | What it does |
|---|---|---|
| `extension` | empty | The `[indx_extension]` it belongs to. `INDX_STATUS` and the support log list the station under it, with what INDX calls it for. Write it always: without it, or naming an `[indx_extension]` that is not there, the station still runs, `INDX_STATUS` lists it without an extension, and a line at start says what to add. |
| `when` | required | `after_pickup`, the only value. |
| `command` | required | The macro INDX calls for the tool change purge and the G28 unfreeze. |
| `purge` | False | True: the station takes the tool change purge in a print ([Where INDX Calls a Station](#where-indx-calls-a-station)). |
| `first_layer` | False | True: on the first layer too, in place of INDX's first-layer re-prime on the bed. |
| `unfreeze` | False | True: G28 may push a frozen reference tool past the latch release here. Needs `moves_z: False`. |
| `clean_param` | empty | A parameter name of `command` that asks for a scrub after the purge (`<NAME>=1`). The G28 unfreeze passes it. |
| `moves_z` | True | False: the station never moves Z. |
| `enabled_by` | empty | `<gcode_macro>.<variable>` that switches the station on. Missing macro: off. |
| `ready_when` | empty | A saved variable that marks the station ready: `var=value`, or `var` alone (ready when it exists). |
| `origin` | empty | Two saved variables (x, y) the zone is relative to. Empty: the zone is absolute. |
| `zone` | required | `x_min, y_min, x_max, y_max` in mm: where the nozzle goes ([The Zone Check](#the-zone-check)). |
| `orientation_by` | empty | `<gcode_macro>.<variable>` holding `normal` or `mirrored`. Mirrored negates the zone's X. An old value `turned` counts as `normal`. |
| `rotation_by` | `<orientation_by's macro>.rotation` | Needs `orientation_by`. Leave it out to use the `rotation` variable of the orientation's macro (0 where it has none), so the section also loads with an `indx_station.py` from before this option. `<gcode_macro>.<variable>` holding 0, 90 or 270. 0: the zone turned by the dock side only, as before. 90 or 270: the zone turned that much clockwise, seen from above, about the origin, not added to the dock side's turn: 90 for a station at the X min end (its entry facing +X), 270 at the X max end (facing -X). Turned, the station's +u end must face the direction Y homes in, which the module reads from `[stepper_y]` at start (`homing_positive_dir`, else `position_endstop`; the status has it as `home`); the other body, an unknown homing direction and 180 make the station's `frame_error` say why. |
| `return` | `clearance` | `clearance`, the only value: the station hands the head back on the print side of the dock clearance line, on it or (a station turned 90 or 270) at its own entry start in front of it. |
| `load_enter`, `load_leave` | empty | Both or neither. `INDX_LOAD` primes at the station: `load_enter TOOL=<n>` takes the head in, `load_leave TOOL=<n>` takes it back out. |
| `cool_enter`, `cool_leave` | empty | Both or neither. Park cooling at this station: `cool_enter TOOL=<n>` takes the head from the clearance line to its cooling point, `cool_leave TOOL=<n>` takes it back. Neither may extrude. Without them INDX cools on the clearance line in front of the station. |
| `guard` | empty | A macro `_INDX_TO_LANE` calls, without parameters, before every travel that may start at a dock or a station. It raises an error when the head is inside the station where that move would hit its frame. It moves only to take the head out of the X band a station turned 90 or 270 claims (straight along X to the band's edge, from beside the station); otherwise it must not move. G28 also calls it, before anything moves when X and Y are known (`HOME=1`), right before X homes (`HOME=X`) and right after (`HOME=OUT`): there it may take the head out of the station through its opening or out of its band, move Y to where X can home clear of it, raise, or do nothing. |
| `print_start` | empty | A macro the print start calls before anything heats, with `CHANGES=` (the print's tool changes, -1 unknown) and `WIPE_TOWER=` (1, 0, or -1 not given). It may stop the print. |

**Ready** means `enabled_by` is on, `ready_when` holds and both `origin` values are saved. It is one rule for every call ([Where INDX Calls a Station](#where-indx-calls-a-station)). `printer["indx_station <name>"]` has it as `ready`, and `why` says what is missing. A station that is not ready is skipped from the start of a print, so it never stops a print halfway for being uncalibrated.

`printing_only`, `every` and `z_min` do nothing: nothing ever acted on them. A section that still sets one starts as before, with a line at start naming the station and the option, which can be removed.

### Where INDX Calls a Station

One station per service: Klipper does not start with two stations that both offer the tool change purge, the G28 unfreeze or the load spot, and the error names both. Every `guard` and every `print_start` is called. INDX notes the stations 0.7 s after a restart.

| Service | When | Called as | Needs |
|---|---|---|---|
| Tool change purge (`purge: True`) | A tool change in a print through `PRINT_TOOLCHANGE`, above the first layer (on it too with `first_layer: True`). Not for a tool already on the head, a tool without heating, or a spool join. | `<command> TEMP=<t> RETRACT=<mm> FLEX=<0/1>`, with `PURGE=` and `MAXVOL=` when the slicer passes them | the station ready |
| G28 unfreeze (`unfreeze: True`) | G28 finds the reference tool's latch short of its release | `<command> TEMP=<t> REFILL=0 PURGE=<mm3>`, plus `<clean_param>=1` | the station ready |
| Load (`load_enter`) | `INDX_LOAD`, homed (the reference tool loads over its purge lane slot instead while INDX's reference tool clean is on) | `load_enter TOOL=<n>`, after the load `load_leave TOOL=<n>` | the station ready |
| Park cooling (`cool_enter`) | A park with park cooling set to a station ([park-cool.md](park-cool.md)) | `cool_enter TOOL=<n>`, the wait, `cool_leave TOOL=<n>` | the station ready |
| Lane guard (`guard`) | Before a travel that may start at a dock or a station; G28 (X and Y known; around the X homing) | `<guard>`; `<guard> HOME=1`, `HOME=X`, `HOME=OUT` | always |
| Print start (`print_start`) | `INDX_PRINT_START`, before anything heats | `<print_start> CHANGES=<n> WIPE_TOWER=<n>` | always |

At the tool change purge the tool is picked up cold. The station heats it with `M109` or `INDX_SET_TEMP` (INDX's heat rules apply) and must leave it at `TEMP` when it hands the head back: INDX pushes the refill back on its way out.

### The Zone Check

Before each purge, unfreeze, `load_enter` and `cool_enter` call, INDX checks the zone. A failed check stops through INDX's stop path with the reason, before anything moves.

1. The zone is in mm, in the G-code coordinates of the tool on the head. With `origin` it is relative to the two saved values.
2. With `orientation_by` set to `mirrored`, X is negated. With `orientation_by` set and the docks at +Y (`dock_dir` 1), the zone is also turned 180 degrees about the origin. With `rotation_by` it is then turned 90 or 270 degrees clockwise, which swaps its X and Y extents. Write the zone for the normal orientation with the docks at -Y. A variable `outline` (four numbers, in zone terms) in the orientation's macro is the station's whole outline: turned the same way it is `outline_xy`, for the station's own checks. A variable `entry_xy` there (`[X, Y, origin along the line, origin across it, frame name, face_clear]`, set by the station once its own checks passed) is where park cooling cools at a station turned 90 or 270: along the clearance line to its X, along Y to it and back. Without one, or with one for another origin, frame or `face_clear` (the orientation macro's variable of that name, where it has one), park cooling cools in the dock. A station turned 90 or 270 stands at an X end at nozzle height and claims the whole X band from there out to that end, over the full Y travel: `band_x` in its status (`[x_lo, x_hi]`, the far side 1e6 out; from the checked `entry_xy`, else the zone's entry-side edge; calibrated, switched on or not), with `band_margin` (the orientation macro's `claim_margin`). G28's premove and the purge lane keep out of it; the stations' names are in `_INDX_STATIONS.bands`. `printer["indx_station <name>"]` has the zone so turned as `zone_xy` and the station's frame as `frame` (its name, and which printer axis and sign each of the station's own axes runs along).
3. INDX adds the tool's G-code offset, which gives carriage positions.
4. The zone must lie inside the axis limits.
5. The zone must not reach past any dock's activation line within 22 mm in X of that dock. A station may sit in the dock row between docks.
6. An origin that is not saved yet fails the check.

### The Return Check

After each purge, unfreeze, `load_leave` and `cool_leave` call, INDX checks the head's Y. When the head is behind the dock clearance line (on the dock side) by more than 0.01 mm, INDX stops where it is. INDX's own move back starts from where the station left the head: on the clearance line, or anywhere on the print side of it (a station turned 90 or 270 leaves the head at its entry start).

### Which Call Has Which Check

Every visit into a station is bracketed the same way: the zone check before the station's first macro runs, the return check after its last one. Both only read positions and saved values: they add no move and no wait to a tool change.

| Visit | Zone check before | Return check after | Between |
|---|---|---|---|
| Tool change purge | `command` | `command` | nothing |
| G28 unfreeze | `command` | `command` | nothing |
| Load | `load_enter` | `load_leave` | INDX's load purge at the station, with the head inside it |
| Park cooling | `cool_enter` | `cool_leave` | the cooling wait, with the head at the cooling point |
| Park cooling without `cool_enter` | none: INDX's own move to the clearance line, no station macro runs | none | |
| `guard` | none | none | |
| `print_start` | none | none | |

A `guard` and a `print_start` macro only check: they must not move. They get no checks because the head may be anywhere when they run, behind the clearance line too, so a return check there would stop a printer that is fine. A station's own resume after it held a print (the prime bucket's) is not part of the extension API and is not bracketed either.

### What a Purge Station Must Do

**May change.** These rules come from how `PRINT_TOOLCHANGE` treats the station today.

1. Heat the tool to `TEMP` (it arrives cold).
2. Purge, wipe or clean inside the zone.
3. Retract and record through `INDX_RETRACT` ([Station Commands](#station-commands)): it tells INDX how far the tool is left retracted. INDX reads that after the call and pushes back the difference to what the slicer expects. A station that records nothing leaves the value INDX had before the call: the park retraction, which INDX pushes back.
4. After a lock, a retraction is not allowed until the extruder has moved forward far enough to take the latch out of mesh. `INDX_RETRACT` skips a retraction that comes too early and records `BASE` instead. Extrude first. `printer.indx_api.latch_guard` says how far is left.
5. Hand the head back on the clearance line, at an X of your own.

## Events and Hooks

**Stable.** INDX sends each event in order and synchronously, two ways: first as the Klipper event `indx:<event>` to Python modules, then to every `on_<event>` macro, in the order the sections load. A macro gets the parameters as `NAME=value`. Parameters without a value are left out. Text values arrive in double quotes, with `;`, `#` and `*` taken out.

Events are sent only on the full install, and only when something listens.

| Event | When | Parameters |
|---|---|---|
| `boot` | INDX has restored its state after a restart | `TOOLS` (dock count), `ACTIVE` (the tool on the head, -1 empty) |
| `before_prime` | First step of `INDX_PRINT_START`, before the print check, the bed heat and G28 | `DOCKS` (the docks of the print, always text: `0` or `0,1,2`, also for one dock), `FIRST` (the first one) |
| `before_change` | A tool change, park or G28 reference tool fetch was asked for, nothing has moved | `FROM` (-1 empty), `TO` (-1 for a park), `PRINTING` (1 in a print) |
| `after_park` | The old tool is in its dock, the park check passed, the head at the clearance line | `TOOL`, `PARK_G` (the park check's load cell change, g) |
| `before_pickup` | In front of the next dock's magnet, after the empty-head reading | `TOOL`, `EMPTY_G` |
| `after_pickup` | The new tool is locked and its seat check passed | `TOOL`, `SEAT_G`, `LOCK_G`, `FROZEN` (1: the lock stopped short of the release) |
| `before_return` | `PRINT_TOOLCHANGE` only: the change is done, before the move back up | `TOOL`, `X`, `Y` (the head now), `Z` (where INDX returns) |
| `change_done` | The outermost change is complete. Not after a stop. | `FROM`, `TO`, `SECONDS` |
| `stop` | Any INDX stop, or a hook that stopped INDX | `REASON`, `TOOL`, `SOURCE` (`indx` or the hook), `CHECK` |
| `pause` | A print paused by INDX (after `stop`, or by the clog watch) | `TOOL`, `REASON` |
| `resume` | After INDX's own resume check passed | `TOOL`, `REASON` when there is one, `REDONE` (1: this RESUME redid a held tool change), with `REDONE=1` also `FROM` and `TO` |
| `tool_state` | The tool on the head changed | `TOOL`, `STATE`, `ACTIVE` |
| `dock_state` | A dock switch changed (with `[indx_dock_sensor]`) | `DOCK`, `PRESENT` (1 or 0) |
| `heating` | The target or ready state of the nozzle changed through INDX's commands | `TOOL`, `TARGET`, `READY` |
| `filament_state` | A tool's loaded state changed | `TOOL`, `LOADED` |
| `notify` | INDX raised a notification | `LEVEL` (`stop`, `warn` or `info`), `TITLE`, `MSG` |

`STATE` is one of `docked`, `on_head`, `heating`, `ready` (within 5 C of the target), `frozen` and `attention`.

### Hook Rules

1. A change command inside another (`PRINT_TOOLCHANGE` calling a tool change) gives one `before_change` and one `change_done`, for the outermost.
2. `tool_state`, `heating`, `filament_state`, `notify` and `dock_state` sent during a tool change are held, then delivered in order at the change's next event, with the head at rest out of the dock. A hook never runs inside a latch move.
3. During a tool change, G28 and the `stop` event, a hook must not move the head or the extruder. INDX keeps the G-code state around the hook and compares the commanded position before and after it. A move stops INDX. `INDX_CHANGE_TOOL` and `INDX_PARK_TOOL` from such a hook are refused before anything moves, a `stop` hook included.
4. A hook that waits (`G4`, `M400`, `M109`) holds INDX at that point. Inside a tool change that makes every tool change slower: do not wait there.
5. `before_prime` and `boot` are not inside a change. A hook may move and wait there, for example to load lanes at `before_prime`. `pause` and `resume` are not checked for moves either, but the head may be anywhere then, even near the docks: do not move it there.
6. A hook that raises an error stops INDX through its stop path, with the hook named as the stop's `SOURCE`. A hook that fails on the `stop` event is reported and the stop goes on.
7. A hook may cause more events, at most four deep.
8. A tool change that dies on a Klipper error (not INDX's stop) drops the events it held. Listeners of `tool_state` then get one `tool_state` from the saved state.

### Python Modules

A Klipper module registers for an event at its start, before `klippy:ready`:

```python
def load_config(config):
    return MyModule(config)

class MyModule:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.printer.register_event_handler("indx:change_done", self._done)

    def _done(self, params):
        # params: a dict, for example {"FROM": 0, "TO": 2, "SECONDS": 14.2}
        pass
```

- The handler gets a copy of the parameters as a dict.
- Return quickly. Never wait for moves and never run G-code from a handler: `tool_state` after a failed change can arrive while Klipper handles that error.
- A handler that raises stops INDX like a macro hook.
- Your module still needs an `[indx_extension]` section, so INDX lists it.

### Station Commands

**Stable.** Commands for a station's own macros.

| Command | Parameters | What it does |
|---|---|---|
| `INDX_RETRACT` | `E=<mm>` `[F=<mm/min>]` `[TOTAL=<mm>]` `[BASE=<mm>]` `[DONE=1]` | Retracts the tool on the head by `E` at `F` (default 2100) through INDX's latch guard, then records how far the tool is left retracted: `TOTAL` when the retraction ran, `BASE` (default 0) when the guard skipped it. Without `TOTAL` nothing is recorded. `E=0 TOTAL=<mm>` records only. `DONE=1`: the station already retracted `E` itself right behind its purge, so `INDX_RETRACT` only checks and records. An `E` of 0 or less retracts nothing. A value that is not a number is refused before anything moves. |

The record is the saved variable `t<n>_retracted`. Writing it with `SAVE_VARIABLE` still works, but `INDX_RETRACT` is the way to do it: it keeps the latch guard.

## Stopping From an Extension

**Stable.** `INDX_EXT_STOP EXT=<name> MSG=<why>` stops through INDX's own stop path: the heater off, the `stop` event, `printer.indx_api.stop` and the support log. `EXT` is the name of your `[indx_extension]`. The message reads `Extension <name>: <why>`, and the stop's `source` is `the extension <name>`. It is never refused: a name that is not registered still stops, and the message says so. The rest of the macro that called it does not run.

- In a station, a guard or a `print_start` macro: call `INDX_EXT_STOP` before anything moves. INDX does not wrap a station call in its stop path. Put the full reason in a `RESPOND TYPE=error` line first when it is long, and keep `MSG` short.
- In a hook: `INDX_EXT_STOP` works, or raise an error (`{action_raise_error("...")}` in a macro, an exception in Python). Either way INDX stops once.
- The prime bucket also holds a print itself after a failed visit, through inner macros of INDX. That hold is not part of the extension API.

## The Prime Bucket's Inner Names

The prime bucket came before this interface, and it still reaches into INDX where the interface has nothing yet: its hold and resume after a failed visit, its dialogs and progress lines, the setup guide, the way to the clearance line, the refill after a visit and a tool change's speed limits. It no longer calls `_INDX_RETRACT` or `_INDX_RAISE`: it uses `INDX_RETRACT` and `INDX_EXT_STOP`.

The names below are **Internal**. They change without a note, and another extension must not call, read or set them. Use `printer.indx_api` and the commands on this page and in [api.md](api.md) instead.

- Macros it calls: `_INDX_TO_LANE`, `_INDX_STATION_CHECK`, `_PRINT_TOOLCHANGE_PUSH`, `_INDX_PAUSE_PARK`, `_INDX_PROMPT`, `_INDX_PROMPT_END`, `_INDX_PROGRESS`, `_INDX_LATER`, `_INDX_GUIDE_LATER`, `_INDX_RUNNING`, `_INDX_GATE`, `_INDX_MODE_LIMITS`, `_INDX_PA_SET`, `_INDX_BUILD_TOOLS`, `_INDX_HOLD_E` and `_INDX_HAND_BACK` (the print's E and M82/M83 at its hold, given back at its resume).
- Macro variables it reads or sets: `TOOL_POSITIONS`, `_INDX_CFG`, `_INDX_CFG_TC`, `_INDX_CFG_HOME`, `_INDX_RESUME_HOOK` (`station_resume`, its own RESUME), `_INDX_PAUSE_STATES`, `_INDX_PROGRESS`, `_PICKUP_SEAT_FAIL`, `PRIME_GRID`, `PRINT_TOOLCHANGE` (`push_keep`), `_PRIME_SETTINGS`, `_TOOLCHANGE_VARS`, `_INDX_LOCK_MARK`, `_INDX_PARK_CHECK`, `_INDX_TC_FEED`, `_INDX_CONSOLE`, `CALIBRATE_LOAD_CELL_APPLY`, `_INDX_STATIONS` (`dock_half_width`), for a turned station's dock checks.
- INDX's saved variables it reads: `active_tool`, `lock_clear_e`, `lock_short`, `t<n>_retracted`, `t<n>_material`, `t<n>_fil_density`, `t<n>_purge_extra_mm`.

## What the Core Checks

- At start: the API level, the setting lines against the macro's variables, one tool manager at most, the tool manager options only for a tool manager, the station options (`unfreeze` needs `moves_z: False`, `load_` and `cool_` in pairs, the zone in order, one station per service; a line for an `extension` that is missing or not registered, and for `printing_only`, `every` or `z_min`, which do nothing).
- Before each station call: the zone against the axis limits and every dock ([The Zone Check](#the-zone-check)).
- After each station call: the head on the print side of the clearance line, or on it ([The Return Check](#the-return-check)).
- Each hook inside a tool change: no move, and no `INDX_CHANGE_TOOL` or `INDX_PARK_TOOL`.
- At start: no extension setting is one of INDX's own, and no two extensions declare the same one.
- At each `INDX_SETTING`: the value against the declared kind and range.
- At start: each kept extension setting against the declared kind, range and choices ([Installing and Removing](#installing-and-removing)).

## Not Checked by INDX

What an extension author must take care of, because INDX does not:

- Where the station moves between the zone check and the return check. The zone check covers the zone's box, not the path or the moves.
- Z in general. `moves_z: False` is only required for `unfreeze`.
- A call you make yourself, from the console or your own macro: no zone or return check.
- A macro whose name starts with `_` and whose description starts with `Inner - ` has its G-code left out of Klipper's configfile status, as INDX does for its own (it still runs as written). Do not start your descriptions that way.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
