# INDX extension API: printer.indx_api and the INDX events
#
# Stage 1 of the extension API (internal/extension-api.md, sections 3 and 7):
# read-only status and events. Nothing here moves, waits or changes INDX
# state; INDX's macros keep writing their own state (save_variables, macro
# variables) and this module only reads it. One exception lives at the end
# of this file: the latch at rest (IdleLatch) runs INDX's latch close macro
# when the printer is idle with the head empty.
#
#   [indx_api]                     (macros/indx_ext_api.cfg; also loaded by
#                                   any [indx_extension] section)
#   trim_macro_text: True          the G-code text of INDX's hidden macros
#                                  left out of printer.configfile's status
#                                  (trim_config_status, end of this file);
#                                  False keeps it. Read at the start
#   hold_status_in_homing: True    a full status asked for in a homing or
#                                  probing move waits for the move to end
#                                  (StatusHold, end of this file); False
#                                  answers at once. Read at the start
#
# Status (printer.indx_api, get_status()):
#   api              the extension API version: changes only when something
#                    is removed or changes meaning
#   api_minor        goes up when something is added (1: the resume event's
#                    REDONE, FROM, TO and the tool_state after a failed
#                    change [EL-API-010]; 2: screen [EL-API-011]; 3: the
#                    screen's codes, error, running and last_result, the
#                    set_spool and set_material actions, each tool's spool
#                    [EL-API-012]; 4: INDX_RETRACT and INDX_EXT_STOP, a
#                    station's ready, why and services, an extension's
#                    stations)
#   active_tool      dock of the tool on the head, -1 empty, None unknown (before
#                    INDX has restored its state after a restart, or after a tool
#                    change that a restart cut off: INDX_SEAT_TOOL_BY_HAND,
#                    INDX_RELEASE_TOOL_BY_HAND or INDX_FORGET_TOOL settle it)
#   changing         a CHANGE_TOOL is between its start and its end
#   tool_count, no_heat_tools, clearance_y
#   tools[n]         state (docked, on_head, heating, ready, frozen, attention),
#                    loaded, material, color, nozzle, dock_present (the dock's
#                    switch from [indx_dock_sensor]: True, False, or None
#                    without a dock sensor or a usable switch for that dock),
#                    spool_id (the saved t<n>_spool, INDX_SET_SPOOL; None for
#                    0 or none) and spool ({tracker, id}: id the same as a
#                    string, tracker "spoolman" while INDX tells Spoolman the
#                    active spool (_INDX_TOOLS spool_sync spoolman and no tool
#                    manager with spoolman_link: off), else None; None
#                    without a spool) [EL-API-012]
#   last_park        the last park check: tool, change_g, ok (against the limit
#                    it used: min_change_g, the same for every dock,
#                    _INDX_PARK_CHECK last_limit_g); each park check also goes
#                    to the support log as a "park" event (_INDX_PARK_LOG)
#   last_pickup      the last checked pickup: tool, ok, seat_g, lock_g, lock_short,
#                    ambiguous, frozen, reason
#   latch_guard      after a lock: left_mm (forward extruder motion still
#                    needed before a retraction is allowed; 0 clear or no
#                    lock; null unknown), clear_mm (the clear_e in force),
#                    enforced (INDX's retract guard module holds retractions
#                    back itself). The retract guard's rule (_latch_guard)
#                    [EL-API-010]
#   stop             the last stop: reason, source, check, tool, time
#   modes            who owns T<n> (indx, tool_manager), M104/M109 (indx,
#                    tool_manager, printer_cfg) and Spoolman (indx, off)
#   tool_manager     the registered tool manager's name, or None (stage 3).
#                    While one is registered the command INDX_TOOL_MANAGER
#                    exists (it says who it is): what a screen config or
#                    anything else that only sees command names can test
#                    for [EL-API-008]
#   filament_presets the names of INDX's filament presets, sorted: what
#                    INDX_FILAMENT_STATE TYPE= and INDX_SET_TOOL_MATERIAL
#                    take for a material INDX knows (LOAD_FILAMENT's
#                    filament_presets, INDX_FILAMENT_PRESET) [EL-API-008]
#   severity         each check's severity, pause or warn: the load cell checks
#                    (park, seat, lock) always pause; the dock sensor checks
#                    (dock_*) only with [indx_dock_sensor], which keeps their
#                    levels. INDX_SET_SEVERITY CHECK= LEVEL= is the one command
#                    that sets them (logged in the support log)
#   dock_sensors     True with an [indx_dock_sensor] section
#   return_none      an INDX_CHANGE_TOOL RETURN=none is running
#   latch_sync       latch moves unsync the steppers synced to the extruder
#   commands         the public tool manager commands and their API level
#   extensions       the registered extensions (name, version, api, role, hooks,
#                    settings_tab, settings_note (one line for its card, or None)
#                    and settings: each setting's macro, var, label,
#                    type, min, max, choices, help and default, the configured
#                    value; indx_extension.py)
#   settings         the extension settings INDX_SETTING accepts, "MACRO.var" ->
#                    the rule in _INDX_SETTINGS.allowed's form (num/int [min, max],
#                    bool, choice [values]); INDX's own allowed list wins on a clash
#   hooked           True when anything listens to an INDX event (an on_<event>
#                    macro or a Python handler for "indx:<event>"); the macros
#                    render their event lines only then
#   events           the INDX event names
#   screen           what a touch screen reads and sends (API 1.2), built
#                    from its own few reads, never the whole status
#                    (_screen) [EL-API-011]: seat_suspect (-1 none),
#                    docks_calibrated (every dock INDX drives into),
#                    latch (locked, open), speed_mode and speed_modes,
#                    toolchange_count, offsets (per tool x, y, z),
#                    global_z_offset, homed (x, y and z), printing (a
#                    print running or paused), each None when it cannot be
#                    read; actions: name -> cmd (a G-code line with {tool},
#                    {type}, {temp} or {mode}), confirmed (the line that
#                    skips INDX's own question, for a screen that asked
#                    itself; None where there is none), params, allowed and
#                    why (hints for the clear cases: the command decides),
#                    per_tool and tools (the tools that differ), modes for
#                    speed. An action this install cannot run is left out.
#                    API 1.3 [EL-API-012]: code next to every why (one
#                    SCREEN_CODES name, None with why None); error {active,
#                    message, type}: a tool that may be half on the head,
#                    then a change a restart cut off, then a print an INDX
#                    stop paused and nothing resumed since (_stop_error);
#                    running {action, since} and last_result {action, ok,
#                    message, time} of a long action (heater_cal, fan_cal:
#                    _INDX_ACTION_START and _INDX_ACTION_END from the macros,
#                    a command error or a shutdown ends it, in memory);
#                    actions set_spool and set_material
#
# PAUSE: a client PAUSE macro parks with one diagonal move to a fixed point,
# which can lie in the dock zone (behind TOOL_POSITIONS clearance_y, where the
# docks and stations hang) [EL-API-001]. At klippy:ready INDX wraps PAUSE:
# when the printer's own PAUSE would park in or within
# _INDX_PAUSE_PARK.min_clear of the dock zone (its G-code rendered, nested
# macros followed, every absolute G0/G1 Y read), or the head is behind the
# clearance line, the pause runs as _INDX_SAFE_PAUSE (the base PAUSE, then
# _INDX_PAUSE_PARK: out to the clearance line, then only on the bed side).
# Otherwise the printer's own PAUSE runs unchanged.
# _INDX_PAUSE_CHECK reports the verdict (start, print start, INDX_STATUS).
# _INDX_PAUSE_PARK.guard False turns the wrapper's choice off.
#
# QUAD_GANTRY_LEVEL and Z_TILT_ADJUST: wrapped the same way [EL-CAL-025].
# With the nozzle camera noted on the bed (cam_on_bed 1) a levelling whose
# travel is lower than the camera stops before it moves
# (_INDX_CAM_BED_CHECK). Anything else runs as it was registered, a macro
# of the printer's own with rename_existing too.
#
# Events: INDX's macros fire them with _INDX_EVENT EVENT=<name> ... at points
# where INDX is at rest between its own steps (never inside a latch move).
# Each event goes out in order and synchronously, first as the Klipper printer
# event "indx:<name>" with a dict of read-only parameters (Python modules
# register with printer.register_event_handler at their start, before
# klippy:ready), then to every registered on_<name> macro in registration
# order, with the same parameters.
#
# _INDX_EVENT adds no move and no wait (no M400, no toolhead.wait_moves) and
# without a listener is not rendered (printer.indx_api.hooked), except for the
# stop record in INDX's stop path. dock_state comes from the dock sensor poll
# (a reactor timer) through post(), so hooks always run in the gcode stream,
# at the fire point: whatever they queue comes after INDX's moves. During a
# tool change or G28 (before_change to change_done, the stop) a hook must not
# move the head or the extruder: INDX keeps the gcode state around the hook
# (SAVE_GCODE_STATE / RESTORE_GCODE_STATE) and compares the commanded position
# before and after it; a move stops through _INDX_RAISE. State events fired
# inside a change (tool_state, heating, filament_state, notify, dock_state)
# are held and delivered, in order, at the change's next fire point, where the
# head is at rest out of the dock. A hook that waits (G4, M400, M109) holds
# INDX at that fire point; it never lands inside a latch move. Python
# handlers must return quickly and never wait for moves.
#
# A hook that raises (a Python handler or a macro) stops through INDX's stop
# path, _INDX_RAISE (heater off where its caller turned it off, state kept, a
# PAUSE in a print where the caller pauses), never M112. A hook failing on
# the stop event itself is reported and the stop goes on.
#
# resume carries REDONE: 1 when this RESUME redid a held tool change
# (_PICKUP_RESUME, which says the head it started from as FROM, and
# _PICKUP_RESUME_END, which says the tool on the head after the redo got
# through as TO), else 0 without FROM and TO [EL-API-010].
#
# A change that dies on a command error outside INDX's stop path
# (gcode:command_error) drops its held state events, and the listeners of
# tool_state get one tool_state built from the saved state at that moment
# instead: Python handlers at once, the on_tool_state macros later (the
# error handler runs inside Klipper's unwinding of the failed command, with
# the G-code mutex held, where no G-code may run), at the next event or
# from a reactor callback under the G-code mutex, whichever comes first.
# One record is kept for that, never a list [EL-API-010].
#
# Stage 3, the tool manager (internal/extension-api.md sections 1 and 2): an
# [indx_extension] with role: tool_manager (at most one) drives INDX from
# above. Everything below is inactive without one, except INDX's own M104 and
# M109, which live here since stage 3 (the rules are INDX_SET_TEMP in
# indx_prime.cfg):
#   M104/M109        registered at klippy:ready as INDX_SET_TEMP ... SRC=M104/M109,
#                    unless the manager owns them (owns_temp_commands) or the
#                    printer's own config has a [gcode_macro M104]/[gcode_macro
#                    M109]. M99104 is always Klipper's own M104 (the extruder's
#                    handler): INDX_SET_TEMP sets the heater through it, so a
#                    manager's M104 that calls INDX_SET_TEMP never loops
#   T<n>             with owns_tool_commands, a T<n> that is still INDX's stock
#                    macro (gcode: CHANGE_TOOL TOOL=n) refuses at klippy:ready:
#                    the manager defines T<n>; INDX never changes tools behind it
#   INDX_CHANGE_TOOL TOOL= [TEMP=] [RETURN=print|none]   and   INDX_PARK_TOOL
#                    the manager's tool change and park (API 1). Refused when
#                    X, Y or Z are not homed (nothing moves, no homing). A
#                    failure goes through INDX's stop path (and pauses a running
#                    print with the base PAUSE) and raises to the caller
#   latch moves      _INDX_LATCH_SYNC MODE=release/restore around every latch
#                    move (_TC_LATCH_MOVE; SG_HOME_E and SG_LOG_MOVE call
#                    latch_release/latch_restore directly): every stepper
#                    synced to the extruder is unsynced first and synced back
#                    after; a failed restore stops through _INDX_RAISE

import logging
import os
import re
import sys
import time


def _status_types():
    # the status a template reads at the cost of what it reads
    # (indx_vars.py, next to this module) [EL-PY-032]
    try:
        from . import indx_vars
    except Exception:
        import importlib.util
        path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "indx_vars.py")
        spec = importlib.util.spec_from_file_location("indx_vars", path)
        indx_vars = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(indx_vars)
    return indx_vars.status_types(), indx_vars.Missing


(_Status, _Lazy), _Missing = _status_types()


def _lock_rule():
    # the retract guard's rule (indx_retract_guard.py lock_open, lock_left),
    # for latch_guard: one rule, never a second version [EL-API-010]. None
    # when it cannot be loaded: latch_guard is then unknown
    try:
        try:
            from . import indx_retract_guard as g
        except Exception:
            import importlib.util
            path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "indx_retract_guard.py")
            spec = importlib.util.spec_from_file_location("indx_retract_guard", path)
            g = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(g)
        return g.lock_open, g.lock_left
    except Exception:
        logging.exception("INDX extension API: the retract guard's rule not loaded")
        return None


_LOCK_RULE = _lock_rule()

API = 1
# Goes up when something is added; API itself only changes when something is
# removed or changes meaning (docs/extension-api-changes.md) [EL-API-010]
API_MINOR = 4
EVENTS = ("boot", "before_change", "after_park", "before_pickup", "after_pickup", "before_return",
          "change_done", "stop", "pause", "resume", "tool_state", "dock_state", "heating",
          "filament_state", "notify", "before_prime")
# before_prime (stage 3): in INDX_PRINT_START before the print check and the
# first pickup (G28's reference tool fetch); not inside a change, hooks may
# move and wait there (a tool manager loads its lanes)
# Held while a change runs and delivered at its next fire point. dock_state
# comes from the dock sensors (indx_dock_sensor.py, through post())
STATE_EVENTS = ("tool_state", "dock_state", "heating", "filament_state", "notify")
# Fired inside a tool change or G28: hooks must not move the head there
CHANGE_EVENTS = ("before_change", "after_park", "before_pickup", "after_pickup", "before_return", "change_done")
READY_BAND = 5.0       # C: INDX's M109 waits to within 5 C of the target
# The public tool manager commands and the API level each one follows: their
# parameters and behavior change only with a new level
COMMANDS = {"INDX_CHANGE_TOOL": 1, "INDX_PARK_TOOL": 1, "INDX_SET_TEMP": 1,
            "INDX_FILAMENT_STATE": 1, "INDX_SET_TOOL_MATERIAL": 1}
# The ones only a tool manager calls (they refuse without one): out of the
# consoles' command lists until one is registered [EL-TC-110]
TM_ONLY = ("INDX_CHANGE_TOOL", "INDX_PARK_TOOL", "INDX_FILAMENT_STATE", "INDX_SET_TOOL_MATERIAL")
RETURN_MODES = ("print", "none")
# Kalico builds whose extruder sync internals were checked for the latch move
# unsync. An unlisted build that passes _check_sync gets a console note and a
# support log entry; one that fails it refuses the tool manager role
# [EL-API-002]
TESTED_KALICO = ("a6796621", "71498bf6")
RELOAD_SAY_S = 5.0     # a macro reload that held Klipper this long (s) is followed by a warning (indx_clog.py, HOLD_STALL_S)
MAX_NESTING = 4        # an event a hook fires may fire another; no deeper
# The load cell checks: their severity is always pause (principle 1:
# extensions and settings never weaken an INDX check). The dock sensor checks
# (dock_*) belong to indx_dock_sensor.py, which keeps their levels.
LC_CHECKS = ("park", "seat", "lock")
SEVERITY_LEVELS = ("pause", "warn")
# printer.indx_api.screen (API 1.2) [EL-API-011]: its fields besides
# actions, the per tool lists' bound (the most docks INDX counts) and the
# speed modes with a MODE_<NAME> command of their own besides race, whose
# name _TOOLCHANGE_VARS race_mode holds
SCREEN_FIELDS = ("seat_suspect", "docks_calibrated", "latch", "speed_mode", "speed_modes", "toolchange_count",
                 "offsets", "global_z_offset", "homed", "printing", "error", "running", "last_result")
# API 1.3 [EL-API-012]: the code next to each why in screen (actions, their
# per tool and per mode entries) and the type of screen.error, one per
# reason, with the English text it stands for (<n> a tool number). A code
# never changes once shipped; a new reason gets a new code
SCREEN_CODES = {
    "starting_up": "INDX is still starting up.",
    "change_cut": "A tool change was cut off: check the head first.",
    "seat_suspect": "T<n> may be half on the head: check the head first.",
    "changing": "A tool change is running.",
    "dock_unmeasured": "The T<n> dock is not measured yet.",
    "docks_unmeasured": "Not every dock is measured yet.",
    "no_tool": "No tool on the head.",
    "no_heat": "T<n> is a tool without heating.",
    "printing": "Not while a print runs: pause it first.",
    "in_print": "Not while a print runs or is paused.",
    "other_tool_on_head": "T<n> is recorded on the head: release it first.",
    "no_fan": "No part cooling fan to measure.",
    "bundle_busy": "A support bundle is being made.",
    "speed_race_locked": "Locked while a print runs: race mode turns the safety checks off.",
    "speed_stealth_locked": "Locked while a print runs: stealth changes the motor mode.",
    "speed_leave_stealth_locked": "Locked while a print runs: leaving stealth changes the motor mode.",
    # screen.error types besides seat_suspect and change_cut: a print an
    # INDX stop paused, by the stop's check (stop: any other)
    "stop": "INDX stopped and paused the print: fix the cause, then RESUME.",
    "stop_seat": "A pickup did not seat its tool: INDX paused the print.",
    "stop_pickup_pos": "X or Y may have lost steps at a pickup: INDX paused the print.",
    "stop_dock": "A dock sensor check stopped INDX: it paused the print.",
    "stop_prime": "The print start prime stopped: INDX paused the print.",
}
# screen.error's message is at most this long (a stop's reason)
SCREEN_MSG_MAX = 300
# a long action's name (_INDX_ACTION_START ACTION=): screen.actions' form
SCREEN_RUN_NAME = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
SCREEN_MAX_TOOLS = 64
SCREEN_SPEED_MODES = ("stealth", "normal", "sport")
# each tool's names, made once: its saved dock x and y, its indx.cfg x and
# dock_y (TOOL_POSITIONS), its saved offsets x, y, z, its T command
SCREEN_KEYS = tuple(("t%d_dock_x" % i, "t%d_dock_y" % i, "t%d_x" % i, "t%d_dock_y" % i,
                     "t%d_offset_x" % i, "t%d_offset_y" % i, "t%d_offset_z" % i, "T%d" % i)
                    for i in range(SCREEN_MAX_TOOLS))
# each tool's saved spool id (INDX_SET_SPOOL), named once [EL-API-012]
SPOOL_KEYS = tuple("t%d_spool" % i for i in range(SCREEN_MAX_TOOLS))


def _stop_code(check):
    """screen.error's type for a stop that paused the print, by the stop
    record's check (_INDX_EVENT EVENT=stop CHECK=) [EL-API-012]"""
    c = str(check or "").strip().lower()
    if c == "seat":
        return "stop_seat"
    if c == "pickup_pos":
        return "stop_pickup_pos"
    if c.startswith("dock"):
        return "stop_dock"
    if c.startswith("prime"):
        return "stop_prime"
    return "stop"


# ---- the return over the print after a tool change (_INDX_TC_SPOT) --------
#
# Where the incoming tool's own infill on this layer starts, read ahead in the
# print file from the line after PRINT_TOOLCHANGE: its first sparse or
# internal solid infill line at least MIN mm long, before the next layer
# change or the next PRINT_TOOLCHANGE. No slicer passes such a point to the
# tool change G-code [EL-API-004]. A blob left there is printed over right
# after. Never top solid infill, bridges or ironing (a top surface shows, a
# bridge has air under it), nor Cura's SKIN (it mixes top skin in); Cura's
# sparse infill is ;TYPE:FILL, its layers ;LAYER:<n>.
INFILL_TYPES = ("internal infill", "sparse infill", "solid infill", "internal solid infill", "fill")


def infill_spot(lines, abs_e=False, min_mm=3.0, wipe_mm=4.0, excluded=()):
    """First infill line of the tool that the lines start with (the lines
    after its PRINT_TOOLCHANGE). Returns {x, y, wx, wy, z} (the middle of the
    line less half the wipe, the wipe's end along the line, the print Z it
    runs at or None) or {"why": ...} when there is none."""
    x = y = z = None
    sect = ""
    obj = None
    last_e = None
    first = True
    excluded = set(str(n).upper() for n in excluded or ())
    for raw in lines:
        s = raw.strip()
        if not s:
            continue
        if first:
            first = False
            if s.upper().startswith("PRINT_TOOLCHANGE"):
                continue
        if s.startswith(";"):
            c = s[1:].strip()
            if c.upper().startswith("TYPE:"):
                sect = c[5:].strip().lower()
            elif c.upper().startswith("LAYER_CHANGE") or (c.upper().startswith("LAYER:") and c[6:].strip().lstrip("-").isdigit()):
                return {"why": "no infill for this tool before the next layer"}
            continue
        w = s.split(";", 1)[0].split()
        if not w:
            continue
        cmd = w[0].upper()
        if cmd == "PRINT_TOOLCHANGE":
            return {"why": "no infill for this tool before its next change"}
        if cmd == "G91":
            return {"why": "relative moves"}
        if cmd == "M82":
            abs_e = True
            continue
        if cmd == "M83":
            abs_e = False
            continue
        if cmd in ("EXCLUDE_OBJECT_START", "EXCLUDE_OBJECT_END"):
            name = None
            for t in w[1:]:
                if t.upper().startswith("NAME="):
                    name = t[5:].strip("'\"").upper()
            obj = name if cmd == "EXCLUDE_OBJECT_START" else None
            continue
        if cmd not in ("G0", "G1", "G2", "G3", "G92"):
            continue
        v = {}
        for t in w[1:]:
            try:
                v[t[:1].upper()] = float(t[1:])
            except ValueError:
                pass
        if cmd == "G92":
            if "X" in v or "Y" in v:
                return {"why": "G92 on X or Y"}
            if "E" in v:
                last_e = v["E"]
            continue
        nx, ny = v.get("X", x), v.get("Y", y)
        if "Z" in v:
            z = v["Z"]
        de = None
        if "E" in v:
            if abs_e:
                de = v["E"] - last_e if last_e is not None else None
                last_e = v["E"]
            else:
                de = v["E"]
        if (cmd == "G1" and de is not None and de > 0 and sect in INFILL_TYPES and None not in (x, y, nx, ny)
                and (obj is None or obj not in excluded)):
            dx, dy = nx - x, ny - y
            ln = (dx * dx + dy * dy) ** 0.5
            if ln >= min_mm:
                ux, uy = dx / ln, dy / ln
                mx, my = (x + nx) / 2.0, (y + ny) / 2.0
                r = max(0.0, min(wipe_mm / 2.0, ln / 2.0 - 0.5))
                return {"x": round(mx - ux * r, 3), "y": round(my - uy * r, 3),
                        "wx": round(mx + ux * r, 3), "wy": round(my + uy * r, 3),
                        "z": round(z, 4) if z is not None else None}
        x, y = nx, ny
    return {"why": "no infill for this tool within the look-ahead"}


def _file_lines(path, offset, limit):
    # the print file from offset, at most limit bytes, in 32 KB reads (stops
    # as soon as the caller has its point), whole lines only
    with open(path, "rb") as f:
        f.seek(offset)
        rest, left = b"", limit
        while left > 0:
            chunk = f.read(min(32768, left))
            if not chunk:
                break
            left -= len(chunk)
            parts = (rest + chunk).split(b"\n")
            rest = parts.pop()
            for p in parts:
                yield p.decode("utf-8", "replace")
        if rest and left > 0:
            yield rest.decode("utf-8", "replace")


def _num(v):
    # gcode parameters arrive as strings: numbers back to numbers
    if isinstance(v, str):
        s = v.strip()
        if s.lower() in ("none", "null", ""):
            return None
        try:
            return int(s)
        except ValueError:
            pass
        try:
            return float(s)
        except ValueError:
            return v
    return v


def _gval(v):
    # one parameter for a macro hook: no quotes, no comment or checksum characters
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, float):
        return "%.3f" % v
    if isinstance(v, int):
        return str(v)
    s = str(v).replace('"', "'").replace(";", ",").replace("#", "").replace("*", "").replace("\n", " ")
    return '"%s"' % s


def _setting_rule(s):
    # An extension setting (indx_extension.py parse_settings) as an
    # _INDX_SETTINGS.allowed rule, for INDX_SETTING. A percent is held as 0..1
    t = s.get("type")
    if t == "number":
        return ["num", s["min"], s["max"]]
    if t == "percent":
        return ["num", round(s["min"] / 100.0, 6), round(s["max"] / 100.0, 6)]
    if t == "int":
        return ["int", s["min"], s["max"]]
    if t == "bool":
        return ["bool"]
    # old values (~value in the setting line) are still taken, not offered
    return ["choice", list(s.get("choices") or []) + list(s.get("legacy") or [])]


def pause_state_z(saved_states, z, move=1, name="PAUSE_STATE"):
    """The G-code state a pause saved (gcode_move saved_states[name]) takes
    the Z offset z as SET_GCODE_OFFSET Z=z would: the offset (homing_position)
    and the coordinate base move by the difference, and with move the point
    RESTORE_GCODE_STATE MOVE=1 returns to moves with it, so the print's own Z
    stays the same G-code Z. Returns the difference, None when there is no
    such state [EL-TC-123]"""
    st = (saved_states or {}).get(name)
    if not isinstance(st, dict) or not all(k in st for k in ("homing_position", "base_position", "last_position")):
        return None
    hp, bp, lp = list(st["homing_position"]), list(st["base_position"]), list(st["last_position"])
    d = float(z) - float(hp[2])
    hp[2] = float(z)
    bp[2] = float(bp[2]) + d
    if move:
        lp[2] = float(lp[2]) + d
    st["homing_position"], st["base_position"], st["last_position"] = hp, bp, lp
    return d


class _Homed:
    """The printer status for rendering the PAUSE macro: X, Y and Z homed (a
    client PAUSE only moves when homed), everything else as it is."""
    def __init__(self, p):
        self._p = p

    def __getitem__(self, k):
        v = self._p[k]
        if str(k) == "toolhead":
            v = dict(v)
            v["homed_axes"] = "xyz"
        return v

    def __contains__(self, k):
        return k in self._p

    def __iter__(self):
        return iter(self._p)


def _inert(*args, **kwargs):
    return ""


class IndxApi:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        self.extensions = []          # [indx_extension] objects, in config order
        self.settings = {}            # extension settings: "MACRO.var" -> INDX_SETTING rule
        self.hooks = {}               # event -> [(extension name, macro)]
        self.booted = False
        self.depth = 0                # nested change commands (PRINT_TOOLCHANGE > CHANGE_TOOL > ...)
        self.change = None            # the outermost change: FROM, TO, t0
        self.pending = []             # state events held during a change
        # the tool_state after a failed change, for the macro hooks: one
        # record, replaced, never a list [EL-API-010]
        self.late = None
        self.nesting = 0
        self.in_stop = False
        self.ext_source = None        # the extension whose hook is stopping INDX
        self.last_active = None
        self.last_heat = None
        self.loaded = {}
        self.stop = None
        self.stop_seq = 0             # stops recorded so far
        # screen.error's stop case [EL-API-012]: the last stop that paused
        # the print, one record (code, message, ref: the G-code state its
        # pause saved, PAUSE_STATE, once the pause is known), never a list
        self.stop_fault = None
        self.tm_stop0 = 0             # stop_seq when a tool manager command started
        # screen.running and screen.last_result [EL-API-012]: the long action
        # running (action, since, t0) and how the last one ended, one record each
        self.run = None
        self.run_result = None
        self.run_seq = 0
        self.tools_macro = None       # _INDX_TOOLS (spool_sync), looked up at klippy:ready
        # Stage 3: the tool manager (None without one: all of it inactive)
        self.manager = None           # the [indx_extension] with role: tool_manager
        self.return_none = False      # INDX_CHANGE_TOOL RETURN=none is running
        self.tm_busy = None           # the tool manager command running (INDX_CHANGE_TOOL / INDX_PARK_TOOL), any RETURN
        self.guard_depth = 0          # hooks being delivered inside a tool change or G28 (_guarded)
        self.latch_held = []          # [(name, extruder stepper, its queue)] unsynced for a latch move
        self.latch_depth = 0
        self.sync_note = None         # the Kalico build note of the sync check
        self.temp_mode = "indx"       # who defines M104/M109: indx, tool_manager, printer_cfg
        self.change_tool = None       # who defines CHANGE_TOOL: indx, other (a tool manager)
        self.pause_prev = None        # the PAUSE INDX wraps (the printer's macro or Klipper's own)
        self.reload_prev = None       # Kalico's RELOAD_GCODE_MACROS, which INDX wraps
        self.level_prev = {}          # {command: what it ran} of the gantry level commands INDX wraps
        self.pause_park = {"state": "unknown", "ys": [], "why": "", "indx_park": False}
        self.tc_spot = {}             # _INDX_TC_SPOT: where the return over the print goes
        self.gcode.register_command("_INDX_EVENT", self.cmd_INDX_EVENT,
                                    desc="Inner - INDX fires an extension event (EVENT=<name> and its parameters): to indx:<name> Python handlers and on_<name> macros")
        self.gcode.register_command("INDX_EXT_STOP", self.cmd_INDX_EXT_STOP,
                                    desc="For an extension, not a console command: stop through INDX's stop path (heater off, the stop event, the support log) with EXT=<its [indx_extension] name> MSG=<why> in the message. Moves: nothing")
        self.gcode.register_command("INDX_CHANGE_TOOL", self.cmd_INDX_CHANGE_TOOL,
                                    desc="For a tool manager extension, not a console command: use CHANGE_TOOL. Tool manager API 1: change to TOOL=<n> (park, pickup, lock, seat check), heat to TEMP=, RETURN=print (as CHANGE_TOOL) or none (head left at the clearance line, offsets set without a move). Needs a registered tool manager and X, Y, Z homed")
        self.gcode.register_command("INDX_PARK_TOOL", self.cmd_INDX_PARK_TOOL,
                                    desc="For a tool manager extension, not a console command: use PARK_TOOL. Tool manager API 1: park the tool on the head, head left empty at the clearance line. Needs a registered tool manager and X, Y, Z homed")
        self.gcode.register_command("_INDX_LATCH_SYNC", self.cmd_INDX_LATCH_SYNC,
                                    desc="Inner - MODE=release: unsync every stepper synced to the extruder before a latch move; MODE=restore: sync them back (only with a tool manager)")
        # The one INDX_SET_SEVERITY (registered here, at load, so the dock
        # sensor module finds it taken and is routed through set_severity())
        self.gcode.register_command("INDX_SET_SEVERITY", self.cmd_INDX_SET_SEVERITY,
                                    desc="Set a check's severity: CHECK=<name> LEVEL=pause|warn (the dock sensor checks; the load cell checks always pause). No parameters: the list. Logged in the support log")
        self.gcode.register_command("_INDX_TC_SPOT", self.cmd_INDX_TC_SPOT,
                                    desc="Inner - PRINT_TOOLCHANGE: read ahead in the print file for the incoming tool's first infill line on this layer (printer.indx_api.tc_spot). Moves: nothing")
        self.gcode.register_command("_INDX_PARK_LOG", self.cmd_INDX_PARK_LOG,
                                    desc="Inner - the park check's reading in the support log: TOOL= G= (load cell change) LIMIT= STOPPER= (ooze stopper dock) OK= N= (parks in the dock's own record). Moves: nothing")
        self.gcode.register_command("_INDX_PAUSE_CHECK", self.cmd_INDX_PAUSE_CHECK,
                                    desc="Inner - does the printer's own PAUSE macro park in or next to the dock zone? Warns with the fix (QUIET=1: only when it does). Moves: nothing")
        self.gcode.register_command("_INDX_PAUSE_Z", self.cmd_INDX_PAUSE_Z,
                                    desc="Inner - a first-layer trim saved while the print is paused: the G-code state the pause saved (PAUSE_STATE) takes the new Z offset Z= as SET_GCODE_OFFSET would (MOVE=1: the resume point moves with it), so RESUME keeps it. Only that state, the one Klipper's PAUSE saves and its RESUME restores: a RESUME macro that restores another saved state afterwards brings the old offset back. Moves: nothing")
        self.gcode.register_command("_INDX_ACTION_START", self.cmd_INDX_ACTION_START,
                                    desc="Inner - a long action a screen shows as running started: ACTION=<name> (printer.indx_api.screen.running). Moves: nothing")
        self.gcode.register_command("_INDX_ACTION_END", self.cmd_INDX_ACTION_END,
                                    desc="Inner - the running long action ended: ACTION=<name> OK=1|0 MSG=<text> (printer.indx_api.screen.last_result). Moves: nothing")
        self.printer.register_event_handler("klippy:connect", self._connect)
        self._watch_held()
        # a long action does not survive Klipper stopping (in memory)
        self.printer.register_event_handler("klippy:shutdown", self._run_shutdown)
        self.printer.register_event_handler("klippy:disconnect", self._run_shutdown)
        # the config dump trim and the status hold on their own handler, ahead
        # of _ready: an error there does not skip them
        self.printer.register_event_handler("klippy:ready", self._ready_status)
        self.printer.register_event_handler("klippy:ready", self._ready)
        # printer.indx_vars: the saved variables for templates at the cost of
        # what they read (indx_vars.py). Without it the macros read
        # printer.save_variables as before [EL-PY-031]
        load = getattr(self.printer, "load_object", None)
        if load is not None:
            try:
                load(config, "indx_vars")
            except Exception:
                logging.exception("INDX extension API: indx_vars not loaded")
        # A command that dies on an error outside INDX's stop path (a
        # Klipper error, action_raise_error) leaves no change running
        self.printer.register_event_handler("gcode:command_error", self._command_error)
        # The latch at rest (_INDX_IDLE_LATCH) [EL-TC-116]
        self.idle_latch = IdleLatch(self)
        # The G-code of INDX's hidden macros out of printer.configfile's
        # status (trim_config_status) [EL-PY-035]. Read here: a change needs a restart
        gb = getattr(config, "getboolean", None)
        self.trim_text = bool(gb("trim_macro_text", True)) if gb is not None else True
        self.trim_said = False
        # A full status asked for in a homing or probing move waits for the
        # move to end (StatusHold) [EL-PY-036]. Read here: a change needs a restart
        self.hold_on = bool(gb("hold_status_in_homing", True)) if gb is not None else True
        self.status_hold = StatusHold(self.printer) if self.hold_on else None
        # INDX_STOP reaches a running filament load (LoadStop) [EL-SET-096]
        self.load_stop = LoadStop(self.printer)
        # printer.indx_load_stop: the load's macros send _INDX_LOAD_STOP only
        # when it is there (macros read anew by a RESTART run on the modules
        # of the Klipper process that was started before an update)
        add = getattr(self.printer, "add_object", None)
        if add is not None:
            try:
                add("indx_load_stop", self.load_stop)
            except Exception:
                logging.exception("INDX: load stop: not in the printer's objects")
            try:
                add("indx_rapid_scan", RapidScan(self.printer))
            except Exception:
                logging.exception("INDX: rapid scan: not in the printer's objects")

    # ---- registration ------------------------------------------------------

    def _connect(self):
        self.extensions = [obj for name, obj in self.printer.lookup_objects("indx_extension")
                           if name.startswith("indx_extension ")]
        managers = [e for e in self.extensions if getattr(e, "role", "extension") == "tool_manager"]
        if len(managers) > 1:
            raise self.printer.config_error(
                "INDX: %s all register as role: tool_manager. At most one tool manager can drive INDX: keep one, or make the others plain extensions (role: extension)."
                % ", ".join(e.name for e in managers))
        self.manager = managers[0] if managers else None
        if self.manager is not None:
            self._check_sync()
        # Klipper lists a command in the help (the consoles' autocomplete)
        # only when it has a help text. The commands registered and working
        # stay, only their help text is held back until a tool manager
        # exists [EL-TC-110]
        self.held_help = {}
        helps = getattr(self.gcode, "gcode_help", None)
        if self.manager is None and isinstance(helps, dict):
            for name in TM_ONLY:
                if name in helps:
                    self.held_help[name] = helps.pop(name)
        # the extension settings INDX_SETTING accepts (a tab each in the interface)
        self.settings = {}
        owner = {}
        # INDX's own settings stay INDX's: an extension that declares one is
        # refused, so printer.indx_api.settings never shows a rule INDX does
        # not apply (INDX_SETTING checks INDX's own rule for them)
        own = self._vars("gcode_macro _INDX_SETTINGS", None).get("allowed") or {}
        taken = ["%s (%s)" % ("%s.%s" % (s["macro"], s["var"]), ext.name) for ext in self.extensions
                 for s in getattr(ext, "settings", None) or [] if "%s.%s" % (s["macro"], s["var"]) in own]
        if taken:
            raise self.printer.config_error(
                "INDX: %s %s INDX's own setting%s, which INDX_SETTING changes with INDX's own rule: remove the setting_ line%s from the extension"
                % (", ".join(taken), "is" if len(taken) == 1 else "are", "" if len(taken) == 1 else "s", "" if len(taken) == 1 else "s"))
        for ext in self.extensions:
            for s in getattr(ext, "settings", None) or []:
                key = "%s.%s" % (s["macro"], s["var"])
                if key in owner:
                    raise self.printer.config_error(
                        "INDX: [indx_extension %s] and [indx_extension %s] both declare the setting %s: one extension per setting"
                        % (owner[key], ext.name, key))
                owner[key] = ext.name
                self.settings[key] = _setting_rule(s)
        self.hooks = {}
        for ext in self.extensions:
            for ev, macro in sorted(getattr(ext, "hooks", {}).items(), key=lambda kv: kv[0]):
                if ev in EVENTS and macro:
                    self.hooks.setdefault(ev, []).append((ext.name, macro.strip()))

    def _ready(self):
        self.tools_macro = self.printer.lookup_object("gcode_macro _INDX_TOOLS", None)
        self._install_temp_commands()
        self._install_change_tool()
        self._wrap_pause()
        self._wrap_reload()
        self._wrap_level()
        if self.manager is not None:
            self._ready_manager()
        bad = []
        for ext in self.extensions:
            for ev in getattr(ext, "hooks", {}):
                if ev not in EVENTS:
                    bad.append("%s on_%s" % (ext.name, ev))
        if bad:
            self.gcode.respond_info("INDX extension API: %s: not an INDX event, never called (events: %s)"
                                    % (", ".join(bad), ", ".join(EVENTS)))
        if self.hooked():
            logging.info("INDX extension API: listeners for %s", ", ".join(self._listened()))

    def _ready_status(self):
        """klippy:ready: the config dump trim and the status hold, each in its
        own try (both never raise; this is the second guard)."""
        for step in (self._trim_config, self._hold_status, self._stop_load):
            try:
                step()
            except Exception:
                logging.exception("INDX: status at start")

    def _hold_status(self):
        """Wrap Klipper's objects/query and objects/subscribe (StatusHold) at
        klippy:ready. Never raises; one klippy.log line."""
        if self.status_hold is None:
            logging.info("INDX: status answers: not held ([indx_api] hold_status_in_homing: False)")
            return
        try:
            why = self.status_hold.install()
        except Exception:
            logging.exception("INDX: status answers: not held")
            return
        if why is not None:
            logging.info("INDX: status answers: not held (%s)", why)
        elif self.status_hold.drip is not None:
            logging.info(HOLD_LINE)
        else:
            logging.info(HOLD_LINE + " (moves read from Klipper's homing events)")

    def _stop_load(self):
        """Put LoadStop in place at klippy:ready. Never raises; one
        klippy.log line."""
        try:
            why = self.load_stop.install()
        except Exception:
            logging.exception("INDX: load stop: not in place")
            return
        logging.info("INDX: load stop: %s", why if why is not None else "INDX_STOP ends a running filament load")

    def _trim_config(self):
        """The G-code text of INDX's hidden macros out of the config dump
        (trim_config_status): at klippy:ready, after every module read its
        config, and again after a RELOAD_GCODE_MACROS. Never raises; one
        klippy.log line when it removed something or could not."""
        if not self.trim_text:
            if not self.trim_said:
                self.trim_said = True
                logging.info("INDX: status config dump: kept whole ([indx_api] trim_macro_text: False)")
            return
        try:
            cf = self.printer.lookup_object("configfile", None)
            if cf is None:
                n, gone, why = 0, 0, "no configfile object"
            else:
                n, gone, why = trim_config_status(cf, self._now())
        except Exception:
            if not self.trim_said:
                self.trim_said = True
                logging.exception("INDX: status config dump: not trimmed")
            return
        if why is not None:
            if not self.trim_said:
                self.trim_said = True
                logging.info("INDX: status config dump: not trimmed (%s)", why)
        elif n:
            logging.info("INDX: status config dump: G-code text of %d hidden INDX macros left out, %d KB",
                         n, int(round(gone / 1024.0)))

    def _listened(self):
        handlers = getattr(self.printer, "event_handlers", {}) or {}
        return [ev for ev in EVENTS if self.hooks.get(ev) or handlers.get("indx:" + ev)]

    def hooked(self):
        if any(self.hooks.values()):
            return True
        handlers = getattr(self.printer, "event_handlers", {}) or {}
        return any(k.startswith("indx:") and v for k, v in handlers.items())

    def _command_error(self, *args):
        # Klipper sends gcode:command_error from the except clause of
        # _process_commands, once for each script level the error passes
        # through, with the G-code mutex held: nothing here may run G-code
        # or raise [EL-API-010]
        try:
            if self.depth and not self.in_stop:
                logging.info("INDX extension API: a command error ended the change in progress")
            # owed: a change died here outside INDX's stop path. Not on the
            # stop path (in_stop: its held events went out before stop, and
            # stop carries TOOL) and not for a hook's own error (nesting:
            # _deliver turns that into INDX's stop path)
            owed = (self.depth > 0 or bool(self.pending)) and not self.in_stop and self.nesting == 0
            ch = self.change
            self.depth = 0
            self.change = None
            self.return_none = False
            self.pending = []             # stale events from the failed change must not arrive at the next one
            if owed:
                self._error_state(ch)
        except Exception:
            logging.exception("INDX extension API: after a command error")
        # a tool change that died in its motion [EL-TC-176]: a variable
        # write only
        try:
            self._change_cut()
        except Exception:
            logging.exception("INDX: tool change state after a command error")
        # a long action a screen shows as running ended on this error
        # (screen.last_result) [EL-API-012]: bookkeeping only
        try:
            if self.run is not None:
                self._run_failed(self._error_text(args))
        except Exception:
            logging.exception("INDX extension API: screen result after a command error")
        if self.latch_depth:
            # a latch move died on an error between its release and its
            # restore: the manager's steppers go back to the extruder
            self.latch_depth = 1
            try:
                self.latch_restore(stop=False)
            except Exception:
                logging.exception("INDX extension API: latch sync restore after an error")

    def _change_cut(self):
        """A command error inside a tool change's motion that did not come
        through INDX's stop path (a Klipper error, such as a latch move
        Kalico refused): the saved marker (tc_busy) is still set and
        change_busy too. The next change took that for a change that only
        left its modes behind (_INDX_CHANGE_START) and went on from the
        recorded head, which may stand in a dock with its tool still
        recorded on it. change_busy goes to 0 here, so the next tool change,
        park and G28 Z refuse until a person records the head
        (_INDX_CHECK_SUSPECT, which puts the modes back through
        _INDX_RAISE), as after a restart, and the status reports the change
        cut off. Not for an error inside an event's hooks (nesting:
        _deliver turns it into _INDX_RAISE, which needs change_busy as it
        is to clear tc_busy) nor on the stop path (in_stop). INDX's own
        stops clear change_busy before they raise (_INDX_RAISE); a change
        past its motion (the heat wait) has cleared tc_busy. Writes one
        macro variable in place: no G-code, nothing raised [EL-TC-176]"""
        if self.nesting > 0 or self.in_stop:
            return
        tcv = self._mvars("_TOOLCHANGE_VARS")
        if tcv is None or not int(_num(tcv.get("change_busy", 0)) or 0):
            return
        svv = self._vars("save_variables", self._now())
        if not int(_num(svv.get("tc_busy", 0)) or 0):
            return
        tcv["change_busy"] = 0
        logging.info("INDX: a command error ended a tool change in its motion: recorded as cut off (tc_busy kept, change_busy 0)")

    def _error_state(self, ch):
        """The one tool_state after a change a command error ended: built
        from the saved state now (TOOL the tool on the head, or with an
        empty head the tool the change started from, else the one it was
        going to; its STATE; ACTIVE the saved active_tool). Python handlers
        get it at once; the macro hooks at the next safe point (_late_due).
        Nothing before boot or without a tool_state listener. Never raises
        into the error handler: the caller catches."""
        if not self.booted:
            return
        handlers = (getattr(self.printer, "event_handlers", {}) or {}).get("indx:tool_state")
        macros = self.hooks.get("tool_state")
        if not handlers and not macros:
            return
        act = self._active()
        ch = ch or {}
        if act >= 0:
            tool = act
        else:
            tool = next((t for t in (ch.get("FROM"), ch.get("TO"), self.last_active)
                         if isinstance(t, int) and not isinstance(t, bool) and t >= 0), -1)
        tools = self._status(self._now()).get("tools", [])
        state = tools[tool]["state"] if 0 <= tool < len(tools) else None
        p = {"TOOL": tool, "STATE": state, "ACTIVE": act}
        self.last_active = act
        if handlers:
            try:
                self.printer.send_event("indx:tool_state", dict(p))
            except Exception:
                # no stop from here (inside Klipper's error handling): logged
                logging.exception("INDX extension API: a Python handler of indx:tool_state after a command error")
        if macros:
            self.late = p
            try:
                self.reactor.register_callback(self._late_due)
            except Exception:
                logging.exception("INDX extension API: tool_state after a command error not queued")

    def _late_due(self, eventtime):
        """Reactor callback: the macro hooks of the tool_state after a
        failed change, under the G-code mutex (as gcode.run_script holds
        it), so they run after the failed command has unwound. Nothing when
        the next event delivered it first."""
        try:
            if self.late is None:
                return
            with self.gcode.get_mutex():
                self._late_macros()
        except Exception:
            logging.exception("INDX extension API: tool_state after a command error")

    def _late_macros(self):
        p, self.late = self.late, None
        if p is not None:
            self._deliver("tool_state", p, python=False)

    # ---- status --------------------------------------------------------------

    def _vars(self, name, eventtime):
        obj = self.printer.lookup_object(name, None)
        if obj is None or not hasattr(obj, "get_status"):
            return {}
        try:
            # None: the time now. print_stats counts with the time while a
            # print runs or is paused: given None it raised, and the state
            # read as none at all [EL-PY-044]
            st = obj.get_status(self.reactor.monotonic() if eventtime is None else eventtime)
        except Exception:
            return {}
        if name == "save_variables":
            return st.get("variables", {}) or {}
        return st or {}

    def _now(self):
        return self.reactor.monotonic()

    def _frozen(self, lm, eventtime):
        # the lock stopped short of the release (frozen filament) and the tool
        # has not been pushed past it since (_INDX_HOME_Z_DECIDE's rule)
        if not int(_num(lm.get("short", 0)) or 0) or int(_num(lm.get("cleared", 0)) or 0):
            return False
        th = self.printer.lookup_object("toolhead", None)
        try:
            e = float(th.get_position()[3]) if th is not None else float(lm.get("lock_e", 0.0))
        except Exception:
            e = float(lm.get("lock_e", 0.0) or 0.0)
        left = float(lm.get("clear_e", 2.0) or 0.0) - (e - float(lm.get("lock_e", 0.0) or 0.0))
        return left > 0.005

    def _latch_guard(self, eventtime, svv=None, tcv=None, lm=None):
        """printer.indx_api.latch_guard [EL-API-010]: after a lock a
        retraction is illegal until the extruder has moved clear_e mm
        forward (_INDX_LOCK_MARK, [EL-TC-062]). The rule of the retract guard
        (indx_retract_guard.py _guard_reason), on the same variables: a tool
        recorded on the head, the latch locked (toolhead_state 0), an
        uncleared lock saved (lock_clear_e > 0, cleared 0); left_mm is then
        clear_e less the forward motion since lock_e on the toolhead's E.
        Unknown (null): a state that cannot be read, or a saved uncleared lock
        before INIT_STATE has set lock_e again after a restart (the macro's
        lock_e is its default then, so the guard's own reading means
        nothing). Whether INDX itself holds back a retraction meanwhile:
        enforced (the guard module loaded and on); its other condition (no
        INDX routine running) is about who moves, not how far is left.
        Never raises."""
        out = {"left_mm": None, "clear_mm": None, "enforced": False}
        try:
            g = self.printer.lookup_object("indx_retract_guard", None)
            out["enforced"] = bool(getattr(g, "enabled", False)) if g is not None else False
        except Exception:
            pass
        try:
            if svv is None:
                svv = self._vars("save_variables", eventtime)
            if tcv is None:
                tcv = self._vars("gcode_macro _TOOLCHANGE_VARS", eventtime)
            if lm is None:
                lm = self._vars("gcode_macro _INDX_LOCK_MARK", eventtime)
            if _LOCK_RULE is None or not tcv or not lm or "lock_e" not in lm or "clear_e" not in lm:
                return out
            lock_open, lock_left = _LOCK_RULE
            act = _num(svv.get("active_tool"))
            act = int(act) if isinstance(act, (int, float)) else -1
            saved = float(_num(svv.get("lock_clear_e", 0.0)) or 0.0)
            clear = float(_num(lm.get("clear_e")) or 0.0)
            if act >= 0 and saved > 0.0 and not int(_num(tcv.get("init_done", 0)) or 0):
                return out    # after a restart, before INIT_STATE: lock_e not set yet
            out["clear_mm"] = round(clear, 3)
            ths = _num(tcv.get("toolhead_state", 2))
            if not lock_open(act, int(ths) if isinstance(ths, (int, float)) else 2, saved,
                             int(_num(lm.get("cleared", 1)) or 0)):
                out["left_mm"] = 0.0
                return out
            th = self.printer.lookup_object("toolhead", None)
            if th is None:
                return dict(out, clear_mm=None)
            left = lock_left(float(_num(lm.get("lock_e"))), clear, float(th.get_position()[3]))
            # never 0 while the guard still holds: under 0.0005 mm reads 0.001
            out["left_mm"] = (round(left, 3) or 0.001) if left > 0.0 else 0.0
        except Exception:
            out["left_mm"], out["clear_mm"] = None, None
        return out

    def _status(self, eventtime):
        svv = self._vars("save_variables", eventtime)
        tp = self._vars("gcode_macro TOOL_POSITIONS", eventtime)
        tcv = self._vars("gcode_macro _TOOLCHANGE_VARS", eventtime)
        lm = self._vars("gcode_macro _INDX_LOCK_MARK", eventtime)
        sc = self._vars("gcode_macro _INDX_SEAT_CHECK", eventtime)
        pc = self._vars("gcode_macro _INDX_PARK_CHECK", eventtime)
        lp = self._vars("gcode_macro _INDX_LOCK_PAST", eventtime)
        ext = self._vars("extruder", eventtime)
        count = int(_num(tp.get("tool_count", 0)) or 0)
        no_heat = [int(t) for t in (tp.get("no_heat_tools") or [])]
        clr = _num(tp.get("clearance_y"))
        # Resolved here so an extension reads them from this status and not
        # from INDX's macros, whose names may change [EL-API-007]: the side
        # the docks are on (the sign of Y into a dock) and the nozzle's rating
        ddir = _num(tp.get("dock_dir"))
        nmax = _num(self._vars("gcode_macro _INDX_CONSTANTS", eventtime).get("nozzle_max_temp"))
        rec = int(_num(svv.get("active_tool", -1)) if svv.get("active_tool") is not None else -1)
        init_done = int(_num(tcv.get("init_done", 0)) or 0)
        change_busy = int(_num(tcv.get("change_busy", 0)) or 0)
        cut = int(_num(svv.get("tc_busy", 0)) or 0) and not change_busy
        active = None if (not init_done or cut) else rec
        suspect = int(_num(svv.get("seat_suspect", -1)) if svv.get("seat_suspect") is not None else -1)
        frozen = rec >= 0 and self._frozen(lm, eventtime)
        target = float(ext.get("target", 0.0) or 0.0)
        temp = float(ext.get("temperature", 0.0) or 0.0)
        tools = []
        dsens = self._dock_sensor()
        tracker = False                   # who the spool ids are for: read at the first one
        for n in range(count):
            mat = str(svv.get("t%d_material" % n, "") or "")
            dens = float(_num(svv.get("t%d_fil_density" % n, 0.0)) or 0.0)
            col = str(svv.get("t%d_color" % n, "") or "")
            noz = _num(svv.get("t%d_nozzle" % n))
            if n == suspect or (cut and n == rec):
                state = "attention"
            elif n == rec:
                if frozen:
                    state = "frozen"
                elif n not in no_heat and target > 0:
                    state = "ready" if abs(temp - target) <= READY_BAND else "heating"
                else:
                    state = "on_head"
            else:
                state = "docked"
            # the spool INDX_SET_SPOOL saved, from the saved variables in hand
            # (0: none) [EL-API-012]
            sp = svv.get(SPOOL_KEYS[n] if n < SCREEN_MAX_TOOLS else "t%d_spool" % n)
            sid = None
            if type(sp) is int:
                sid = sp if sp >= 1 else None
            elif sp is not None:
                sp = _num(sp)
                if isinstance(sp, (int, float)) and not isinstance(sp, bool) and sp >= 1 and sp == int(sp):
                    sid = int(sp)
            if sid is not None and tracker is False:
                tracker = self._spool_tracker()
            tools.append({"state": state, "loaded": bool(mat) or dens > 0, "material": mat or None,
                          "color": col or None, "nozzle": noz if isinstance(noz, (int, float)) else None,
                          "dock_present": self._dock_present(n, dsens),
                          "spool": {"tracker": tracker, "id": str(sid)} if sid is not None else None,
                          "spool_id": sid})
        lpt = int(_num(pc.get("last_tool", -1)) if pc.get("last_tool") is not None else -1)
        lpg = _num(pc.get("last_g"))
        last_park = None
        if lpt >= 0 and isinstance(lpg, (int, float)):
            last_park = {"tool": lpt, "change_g": round(float(lpg), 1),
                         "ok": abs(float(lpg)) >= float(_num(pc.get("last_limit_g", pc.get("min_change_g", 380))) or 380)}
        skt = int(_num(sc.get("last_tool", -1)) if sc.get("last_tool") is not None else -1)
        last_pickup = None
        if skt >= 0:
            last_pickup = {"tool": skt, "ok": bool(int(_num(sc.get("ok", 0)) or 0)),
                           "seat_g": round(float(_num(sc.get("force_g", 0.0)) or 0.0), 1),
                           "lock_g": round(float(_num(lm.get("lock_force_g", 0.0)) or 0.0), 1),
                           "lock_short": bool(int(_num(sc.get("lock_short", 0)) or 0)),
                           "ambiguous": bool(int(_num(sc.get("ambiguous", 0)) or 0)),
                           "frozen": bool(int(_num(lp.get("frozen", 0)) or 0)),
                           "reason": str(sc.get("reason", "") or "")}
        # the whole status (a key read alone: STATUS_KEYS, which takes the
        # keys read from the macros and the saved variables from here)
        return {
            "api": API,
            "api_minor": API_MINOR,
            "active_tool": active,
            "changing": bool(change_busy),
            "tool_count": count,
            "no_heat_tools": no_heat,
            "clearance_y": clr if isinstance(clr, (int, float)) else None,
            "dock_dir": (1 if ddir > 0 else -1) if isinstance(ddir, (int, float)) and ddir else None,
            "nozzle_max_temp": float(nmax) if isinstance(nmax, (int, float)) and nmax > 0 else None,
            "tools": tools,
            "last_park": last_park,
            "last_pickup": last_pickup,
            "latch_guard": self._latch_guard(eventtime, svv, tcv, lm),
            "stop": dict(self.stop) if self.stop else None,
            "modes": self._modes(),
            "tool_manager": self.manager.name if self.manager is not None else None,
            "filament_presets": self._presets(),
            "severity": self.severity(),
            "dock_sensors": self._dock_sensor() is not None,
            "return_none": bool(self.return_none),
            "latch_sync": self.manager is not None,
            "commands": dict(COMMANDS),
            "extensions": self._ext_list(),
            "settings": self._settings(),
            "hooked": self.hooked(),
            "events": list(EVENTS),
            "pause_park": dict(self.pause_park),
            "tc_spot": dict(self.tc_spot),
        }

    def _spool_tracker(self):
        """tools[n].spool's tracker [EL-API-012]: "spoolman" while INDX
        tells Spoolman which spool feeds (_INDX_TOOLS spool_sync spoolman, and
        no tool manager that owns Spoolman: modes.spoolman indx), else None:
        the id is still the one saved, but INDX hands it to no Spoolman (a
        tracker macro, spool_sync off, or the tool manager's own map). The
        macro object comes from klippy:ready (no lookup here)"""
        m = self.manager
        if m is not None and getattr(m, "spoolman_link", "on") == "off":
            return None
        obj = self.tools_macro
        v = getattr(obj, "variables", None)
        if not isinstance(v, dict) and obj is not None:
            try:
                v = obj.get_status(self._now())
            except Exception:
                v = None
        if not isinstance(v, dict):
            return None
        return "spoolman" if str(v.get("spool_sync", "off")).strip().lower() == "spoolman" else None

    def _core(self, st):
        """the status's part from _status, once per status; None when it
        failed (the status of an error: active_tool None, tc_spot {},
        error True, the rest of _status's keys not there)"""
        def build():
            try:
                return self._status(st.eventtime)
            except Exception:
                logging.exception("INDX extension API: status")
                return None
        return st.shared("core", build)

    def get_status(self, eventtime=None):
        # Built key by key, when a key is read (STATUS_KEYS): the many
        # "indx_api" in printer tests of a tool change build and copy
        # nothing, a read of hooked builds that alone; a key of _status
        # builds that part once for the status. A Python caller, Moonraker
        # and the status polling get the dict as before [EL-PY-032]
        if eventtime is None:
            eventtime = self._now()
        return _Lazy(self, eventtime, STATUS_KEYS, _status_whole)

    def _presets(self):
        """The names of INDX's filament presets, sorted (never raises)."""
        try:
            p = self._vars("gcode_macro LOAD_FILAMENT", self._now()).get("filament_presets")
            return sorted(str(k) for k in p) if isinstance(p, dict) else []
        except Exception:
            return []

    def _ext_list(self):
        return [{"name": e.name, "version": getattr(e, "version", ""), "api": getattr(e, "api", API),
                 "role": getattr(e, "role", "extension"), "hooks": sorted(getattr(e, "hooks", {})),
                 "settings_tab": getattr(e, "settings_tab", None),
                 "settings_note": getattr(e, "settings_note", None),
                 "settings": [dict(x) for x in getattr(e, "settings", None) or []]}
                for e in self.extensions]

    def _settings(self):
        return {k: list(v) for k, v in getattr(self, "settings", {}).items()}

    # ---- the screen part (API 1.2) [EL-API-011] -------------------------------
    #
    # printer.indx_api.screen: what a touch screen (or a tool manager's page)
    # needs to show INDX and drive it with INDX's own commands, so it reads
    # nothing of INDX's macros and sends no old name. Read about 4 times a
    # second by a subscribed screen, also during tool changes: only its own
    # few reads (the saved variables, two macros' variables without a copy,
    # toolhead, print_stats, idle_timeout), never the whole status, and not
    # part of _status (the core every tool change's tc_spot read builds).
    # Fixed size: per tool lists of at most SCREEN_MAX_TOOLS. Anything it
    # cannot read is None, never a guessed value. Never raises. API 1.3
    # adds reads only while a stop's pause is held (pause_resume,
    # gcode_move and the two resuming flags: _stop_error) [EL-API-012].
    #
    # The allowed/why of each action is a hint from that state, for the
    # clear cases only (a refusal of the command itself, or nothing for it
    # to do); the command stays the authority and refuses on its own. Each
    # why comes with its code (SCREEN_CODES), the same for every language.

    def _mvars(self, name):
        """a macro's variables, read in place (no copy), or None when
        there is no such macro"""
        obj = self.printer.lookup_object("gcode_macro " + name, None)
        if obj is None:
            return None
        v = getattr(obj, "variables", None)
        if isinstance(v, dict):
            return v
        try:
            st = obj.get_status(self._now())
        except Exception:
            return None
        return st if isinstance(st, dict) else None

    def _has_cmd(self, name):
        """a G-code command by that name exists (a Python command or a
        gcode_macro)"""
        h = getattr(self.gcode, "ready_gcode_handlers", None)
        if isinstance(h, dict) and name in h:
            return True
        return self.printer.lookup_object("gcode_macro " + name, None) is not None

    def _obj_status(self, name, eventtime):
        obj = self.printer.lookup_object(name, None)
        if obj is None or not hasattr(obj, "get_status"):
            return None
        try:
            st = obj.get_status(eventtime)
        except Exception:
            return None
        return st if isinstance(st, dict) else None

    def _screen(self, eventtime):
        """printer.indx_api.screen (API 1.2). Never raises: a failure gives
        every field None and no actions, logged once; error then reads no
        fault (every key there) and running and last_result are what this
        module holds (API 1.3) [EL-API-012]."""
        try:
            return self._screen_build(eventtime)
        except Exception:
            if not getattr(self, "screen_said", False):
                self.screen_said = True
                logging.exception("INDX extension API: screen status")
            out = dict((k, None) for k in SCREEN_FIELDS)
            out["error"] = {"active": False, "message": None, "type": None}
            try:
                out["running"], out["last_result"] = self._run_status()
            except Exception:
                pass
            out["actions"] = {}
            return out

    def _screen_build(self, eventtime):
        svo = self.printer.lookup_object("save_variables", None)
        svv = None
        if svo is not None:
            try:
                svv = (svo.get_status(eventtime) or {}).get("variables")
            except Exception:
                svv = None
            if not isinstance(svv, dict):
                svv = None
        tp = self._mvars("TOOL_POSITIONS")
        tcv = self._mvars("_TOOLCHANGE_VARS")

        def num(v):
            if type(v) is float:
                return v
            v = _num(v)
            return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None

        def integer(v):
            v = num(v)
            return int(v) if v is not None and v == int(v) else None

        count = integer(tp.get("tool_count")) if tp is not None else None
        if count is not None:
            count = max(0, min(count, SCREEN_MAX_TOOLS))
        init_done = bool(integer(tcv.get("init_done", 0)) or 0) if tcv is not None else False
        no_heat = []
        if tp is not None:
            try:
                no_heat = [int(t) for t in (tp.get("no_heat_tools") or [])]
            except Exception:
                no_heat = []

        # the head: the saved tool (None before INIT_STATE or after a change
        # a restart cut off, as active_tool), the suspect tool
        act = None
        cut = False
        suspect = None
        if svv is not None:
            rec = integer(svv.get("active_tool", -1))
            change_busy = bool(integer(tcv.get("change_busy", 0)) or 0) if tcv is not None else False
            cut = bool(integer(svv.get("tc_busy", 0)) or 0) and not change_busy
            if init_done and not cut and rec is not None:
                act = rec
            suspect = integer(svv.get("seat_suspect", -1))
            if suspect is None:
                suspect = -1

        # docks INDX drives into: measured (t<n>_dock_x and _y saved), or
        # the indx.cfg pair with docks_calibrated (_INDX_CHECK_DOCKS' rule)
        docks = None
        if svv is not None and tp is not None and count is not None:
            trust = tp.get("docks_calibrated", True)
            trust = bool(trust) and str(trust).strip().lower() not in ("false", "0", "none")
            docks = []
            for k in SCREEN_KEYS[:count]:
                saved = svv.get(k[0]) is not None and svv.get(k[1]) is not None
                docks.append(saved or (trust and k[2] in tp and tp.get(k[3]) is not None))

        # the latch, as INIT_STATE restores it: 0 locked, 2 open
        latch = None
        if tcv is not None and init_done:
            latch = {0: "locked", 2: "open"}.get(integer(tcv.get("toolhead_state")))
        mode = None
        if tcv is not None and init_done and isinstance(tcv.get("mode"), str) and tcv.get("mode"):
            mode = str(tcv.get("mode")).lower()
        race = str(tcv.get("race_mode") or "race").lower() if tcv is not None else "race"
        modes = [m for m in SCREEN_SPEED_MODES + (race,) if self._has_cmd("MODE_" + m.upper())]

        offsets = None
        gz = None
        tc_count = None
        if svv is not None:
            gz = num(svv.get("global_z_offset"))
            tc_count = integer(svv.get("toolchange_count", 0))
            if count is not None:
                offsets = [{"x": num(svv.get(k[4])), "y": num(svv.get(k[5])), "z": num(svv.get(k[6]))}
                           for k in SCREEN_KEYS[:count]]

        th = self._obj_status("toolhead", eventtime)
        homed = None
        if th is not None and isinstance(th.get("homed_axes"), str):
            ax = th["homed_axes"].lower()
            homed = all(a in ax for a in "xyz")
        ps = self._obj_status("print_stats", eventtime)
        pstate = str(ps.get("state")) if ps is not None and ps.get("state") is not None else None
        printing = pstate in ("printing", "paused") if pstate is not None else None
        # a change running: the marker set and Klipper busy running it (a
        # change that died on a plain error leaves the marker until the next
        # change clears it: the printer is idle then, so no hint)
        idle = self._obj_status("idle_timeout", eventtime)
        changing = (tcv is not None and bool(integer(tcv.get("change_busy", 0)) or 0)
                    and idle is not None and str(idle.get("state")) == "Printing")

        running, last_result = self._run_status()
        out = {"seat_suspect": suspect,
               "docks_calibrated": all(docks) if docks is not None else None,
               "latch": latch,
               "speed_mode": mode,
               "speed_modes": modes,
               "toolchange_count": tc_count,
               "offsets": offsets,
               "global_z_offset": gz,
               "homed": homed,
               "printing": printing,
               "error": self._screen_error(suspect, cut, pstate),
               "running": running,
               "last_result": last_result,
               "actions": self._screen_actions(count, act, cut, suspect, docks, no_heat, init_done, changing,
                                               pstate, mode, modes, race)}
        return out

    def _screen_actions(self, count, act, cut, suspect, docks, no_heat, init_done, changing, pstate, mode, modes, race):
        """The actions of printer.indx_api.screen: each INDX command a
        screen sends, with the hints (allowed, why and its code) for the
        clear cases. A reason is a (code, why) pair, its code one of
        SCREEN_CODES [EL-API-012]."""
        in_print = pstate in ("printing", "paused")
        acts = {}

        def dock_why(t):
            if docks is not None and 0 <= t < len(docks) and not docks[t]:
                return ("dock_unmeasured", "The T%d dock is not measured yet." % t)
            return None

        def first(*reasons):
            for r in reasons:
                if r:
                    return r
            return None

        busy = ("changing", "A tool change is running.") if changing else None
        # what stops every command that goes through INDX's tool change
        # (_INDX_INIT_GATE, _INDX_CHECK_SUSPECT, _INDX_CHECK_DOCKS of the
        # tool on the head)
        change_gate = first(
            None if init_done else ("starting_up", "INDX is still starting up."),
            ("change_cut", "A tool change was cut off: check the head first.") if cut else None,
            ("seat_suspect", "T%d may be half on the head: check the head first." % suspect)
            if suspect is not None and suspect >= 0 else None,
            busy,
            dock_why(act) if act is not None and act >= 0 else None)

        # the tools that differ: only those the reasons name (sparse, so 64
        # docks cost no more than the few that differ), each with the first
        # reason; none when the action is not allowed at all
        unmeasured = [t for t, ok in enumerate(docks) if not ok] if docks is not None else []
        nh = sorted(set(t for t in no_heat if count is not None and 0 <= t < count))

        def tools_of(*groups):
            out = {}
            for ts, code, msg in groups:
                for t in ts:
                    k = str(t)
                    if k not in out:
                        out[k] = {"allowed": False, "why": msg(t), "code": code}
            return dict(sorted(out.items(), key=lambda kv: int(kv[0])))

        def add(name, cmd, confirmed, params, reason=None, tools=None, **more):
            word = cmd.split()[0]
            if "{" not in word and not self._has_cmd(word):
                return      # not on this install
            a = {"cmd": cmd, "confirmed": confirmed, "params": list(params), "allowed": reason is None,
                 "why": reason[1] if reason else None, "code": reason[0] if reason else None,
                 "per_tool": tools is not None}
            if tools is not None:
                a["tools"] = tools() if reason is None else {}
            a.update(more)
            acts[name] = a

        def no_dock(t):
            return "The T%d dock is not measured yet." % t

        def no_heat_msg(t):
            return "T%d is a tool without heating." % t

        # change: the user's T<n> as a slicer's change runs it, when every
        # dock has one and they are INDX's (a tool manager's T<n> are its own
        # tool numbers); else INDX's own change by dock, as INDX_SCREEN_TOOLS
        # runs it. Never CHANGE_TOOL: a tool manager may own that name, and
        # INDX never calls it itself [EL-API-005]
        m = self.manager
        t_own = m is not None and getattr(m, "owns_tool_commands", False)
        if not t_own and count and all(self._has_cmd(k[7]) for k in SCREEN_KEYS[:count]):
            change = "T{tool}"
        else:
            change = "_INDX_CHANGE_TOOL TOOL={tool}"
        add("change", change, change, ["tool"], change_gate, lambda: tools_of((unmeasured, "dock_unmeasured", no_dock)))
        park_why = first(change_gate, ("no_tool", "No tool on the head.") if act == -1 else None)
        add("park", "PARK_TOOL", "PARK_TOOL", [], park_why)

        def heat_tools():
            return tools_of((nh, "no_heat", no_heat_msg), (unmeasured, "dock_unmeasured", no_dock))
        add("load", "INDX_LOAD TOOL={tool} TYPE={type}", "LOAD_FILAMENT TOOL={tool} TYPE={type}", ["tool", "type"],
            change_gate, heat_tools)
        add("unload", "INDX_UNLOAD TOOL={tool}", "INDX_UNLOAD TOOL={tool} CONFIRM=1", ["tool"],
            first(("printing", "Not while a print runs: pause it first.") if pstate == "printing" else None, change_gate),
            heat_tools)

        # another tool recorded on the head: INDX_SEAT_TOOL_BY_HAND refuses
        # every other tool (without FORCE=1)
        def seat_tools():
            if act is None or act < 0 or not count:
                return {}
            return tools_of(([t for t in range(count) if t != act], "other_tool_on_head",
                             lambda t: "T%d is recorded on the head: release it first." % act))
        add("seat_by_hand", "INDX_SEAT_TOOL_BY_HAND TOOL={tool}", None, ["tool"], busy, seat_tools)
        add("release_by_hand", "INDX_RELEASE_TOOL_BY_HAND", "INDX_RELEASE_TOOL_BY_HAND CONFIRM=1", [], busy)
        not_in_print = ("in_print", "Not while a print runs or is paused.") if in_print else None
        add("test_all_tools", "INDX_TEST_ALL_TOOLS", "INDX_TEST_ALL_TOOLS", [],
            first(not_in_print, change_gate,
                  ("docks_unmeasured", "Not every dock is measured yet.") if docks is not None and not all(docks) else None))
        # INDX_CAL_HEATER and INDX_CAL_FAN fetch the reference tool for an
        # empty head and home themselves (_INDX_GATE AUTO=1): no hint for those
        add("heater_cal", "INDX_CAL_HEATER", "INDX_CAL_HEATER CONFIRM=1", [], first(not_in_print, busy))
        mach = self._mvars("_INDX_MACHINE")
        no_fan = mach is not None and str(mach.get("part_cooling", "")).lower() == "none"
        add("fan_cal", "INDX_CAL_FAN", "INDX_CAL_FAN CONFIRM=1", [],
            first(not_in_print, busy, ("no_fan", "No part cooling fan to measure.") if no_fan else None))
        if modes:
            # MODE_<NAME> in a print (_SET_MODE's print rule): stealth only
            # from stealth, normal and sport not from stealth, race never
            per = {}
            if in_print:
                for name in modes:
                    r = None
                    if name == race:
                        r = ("speed_race_locked", "Locked while a print runs: race mode turns the safety checks off.")
                    elif name == "stealth" and mode is not None and mode != "stealth":
                        r = ("speed_stealth_locked", "Locked while a print runs: stealth changes the motor mode.")
                    elif name != "stealth" and mode == "stealth":
                        r = ("speed_leave_stealth_locked", "Locked while a print runs: leaving stealth changes the motor mode.")
                    if r:
                        per[name] = {"allowed": False, "why": r[1], "code": r[0]}
            add("speed", "MODE_{mode}", "MODE_{mode} CONFIRM=1", ["mode"], None, modes=per)
        tool_on = act is not None and act >= 0
        add("heat", "INDX_SET_TEMP TARGET={temp}", "INDX_SET_TEMP TARGET={temp}", ["temp"],
            first(("no_tool", "No tool on the head.") if act == -1 else None,
                  ("no_heat", "T%d is a tool without heating." % act) if tool_on and act in no_heat else None))

        # API 1.3 [EL-API-012]: what is in a tool, from the screen. Records
        # only (nothing moves), in a print too; a tool without heating takes
        # no filament, so neither a spool nor a material. INDX_SET_MATERIAL
        # keeps a measured heater model filament (MODEL=1 takes the
        # preset's) and refuses TYPE=NONE on a loaded tool while a print runs
        def record_tools():
            return tools_of((nh, "no_heat", no_heat_msg))
        add("set_spool", "INDX_SET_SPOOL TOOL={tool} ID={spool_id}", "INDX_SET_SPOOL TOOL={tool} ID={spool_id}",
            ["tool", "spool_id"], None, record_tools)
        add("set_material", "INDX_SET_MATERIAL TOOL={tool} TYPE={type} COLOR={color}",
            "INDX_SET_MATERIAL TOOL={tool} TYPE={type} COLOR={color}", ["tool", "type", "color"], None, record_tools)
        data = self.printer.lookup_object("indx_data", None)
        if data is not None:
            busy_bundle = bool((getattr(data, "bundle", None) or {}).get("busy"))
            add("support_bundle", "INDX_SUPPORT_BUNDLE", "INDX_SUPPORT_BUNDLE", [],
                first(not_in_print, ("bundle_busy", "A support bundle is being made.") if busy_bundle else None))
        add("setup", "INDX_SETUP", None, [])
        add("status", "INDX_STATUS", "INDX_STATUS", [])
        return acts

    # ---- screen.error (API 1.3) [EL-API-012] ----------------------------------
    #
    # One fault, the most urgent: a tool that may be half on the head
    # (seat_suspect), then a tool change a restart cut off (change_cut),
    # then a print an INDX stop paused and nothing resumed since (stop and
    # its kind). The first two are the saved state the screen reads anyway.
    # The stop is one record: a stop event with PAUSE=1 (or a tool manager
    # command INDX paused) arms it; once the command that stopped has
    # finished (a reactor callback under the G-code mutex, as _late_due) it
    # takes the G-code state that pause saved (gcode_move's PAUSE_STATE, a
    # new one at every base PAUSE), or is dropped when the print did not
    # pause. It shows only while Klipper's pause_resume is paused with that
    # very state, print_stats is paused and no RESUME is redoing INDX's
    # hold: a RESUME, a CANCEL_PRINT, a new pause or a new print ends it at
    # once, whether or not a screen read in between; the resume, before_prime
    # and boot events drop the record. A screen never shows a stop whose
    # pause is over.

    def _stop_arm(self, code, message, now=False):
        msg = str(message or "").strip()[:SCREEN_MSG_MAX] or SCREEN_CODES.get(code)
        self.stop_fault = {"code": code, "message": msg, "ref": None}
        if now:
            self._stop_bind_now()
        else:
            self.reactor.register_callback(self._stop_bind)

    def _stop_bind(self, eventtime):
        """Reactor callback: after the command that stopped (and paused)
        has finished, under the G-code mutex. Never raises."""
        try:
            with self.gcode.get_mutex():
                self._stop_bind_now()
        except Exception:
            logging.exception("INDX extension API: screen error after a stop")

    def _stop_bind_now(self):
        f = self.stop_fault
        if f is None or f.get("ref") is not None:
            return
        ref = self._pause_ref()
        if ref is None:
            self.stop_fault = None      # the print did not pause: nothing to show
        else:
            f["ref"] = ref

    def _pause_ref(self):
        """the G-code state the pause in force saved (PAUSE_STATE), None
        when Klipper's pause_resume is not paused or has none"""
        pr = self.printer.lookup_object("pause_resume", None)
        if pr is None:
            return None
        paused = getattr(pr, "is_paused", None)
        if paused is None:
            try:
                paused = (pr.get_status(self._now()) or {}).get("is_paused")
            except Exception:
                paused = None
        if not paused:
            return None
        gm = self.printer.lookup_object("gcode_move", None)
        states = getattr(gm, "saved_states", None) if gm is not None else None
        ref = states.get("PAUSE_STATE") if isinstance(states, dict) else None
        return ref if isinstance(ref, dict) else None

    def _stop_error(self, pstate):
        f = self.stop_fault
        if f is None or f.get("ref") is None:
            return None
        if self._pause_ref() is not f["ref"]:
            self.stop_fault = None      # resumed, cancelled or paused again since
            return None
        if pstate != "paused":
            return None
        for name in ("_PICKUP_SEAT_FAIL", "PRIME_GRID"):
            v = self._mvars(name)
            if v is not None and int(_num(v.get("resuming", 0)) or 0):
                return None             # a RESUME is redoing the hold
        return f

    def _screen_error(self, suspect, cut, pstate):
        if suspect is not None and suspect >= 0:
            return {"active": True, "message": "T%d may be half on the head: check the head first." % suspect,
                    "type": "seat_suspect"}
        if cut:
            return {"active": True, "message": SCREEN_CODES["change_cut"], "type": "change_cut"}
        f = self._stop_error(pstate)
        if f is not None:
            return {"active": True, "message": f["message"], "type": f["code"]}
        return {"active": False, "message": None, "type": None}

    # ---- screen.running and screen.last_result (API 1.3) [EL-API-012] ---------
    #
    # A long action (heater_cal, fan_cal) says it started with
    # _INDX_ACTION_START ACTION=<name> once it really runs (after its
    # question) and that it ended with _INDX_ACTION_END ACTION=<name> OK=
    # MSG=, both rendered only with indx_api (an INDX Macros install has
    # neither). A command error while it runs ends it with ok False and the
    # error's text (_command_error); a Klipper shutdown or disconnect ends it
    # too. One at a time: a start inside a running one (a routine that runs
    # another) changes nothing, and an end for another action is ignored.
    # In memory, two records; a restart clears them.

    def _run_status(self):
        r = self.run
        running = {"action": r["action"], "since": r["since"]} if r is not None else None
        lr = self.run_result
        last = {"action": lr["action"], "ok": lr["ok"], "message": lr["message"], "time": lr["time"]} \
            if lr is not None else None
        return running, last

    def _run_end(self, ok, message, run=None, error=False):
        # error: ended by a command error (its own end may still follow)
        r = run or self.run
        self.run = None
        if r is None:
            return
        msg = str(message).strip()[:SCREEN_MSG_MAX] if message is not None else ""
        self.run_result = {"action": r["action"], "ok": bool(ok), "message": msg or None,
                           "time": time.time(), "seq": r["seq"], "error": error}

    def _run_failed(self, message):
        self._run_end(False, message, error=True)

    def _error_text(self, args):
        # the error being handled: Klipper sends gcode:command_error from the
        # except clause of _process_commands, so it is the current exception
        e = sys.exc_info()[1]
        if e is not None and str(e).strip():
            return str(e).strip()
        for a in args:
            if isinstance(a, str) and a.strip():
                return a.strip()
        return "Stopped with an error: see the console."

    def _run_shutdown(self, *args):
        try:
            if self.run is not None:
                self._run_failed("Klipper stopped while it ran.")
        except Exception:
            logging.exception("INDX extension API: screen result at a shutdown")

    def cmd_INDX_ACTION_START(self, gcmd):
        name = str(gcmd.get("ACTION", "") or "").strip().lower()
        if not SCREEN_RUN_NAME.match(name):
            # never stops the routine that calls it
            logging.warning("INDX extension API: _INDX_ACTION_START ACTION=%s: not an action name, ignored", name)
            return
        if self.run is not None:
            return          # inside a running one: that one reports
        self.run_seq += 1
        self.run = {"action": name, "since": time.time(), "seq": self.run_seq}

    def cmd_INDX_ACTION_END(self, gcmd):
        name = str(gcmd.get("ACTION", "") or "").strip().lower()
        ok = gcmd.get_int("OK", 1, minval=0, maxval=1)
        msg = gcmd.get("MSG", None)
        r = self.run
        if r is not None and r["action"] == name:
            self._run_end(ok, msg)
            return
        lr = self.run_result
        if r is None and lr is not None and lr["error"] and lr["action"] == name and lr["seq"] == self.run_seq:
            # an error inside it that something caught: it went on to its
            # end, so its own end is the result
            self._run_end(ok, msg, run={"action": name, "seq": lr["seq"]})

    # ---- dock sensors and severity (stage 2) ---------------------------------

    def _dock_sensor(self):
        return self.printer.lookup_object("indx_dock_sensor", None)

    def _dock_present(self, n, ds=False):
        # ds: the dock sensor object when the caller looked it up already
        if ds is False:
            ds = self._dock_sensor()
        if ds is None or not hasattr(ds, "dock_present"):
            return None
        try:
            v = ds.dock_present(n)
        except Exception:
            return None
        return None if v is None else bool(v)

    def severity(self):
        """Each check's severity: the load cell checks always pause, the
        dock sensor checks as [indx_dock_sensor] has them."""
        table = {c: "pause" for c in LC_CHECKS}
        ds = self._dock_sensor()
        try:
            table.update(dict(getattr(ds, "severity", None) or {}))
        except Exception:
            pass
        return table

    def set_severity(self, check, level, source="command"):
        """Set a check's severity; returns the old level. Raises ValueError
        for a load cell check, an unknown check or level."""
        c = str(check).strip().lower()
        lv = str(level).strip().lower()
        if c in LC_CHECKS:
            raise ValueError("%s is a load cell check: it always pauses and cannot be set (extensions and settings never weaken an INDX check)" % c)
        ds = self._dock_sensor()
        dock = sorted(getattr(ds, "severity", None) or {}) if ds is not None else []
        if c not in dock:
            if c.startswith("dock_") and ds is None:
                raise ValueError("%s is a dock sensor check and this printer has no [indx_dock_sensor]" % c)
            raise ValueError("no check %s (settable: %s)" % (c, ", ".join(dock) or "none without [indx_dock_sensor]"))
        if lv not in SEVERITY_LEVELS:
            raise ValueError("LEVEL is pause or warn")
        return ds.set_severity(c, lv, source=source)

    def cmd_INDX_SET_SEVERITY(self, gcmd):
        check = gcmd.get("CHECK", None)
        level = gcmd.get("LEVEL", None)
        if not check or not level:
            table = self.severity()
            gcmd.respond_info("INDX_SET_SEVERITY CHECK=<check> LEVEL=pause|warn. Now: %s. The load cell checks (%s) always pause."
                              % (", ".join("%s %s" % kv for kv in sorted(table.items())), ", ".join(LC_CHECKS)))
            return
        try:
            old = self.set_severity(check, level)
        except ValueError as e:
            raise gcmd.error("INDX_SET_SEVERITY: %s" % e)
        c = check.strip().lower()
        gcmd.respond_info("INDX ok %s: %s (was %s), until the next restart (severity_%s: in [indx_dock_sensor] keeps it). Recorded in the support log."
                          % (c, level.strip().lower(), old, c))

    def cmd_INDX_PARK_LOG(self, gcmd):
        # One "park" event per park check in the INDX log (with [indx_clog]),
        # data for the park check's limits. One line append, no wait.
        # A park without a verdict (no reading: no G, race mode: RACE=) is
        # logged without one: no change_g, limit_g, stopper, ok or own_n.
        # STOPPED=hang or probe: the check after the park stopped it, an
        # event of its own (park_stop) next to the park's [EL-TC-172]
        clog = self.printer.lookup_object("indx_clog", None)
        if clog is None or not hasattr(clog, "log_event"):
            return
        t = gcmd.get_int("TOOL", -1)
        stopped = gcmd.get("STOPPED", None)
        if stopped:
            try:
                clog.log_event("park_stop", "T%d park stopped: %s" % (
                    t, "the latch clamped a tool after it" if stopped == "probe" else "the tool may hang on the head"),
                    level="error", force=True, tool=t, why=stopped)
            except Exception:
                logging.exception("INDX park log")
            return
        g = gcmd.get_float("G", None)
        judged = g is not None or gcmd.get("OK", None) is not None
        ok = gcmd.get_int("OK", 1)
        # the load cell stick indicator [EL-TC-073]: the empty head after the
        # park (empty_g, against the calibration zero) and its shift from the
        # empty head this tool's pickup weighed against (stick_g, stick_s apart)
        more = {}
        # and the latch homing of this park in the dock (latch_stop, mm into
        # its search), when it ran [EL-TC-109]
        for key, name, *nd in (("EMPTY", "empty_g"), ("STICK", "stick_g"), ("STICK_S", "stick_s"), ("LATCH_STOP", "latch_stop", 3)):
            v = gcmd.get_float(key, -99999.0)
            if v > -99999.0:
                more[name] = round(v, nd[0] if nd else 1)
        # what the park check worked out [EL-DATA-008]: under the usual limit,
        # the load cell could not tell a weak tool's release (blind), the
        # median of the dock's own normal it compared with, this park's latch
        # homing out of its window (oob); each only when the check gave it
        for key, name in (("UNDER", "under"), ("BLIND", "blind"), ("OOB", "oob"), ("MED", "med_g")):
            v = gcmd.get_float(key, -99999.0)
            if v > -99999.0:
                more[name] = round(v) if name == "med_g" else int(v)
        # the time on the head (head_s), the latch stop late for the fixed
        # band or not (late), its mark, and that the park homed twice, opened
        # from a hard lock or ran in race mode (or without its check, race 0)
        for key, name in (("HEAD_S", "head_s"), ("LATE", "late"), ("MARK", "mark"), ("AGAIN", "again"), ("HARD", "hard"), ("RACE", "race")):
            v = gcmd.get_float(key, -99999.0)
            if v > -99999.0:
                more[name] = int(round(v))
        # a park that passed but looks as if the tool stayed on the head (odd:
        # way, empty), with the empty head's shift (odd_g) [EL-TC-178]
        odd = [w for w in gcmd.get("ODD", "").split(",") if w in ("way", "empty")]
        if odd:
            more["odd"] = ",".join(odd)
            v = gcmd.get_float("ODD_G", -99999.0)
            if v > -99999.0:
                more["odd_g"] = int(round(v))
        # sg: the latch homing's StallGuard lowest, highest and mean at speed,
        # the reading at the stop, and its readings under speed, in the
        # start-up window and alone under the stop level (None: not known)
        sg = gcmd.get("SG", None)
        if sg:
            more["sg"] = [self._sg_num(x) for x in sg.split(",")[:7]]
        more.update(self._latch_driver())
        if not judged:
            try:
                clog.log_event("park", "T%d park, not checked" % t, level="info", force=True, tool=t, **more)
            except Exception:
                logging.exception("INDX park log")
            return
        g = 0.0 if g is None else g
        try:
            clog.log_event("park", "T%d park %s" % (t, "ok" if ok else "may still be on the head"),
                           level="info" if ok else "error", force=True, tool=t, change_g=round(g, 1),
                           limit_g=round(gcmd.get_float("LIMIT", 0.0), 1), stopper=gcmd.get_int("STOPPER", 0),
                           ok=ok, own_n=gcmd.get_int("N", 0), **more)
        except Exception:
            logging.exception("INDX park log")

    @staticmethod
    def _sg_num(x):
        try:
            return round(float(x), 1)
        except ValueError:
            return None

    def _latch_driver(self):
        # [EL-TC-150] the park record's latch driver: its temperature as the
        # driver's status left it. Klipper's TMC check reads it once a second
        # while the motor is enabled and reports none while it is off (a
        # TMC2240 has one; other drivers none), so it is at most about a
        # second old or absent. The driver is the one the latch modules
        # found for their configured stepper (tmc_sg_log, indx_tc_fast:
        # their tmc); without either, nothing. Values already in memory: no
        # driver read, no gcode, nothing added to the park. The unlock's
        # current is the configured _INDX_CONSTANTS run_current every latch
        # move passes: the support report shows it once, not per park.
        out = {}
        try:
            tmc = getattr(self, "_latch_tmc", None)
            if tmc is None:
                for mod in ("tmc_sg_log", "indx_tc_fast"):
                    tmc = getattr(self.printer.lookup_object(mod, None), "tmc", None)
                    if tmc is not None:
                        break
                # not cached while no module has found its driver yet
                if tmc is not None:
                    self._latch_tmc = tmc
            if tmc is not None:
                temp = tmc.get_status(None).get("temperature")
                if isinstance(temp, (int, float)) and not isinstance(temp, bool):
                    out["drv_c"] = round(float(temp), 1)
        except Exception:
            logging.exception("INDX park log: latch driver")
        return out

    def post(self, ev, params):
        """A state event from outside the gcode stream (the dock sensor
        poll, a reactor timer); a hook never runs from the timer. Inside a
        change it is held and delivered at the change's next fire point;
        otherwise it goes on the gcode stream as _INDX_EVENT. Nothing when
        nothing listens."""
        if ev not in STATE_EVENTS:
            raise ValueError("post: %s is not a state event" % ev)
        if not self.hooked():
            return
        p = {str(k).upper(): v for k, v in params.items()}
        if self.depth > 0:
            self.pending.append((ev, p))
            return
        args = " ".join("%s=%s" % (k, _gval(v)) for k, v in p.items() if v is not None)
        script = ("_INDX_EVENT EVENT=%s %s" % (ev, args)).strip()

        def run(eventtime):
            try:
                self.gcode.run_script(script)
            except Exception:
                logging.exception("INDX extension API: %s", script)
        self.reactor.register_callback(run)

    # ---- the stop for extensions ---------------------------------------------

    def cmd_INDX_EXT_STOP(self, gcmd):
        """An extension stops INDX through INDX's own stop path (_INDX_RAISE):
        the message names the extension, the stop event's SOURCE too. Never
        refused: a name that is not registered still stops, and says so."""
        ext = gcmd.get("EXT", "").strip()
        msg = gcmd.get("MSG", "").strip() or "stopped"
        names = [e.name for e in getattr(self, "extensions", [])]
        text = "Extension %s: %s" % (ext or "(not named)", msg)
        if ext not in names:
            text += " (EXT=%s is not a registered [indx_extension])" % (ext or "")
        raise_macro = self.printer.lookup_object("gcode_macro _INDX_RAISE", None)
        if raise_macro is not None and not getattr(raise_macro, "in_script", False):
            self.ext_source = "the extension %s" % (ext or "(not named)")
            try:
                self.gcode.run_script_from_command("_INDX_RAISE MSG=%s" % _gval(text))
            finally:
                self.ext_source = None
        # _INDX_RAISE raised already; without it (or inside it) the error alone
        raise gcmd.error(text)

    # ---- events ------------------------------------------------------------

    def cmd_INDX_EVENT(self, gcmd):
        ev = gcmd.get("EVENT").strip().lower()
        if ev not in EVENTS:
            raise gcmd.error("_INDX_EVENT: %s is not an INDX event (%s)" % (ev, ", ".join(EVENTS)))
        params = {}
        for k, v in gcmd.get_command_parameters().items():
            if k.upper() != "EVENT":
                # before_prime's DOCKS is a list of docks: always the text
                # "0" or "0,1,2", never a number for one dock
                params[k.upper()] = str(v).strip() if (ev == "before_prime" and k.upper() == "DOCKS") else _num(v)
        try:
            self.fire(ev, params)
        except self.gcode.error:
            raise          # a hook stopped INDX (through _INDX_RAISE)
        except Exception:
            # a fault in this module never stops INDX, least of all its stop path
            logging.exception("INDX extension API: %s", ev)

    def fire(self, ev, params):
        """Deliver one INDX event (and what it implies) in order. Raises a
        gcode error when a hook stopped INDX."""
        now = self._now()
        st = self.get_status(now)
        out = []
        if ev in ("boot", "resume", "before_prime"):
            # a resume, a new print start or a restart ends a stop's pause
            # (screen.error) [EL-API-012]
            self.stop_fault = None
        if ev == "boot":
            self.booted = True
            self.depth, self.change, self.pending, self.late = 0, None, [], None
            self.last_active = st.get("active_tool")
            self.loaded = {n: t.get("loaded") for n, t in enumerate(st.get("tools", []))}
            out.append(("boot", {"TOOLS": st.get("tool_count"), "ACTIVE": st.get("active_tool")}))
        elif ev == "tool_state":
            if not self.booted:
                return        # INDX restoring its saved tool after a restart: boot says it
            new = params.get("TOOL")
            new = -1 if new is None else int(new)
            old = self.last_active
            self.last_active = new
            if old == new:
                return
            tools = st.get("tools", [])
            for n in ([old] if isinstance(old, int) and old >= 0 else []) + ([new] if new >= 0 else []):
                state = tools[n]["state"] if n < len(tools) else ("on_head" if n == new else "docked")
                out.append(("tool_state", {"TOOL": n, "STATE": state, "ACTIVE": new}))
        elif ev == "heating":
            act = st.get("active_tool")
            tool = params.get("TOOL", act)
            target = float(params.get("TARGET") or 0.0)
            ext = self._vars("extruder", now)
            ready = 1 if params.get("READY") is not None and int(params.get("READY")) else 0
            if not ready and target > 0:
                ready = 1 if abs(float(ext.get("temperature", 0.0) or 0.0) - target) <= READY_BAND else 0
            key = (tool, round(target, 1), ready)
            if key == self.last_heat:
                return
            self.last_heat = key
            out.append(("heating", {"TOOL": tool, "TARGET": target, "READY": ready}))
        elif ev == "filament_state":
            tool = params.get("TOOL")
            loaded = 1 if params.get("LOADED") else 0
            if tool is None or self.loaded.get(int(tool)) == bool(loaded):
                return
            self.loaded[int(tool)] = bool(loaded)
            out.append(("filament_state", {"TOOL": int(tool), "LOADED": loaded}))
        elif ev == "stop":
            src = self.ext_source or params.get("SOURCE") or "indx"
            self.ext_source = None
            p = {"REASON": params.get("REASON") or "", "TOOL": st.get("active_tool"), "SOURCE": src,
                 "CHECK": params.get("CHECK") or ""}
            self.stop = {"reason": p["REASON"], "source": src, "check": p["CHECK"], "tool": p["TOOL"],
                         "time": time.time()}
            self.stop_seq += 1
            if params.get("PAUSE"):
                # a stop that pauses the print: screen.error until that pause
                # ends; a stop without PAUSE keeps an earlier one [EL-API-012]
                try:
                    self._stop_arm(_stop_code(p["CHECK"]), p["REASON"])
                except Exception:
                    logging.exception("INDX extension API: screen error of a stop")
            out.append(("stop", p))
            if params.get("PAUSE"):
                out.append(("pause", {"TOOL": st.get("active_tool"), "REASON": p["REASON"]}))
        elif ev == "before_change":
            ps = self._vars("print_stats", now)
            p = {"FROM": params.get("FROM", st.get("active_tool")), "TO": params.get("TO"),
                 "PRINTING": 1 if ps.get("state") == "printing" else 0}
            out.append(("before_change", p))
        elif ev == "after_park":
            lp = st.get("last_park") or {}
            tool = params.get("TOOL")
            out.append(("after_park", {"TOOL": tool, "PARK_G": lp.get("change_g") if lp.get("tool") == tool else None}))
        elif ev == "before_pickup":
            lc = self._vars("gcode_macro _INDX_LC_STORE", now)
            valid = int(_num(lc.get("empty_valid", 0)) or 0)
            out.append(("before_pickup", {"TOOL": params.get("TOOL"),
                                          "EMPTY_G": round(float(_num(lc.get("empty_g", 0.0)) or 0.0), 1) if valid else None}))
        elif ev == "after_pickup":
            lk = st.get("last_pickup") or {}
            tool = params.get("TOOL")
            n = int(tool) if tool is not None else -1
            tools = st.get("tools", [])
            out.append(("after_pickup", {"TOOL": tool,
                                         "SEAT_G": lk.get("seat_g") if lk.get("tool") == tool else None,
                                         "LOCK_G": lk.get("lock_g") if lk.get("tool") == tool else None,
                                         "FROZEN": 1 if 0 <= n < len(tools) and tools[n]["state"] == "frozen" else 0}))
        elif ev == "before_return":
            th = self.printer.lookup_object("toolhead", None)
            pos = th.get_position() if th is not None else [None] * 4
            gm = self._vars("gcode_move", now)
            off = gm.get("homing_origin") or [0.0, 0.0, 0.0]
            x = params.get("X", pos[0] - off[0] if pos[0] is not None else None)
            y = params.get("Y", pos[1] - off[1] if pos[1] is not None else None)
            out.append(("before_return", {"TOOL": params.get("TOOL"), "X": x, "Y": y, "Z": params.get("Z")}))
        elif ev == "change_done":
            out.append(("change_done", {}))
        elif ev in ("pause", "resume"):
            p = {"TOOL": st.get("active_tool")}
            if params.get("REASON"):
                p["REASON"] = params.get("REASON")
            if ev == "resume":
                # REDONE: this RESUME redid a held tool change; FROM and TO
                # as on before_change / change_done, said by the macros that
                # ran the redo (_PICKUP_RESUME, _PICKUP_RESUME_END) [EL-API-010]
                p["REDONE"] = 1 if params.get("REDONE") else 0
                if p["REDONE"]:
                    p["FROM"] = params.get("FROM")
                    p["TO"] = params.get("TO")
            out.append((ev, p))
        else:
            # notify, dock_state: as given
            out.append((ev, dict(params)))
        for e, p in out:
            self._route(e, p, now)

    def _route(self, e, p, now):
        if self.late is not None:
            # the tool_state after a failed change goes to the macro hooks
            # before anything that follows it (a safe point: an event's
            # own delivery) [EL-API-010]
            self._late_macros()
        if e == "before_change":
            self.depth += 1
            if self.depth > 1:
                return        # a change command inside another (PRINT_TOOLCHANGE > CHANGE_TOOL)
            self.change = {"FROM": p.get("FROM"), "TO": p.get("TO"), "t0": now}
            self._deliver(e, p)
        elif e == "change_done":
            if self.depth == 0:
                return        # its change stopped: no change_done
            self.depth -= 1
            if self.depth > 0:
                return
            ch = self.change or {}
            self.change = None
            p = {"FROM": ch.get("FROM"), "TO": ch.get("TO"),
                 "SECONDS": round(now - ch.get("t0", now), 2)}
            self._flush()
            self._deliver(e, p)
        elif e in STATE_EVENTS and self.depth > 0:
            self.pending.append((e, p))
        else:
            self._flush()
            self._deliver(e, p)
            if e == "stop":
                self.depth, self.change = 0, None

    def _flush(self):
        while self.pending:
            e, p = self.pending.pop(0)
            self._deliver(e, p)

    def _guarded(self, e):
        if e in CHANGE_EVENTS or e == "stop" or self.depth > 0:
            return True
        tcv = self._vars("gcode_macro _TOOLCHANGE_VARS", None)
        return bool(int(_num(tcv.get("homing_busy", 0)) or 0) or int(_num(tcv.get("change_busy", 0)) or 0))

    def _deliver(self, e, p, python=True):
        # python False: the macro hooks only (their Python handlers had it)
        handlers = (getattr(self.printer, "event_handlers", {}) or {}).get("indx:" + e) if python else None
        macros = self.hooks.get(e, [])
        if not handlers and not macros:
            return
        if self.nesting >= MAX_NESTING:
            logging.warning("INDX extension API: %s not delivered, events nested %d deep", e, self.nesting)
            return
        guard = self._guarded(e)
        th = self.printer.lookup_object("toolhead", None)
        before = list(th.get_position()) if (guard and th is not None) else None
        stop = e == "stop"
        if stop:
            self.in_stop = True
        stops = self.stop_seq
        self.nesting += 1
        if guard:
            self.guard_depth += 1
        state = "_indx_event%d" % self.nesting
        who, err = None, None
        try:
            if guard:
                self.gcode.run_script_from_command("SAVE_GCODE_STATE NAME=%s" % state)
            if handlers:
                who = "a Python handler of indx:%s" % e
                try:
                    self.printer.send_event("indx:" + e, dict(p))
                except Exception as ex:
                    err = ex
            if err is None:
                for ext, macro in macros:
                    who = "the extension macro %s (%s)" % (macro, ext)
                    args = " ".join("%s=%s" % (k, _gval(v)) for k, v in p.items() if v is not None)
                    try:
                        self.gcode.run_script_from_command(("%s %s" % (macro, args)).strip())
                    except Exception as ex:
                        err = ex
                        break
            moved = False
            if before is not None:
                after = list(th.get_position())
                moved = any(abs(a - b) > 1e-6 for a, b in zip(after, before))
            if moved:
                gm = self.printer.lookup_object("gcode_move", None)
                if gm is not None and hasattr(gm, "reset_last_position"):
                    gm.reset_last_position()
                if err is None:
                    err = "it moved the head or the extruder (X%.2f Y%.2f Z%.2f E%.2f to X%.2f Y%.2f Z%.2f E%.2f); hooks never move inside a tool change, a station does that" % tuple(before[:4] + after[:4])
            elif guard:
                try:
                    self.gcode.run_script_from_command("RESTORE_GCODE_STATE NAME=%s" % state)
                except Exception:
                    logging.exception("INDX extension API: gcode state after %s", e)
        finally:
            self.nesting -= 1
            if guard:
                self.guard_depth -= 1
            if stop:
                self.in_stop = False
        if err is None:
            return
        msg = "INDX: %s failed on the %s event: %s" % (who, e, str(err).strip() or type(err).__name__)
        logging.error(msg)
        if stop or self.in_stop:
            # already stopping: report it, the stop goes on
            self.gcode.respond_raw("!! %s. The stop goes on." % msg)
            return
        self.ext_source = who
        raise_macro = self.printer.lookup_object("gcode_macro _INDX_RAISE", None)
        # the hook itself went through INDX's stop path already: no second stop
        if self.stop_seq == stops and raise_macro is not None and not getattr(raise_macro, "in_script", False):
            self.gcode.run_script_from_command('_INDX_RAISE MSG=%s' % _gval(msg + ". Stopped where INDX was"))
        self.ext_source = None
        raise self.gcode.error(msg)


    # ---- stage 3: the tool manager -------------------------------------------

    def _modes(self):
        m = self.manager
        return {"tool_commands": "tool_manager" if m is not None and getattr(m, "owns_tool_commands", False) else "indx",
                "temp_commands": self.temp_mode,
                "change_tool": self.change_tool,
                "spoolman": "off" if m is not None and getattr(m, "spoolman_link", "on") == "off" else "indx"}

    def _check_sync(self):
        # The Kalico internals the latch move unsync relies on
        # (TESTED_KALICO). Checked at start, before anything can move: a
        # build without them refuses the tool manager role instead of moving
        # a synced stepper with the latch.
        if getattr(self.manager, "owns_temp_commands", False):
            self.temp_mode = "tool_manager"
        ext = self.printer.lookup_object("extruder", None)
        es = getattr(ext, "extruder_stepper", None)
        missing = []
        if ext is None or not hasattr(ext, "get_trapq"):
            missing.append("extruder.get_trapq")
        if es is None or not hasattr(es, "sync_to_extruder") or not hasattr(es, "motion_queue"):
            missing.append("ExtruderStepper.sync_to_extruder/motion_queue")
        elif not hasattr(getattr(es, "stepper", None), "get_trapq"):
            missing.append("MCU_stepper.get_trapq")
        if missing:
            raise self.printer.config_error(
                "INDX: this Kalico does not have the extruder sync internals INDX was checked against (%s), so INDX cannot unsync the tool manager's steppers before a latch move. The tool manager %s is refused: update Kalico and INDX, or remove role: tool_manager."
                % (", ".join(missing), self.manager.name))
        build = ""
        try:
            sv = str(self.printer.get_start_args().get("software_version", ""))
            mm = re.search(r"-g([0-9a-f]{7,})", sv)
            build = mm.group(1)[:8] if mm else ""
        except Exception:
            pass
        if not build or not any(t.startswith(build) or build.startswith(t) for t in TESTED_KALICO):
            self.sync_note = ("Kalico build %s is not one the latch move unsync was checked against (%s); its structural check passed. Report it if a latch move misbehaves with synced steppers."
                              % (build or "unknown", ", ".join(TESTED_KALICO)))

    def _install_temp_commands(self):
        """INDX's M104/M109 (the heat rules are INDX_SET_TEMP). Registered at
        klippy:ready, after every [gcode_macro] rename has run at connect,
        so nothing collides when Klipper loads."""
        ext = self.printer.lookup_object("extruder", None)
        base = getattr(ext, "cmd_M104", None)
        if base is not None:
            # INDX's handle on Klipper's own M104, whoever defines M104.
            # Already there: a [gcode_macro M104] of the printer's own renamed
            # the builtin to it
            try:
                self.gcode.register_command("M99104", base, desc="INDX: Klipper's own M104 (INDX_SET_TEMP sets the nozzle through it)")
            except Exception:
                pass
        if self.manager is not None and getattr(self.manager, "owns_temp_commands", False):
            self.temp_mode = "tool_manager"
            return
        own = []
        for cmd, wait in (("M104", 0), ("M109", 1)):
            prev = self.gcode.register_command(cmd, None)
            if prev is None:
                continue      # no [extruder]: nothing to wrap
            if getattr(prev, "__self__", None) is not ext:
                # not Klipper's own any more: the printer's config wraps it
                # (a [gcode_macro M104] with rename_existing, in any case): kept
                self.gcode.register_command(cmd, prev)
                own.append(cmd)
                continue
            self.gcode.register_command(cmd, (lambda gcmd, w=wait: self._cmd_temp(gcmd, w)),
                                        desc=("Set the nozzle temperature and wait to within 5 C" if wait else "Set the nozzle temperature")
                                        + " with INDX's heat rules (INDX_SET_TEMP); a T for a tool that is not on the head is ignored")
        if own:
            self.temp_mode = "printer_cfg"
            self.gcode.respond_info(
                "INDX: your config defines %s itself, so INDX does not add its own. INDX's heat rules (no heating with an empty head, a parked tool or a tool without heating) apply only if it calls INDX_SET_TEMP TARGET=<S> WAIT=<0 for M104, 1 for M109> SRC=<M104 or M109> [TOOL=<T>]."
                % " and ".join(own))

    def _install_change_tool(self):
        """CHANGE_TOOL, INDX's public tool change, when nothing has registered
        it: a tool manager (AFC) owns CHANGE_TOOL itself. Registered at
        klippy:ready, after every module and macro, so it never collides.
        INDX's own callers run _INDX_CHANGE_TOOL. [EL-API-005]"""
        prev = self.gcode.register_command("CHANGE_TOOL", None)
        if prev is not None:
            self.gcode.register_command("CHANGE_TOOL", prev)
            self.change_tool = "other"
            if self.manager is None:
                self.gcode.respond_info(
                    "INDX: CHANGE_TOOL is registered by something else (a tool manager such as AFC, or a macro of your own), "
                    "so INDX does not add its own. INDX's tool change is _INDX_CHANGE_TOOL TOOL=<n>; INDX's T<n> and the "
                    "INDX Suite interface use it.")
            return
        self.change_tool = "indx"
        self.gcode.register_command(
            "CHANGE_TOOL", self.cmd_CHANGE_TOOL,
            desc="Change to TOOL=n: park the tool on the head, pick up n, apply its offsets, heat to TEMP= if given. "
                 "Needs: measured docks (homes X and Y first if needed, never Z; HOME=all: all axes). Moves: the head to the docks and back. Saves: active_tool, global_z_offset")

    def cmd_CHANGE_TOOL(self, gcmd):
        # KEEP_F=1: the change puts the feedrate of the call back at its end
        # (a slicer may leave the F out of its next travel) [EL-TC-117]. KEEP_F is
        # INDX's own: a KEEP_F= the user passes comes before this one, and
        # Klipper and Kalico keep the last value of a parameter given twice, so
        # it always reads 1 (a user's KEEP_F=0 or a bad value is never read).
        # It only puts the feedrate back, which a CHANGE_TOOL always does.
        self.gcode.run_script_from_command(("_INDX_CHANGE_TOOL " + gcmd.get_raw_command_parameters()).strip() + " KEEP_F=1")

    def _cmd_temp(self, gcmd, wait):
        name = "M109" if wait else "M104"
        p = gcmd.get_command_parameters()
        raw = str(p.get("S", "0")).strip() or "0"
        try:
            float(raw)
        except ValueError:
            raise gcmd.error("%s: S%s is not a temperature" % (name, raw))
        args = "TARGET=%s WAIT=%d SRC=%s" % (raw, wait, name)
        if "T" in p:
            try:
                args += " TOOL=%d" % int(float(p["T"]))
            except ValueError:
                raise gcmd.error("%s: T%s is not a tool number" % (name, p["T"]))
        self.gcode.run_script_from_command("INDX_SET_TEMP " + args)

    def cmd_INDX_TOOL_MANAGER(self, gcmd):
        m = self.manager
        modes = self._modes()
        gcmd.respond_info("INDX > Tool manager: %s %s. T<n>: %s. M104/M109: %s. Spoolman: %s." % (
            m.name, getattr(m, "version", ""), modes["tool_commands"], modes["temp_commands"], modes["spoolman"]))

    def _ready_manager(self):
        m = self.manager
        helps = getattr(self.gcode, "gcode_help", None)
        if isinstance(helps, dict):
            helps.update(getattr(self, "held_help", {}))
        # registered only while a tool manager is: a KlipperScreen menu
        # (enable: sees command names, not printer.indx_api) can test for it
        # [EL-API-008]
        self.gcode.register_command("INDX_TOOL_MANAGER", self.cmd_INDX_TOOL_MANAGER,
                                    desc="Says which tool manager drives INDX. The command exists only while one is registered")
        if getattr(m, "owns_tool_commands", False):
            self._take_tool_commands()
        modes = self._modes()
        text = "%s %s: T<n> %s, M104/M109 %s, Spoolman %s; latch moves unsync the steppers synced to the extruder" % (
            m.name, getattr(m, "version", ""), modes["tool_commands"], modes["temp_commands"], modes["spoolman"])
        logging.info("INDX tool manager: %s", text)
        if self.sync_note:
            logging.info("INDX tool manager: %s", self.sync_note)
            self.gcode.respond_info("INDX tool manager: " + self.sync_note)
        clog = self.printer.lookup_object("indx_clog", None)
        if clog is not None and hasattr(clog, "log_event"):
            try:
                clog.log_event("tool_manager", text, force=True, ext=m.name, modes=modes,
                               kalico_note=self.sync_note or "")
            except Exception:
                logging.exception("INDX tool manager: support log entry")

    def _take_tool_commands(self):
        # owns_tool_commands: a T<n> that is still INDX's stock macro
        # (gcode: CHANGE_TOOL TOOL=n, indx.cfg) refuses, so a slicer's T<n>
        # never changes tools behind the manager. A T<n> the manager took
        # over (its own command, or its own body in the macro) is left alone.
        try:
            settings = self.printer.lookup_object("configfile").get_status(self._now()).get("settings", {})
        except Exception:
            settings = {}
        for name, obj in self.printer.lookup_objects("gcode_macro"):
            if not name.startswith("gcode_macro "):
                continue
            alias = name.split(None, 1)[1].strip().upper()
            mt = re.match(r"^T(\d+)$", alias)
            if not mt:
                continue
            n = int(mt.group(1))
            body = " ".join(str((settings.get(name.lower()) or {}).get("gcode", "")).split()).upper()
            if body not in ("CHANGE_TOOL TOOL=%d" % n, "_INDX_CHANGE_TOOL TOOL=%d" % n):
                continue
            prev = self.gcode.register_command(alias, None)
            if prev is None:
                continue
            if getattr(prev, "__self__", None) is not obj:
                self.gcode.register_command(alias, prev)       # not the stock macro's command
                continue
            self.gcode.register_command(alias, self._refuse_t(alias),
                                        desc="INDX: refused, the tool manager %s owns T<n> and has not taken over %s" % (self.manager.name, alias))

    def _refuse_t(self, alias):
        def cmd(gcmd):
            raise gcmd.error("%s: the tool manager %s owns the T<n> commands (owns_tool_commands) but %s is still INDX's own macro, so INDX does not change tools from it. The manager defines %s. Nothing moved."
                             % (alias, self.manager.name, alias, alias))
        return cmd

    def _tm_check(self, gcmd, name):
        if self.manager is None:
            raise gcmd.error("%s is INDX's tool manager command: no [indx_extension] with role: tool_manager is registered. Use CHANGE_TOOL / PARK_TOOL. Nothing moved." % name)
        th = self.printer.lookup_object("toolhead")
        homed = str(th.get_status(self._now()).get("homed_axes", ""))
        if not all(a in homed for a in "xyz"):
            raise gcmd.error("%s: X, Y and Z must be homed first (homed: %s). INDX does not home from here: run G28 first. Nothing moved." % (name, homed or "none"))
        tcv = self._vars("gcode_macro _TOOLCHANGE_VARS", None)
        if int(_num(tcv.get("homing_busy", 0)) or 0):
            raise gcmd.error("%s: G28 is running. Nothing moved." % name)
        # A tool change inside another, from a hook: refused up front, for
        # every RETURN (a hook inside a change or G28 may not move at all)
        if self.tm_busy or self.return_none:
            raise gcmd.error("%s: %s is still running (a hook may not change tools). Nothing moved." % (name, self.tm_busy or "an INDX_CHANGE_TOOL"))
        if self.guard_depth > 0:
            raise gcmd.error("%s: called from an extension hook inside a tool change or G28 (a hook may not change tools). Nothing moved." % name)

    def _set_outer(self, cmd):
        # what RESUME redoes after a failed pickup in a print (_PICKUP_SEAT_FAIL)
        if self.printer.lookup_object("gcode_macro _PICKUP_SEAT_FAIL", None) is not None:
            self.gcode.run_script_from_command(
                "SET_GCODE_VARIABLE MACRO=_PICKUP_SEAT_FAIL VARIABLE=outer_cmd VALUE='\"%s\"'" % cmd)

    def _active(self):
        svv = self._vars("save_variables", None)
        v = _num(svv.get("active_tool"))
        return int(v) if isinstance(v, (int, float)) else -1

    def _from_file(self):
        """True while the running print file's own line runs (virtual_sdcard):
        an error raised now ends that print. Not known: True, so nothing
        pauses."""
        try:
            return bool(self.printer.lookup_object("virtual_sdcard").is_cmd_from_sd())
        except Exception:
            return True

    def _pause_print(self, reason):
        """A failed manager command sent from outside the file of a running
        print (the console, a manager's own timer): heater off, motors
        kept on, the base PAUSE (never a client PAUSE macro, which may move
        the head), the pause event. Not printing: nothing, the error alone.
        From the print file: the error alone too. It ends the print
        (virtual_sdcard: print_stats error, on_error_gcode), and a pause
        before it would outlive the print: pause_resume stays paused, and the
        next print's PAUSE does nothing ("Print already paused") [EL-PY-045]"""
        ps = self._vars("print_stats", None)
        if ps.get("state") != "printing" or self._from_file():
            return
        try:
            settings = self.printer.lookup_object("configfile").get_status(self._now()).get("settings", {})
        except Exception:
            settings = {}
        base = (settings.get("gcode_macro pause") or {}).get("rename_existing") or "PAUSE"
        for line in ("M99104 S0", "SET_IDLE_TIMEOUT TIMEOUT=43200", base):
            try:
                self.gcode.run_script_from_command(line)
            except Exception:
                logging.exception("INDX tool manager: %s after a failed command", line)
        # the base PAUSE ran: screen.error for this pause, the check of the
        # stop this command recorded, if any [EL-API-012]
        try:
            code = _stop_code(self.stop.get("check")) if self.stop and self.stop_seq > self.tm_stop0 else "stop"
            self._stop_arm(code, reason, now=True)
        except Exception:
            logging.exception("INDX tool manager: screen error after a failed command")
        try:
            self.fire("pause", {"REASON": reason})
        except Exception:
            logging.exception("INDX tool manager: pause event")

    def _fail(self, gcmd, what, err):
        msg = str(err).strip() or type(err).__name__
        self._pause_print("%s failed: %s" % (what, msg))
        raise gcmd.error("%s failed: %s" % (what, msg))

    def _held(self):
        pf = self._vars("gcode_macro _PICKUP_SEAT_FAIL", None)
        return bool(int(_num(pf.get("held", 0)) or 0))

    # A held pickup has paused before INDX_CHANGE_TOOL raises. In a print file
    # that error ends the print, but the pause must stay: RESUME redoes the
    # change and goes on in the file, still open. Another file loaded (or this
    # one reset) ends that way on, and a pause left then would make the new
    # print's PAUSE do nothing: cleared there, only after such a hold, and with
    # it what RESUME would redo (held, pending), or a RESUME in the new print
    # would run the old change. A tool that may be on the head stays recorded
    # (seat_suspect) [EL-PY-045]
    held_file = False

    def _watch_held(self):
        self.printer.register_event_handler("virtual_sdcard:reset_file", self._file_reset)

    def _file_reset(self):
        held, self.held_file = self.held_file, False
        if not held:
            return
        todo = []
        if getattr(self.printer.lookup_object("pause_resume", None), "is_paused", False):
            todo.append("CLEAR_PAUSE")
        pf = self._vars("gcode_macro _PICKUP_SEAT_FAIL", None)
        if self._held() or int(_num(pf.get("pending", 0)) or 0):
            if int(_num(self._vars("gcode_macro PRIME_GRID", None).get("held", 0)) or 0):
                # the state clear would also stop a held prime's heater-off timer
                todo += ["SET_GCODE_VARIABLE MACRO=_PICKUP_SEAT_FAIL VARIABLE=%s VALUE=0" % v for v in ("held", "pending")]
            else:
                # variables and the idle timeout only, as at every print start
                todo.append("_INDX_PRINT_STATE_CLEAR")
        for line in todo:
            try:
                self.gcode.run_script_from_command(line)
            except Exception:
                logging.exception("INDX tool manager: %s after an ended print", line)

    def cmd_INDX_CHANGE_TOOL(self, gcmd):
        self._tm_check(gcmd, "INDX_CHANGE_TOOL")
        self.tm_stop0 = self.stop_seq
        tool = gcmd.get_int("TOOL", minval=0)
        count = int(_num(self._vars("gcode_macro TOOL_POSITIONS", None).get("tool_count", 0)) or 0)
        if tool >= count:
            raise gcmd.error("INDX_CHANGE_TOOL: TOOL=%d, this INDX has docks 0 to %d. Nothing moved." % (tool, count - 1))
        temp = gcmd.get_float("TEMP", None)
        ret = gcmd.get("RETURN", "print").strip().lower()
        if ret not in RETURN_MODES:
            raise gcmd.error("INDX_CHANGE_TOOL: RETURN=%s, use %s. Nothing moved." % (ret, " or ".join(RETURN_MODES)))
        what = "INDX_CHANGE_TOOL TOOL=%d" % tool
        tp = (" TEMP=%.1f" % temp) if temp is not None else ""
        self._set_outer("INDX_CHANGE_TOOL TOOL=%d%s RETURN=%s" % (tool, tp, ret))
        # RETURN=none: _CHANGE_TOOL_APPLY keeps the head at the clearance line
        # (no Z drop) and _PICKUP_FINISH sets the offsets with MOVE=0; both
        # read printer.indx_api.return_none
        self.return_none = ret == "none"
        self.tm_busy = what
        try:
            self.gcode.run_script_from_command("_INDX_CHANGE_TOOL TOOL=%d%s" % (tool, tp))
        except Exception as e:
            self.return_none = False
            self.tm_busy = None
            self._set_outer("")
            self._fail(gcmd, what, e)
        finally:
            self.tm_busy = None
        self.return_none = False
        if self._held():
            # _PICKUP_SEAT_FAIL or the pickup position check paused the print through INDX's stop path
            # (heater off, the stop and pause events); RESUME redoes this change
            if self._from_file():
                self.held_file = True
            raise gcmd.error("%s failed: the pickup stopped (not seated, or X or Y may have lost steps) and the print is paused (see above). Fix it, then RESUME: INDX redoes this change and then sends the resume event." % what)
        self._set_outer("")
        act = self._active()
        if act != tool:
            self._fail(gcmd, what, "INDX has %s on the head afterwards, not T%d" % (("T%d" % act) if act >= 0 else "an empty head", tool))

    def cmd_INDX_PARK_TOOL(self, gcmd):
        self._tm_check(gcmd, "INDX_PARK_TOOL")
        self.tm_stop0 = self.stop_seq
        zhop = _num(self._vars("gcode_macro TOOL_POSITIONS", None).get("z_hop", 0.0))
        zhop = float(zhop) if isinstance(zhop, (int, float)) else 0.0
        self.tm_busy = "INDX_PARK_TOOL"
        try:
            # Z clears first, as in a change: the travel to the dock never
            # drags over the print
            self.gcode.run_script_from_command("PARK_TOOL ZHOP=%.3f" % zhop)
        except Exception as e:
            self.tm_busy = None
            self._fail(gcmd, "INDX_PARK_TOOL", e)
        finally:
            self.tm_busy = None
        act = self._active()
        if act != -1:
            self._fail(gcmd, "INDX_PARK_TOOL", "INDX has T%d on the head afterwards, not an empty head" % act)


    # ---- PAUSE: never into the docks or a station ------------------------------

    def _wrap_pause(self):
        """Registered at klippy:ready, after every [gcode_macro] rename ran at
        connect: PAUSE is then the printer's own macro (or Klipper's)."""
        prev = self.gcode.register_command("PAUSE", None)
        if prev is None:
            return
        self.pause_prev = prev
        desc = (getattr(self.gcode, "gcode_help", {}) or {}).get("PAUSE") or "Pauses the current print"
        self.gcode.register_command("PAUSE", self.cmd_PAUSE, desc=desc)

    # ---- the gantry level: never into a camera on the bed ----------------------

    def _wrap_level(self):
        """As _wrap_pause: at klippy:ready each command is Klipper's own or
        the printer's macro over it. [EL-CAL-025]"""
        for cmd in ("QUAD_GANTRY_LEVEL", "Z_TILT_ADJUST"):
            prev = self.gcode.register_command(cmd, None)
            if prev is None:
                continue
            self.level_prev[cmd] = prev
            desc = (getattr(self.gcode, "gcode_help", {}) or {}).get(cmd) or "Level the gantry"
            self.gcode.register_command(cmd, lambda gcmd, c=cmd: self._level(gcmd, c), desc=desc)

    def _level(self, gcmd, cmd):
        if (_num(self._vars("save_variables", None).get("cam_on_bed")) == 1
                and self.printer.lookup_object("gcode_macro _INDX_CAM_BED_CHECK", None) is not None):
            sec = "quad_gantry_level"
            if cmd != "QUAD_GANTRY_LEVEL":
                sec = "z_tilt_ng" if self.printer.lookup_object("z_tilt_ng", None) is not None else "z_tilt"
            z = gcmd.get_float("HORIZONTAL_MOVE_Z", None)
            # its error ends this command before anything moves
            self.gcode.run_script_from_command('_INDX_CAM_BED_CHECK WHAT="%s" LEVEL=%s SPOT=0%s'
                                               % (cmd, sec, "" if z is None else " TRAVEL=%.3f" % z))
        self.level_prev[cmd](gcmd)

    # ---- RELOAD_GCODE_MACROS: never during a print ----------------------------

    def _wrap_reload(self):
        """Kalico's RELOAD_GCODE_MACROS compiles every [gcode_macro] anew in
        Klipper's main thread, which blocks Klipper long enough for the
        heaters to switch off and a print to stop on a heater error
        [EL-API-003]. Refused during a print (printing or paused), and with a
        heater on unless FORCE=1. Mid-print only paused with every heater's
        target at 0 (extruders, bed, generic heaters) and FORCE=1, with a
        warning; the RESUME reheats. Outside a print a refusal is an error,
        so a script or the console sees the reload did not happen. During a
        print it is a message only: an error raised from the print file
        itself would end the print, and a refusal must never do that.
        [EL-API-006]
        A reload that held Klipper for RELOAD_SAY_S or more can leave the MCU
        clock estimates off for minutes (indx_clog.py, HOLD_STALL_S), and a
        move then ends in "Timer too close": said once it is done. Paused it
        is said before, with the wait: a restart would end the print."""
        prev = self.gcode.register_command("RELOAD_GCODE_MACROS", None)
        if prev is None:
            return
        self.reload_prev = prev
        desc = (getattr(self.gcode, "gcode_help", {}) or {}).get("RELOAD_GCODE_MACROS") or "Reload the gcode macros"
        self.gcode.register_command("RELOAD_GCODE_MACROS", self.cmd_RELOAD_GCODE_MACROS,
                                    desc=desc + " (INDX: refused during a print, and with a heater on unless FORCE=1; paused with every heater target 0: FORCE=1)")

    def _heating(self, now, strict=False):
        # the heaters with a target, by name. strict: None when the targets
        # cannot be read (no heaters object, an error), so nothing is assumed off
        ph = self.printer.lookup_object("heaters", None)
        out = []
        if ph is None:
            return None if strict else out
        try:
            for name in ph.get_all_heaters():
                h = ph.lookup_heater(name)
                if h.get_temp(now)[1] > 0.0:
                    out.append(name)
        except Exception:
            logging.exception("INDX: heater targets")
            if strict:
                return None
        return out

    def cmd_RELOAD_GCODE_MACROS(self, gcmd):
        now = self._now()
        ps = self.printer.lookup_object("print_stats", None)
        state = ps.get_status(now).get("state") if ps is not None else None
        sd = self.printer.lookup_object("virtual_sdcard", None)
        try:
            sd_active = bool(sd is not None and sd.is_active())
        except Exception:
            sd_active = False
        force = gcmd.get_int("FORCE", 0, minval=0, maxval=1)
        if state == "paused" and not sd_active:
            hot = self._heating(now, strict=True)
            if hot is None:
                gcmd.respond_raw("!! INDX: RELOAD_GCODE_MACROS refused while paused: the heater targets could not be read. Reload the macros after the print.")
                return
            if hot:
                gcmd.respond_raw("!! INDX: RELOAD_GCODE_MACROS refused while paused with %s heating (target above 0). It holds Klipper for about 20 s on a small host (Raspberry Pi 3B) and the heaters switch off meanwhile. To reload in a pause: M140 S0 (and M104 S0 if needed), wait until every target is 0, then RELOAD_GCODE_MACROS FORCE=1."
                                 % ", ".join(hot))
                return
            if not force:
                gcmd.respond_raw("!! INDX: RELOAD_GCODE_MACROS refused during a print (paused). Every heater target is 0: RELOAD_GCODE_MACROS FORCE=1 reloads now; Klipper stalls about 20 s on a small host (Raspberry Pi 3B). Reheat the bed (M190) before RESUME.")
                return
            gcmd.respond_raw("!! INDX: RELOAD_GCODE_MACROS FORCE=1 while paused, every heater target 0: Klipper stalls about 20 s on a small host (Raspberry Pi 3B) while the macros compile. A move right after it can end in 'Timer too close': wait 5 minutes before anything moves (FIRMWARE_RESTART is at once, but ends the print). Reheat the bed (M190) before RESUME; the RESUME reheats the nozzle.")
            self.reload_prev(gcmd)
            self._trim_config()
            self.tools_macro = self.printer.lookup_object("gcode_macro _INDX_TOOLS", None)
            return
        if state in ("printing", "paused") or sd_active:
            gcmd.respond_raw("!! INDX: RELOAD_GCODE_MACROS refused during a print (%s). It compiles every macro again and holds Klipper for about 20 s on a small host (Raspberry Pi 3B): the head stops, the heaters switch off and the print ends on a heater error. Reload the macros after the print."
                             % (state if state in ("printing", "paused") else "printing from a file"))
            return
        hot = self._heating(now)
        if hot and not force:
            raise gcmd.error("INDX: RELOAD_GCODE_MACROS refused with %s heating. It holds Klipper for about 20 s on a small host (Raspberry Pi 3B), the heaters switch off meanwhile and Klipper may stop on a heater error. Turn the heaters off first, or RELOAD_GCODE_MACROS FORCE=1."
                             % ", ".join(hot))
        self.reload_prev(gcmd)
        took = self._now() - now
        if took >= RELOAD_SAY_S:
            gcmd.respond_raw("!! INDX: RELOAD_GCODE_MACROS held Klipper up %.0f s. A move right after it can end in 'Timer too close': run FIRMWARE_RESTART before anything moves."
                             % took)
        # a reload that built the config status again gets it trimmed again
        self._trim_config()
        self.tools_macro = self.printer.lookup_object("gcode_macro _INDX_TOOLS", None)

    def _pause_macro(self):
        """The printer's own [gcode_macro PAUSE] and its base command name, or (None, None)."""
        for name, obj in self.printer.lookup_objects("gcode_macro"):
            if name.split(None, 1)[-1].upper() == "PAUSE":
                return obj, getattr(obj, "rename_existing", None)
        return None, None

    def _macro_map(self):
        return {name.split(None, 1)[-1].upper(): obj for name, obj in self.printer.lookup_objects("gcode_macro")
                if name.startswith("gcode_macro ")}

    def _render(self, macro, params, homed=True):
        """A macro's G-code as it would run now, with X, Y and Z homed (a
        client PAUSE moves only when homed) and the action_* calls inert.
        None: it cannot be rendered here (not a Jinja macro, an error)."""
        tw = getattr(macro, "template", None)
        tpl = getattr(tw, "template", None)
        if tpl is None or not hasattr(tpl, "render") or not hasattr(tw, "create_template_context"):
            return None
        ctx = dict(getattr(macro, "variables", {}) or {})
        ctx.update(tw.create_template_context())
        if homed and "printer" in ctx:
            ctx["printer"] = _Homed(ctx["printer"])
        ctx["params"] = dict(params)
        ctx["rawparams"] = " ".join("%s=%s" % kv for kv in params.items())
        for k in list(ctx):
            if k.startswith("action_"):
                ctx[k] = _inert
        try:
            return str(tpl.render(ctx))
        except Exception as e:
            # one line, no traceback: a user's macro that reads a variable this
            # render does not have is common and the check's answer is the same
            # [EL-UI-046]
            logging.info("INDX: the PAUSE check could not render %s (%s: %s)", getattr(macro, "alias", "a macro"), type(e).__name__, e)
            return None

    def pause_moves(self):
        """(absolute G-code Y targets of the PAUSE macro and what it calls,
        whether it calls _INDX_PAUSE_PARK, readable)."""
        pm, base = self._pause_macro()
        if pm is None:
            return [], False, True
        macros = self._macro_map()
        skip = {"PAUSE", "RESUME", "CANCEL_PRINT", "_INDX_PAUSE_PARK", "_INDX_SAFE_PAUSE"} | ({base.upper()} if base else set())
        out = {"ys": [], "indx": False, "ok": True}

        def walk(m, params, depth):
            text = self._render(m, params)
            if text is None:
                out["ok"] = False
                return
            absolute = True
            for raw in text.splitlines():
                line = raw.split(";", 1)[0].strip()
                if not line:
                    continue
                words = line.split()
                cmd = words[0].upper()
                if cmd == "G90":
                    absolute = True
                elif cmd == "G91":
                    absolute = False
                elif cmd in ("G0", "G1") and absolute:
                    for w in words[1:]:
                        if w[:1].upper() == "Y":
                            try:
                                out["ys"].append(float(w[1:]))
                            except ValueError:
                                out["ok"] = False
                elif cmd == "_INDX_PAUSE_PARK":
                    out["indx"] = True
                elif cmd in macros and cmd not in skip and depth < 4:
                    sub = {}
                    for w in words[1:]:
                        if "=" in w:
                            k, v = w.split("=", 1)
                            sub[k.upper()] = v.strip('"')
                    walk(macros[cmd], sub, depth + 1)
        walk(pm, {}, 0)
        return out["ys"], out["indx"], out["ok"]

    def _pause_verdict(self):
        """The printer's own PAUSE against the dock zone: state none (no PAUSE
        macro), safe, unsafe or unknown, the Y targets and why."""
        v = {"state": "unknown", "ys": [], "why": "", "indx_park": False}
        pm, base = self._pause_macro()
        if pm is None:
            v["state"] = "none"
            self.pause_park = v
            return v
        tp = self._vars("gcode_macro TOOL_POSITIONS", None)
        pp = self._vars("gcode_macro _INDX_PAUSE_PARK", None)
        clear = _num(tp.get("clearance_y"))
        try:
            ys, indx, ok = self.pause_moves()
        except Exception:
            logging.exception("INDX: PAUSE check")
            ys, indx, ok = [], False, False
        v["ys"], v["indx_park"] = [round(y, 2) for y in ys], indx
        if not isinstance(clear, (int, float)):
            v["why"] = "the dock clearance line is not known yet"
            self.pause_park = v
            return v
        dd = -1.0 if float(_num(tp.get("dock_dir", -1)) or -1) < 0 else 1.0
        gm = self._vars("gcode_move", None)
        oy = 0.0
        try:
            oy = float(gm.get("homing_origin")[1])
        except Exception:
            pass
        min_clear = float(_num(pp.get("min_clear", 30.0)) or 30.0)
        bad = []
        for y in ys:
            d = (float(clear) - (y + oy)) * dd   # > 0: on the bed side
            if d < 0.001:
                bad.append("Y%.1f, in the dock zone (behind the clearance line Y%.1f)" % (y, float(clear) - oy))
            elif d < min_clear:
                bad.append("Y%.1f, %.0f mm from the dock zone (clearance line Y%.1f: a RESUME that primes there drips onto the docks or a station)" % (y, d, float(clear) - oy))
        if bad:
            v["state"], v["why"] = "unsafe", ", and ".join(bad)
        elif not ok:
            v["why"] = "its G-code could not be read here"
        else:
            v["state"] = "safe"
        self.pause_park = v
        return v

    def _behind_line(self):
        tp = self._vars("gcode_macro TOOL_POSITIONS", None)
        clear = _num(tp.get("clearance_y"))
        th = self.printer.lookup_object("toolhead", None)
        if th is None or not isinstance(clear, (int, float)):
            return False
        try:
            y = float(th.get_position()[1])
        except Exception:
            return False
        dd = -1.0 if float(_num(tp.get("dock_dir", -1)) or -1) < 0 else 1.0
        return (y - float(clear)) * dd > 0.001

    def cmd_PAUSE(self, gcmd):
        # no pressure advance from the pause on: its retraction and park are
        # not printing (indx_tc_fast.py, the gate) [EL-TC-079]
        tc = self.printer.lookup_object("indx_tc_fast", None)
        if tc is not None and hasattr(tc, "pa_pause"):
            tc.pa_pause()
        pp = self._vars("gcode_macro _INDX_PAUSE_PARK", None)
        pm, base = self._pause_macro()
        guard = pp.get("guard", True) not in (False, 0, "False", "false", "0")
        if not guard or pm is None or not base or self.printer.lookup_object("gcode_macro _INDX_SAFE_PAUSE", None) is None:
            return self.pause_prev(gcmd)
        why = ""
        if self._behind_line():
            why = "the head is behind the dock clearance line"
        else:
            v = self._pause_verdict()
            if v["state"] == "unsafe":
                why = "your PAUSE macro parks at " + v["why"]
        if not why:
            return self.pause_prev(gcmd)
        self.gcode.run_script_from_command("_INDX_SAFE_PAUSE WHY=\"%s\"" % why.replace("\"", "'").replace(";", ","))

    def cmd_INDX_PAUSE_Z(self, gcmd):
        # [EL-TC-123] RESUME restores PAUSE_STATE, the Z offset of before the pause
        # with it: a trim saved in the pause would be gone after RESUME, and
        # the next park's Z sync would fold the difference back into
        # global_z_offset. Only while paused, only that one state; INDX's own
        # holds save it again from the live offset before they resume.
        z = gcmd.get_float("Z")
        move = gcmd.get_int("MOVE", 1)
        pr = self.printer.lookup_object("pause_resume", None)
        gm = self.printer.lookup_object("gcode_move", None)
        if pr is None or gm is None or not getattr(pr, "is_paused", False):
            return
        d = pause_state_z(getattr(gm, "saved_states", None), z, move)
        if d is not None:
            logging.info("INDX: first-layer trim in a pause: PAUSE_STATE Z offset %+.4f mm (now %.4f)", d, z)

    def cmd_INDX_PAUSE_CHECK(self, gcmd):
        tp = self._vars("gcode_macro TOOL_POSITIONS", None)
        if not isinstance(_num(tp.get("clearance_y")), (int, float)) and \
                self.printer.lookup_object("gcode_macro _INDX_BUILD_TOOLS", None) is not None:
            try:
                self.gcode.run_script_from_command("_INDX_BUILD_TOOLS")
            except Exception:
                logging.exception("INDX: PAUSE check, _INDX_BUILD_TOOLS")
        v = self._pause_verdict()
        quiet = gcmd.get_int("QUIET", 0)
        if v["state"] == "unsafe":
            gcmd.respond_raw("!! INDX ! Your PAUSE macro parks the head at %s. INDX pauses with its own park instead "
                             "(_INDX_PAUSE_PARK: out to the clearance line, then only on the bed side) until it is fixed. "
                             "Fix: in your PAUSE macro, after the base PAUSE, replace the park move (G1 X.. Y..) with "
                             "_INDX_PAUSE_PARK; Mainsail and Fluidd: set variable_custom_park_y in your _CLIENT_VARIABLE "
                             "(with variable_use_custom_pos: True) to a Y on the bed side, or set variable_user_pause_macro "
                             "to _INDX_PAUSE_PARK and the park on the bed side." % v["why"])
        elif not quiet:
            if v["state"] == "safe":
                gcmd.respond_info("INDX ok PAUSE: your PAUSE macro parks on the bed side, clear of the docks and stations%s."
                                  % (" (it calls _INDX_PAUSE_PARK)" if v["indx_park"] else ""))
            elif v["state"] == "none":
                gcmd.respond_info("INDX ok PAUSE: no PAUSE macro of your own; the base PAUSE does not move the head.")
            else:
                gcmd.respond_info("INDX > PAUSE: could not check where your PAUSE macro parks (%s). INDX still parks itself when PAUSE comes with the head behind the clearance line." % v["why"])

    def cmd_INDX_TC_SPOT(self, gcmd):
        # Called first in PRINT_TOOLCHANGE, while the file sits on the line
        # after it (virtual_sdcard's next_file_position). Reads at most KB
        # kilobytes, once per tool change, from the file being printed.
        self.tc_spot = {}
        sd = self.printer.lookup_object("virtual_sdcard", None)
        path = pos = None
        try:
            if sd is not None and hasattr(sd, "file_path"):
                path = sd.file_path()
                pos = getattr(sd, "next_file_position", None)
                if pos is None:
                    pos = sd.file_position
        except Exception:
            path = None
        if not path or pos is None:
            self.tc_spot = {"why": "not printing from a file"}
            return
        now = self._now()
        gm = self.printer.lookup_object("gcode_move", None)
        abs_e = bool(gm.get_status(now).get("absolute_extrude")) if gm is not None else False
        eo = self.printer.lookup_object("exclude_object", None)
        excluded = []
        if eo is not None:
            try:
                excluded = eo.get_status(now).get("excluded_objects") or []
            except Exception:
                excluded = []
        try:
            self.tc_spot = infill_spot(_file_lines(path, int(pos), gcmd.get_int("KB", 256, minval=8, maxval=1024) * 1024),
                                       abs_e=abs_e, min_mm=gcmd.get_float("MIN", 3.0, minval=1.0),
                                       wipe_mm=gcmd.get_float("WIPE", 4.0, minval=0.0), excluded=excluded)
        except Exception:
            logging.exception("INDX: _INDX_TC_SPOT")
            self.tc_spot = {"why": "could not read the print file"}

    # ---- latch moves and synced steppers -------------------------------------

    def _extruder_steppers(self):
        # Every Klipper ExtruderStepper: an [extruder_stepper] section's, or
        # one an object holds as .extruder_stepper (AFC's lanes)
        seen, out = set(), []
        for name, obj in self.printer.lookup_objects():
            for es in (obj, getattr(obj, "extruder_stepper", None)):
                if es is None or id(es) in seen:
                    continue
                if hasattr(es, "sync_to_extruder") and hasattr(es, "motion_queue") and hasattr(es, "stepper"):
                    seen.add(id(es))
                    out.append((name, es))
        return out

    def latch_release(self):
        """Before a latch move: unsync every stepper synced to the extruder
        the latch runs on. Nothing synced (or no tool manager): no-op, no
        queue flush. Nested calls count; the outermost restores."""
        if self.manager is None:
            return
        self.latch_depth += 1
        if self.latch_depth > 1:
            return
        th = self.printer.lookup_object("toolhead")
        ext = th.get_extruder()
        tq = ext.get_trapq()
        own = getattr(ext, "extruder_stepper", None)
        held = []
        for name, es in self._extruder_steppers():
            if es is own:
                continue
            try:
                on = es.stepper.get_trapq() == tq
            except Exception:
                on = es.motion_queue == ext.get_name()
            if on:
                held.append((name, es, es.motion_queue or ext.get_name()))
        done = []
        for name, es, q in held:
            try:
                es.sync_to_extruder(None)
            except Exception as e:
                self.latch_held = done
                self.latch_depth = 1
                self.latch_restore(stop=False)
                self._stop_now("INDX: could not unsync %s from the extruder before a latch move (%s). Stopped before the latch moved." % (name, e))
            done.append((name, es, q))
        self.latch_held = done
        if done:
            logging.info("INDX latch move: unsynced %s", ", ".join(n for n, _, _ in done))

    def latch_restore(self, stop=True):
        """After a latch move: sync back what latch_release unsynced, and
        check each one is on its extruder's motion queue again."""
        if self.manager is None or self.latch_depth <= 0:
            return
        self.latch_depth -= 1
        if self.latch_depth:
            return
        held, self.latch_held = self.latch_held, []
        bad = []
        for name, es, q in held:
            try:
                es.sync_to_extruder(q)
                if es.stepper.get_trapq() != self.printer.lookup_object(q).get_trapq():
                    bad.append(name)
            except Exception as e:
                logging.exception("INDX latch move: sync back %s", name)
                bad.append("%s (%s)" % (name, e))
        if bad:
            msg = ("INDX: after a latch move %s could not be synced back to the extruder, so the tool manager's filament drive no longer follows it. Stopped. Check the manager (SYNC_EXTRUDER_MOTION) before going on."
                   % ", ".join(bad))
            if stop:
                self._stop_now(msg)
            else:
                self.gcode.respond_raw("!! " + msg)

    def _stop_now(self, msg):
        # INDX's one stop path
        if self.printer.lookup_object("gcode_macro _INDX_RAISE", None) is not None:
            self.gcode.run_script_from_command("_INDX_RAISE MSG=%s" % _gval(msg))
        raise self.gcode.error(msg)

    def cmd_INDX_LATCH_SYNC(self, gcmd):
        mode = gcmd.get("MODE").strip().lower()
        if mode == "release":
            self.latch_release()
        elif mode == "restore":
            self.latch_restore()
        else:
            raise gcmd.error("_INDX_LATCH_SYNC: MODE=release or restore")


def _core_key(name):
    def fn(o, st):
        c = o._core(st)
        if c is None:
            raise _Missing(name)
        return c[name]
    return fn


def _core_or(name, err):
    def fn(o, st):
        c = o._core(st)
        return err() if c is None else c[name]
    return fn


def _error(o, st):
    if o._core(st) is None:
        return True
    raise _Missing("error")


# printer.indx_api, key by key, in the order the status always had; the
# keys read from the macros and the saved variables come from _status (built
# once per status), the others from this object alone. When _status fails,
# the status is the error's as before: active_tool None, tc_spot {}, error
# True, and the keys only _status has are not there [EL-PY-032]
STATUS_KEYS = {
    "api": lambda o, st: API,
    "api_minor": lambda o, st: API_MINOR,
    "active_tool": _core_or("active_tool", lambda: None),
    "changing": _core_key("changing"),
    "tool_count": _core_key("tool_count"),
    "no_heat_tools": _core_key("no_heat_tools"),
    "clearance_y": _core_key("clearance_y"),
    "dock_dir": _core_key("dock_dir"),
    "nozzle_max_temp": _core_key("nozzle_max_temp"),
    "tools": _core_key("tools"),
    "last_park": _core_key("last_park"),
    "last_pickup": _core_key("last_pickup"),
    # its own few reads, not the whole _status [EL-API-010]
    "latch_guard": lambda o, st: o._latch_guard(st.eventtime),
    "stop": _core_key("stop"),
    "modes": lambda o, st: o._modes(),
    "tool_manager": lambda o, st: o.manager.name if o.manager is not None else None,
    "filament_presets": lambda o, st: o._presets(),
    "severity": lambda o, st: o.severity(),
    "dock_sensors": _core_key("dock_sensors"),
    "return_none": lambda o, st: bool(o.return_none),
    "latch_sync": lambda o, st: o.manager is not None,
    "commands": lambda o, st: dict(COMMANDS),
    "extensions": lambda o, st: o._ext_list(),
    "settings": lambda o, st: o._settings(),
    "hooked": lambda o, st: o.hooked(),
    "events": lambda o, st: list(EVENTS),
    "pause_park": _core_key("pause_park"),
    "tc_spot": _core_or("tc_spot", dict),
    # its own few reads, never the whole status [EL-API-011]
    "screen": lambda o, st: o._screen(st.eventtime),
    "error": _error,
}


def _status_whole(o, st):
    # every key at once, as STATUS_KEYS builds them (a client subscribed to
    # the whole status pays what get_status cost before);
    # tools/test_module_status.py holds the two the same
    c = o._core(st)
    if c is None:
        return {"api": API, "api_minor": API_MINOR, "active_tool": None, "hooked": o.hooked(), "events": list(EVENTS), "error": True,
                "modes": o._modes(), "tool_manager": o.manager.name if o.manager is not None else None,
                "severity": o.severity(), "return_none": bool(o.return_none), "latch_sync": o.manager is not None,
                "commands": dict(COMMANDS), "extensions": o._ext_list(), "settings": o._settings(),
                "filament_presets": o._presets(), "tc_spot": {}, "latch_guard": o._latch_guard(st.eventtime),
                "screen": o._screen(st.eventtime)}
    # screen is not in _status, the core a tool change's read of tc_spot
    # builds: added here, last as in STATUS_KEYS [EL-API-011]
    out = dict(c)
    out["screen"] = o._screen(st.eventtime)
    return out


# ---- the scanner's rapid scan --------------------------------------------------

class RapidScan:
    """printer.indx_rapid_scan.probes: the names of Kalico's probes that
    METHOD=rapid_scan scans with, as its probe.py decides it: the probe
    collects distances, and this Kalico has the rapid scan. Empty: none, or it
    cannot be told. With any other probe Kalico taps point by point with the
    scanner, or stops. An object of its own: INDX_SCANNER_MESH alone reads it,
    and nothing is built for the clients of printer.indx_api [EL-CAL-036]"""
    def __init__(self, printer):
        self.printer = printer

    def get_status(self, eventtime=None):
        return {"probes": self.probes()}

    def probes(self):
        try:
            pl = self.printer.lookup_object("probe_list", None)
            mod = sys.modules.get(type(pl).__module__)
            if not (hasattr(getattr(mod, "ProbePointsHelper", None), "_start_rapid_scan")
                    or hasattr(mod, "ProbeDistanceCollector")):
                return []
            return sorted(str(n) for n, p in pl.get_all().items()
                          if hasattr(getattr(p, "mcu_probe", None), "begin_collect_distance"))
        except Exception:
            return []


# ---- the latch at rest -------------------------------------------------------
#
# An open latch holds its spring stretched. With the head empty and the
# printer idle, the latch closes where the head stands and is recorded
# locked with the head empty (_INDX_IDLE_LATCH_CLOSE), so the next pickup
# opens it at the dock first (_PICKUP_GRAB). _INDX_IDLE_LATCH holds the
# setting: enabled (on by default) and minutes. Off: nothing here runs and
# the idle timeout's G-code is left as it is. [EL-TC-116]
#
# When:
#   idle    the printer has stood still (idle_timeout "Ready": nothing
#           moving, no command running) for minutes: one reactor timer,
#           armed at each idle_timeout:ready, disarmed at each
#           idle_timeout:printing. Not armed when the idle timeout comes
#           first or at the same time: its own G-code closes it then (off,
#           below). The close is a move, so the idle timeout counts again
#           from it
#   finished, only with IDLE_QUICK_S set (None as shipped: such a print is
#   cancel  idle as any other, above). The first "Ready" after a print ended
#           (complete) or was cancelled, IDLE_QUICK_S after it, read from
#           print_stats, whatever the printer's CANCEL_PRINT runs. It runs
#           only while print_stats still says complete or cancelled: a next
#           print that has started (printing) refuses, and a command running
#           then goes first
#   end     INDX_PRINT_END with the head empty, at once (the one close in a
#           print that is still "printing": its last macro, after the park
#           and the move away from the docks, before a slicer's M84)
#   off     the idle timeout: _INDX_IDLE_CLOSE WHY=off goes in front of the
#           idle timeout's own G-code, before it turns the motors off
# A command running when the timer fires (the G-code mutex held) goes first:
# the timer tries again IDLE_RETRY_S later. A command sent while the close
# runs waits for it (about a second), and the pickup it may start reads the
# new record (closed: it opens at the dock first). M84 and M18 by hand are
# left alone: INDX's own routines turn the motors off for a slide by hand
# onto a docked tool, which needs the latch open.
#
# Checked at the close itself (_check): the head recorded empty, the latch
# recorded open and homed (at_open), the extruder not moved since it was
# homed open (_INDX_LATCH_HOME open_e), X and Y homed and the head in front
# of the dock clearance line (closing in a dock would grab the tool), no tool
# change, homing, INDX routine or setup guide under way, no cut-off change or
# suspect tool, no print printing or paused (a hold has just told the user to
# look at the head and the docks: nothing moves by itself then, and the
# redo's pickup finds the latch as the hold left it; only INDX_PRINT_END's
# WHY=end runs in a print, which is still "printing" at its end).
# A close that cannot run does nothing: one line in klippy.log per reason,
# nothing to the user. A close that fails (a macro error) is caught: one
# klippy.log line and one console line, and _INDX_IDLE_CLOSE returns
# normally, so the idle timeout's own G-code (heaters off, motors off) still
# runs after it. State: the timer, the reason last logged, two flags.
# The quick close after a print that ended or was cancelled, in seconds. It
# never ran while INDX could not read a running print's state [EL-PY-044], and
# it is a move nobody has tried on a printer: None, off. 2.0 turns it on.
IDLE_QUICK_S = None
IDLE_RETRY_S = 5.0
IDLE_MINUTES = 10


def _truthy(v):
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on")
    return bool(v)


class _IdleGcode:
    """The idle timeout's G-code template with the latch close in front of
    it while the setting is on; everything else is the template's own."""
    def __init__(self, inner, owner):
        self._inner = inner
        self._owner = owner

    def render(self, context=None):
        body = self._inner.render(context) if context is not None else self._inner.render()
        try:
            if self._owner.on():
                return "_INDX_IDLE_CLOSE WHY=off\n" + body
        except Exception:
            logging.exception("INDX latch at rest: the idle timeout's G-code")
        return body

    def __getattr__(self, name):
        return getattr(self._inner, name)


class IdleLatch:
    def __init__(self, api):
        self.api = api
        self.printer = api.printer
        self.reactor = api.reactor
        self.gcode = api.gcode
        self.timer = None
        self.why = "idle"
        self.in_print = False         # a print was seen running since the last close chance
        self.said = None              # the reason last written to klippy.log
        self.gcode.register_command("_INDX_IDLE_CLOSE", self.cmd_INDX_IDLE_CLOSE,
                                    desc="Inner - the latch at rest (_INDX_IDLE_LATCH): close the empty latch where the head stands when every check passes (WHY= end, finished, cancel, idle, off), else nothing and one klippy.log line. Moves: the latch only")
        self.printer.register_event_handler("klippy:ready", self._ready)
        self.printer.register_event_handler("idle_timeout:ready", self._on_ready)
        self.printer.register_event_handler("idle_timeout:printing", self._on_printing)
        # a print that ends with nothing moving after it (a paused one
        # cancelled) brings no idle_timeout event: the timer that fired in the
        # pause did nothing, so the idle time counts from the end
        for ev in ("cancelled_printing", "error_printing", "complete_printing", "reset"):
            self.printer.register_event_handler("print_stats:" + ev, self._on_print_end)

    # the setting
    def _macro(self, name):
        return self.api._vars("gcode_macro " + name, None)

    def on(self):
        return _truthy(self._macro("_INDX_IDLE_LATCH").get("enabled", False))

    def minutes(self):
        v = _num(self._macro("_INDX_IDLE_LATCH").get("minutes", IDLE_MINUTES))
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            v = IDLE_MINUTES
        return min(max(float(v), 1.0), 240.0)

    def _ps_state(self):
        return self.api._vars("print_stats", None).get("state")

    # the events
    def _ready(self):
        try:
            self.timer = self.reactor.register_timer(self._fire, self.reactor.NEVER)
        except Exception:
            logging.exception("INDX latch at rest: no timer")
            self.timer = None
        it = self.printer.lookup_object("idle_timeout", None)
        tmpl = getattr(it, "idle_gcode", None)
        if tmpl is not None and hasattr(tmpl, "render") and not isinstance(tmpl, _IdleGcode):
            it.idle_gcode = _IdleGcode(tmpl, self)

    def _arm(self, waketime):
        if self.timer is not None:
            self.reactor.update_timer(self.timer, waketime)

    def _on_printing(self, print_time=None):
        if self.timer is None:
            return
        self._arm(self.reactor.NEVER)
        if self._ps_state() in ("printing", "paused"):
            self.in_print = True

    def _on_print_end(self, *args):
        if self.timer is None:
            return
        it = self.printer.lookup_object("idle_timeout", None)
        if it is not None and it.get_status(self.reactor.monotonic()).get("state") == "Ready":
            self._on_ready()

    def _on_ready(self, print_time=None):
        if self.timer is None:
            return
        if not self.on():
            self._arm(self.reactor.NEVER)
            return
        st = self._ps_state()
        now = self.reactor.monotonic()
        if st in ("printing", "paused"):
            self.in_print = True
        if IDLE_QUICK_S is not None and self.in_print and st in ("complete", "cancelled"):
            self.in_print = False
            self.why = "cancel" if st == "cancelled" else "finished"
            self._arm(now + IDLE_QUICK_S)
            return
        if st not in ("printing", "paused"):
            self.in_print = False
        self.why = "idle"
        wait = self.minutes() * 60.0
        it = self.printer.lookup_object("idle_timeout", None)
        it_s = getattr(it, "idle_timeout", None)
        if isinstance(it_s, (int, float)) and not isinstance(it_s, bool) and wait >= float(it_s) - 1.0:
            # the idle timeout comes first: its G-code runs the close (WHY=off)
            self._arm(self.reactor.NEVER)
            return
        self._arm(now + wait)

    def _fire(self, eventtime):
        try:
            if self.gcode.get_mutex().test():
                # a command runs: it goes first
                return eventtime + IDLE_RETRY_S
            it = self.printer.lookup_object("idle_timeout", None)
            if it is not None and it.get_status(eventtime).get("state") == "Printing":
                return self.reactor.NEVER
            if self.why in ("finished", "cancel") and self._ps_state() not in ("complete", "cancelled"):
                # the print that ended is not the state any more (a next print)
                return self.reactor.NEVER
            self.gcode.run_script("_INDX_IDLE_CLOSE WHY=%s" % self.why)
        except Exception:
            logging.exception("INDX latch at rest: the close")
        return self.reactor.NEVER

    # the checks and the close
    def _check(self, why):
        """(None, False) when the latch may close now, else (reason, log it)."""
        if not self.on():
            return "the setting is off", False
        if self.printer.lookup_object("tmc_sg_log", None) is None or "_INDX_IDLE_LATCH_CLOSE" not in getattr(self.gcode, "ready_gcode_handlers", {}):
            return "no latch homing on this printer", True
        tv = self._macro("_TOOLCHANGE_VARS")
        if not int(_num(tv.get("init_done", 0)) or 0):
            return "INDX is still starting up", True
        if int(_num(tv.get("change_busy", 0)) or 0) or int(_num(tv.get("homing_busy", 0)) or 0):
            return "a tool change or a homing runs", True
        svv = self.api._vars("save_variables", None)
        act = _num(svv.get("active_tool", -1))
        if not isinstance(act, (int, float)) or int(act) >= 0:
            return "a tool is on the head", False
        if int(_num(tv.get("toolhead_state", 0)) or 0) != 2:
            return "the latch is recorded locked", False
        if int(_num(svv.get("tc_busy", 0)) or 0):
            return "a tool change was cut off: the head and the latch are not known", True
        sus = _num(svv.get("seat_suspect", -1))
        if isinstance(sus, (int, float)) and int(sus) >= 0:
            return "T%d may still hang on the head" % int(sus), True
        ps = self._ps_state()
        if ps == "paused":
            return "a print is paused or held", True
        if ps == "printing" and why != "end":
            return "a print is running", False
        cal = svv.get("indx_cal")
        running = cal.get("running") if isinstance(cal, dict) else None
        if running:
            return "an INDX routine is under way (%s)" % running, True
        if int(_num(self._macro("_INDX_GUIDE").get("on", 0)) or 0):
            return "the setup guide runs", True
        lh = self._macro("_INDX_LATCH_HOME")
        if int(_num(lh.get("at_open", 0)) or 0) != 1:
            return "the latch is not homed open (the next pickup homes it)", True
        th = self.printer.lookup_object("toolhead", None)
        if th is None:
            return "no toolhead", True
        try:
            pos = th.get_position()
            homed = th.get_status(self.reactor.monotonic()).get("homed_axes", "")
        except Exception:
            logging.exception("INDX latch at rest: the toolhead")
            return "the toolhead could not be read", True
        oe = _num(lh.get("open_e", 0.0))
        if not isinstance(oe, (int, float)) or abs(float(pos[3]) - float(oe)) > 0.01:
            return "the extruder moved since the latch was homed open", True
        if "x" not in homed or "y" not in homed:
            return "X and Y are not homed: where the head stands is not known", True
        tp = self._macro("TOOL_POSITIONS")
        cy, dd = _num(tp.get("clearance_y")), _num(tp.get("dock_dir"))
        if not isinstance(cy, (int, float)) or not isinstance(dd, (int, float)):
            return "no dock clearance line", True
        if (float(pos[1]) - float(cy)) * float(dd) > 0.001:
            return "the head stands behind the dock clearance line, where the docks are", True
        return None, False

    def cmd_INDX_IDLE_CLOSE(self, gcmd):
        why = gcmd.get("WHY", "idle").lower()
        if why not in ("end", "finished", "cancel", "idle", "off"):
            why = "idle"
        reason, loud = self._check(why)
        if reason is None:
            self.said = None
            try:
                self.gcode.run_script_from_command("_INDX_IDLE_LATCH_CLOSE WHY=%s" % why)
            except Exception as e:
                # never raise: in front of the idle timeout's G-code an error
                # would keep the heaters and motors on until the next timeout
                msg = str(e).strip() or type(e).__name__
                logging.exception("INDX latch at rest: the close failed (%s)", why)
                try:
                    gcmd.respond_info("INDX > The latch could not be closed (%s). INDX_STATUS shows how the latch is recorded." % msg)
                except Exception:
                    logging.exception("INDX latch at rest: the console line")
            return
        if loud and reason != self.said:
            self.said = reason
            logging.info("INDX latch at rest: the latch stays open (%s): %s", why, reason)


# ---- the config dump in printer.configfile's status --------------------------
#
# printer.configfile holds the whole config twice (config: the raw text,
# settings: the parsed values), more than 3 MB with INDX's macros, most of it
# the G-code of INDX's hidden macros. Klipper encodes all of it on its main
# loop for every client that asks for the config (Mainsail subscribes to it,
# and Moonraker asks again for every client's objects when one more page
# connects): 60 to 100 ms on a Raspberry Pi 4, long enough for "Timer too
# close" in a homing or probing move [EL-PY-035]. At klippy:ready (and after a
# RELOAD_GCODE_MACROS) the G-code text of INDX's hidden macros is replaced in
# both copies by one comment line. Data only: no Klipper method is changed.
# The macros are compiled from the config file at the start (gcode_macro
# keeps its own template), SAVE_CONFIG writes from the config file, not from
# these dicts, and RELOAD_GCODE_MACROS reads the files again.
# INDX's own: a section gcode_macro _<name> whose description starts with
# "Inner - ", the mark of every hidden INDX macro meant only for INDX's own
# macros. A user's own hidden macro has no such description and is not
# touched, unless it is a copy of an INDX hidden macro that kept INDX's
# "Inner - " description: its text is left out too (it runs as written). The
# few hidden INDX macros without the mark keep their text (bytes only).
# A printer.cfg section that replaces the gcode of such a macro (one section
# with INDX's, its description kept) is trimmed too: it runs as written.
# [indx_api] trim_macro_text: False keeps the whole text (read at the start).
# The stub is short: it stands in for some 600 macros in each copy
TRIM_STUB = "# In INDX's macro files, left out of Klipper's status"
TRIM_MARK = "Inner - "


def _indx_hidden(name, sec):
    """A section of printer.configfile's status that is a hidden INDX macro."""
    return (isinstance(name, str) and name.lower().startswith("gcode_macro _")
            and isinstance(sec, dict) and str(sec.get("description", "")).strip().startswith(TRIM_MARK))


def trim_config_status(cf, eventtime=None):
    """Replace the G-code of INDX's hidden macros in configfile's status
    (config and settings) by TRIM_STUB. Each trimmed section becomes a new
    dict with every other key as it was; nothing shared is changed in place
    but the top-level entry. Returns (macros trimmed, characters removed, None),
    or (0, 0, why) when the status is not as expected (nothing changed).
    The characters count both copies."""
    get = getattr(cf, "get_status", None)
    if get is None:
        return 0, 0, "no configfile status"
    st, again = get(eventtime), get(eventtime)
    if not isinstance(st, dict) or not isinstance(again, dict):
        return 0, 0, "configfile's status is not a dict"
    copies = []
    for key in ("config", "settings"):
        d = st.get(key)
        if d is None:
            continue
        if not isinstance(d, dict):
            return 0, 0, "configfile's %s is not a dict" % key
        if again.get(key) is not d:
            # built anew on each read: a change here would not be served
            return 0, 0, "configfile's %s is built anew on each read" % key
        copies.append(d)
    if not copies:
        return 0, 0, "configfile's status has no config or settings"
    names = set()
    for d in copies:
        for name, sec in d.items():
            if _indx_hidden(name, sec):
                names.add(name.lower())
    done, gone = set(), 0
    for d in copies:
        for name in [k for k in d if isinstance(k, str) and k.lower() in names]:
            sec = d[name]
            if not isinstance(sec, dict) or "gcode" not in sec:
                continue
            old = sec["gcode"]
            if old == TRIM_STUB or not isinstance(old, str):
                continue
            new = dict(sec)
            new["gcode"] = TRIM_STUB
            d[name] = new
            done.add(name.lower())
            gone += len(old) - len(TRIM_STUB)
    return len(done), gone, None


# ---- status answers held in a homing or probing move -------------------------
#
# The second half of the config dump fix. Even trimmed, the whole status is
# some 2 MB, and Klipper encodes an answer (json.dumps) on its main loop: 55
# to 90 ms on a Raspberry Pi 4 for an objects/query or objects/subscribe of
# everything (a web page connecting: Moonraker asks again for the objects of
# every page). Homing and probing moves are sent 100 ms ahead of the board's
# clock, so that hold inside one ends in "Timer too close" [EL-PY-036].
# At klippy:ready the two webhook callbacks objects/query and
# objects/subscribe in Klipper's endpoint table (webhooks._endpoints) are
# replaced by a wrapper; nothing of Klipper's classes is changed. A heavy
# request (configfile among its objects, or more than HOLD_OBJECTS objects)
# that arrives while a homing or probing move runs waits in its own callback
# (each request is its own reactor callback: nothing else is held) until no
# such move runs, then goes to Klipper's callback as it came. Everything else
# goes straight through: one dict read and a length. G-code never passes
# here: nothing is added to a tool change. Through Moonraker every subscribe
# is heavy while Mainsail is open (Moonraker subscribes once for all its
# clients, Mainsail to every object), so any page connecting waits too.
# Released: Klipper's callback (QueryStatusHelper._handle_query) only queues
# the request and waits for the helper's timer, up to 0.25 s away when
# subscriptions exist, and the answer is encoded after that. A request that
# waited therefore also moves that timer to now (_kick, a reactor callback
# registered just before Klipper's callback, so it runs once the request is
# queued and Klipper's callback waits): the encode follows the release at
# once, at a moment with no drip move. A move set up after the encode has its
# own lead (homing_move starts from a flushed, idle step generation, a
# quarter second ahead); one set up before it cannot exist, as the main loop
# was busy encoding. Nothing waits after Klipper's callback returns: a
# subscribe is registered by then, and a later answer would reach Moonraker
# after newer changes. A request whose client went away while it waited is
# not passed on (no megabytes encoded for nobody): Klipper then sends its
# empty result to the closed connection, where it is dropped.
# A move runs: motion_queuing.check_drip_timing() is not None (Kalico; every
# homing and probing move and INDX's latch homing are drip moves), else a
# count of homing:homing_move_begin minus _end (Klipper before the
# motion_queuing rework; a new G28 starts it at zero).
# Guards: a request waits as long as the move runs (a slow Z home can take
# more than 30 s): one klippy.log line per start when one has waited
# HOLD_SAY_S. Only a move test stuck for HOLD_MAX_S answers in a "move" (one
# line per start; the count is reset). No wait while shut down or not ready;
# any error in the wait or the kick answers as before. A standing
# subscription's refresh only sends what changed and is never held.
# [indx_api] hold_status_in_homing: False turns it off (read at the start).
# State: two numbers (requests held, the longest wait), four flags.
HOLD_PATHS = ("objects/query", "objects/subscribe")
HOLD_OBJECTS = 100
HOLD_SAY_S = 30.0
HOLD_MAX_S = 300.0
HOLD_STEP_S = 0.05
HOLD_LINE = "INDX: status answers: a full status asked for in a homing or probing move waits for the move to end"


def heavy_status_request(web_request):
    """A query or subscribe whose answer is large: configfile among its
    objects, or more than HOLD_OBJECTS objects. Anything odd is not heavy
    (Klipper's own callback then answers with its own error)."""
    try:
        objs = web_request.get_dict("objects")
        return isinstance(objs, dict) and ("configfile" in objs or len(objs) > HOLD_OBJECTS)
    except Exception:
        return False


class StatusHold:
    def __init__(self, printer):
        self.printer = printer
        self.reactor = printer.get_reactor()
        self.drip = None              # motion_queuing.check_drip_timing, when there is one
        self.moves = 0                # homing moves begun and not ended (the fallback)
        self.held = 0                 # requests that waited
        self.longest = 0.0            # the longest wait, s
        self.held_said = False
        self.long_said = False
        self.cap_said = False
        self.fail_said = False
        # cheap, and only read without motion_queuing
        printer.register_event_handler("homing:homing_move_begin", self._move_begin)
        printer.register_event_handler("homing:homing_move_end", self._move_end)
        printer.register_event_handler("homing:home_rails_begin", self._session)

    def _move_begin(self, *args):
        self.moves += 1

    def _move_end(self, *args):
        if self.moves > 0:
            self.moves -= 1

    def _session(self, *args):
        # a move whose start failed sends no end event: a new G28 starts clean
        self.moves = 0

    def install(self):
        """Replace the two callbacks in webhooks' endpoint table. None when
        done, else why not (nothing changed)."""
        wh = self.printer.lookup_object("webhooks", None)
        if wh is None:
            return "no webhooks object"
        eps = getattr(wh, "_endpoints", None)
        if not isinstance(eps, dict):
            return "Klipper's webhooks have no endpoint table"
        cbs = [eps.get(p) for p in HOLD_PATHS]
        if any(cb is None or not callable(cb) for cb in cbs):
            return "objects/query or objects/subscribe not registered"
        if any(getattr(cb, "_indx_hold", False) for cb in cbs):
            return "already in place"
        mq = self.printer.lookup_object("motion_queuing", None)
        drip = getattr(mq, "check_drip_timing", None) if mq is not None else None
        self.drip = drip if callable(drip) else None
        for p, cb in zip(HOLD_PATHS, cbs):
            eps[p] = self._wrap(cb)
        return None

    def _wrap(self, orig):
        """Klipper's callback for each request, as it came, except a request
        that waited and whose client went away meanwhile (not passed on)."""
        def held(web_request):
            if heavy_status_request(web_request) and self._wait():
                if self._gone(web_request):
                    return None
                self._kick(orig)
            return orig(web_request)
        held._indx_hold = True
        return held

    def _gone(self, web_request):
        """The request's client has closed its connection (False when that
        cannot be read)."""
        try:
            return web_request.get_client_connection().is_closed() is True
        except Exception:
            return False

    def _kick(self, orig):
        """Once Klipper's callback has queued the released request, run the
        status helper's timer now instead of at its next tick. Only when the
        timer exists already (Klipper's callback starts a missing one at once
        itself). Never raises; anything odd: no kick."""
        try:
            helper = getattr(orig, "__self__", None)
            if helper is None or getattr(helper, "query_timer", None) is None:
                return
            r = self.reactor

            def kick(eventtime):
                try:
                    t = getattr(helper, "query_timer", None)
                    if t is not None:
                        r.update_timer(t, r.NOW)
                except Exception:
                    pass
            r.register_callback(kick)
        except Exception:
            pass

    def _moving(self):
        if self.drip is not None:
            return self.drip() is not None
        return self.moves > 0

    def _may_wait(self):
        p = self.printer
        sd = getattr(p, "is_shutdown", None)
        if sd is not None and sd():
            return False
        sm = getattr(p, "get_state_message", None)
        if sm is not None:
            m = sm()
            if isinstance(m, tuple) and len(m) > 1 and m[1] != "ready":
                return False
        return True

    def _wait(self):
        """Wait while a homing or probing move runs (at most HOLD_MAX_S, for
        a stuck move test). True when it waited, False when it did not (or
        on an error). Never raises (an error answers at once)."""
        try:
            if not self._moving() or not self._may_wait():
                return False
            r = self.reactor
            t0 = now = r.monotonic()
            capped = False
            while self._moving() and self._may_wait():
                if now - t0 >= HOLD_SAY_S and not self.long_said:
                    self.long_said = True
                    logging.info("INDX: status answers: a full status has waited %.0f s for a homing or probing move to end and waits on (said once per start)",
                                 HOLD_SAY_S)
                if now - t0 >= HOLD_MAX_S:
                    capped = True
                    break
                r.pause(now + HOLD_STEP_S)
                now = r.monotonic()
            waited = now - t0
            self.held += 1
            if waited > self.longest:
                self.longest = waited
            if capped:
                if self.drip is None:
                    self.moves = 0
                if not self.cap_said:
                    self.cap_said = True
                    logging.info("INDX: status answers: a full status waited %.0f s, the move test looks stuck, answered now (said once per start)",
                                 HOLD_MAX_S)
            elif not self.held_said:
                self.held_said = True
                logging.info("INDX: status answers: a full status asked for in a homing or probing move waited %.2f s for it to end (the first since the start)",
                             waited)
            return True
        except Exception:
            if not self.fail_said:
                self.fail_said = True
                logging.exception("INDX: status answers: the wait failed, answered at once")
            return False


# ---- INDX_STOP reaches a running filament load -------------------------------
#
# [EL-SET-096] A load is one G-code script: the pickup, the travel to the
# purge spot, the heat wait and Kalico's INDX_LOAD_FILAMENT, which feeds in
# a loop of its own. Klipper runs one script at a time, so an INDX_STOP sent
# meanwhile waits until the load is over: it stopped nothing. Here the stop
# is seen as it arrives and the load ends on it.
#   seen      Every console, button and screen sends G-code through
#             Klipper's gcode/script webhook, and a webhook callback does not
#             wait for the running script. At klippy:ready that callback in
#             Klipper's endpoint table (webhooks._endpoints) is replaced by
#             one that looks for a line whose command is INDX_STOP, notes it
#             while a load runs, and passes every request on unchanged
#             (INDX_STOP itself still runs after the load, as before: heater
#             off, dialog closed). Nothing of Klipper's classes is changed.
#   armed     The load's macros say where they are (_INDX_LOAD_STOP ARM=<n>,
#             CHECK=1, PHASE=heat, END=1). A stop counts only between ARM
#             and END (or a command error, or LOAD_ARM_MAX_S), and while
#             INDX_LOAD_FILAMENT runs. Outside that nothing is noted: a stop
#             can never wait for a later load.
#   several   INDX_LOAD_ALL is one script for all its tools. It arms once
#             (CHAIN=1) and END then keeps the load armed, so a stop that
#             comes while one tool's tip is formed is kept: that tool
#             finishes and the next one's CHECK=1 AT=next ends the run
#             before its pickup. CHAIN=0 after the last tool.
#   print     With a print running or paused nothing is noted: INDX_STOP
#             refuses there (Cancel is for prints), so it ends no load
#             either.
#   pickup    A tool change is never cut short. CHECK=1 after it raises,
#             and again after the cold grab and the travel to the purge
#             spot: nothing heated.
#   heat      Kalico's own interruption of a wait (gcode.interrupt, what
#             HEATER_INTERRUPT does) ends TEMPERATURE_WAIT at once where
#             this Kalico has it. It is handed the load's own error, which
#             the wait raises as its own, so the load ends with INDX's
#             text; an interruption that takes no error ends the wait with
#             Klipper's "Command interrupted". Without any the wait runs
#             out and the feed refuses to start.
#   feed      INDX_LOAD_FILAMENT is wrapped (Kalico's handler runs inside
#             ours). For its duration the toolhead's manual_move, which
#             Kalico's loop calls for every segment, is one that raises once
#             a stop is noted, only in the load's own greenlet; put back in
#             a finally. No more filament is planned from there on. What
#             Klipper has planned already still runs: Kalico's loop keeps
#             about 4.5 s of feed ahead of the motor (two tester loads with
#             PRIME_LENGTH 5 primed 46.5 and 50.4 mm), and nothing here cuts
#             planned motion short.
#   after     Once the feed has ended the filament is in: the load records
#             it and forms the tip as always, and INDX_STOP runs after it.
#   typed     INDX_LOAD_FILAMENT sent without the macros (no ARM) stops in
#             its feed too; nothing of a stop is kept past its end.
# Cost: a healthy load pays four commands that set a flag and one function
# call per feed segment. Nothing is added to a tool change. State: eight
# values, none grows.
STOP_PATH = "gcode/script"
STOP_CMD = "INDX_STOP"
LOAD_CMD = "INDX_LOAD_FILAMENT"
LOAD_ARM_MAX_S = 1800.0
LOAD_STOP_AT = {"pickup": "after the pickup, before it heated", "heat": "in its heat-up", "feed": "before the feed"}

try:
    import greenlet as _greenlet
except Exception:           # off the printer (tests): no greenlets, one caller
    _greenlet = None


def _greenlet_now():
    return _greenlet.getcurrent() if _greenlet is not None else None


def stop_in_script(script):
    """A line of the script is INDX_STOP (any case, with or without
    parameters or a comment). Anything odd: False."""
    try:
        for line in str(script).split("\n"):
            parts = line.split(";", 1)[0].split()
            if parts and parts[0].upper() == STOP_CMD:
                return True
    except Exception:
        pass
    return False


class LoadStop:
    def __init__(self, printer):
        self.printer = printer
        self.reactor = printer.get_reactor()
        self.gcode = printer.lookup_object("gcode")
        self.tool = -1                # the tool of the load in progress (-1: none)
        self.armed_at = 0.0
        self.phase = ""               # "", "heat", "feed" or "after" (a tool of several is loaded)
        self.chain = False            # INDX_LOAD_ALL: END keeps the load armed for its next tool
        self.asked = False            # INDX_STOP came while the load ran
        self.feeding = False          # Kalico's INDX_LOAD_FILAMENT runs
        self.prev = None              # Kalico's INDX_LOAD_FILAMENT
        self.stopped = 0              # loads ended by a stop since the start
        self.cut = False              # the heat wait was handed the load's own error (counted already)
        self.fail_said = False
        self.gcode.register_command(
            "_INDX_LOAD_STOP", self.cmd_INDX_LOAD_STOP,
            desc="Inner - where a filament load is, for INDX_STOP: ARM=<tool> (the load starts), CHECK=1 AT=pickup|heat|feed|next "
                 "(raises when INDX_STOP came since ARM), PHASE=heat|none (the heat wait runs), END=1 (the feed is over), "
                 "CHAIN=1|0 (several tools in one run: END keeps it armed until CHAIN=0). Moves: nothing")
        # nothing here may run G-code or raise (sent with the G-code mutex held)
        printer.register_event_handler("gcode:command_error", self._disarm)

    # ---- state ----
    def _now(self):
        return self.reactor.monotonic()

    def _armed(self):
        return self.tool >= 0 and self._now() - self.armed_at < LOAD_ARM_MAX_S

    def running(self):
        """A load is between ARM and END, or its feed runs."""
        return self.feeding or self._armed()

    def _printing(self):
        """A print runs or is paused: INDX_STOP refuses there (Cancel is
        for prints), so it ends no load either."""
        ps = self.printer.lookup_object("print_stats", None)
        if ps is None:
            return False
        return (ps.get_status(self._now()) or {}).get("state") in ("printing", "paused")

    def _disarm(self, *args):
        self.tool = -1
        self.phase = ""
        self.asked = False
        self.chain = False
        self.cut = False

    def _name(self):
        return ("T%d" % self.tool) if self.tool >= 0 else "the tool on the head"

    def get_status(self, eventtime=None):
        return {"tool": self.tool, "phase": self.phase, "asked": bool(self.asked), "chain": bool(self.chain),
                "feed": self.prev is not None, "stopped": self.stopped}

    def _error(self):
        return getattr(self.printer, "command_error", None) or self.gcode.error

    # ---- the stop arrives ----
    def install(self):
        """Wrap Klipper's gcode/script callback and Kalico's
        INDX_LOAD_FILAMENT. None when both are in place, else what is
        missing (the rest is in place)."""
        why = []
        wh = self.printer.lookup_object("webhooks", None)
        eps = getattr(wh, "_endpoints", None) if wh is not None else None
        cb = eps.get(STOP_PATH) if isinstance(eps, dict) else None
        if cb is None or not callable(cb):
            why.append("no gcode/script callback in Klipper's webhooks: INDX_STOP waits for a load as before")
        elif not getattr(cb, "_indx_stop", False):
            eps[STOP_PATH] = self._wrap(cb)
        if self.prev is None:
            prev = self.gcode.register_command(LOAD_CMD, None)
            if prev is None:
                why.append("no %s in this Klipper: a stop ends a load before its feed only" % LOAD_CMD)
            else:
                self.prev = prev
                desc = (getattr(self.gcode, "gcode_help", {}) or {}).get(LOAD_CMD)
                self.gcode.register_command(LOAD_CMD, self.cmd_LOAD, desc=desc)
        return "; ".join(why) if why else None

    def _wrap(self, orig):
        def seen(web_request):
            try:
                if stop_in_script(web_request.get_str("script", "")):
                    self.request()
            except Exception:
                if not self.fail_said:
                    self.fail_said = True
                    logging.exception("INDX: load stop: reading a script failed, passed on as it came")
            return orig(web_request)
        seen._indx_stop = True
        return seen

    def request(self):
        """INDX_STOP came in. True when a load runs and ends on it. Never
        raises: this runs in the webhook's callback."""
        try:
            if not self.running() or self._printing():
                return False
            if self.asked:
                return True
            self.asked = True
            name = self._name()
            if self.feeding:
                msg = ("INDX > Stop: the load of %s ends now. No more filament is planned; the extruder still runs "
                       "what Klipper has planned already, a few seconds at most." % name)
            elif self.phase == "heat":
                cut = getattr(self.gcode, "interrupt", None)
                if callable(cut):
                    msg = "INDX > Stop: the load of %s ends in its heat-up. Nothing is fed." % name
                    try:
                        try:
                            # the wait raises this as its own error: the load ends with INDX's text
                            cut(self._error()(self._stop_text("heat")))
                            self.cut = True
                            self.stopped += 1
                        except TypeError:
                            cut()       # an interruption that takes no error: "Command interrupted"
                    except Exception:
                        logging.exception("INDX: load stop: the heat wait was not interrupted")
                else:
                    msg = ("INDX > Stop: the load of %s ends when its heat-up is over (this Kalico cannot interrupt the wait). "
                           "Nothing is fed." % name)
            elif self.phase == "after":
                msg = ("INDX > Stop: %s is loaded and finishes (its filament recorded, its tip formed). "
                       "The tools after it are not loaded." % name)
            else:
                msg = "INDX > Stop: the load of %s ends after the move in progress, before it heats." % name
            logging.info("INDX: load stop: INDX_STOP came in the load of %s (%s)", name, self.phase or "moves")
            self.gcode.respond_info(msg)
            return True
        except Exception:
            logging.exception("INDX: load stop: the request failed")
            return False

    # ---- the load says where it is ----
    def cmd_INDX_LOAD_STOP(self, gcmd):
        arm = gcmd.get("ARM", None)
        if arm is not None:
            try:
                tool = int(float(arm))
            except (TypeError, ValueError):
                tool = -1
            if not (self.tool >= 0 and self._now() - self.armed_at < LOAD_ARM_MAX_S):
                self.asked = False        # a stop from before this load never counts
                self.chain = False
            self.armed_at = self._now()
            self.tool = tool if tool >= 0 else self.tool
            self.phase = ""
        chain = gcmd.get("CHAIN", None)
        if chain is not None and chain not in ("0", 0):
            self.chain = self.tool >= 0
        if gcmd.get("CHECK", None) not in (None, "0", 0):
            self.phase = ""
            if self.asked and self.running():
                self._stopped(gcmd, str(gcmd.get("AT", "pickup") or "pickup").lower())
        phase = gcmd.get("PHASE", None)
        if phase is not None and self.tool >= 0:
            self.phase = "heat" if str(phase).lower() == "heat" else ""
        if gcmd.get("END", None) not in (None, "0", 0):
            if self.chain and self.tool >= 0:
                self.phase = "after"      # this tool is loaded; a stop is kept for the next one
            else:
                self._disarm()
        if chain is not None and chain in ("0", 0):
            self._disarm()

    def _stopped(self, gcmd, at, planned=None):
        """Raise the load's end on a stop."""
        text = self._stop_text(at, planned)
        counted = self.cut
        self._disarm()
        if not counted:
            self.stopped += 1
        raise gcmd.error(text)

    def _stop_text(self, at, planned=None):
        """The load's end on a stop: where it was, what was fed, where the
        tool is, what to do next."""
        name = self._name()
        tool = self.tool
        if at == "next":
            return ("INDX_LOAD_ALL: stopped by INDX_STOP before the load of %s. Nothing moved for it: %s and the tools "
                    "after it are not loaded, the tools loaded before it stay loaded." % (name, name))
        if planned is None:
            fed = "Nothing was fed into the nozzle."
        else:
            fed = ("At most %.0f mm of filament are fed in all: the extruder runs what Klipper had planned, a few seconds. "
                   "The filament is somewhere between the gears and the nozzle." % planned)
        nxt = (" Next: INDX_UNLOAD TOOL=%d takes the filament out, INDX_LOAD TOOL=%d loads again." % (tool, tool)) if tool >= 0 else ""
        return ("LOAD_FILAMENT: stopped by INDX_STOP %s. %s %s stays on the head, and no material was recorded for it.%s"
                % (LOAD_STOP_AT.get(at, at) if planned is None else "in the feed", fed, name if tool >= 0 else "The tool", nxt))

    # ---- Kalico's feed, stoppable ----
    def _e(self, th):
        try:
            return float(th.get_position()[3])
        except Exception:
            return None

    def cmd_LOAD(self, gcmd):
        if not self._armed():
            self.asked = False        # typed without the macros: a stop from before this feed never counts
        if self.asked:
            self._stopped(gcmd, "feed")
        th = self.printer.lookup_object("toolhead", None)
        orig = getattr(th, "manual_move", None)
        own = isinstance(getattr(th, "__dict__", None), dict) and "manual_move" in th.__dict__
        me = _greenlet_now()
        e0 = self._e(th)
        hit = []

        def guarded(*args, **kwargs):
            if self.asked and self.feeding and _greenlet_now() is me:
                hit.append(True)
                raise self._error()("INDX: load stopped")
            return orig(*args, **kwargs)

        patched = False
        if callable(orig):
            try:
                th.manual_move = guarded
                patched = True
            except Exception:
                logging.exception("INDX: load stop: the feed cannot be stopped in this Klipper")
        self.feeding = True
        self.phase = "feed"
        try:
            try:
                self.prev(gcmd)
            except Exception:
                if not hit:
                    raise
                e1 = self._e(th)
                self.feeding = False
                self._stopped(gcmd, "feed", planned=max(0.0, e1 - e0) if e0 is not None and e1 is not None else 0.0)
            if self.asked:
                # the stop came as the last segment was planned: the filament is in
                gcmd.respond_info("INDX > Stop came as the feed ended: the filament is in, so the load finishes "
                                  "(the filament recorded, the tip formed). INDX_STOP runs after it.")
        finally:
            self.feeding = False
            self.phase = ""
            if not self._armed():
                self.asked = False    # no END follows a typed feed: nothing of a stop is kept
            if patched:
                try:
                    if own:
                        th.manual_move = orig
                    else:
                        del th.manual_move
                except Exception:
                    logging.exception("INDX: load stop: the toolhead's manual_move was not put back")


def load_config(config):
    return IndxApi(config)
