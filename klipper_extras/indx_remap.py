# INDX remap and spool join.
#
# REMAP: at print start, before anything heats, INDX matches every slicer tool
# the file uses to a loaded tool by material, nozzle size and color (the
# file's metadata through Moonraker, else the print start line's MATERIALS=,
# NOZZLES= and COLORS=). When the tools as numbered fit, the print starts as
# before. Otherwise the print waits (paused, nothing heated or homed) with a
# dialog: use the proposed mapping, print as numbered, or cancel. The choice
# runs the rest of the print start (_INDX_REMAP_GO). [EL-PRI-047]
#
#   The rules (plan()):
#   1. a slicer tool whose own tool fits exactly (material, nozzle, color
#      within COLOR_TOL) keeps it;
#   2. the others, the one with the fewest exact choices first, take a free
#      exact tool, the closest color first (then the lowest number);
#   3. then a tool already given to a slicer tool that wants the same
#      filament (many to one: two slicer tools, one tool);
#   4. then their own tool if only its color is off or nothing is recorded;
#   5. then a free tool of the right material and nozzle in another color;
#   6. else none: the print cannot start as mapped ("missing").
#   A file that names no material keeps its own tools. Spoolman's remaining
#   weight is shown, never a reason to move a slicer tool.
#
#   The map is applied where a slicer tool number enters INDX, so everything
#   after works in docks: INDX_PRINT_START's TOOL/TOOLS/TEMPS/MATERIALS/
#   NOZZLES (_INDX_PRINT_START_RUN), PRINT_TOOLCHANGE NEXT=, T<n> (the stock
#   T<n> macros are routed here at klippy:ready; a T<n> for a slicer tool
#   with no dock of its own is added while a map needs it), M104/M109 T<n>
#   (INDX_SET_TEMP SRC=M104|M109), the preflight check. A redo after a held
#   change runs the slicer's own line again, so it is mapped once, never
#   twice; INDX's own redo commands are in docks. Off with a tool manager
#   (it owns the mapping) and on INDX Macros (no module).
#
# SPOOL JOIN: with a runout switch per dock (runout_sensors), when a spool
# runs out during a print and another loaded tool holds the same filament
# (same material and nozzle, both colors recorded and within COLOR_TOL, its
# own sensor not empty), INDX moves the slicer tools of the empty tool to it.
# On the head while printing: the switch runs at once (_INDX_SPOOL_JOIN:
# retract, a tool change with the print's own checks and purge, back to the
# exact print point, the slicer's next line goes on). Parked: its next change
# goes to the partner. Paused: the switch runs right after RESUME. No partner:
# the print pauses (PAUSE), as a runout always does. The sensors need
# pause_on_runout: False, or Klipper pauses before INDX can switch.
# [EL-PRI-048]
#
#   [indx_remap]                   (indx_suite.cfg)
#   #remap: True                   INDX_REMAP ENABLE=0|1 (saved) wins
#   #spool_join: True              INDX_REMAP JOIN=0|1 (saved) wins
#   #runout_sensors:               one [filament_switch_sensor] or
#                                  [filament_motion_sensor] name per dock, in
#                                  dock order, empty for none: t0, t1, , t3
#   #join_retract: 0.8             mm retracted before a spool join's change
#
#   INDX_REMAP [ENABLE=0|1] [JOIN=0|1]   the settings and this print's map
#   INDX_RUNOUT DOCK=<n> [PRESENT=1]     a runout (or a reload) by hand or from
#                                        a sensor's runout_gcode / insert_gcode
#   INDX_REMAP_PLAN, _INDX_REMAP_GO, _INDX_REMAP_JOINED   inner
#
# A PRINT START THAT STOPS AFTER A DIALOG: the dialog's answer runs the print
# start from a console command, where an error does not end the print as it
# does inside the file. The print is cancelled (CANCEL_PRINT, the dialog's
# own Cancel), and start_failed refuses every RESUME until the print ends:
# the file is past its print start line, so a RESUME would print it with no
# bed heat, homing, levelling, mesh or prime. [EL-PRI-064]
#
# THE HOMING QUESTION: a print start whose homing is not INDX's
# (_INDX_HOME_OWNER.kind) waits paused with a dialog before anything heats,
# the same way the tool mapping dialog holds it (hold = "homing").
# _INDX_REMAP_HOME_HOLD keeps the print start's parameters,
# _INDX_REMAP_HOME_GO (Proceed anyway) goes on with the plan and the print
# start. [EL-HOM-039]
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
import logging
import re
import sys
import time


def _status_types():
    # the status a template reads at the cost of what it reads
    # (indx_vars.py, next to this module) [EL-PY-032]
    import os
    try:
        from . import indx_vars
    except Exception:
        import importlib.util
        path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "indx_vars.py")
        spec = importlib.util.spec_from_file_location("indx_vars", path)
        indx_vars = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(indx_vars)
    return indx_vars.status_types()


_Status, _Lazy = _status_types()


# The color tolerance (RGB distance): the preflight's "looks different", the
# remap's "same color", the spool join's "same filament"
COLOR_TOL = 150.0
EXACT, OFF, UNKNOWN, NO = "exact", "off", "unknown", "no"


def _mcu_down(m):
    # Klipper's MCU.is_shutdown(), Kalico main's on its connect helper, or
    # the flag of an older build
    for o in (m, getattr(m, "_conn_helper", None)):
        f = getattr(o, "is_shutdown", None)
        if callable(f):
            try:
                if f():
                    return True
            except Exception:
                pass
    return getattr(m, "_is_shutdown", False) is True


def printer_down(printer):
    """The printer is shut down, or one of its MCUs has reported its own
    shutdown or lost contact (the host makes that the printer's shutdown a
    moment later). A read or write that fails then is a consequence of the
    shutdown, not a fault of its own. [EL-PY-029]"""
    try:
        if printer.is_shutdown():
            return True
        return any(_mcu_down(m) for _, m in printer.lookup_objects("mcu"))
    except Exception:
        return False


def reactor_safe(printer, what, fn, again=None):
    """fn as a reactor timer (again: its period after a failure, s) or
    callback (again None) that cannot raise: an exception leaving one takes
    Klipper's main loop down ("Unhandled exception during run"). The first
    failure is logged; one while the printer is shut down only as
    information (a consequence). A timer keeps going, so it works again once
    Klipper is ready. [EL-PY-029]"""
    said = []

    def cb(eventtime):
        try:
            return fn(eventtime)
        except Exception as e:
            if printer_down(printer):
                logging.info("%s: not done, the printer is shut down (%s)", what, e)
            elif not said:
                said.append(True)
                logging.exception("%s failed (logged once)", what)
            return None if again is None else eventtime + again
    return cb


def _pre():
    # indx_preflight's helpers (norm_material, hex_rgb): one definition
    return sys.modules.get(__name__.rsplit(".", 1)[0] + ".indx_preflight") or sys.modules.get("indx_preflight")


def norm_material(t):
    p = _pre()
    if p is not None:
        return p.norm_material(t)
    t = (t or "").upper().strip()
    return (re.split(r"[-+ /_]", t)[0] if t else ""), False


def nozzle_of(meta, i):
    # the nozzle size the file is sliced for at slicer tool i (indx_preflight
    # reads the file's own list; Moonraker's one value is the first tool's)
    # [EL-PRI-067]
    p = _pre()
    if p is not None and hasattr(p, "nozzle_of"):
        return p.nozzle_of(meta, i)
    return (meta or {}).get("nozzle_diameter") if i == 0 else None


def hex_rgb(c):
    c = (c or "").strip().lstrip("#")
    if len(c) != 6:
        return None
    try:
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def rgb_dist(a, b):
    if a is None or b is None:
        return None
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


# Color names for the dialogs, nearest by RGB distance: the INDX load dialog's
# colors (_INDX_LOAD_COLOR), so a dialog says "black PLA", not "PLA color 000000"
COLOR_NAMES = (("black", "000000"), ("white", "ffffff"), ("gray", "808080"), ("red", "d71920"), ("orange", "ff7f00"),
               ("yellow", "ffd500"), ("green", "00a651"), ("blue", "0057b8"), ("purple", "7a3fbf"), ("natural", "f2ead3"))


def color_name(c):
    rgb = hex_rgb(c)
    if rgb is None:
        return ""
    return min(COLOR_NAMES, key=lambda n: rgb_dist(rgb, hex_rgb(n[1])))[0]


def _desc(mat, col, noz, empty):
    # "black PLA 0.40 mm": the color by name, then the material and nozzle
    m = clean(mat)
    return " ".join(x for x in (m and color_name(col), m or empty, noz and ("%.2f mm" % noz)) if x)


def _pos(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x > 0 else None


def clean(v, n=40):
    # a value that goes into a gcode command or a dialog (_INDX_PROMPT: no
    # quotes, | # ; * and no ^, its line separator)
    return re.sub(r"[\\\"';#*|^~]", "", str(v or ""))[:n]


def tool_record(sv, t, n, noheat):
    """What INDX has recorded for tool t (save_variables)."""
    mat = sv.get("t%d_material" % t)
    col = str(sv.get("t%d_color" % t, "") or "")
    return {"dock": t < n, "heat": t not in noheat,
            "mat": None if mat is None else str(mat),
            "base": norm_material(mat)[0] if mat else "",
            "rgb": hex_rgb(col), "col": col.strip().lstrip("#").upper() if hex_rgb(col) else "",
            "noz": _pos(sv.get("t%d_nozzle" % t)), "name": clean(sv.get("t%d_name" % t, ""), 24)}


def want_record(mat, col, noz=None, grams=0.0):
    """What the file wants of one slicer tool."""
    c = (col or "").strip().lstrip("#")
    rgb = hex_rgb(c)
    return {"mat": (mat or "").strip(), "base": norm_material(mat)[0], "rgb": rgb,
            "col": c.upper() if rgb is not None else "", "noz": _pos(noz), "g": float(grams or 0.0)}


def judge(want, tool):
    """How a tool fits a slicer tool's filament: (level, why). exact, off (the
    color differs), unknown (nothing recorded) or no."""
    if not tool["dock"]:
        return NO, "has no dock"
    if not tool["heat"]:
        return NO, "is a tool without heating"
    if tool["mat"] is None:
        return UNKNOWN, "has nothing recorded"
    if tool["mat"].strip() == "" or tool["mat"].strip().upper() == "NONE":
        return NO, "is empty"
    if want["base"] and tool["base"] and tool["base"] != want["base"]:
        return NO, "holds %s" % clean(tool["mat"])
    if want["noz"] and tool["noz"] and abs(want["noz"] - tool["noz"]) > 0.01:
        return NO, "has a %.2f mm nozzle" % tool["noz"]
    d = rgb_dist(want["rgb"], tool["rgb"])
    if d is not None and d > COLOR_TOL:
        return OFF, "has another color"
    return EXACT, ""


def same_filament(a, b):
    """Two slicer tools that want the same filament (many to one): the same
    material, nozzle sizes not different, both colors given and within the
    tolerance, or neither given."""
    if not a["base"] or a["base"] != b["base"]:
        return False
    if a["noz"] and b["noz"] and abs(a["noz"] - b["noz"]) > 0.01:
        return False
    if (a["rgb"] is None) != (b["rgb"] is None):
        return False
    d = rgb_dist(a["rgb"], b["rgb"])
    return d is None or d <= COLOR_TOL


def join_partner(p, q):
    """q holds the same filament as p (spool join): both loaded, the same
    material, nozzle sizes not different, both colors recorded and within the
    tolerance."""
    if not q["dock"] or not q["heat"] or not q["mat"] or not p["mat"]:
        return False
    if q["mat"].strip().upper() == "NONE" or not q["base"] or q["base"] != p["base"]:
        return False
    if p["noz"] and q["noz"] and abs(p["noz"] - q["noz"]) > 0.01:
        return False
    d = rgb_dist(p["rgb"], q["rgb"])
    return d is not None and d <= COLOR_TOL


def plan(used, wants, tools, spools=None, margin=1.0):
    """The proposal, slicer tool -> tool. used: the slicer tools the file uses;
    wants: {slicer tool: want_record}; tools: {tool: tool_record}; spools:
    {tool: grams left} where Spoolman knows it (information only).
    state: ok (the tools as numbered), ask (a proposal) or missing (a slicer
    tool has no tool)."""
    spools = spools or {}
    used = sorted(set(used))
    lv = {}
    for k in used:
        for p in tools:
            if not wants[k]["base"] and p != k:
                # the file names no material: only its own tool can tell
                lv[(k, p)] = (NO, "")
            else:
                lv[(k, p)] = judge(wants[k], tools[p])

    def key(k, p):
        # closest color first; a tool or a slicer tool with no color after
        # every known distance, then the lowest number
        d = rgb_dist(wants[k]["rgb"], tools[p]["rgb"])
        return (0 if d is not None else 1, d or 0.0, p)

    def cands(k, level):
        return sorted([p for p in tools if lv[(k, p)][0] == level], key=lambda p: key(k, p))

    def own(k):
        return lv[(k, k)][0] if k in tools else NO

    prop, taken = {}, {}
    for k in used:
        if own(k) == EXACT:
            prop[k] = k
            taken.setdefault(k, []).append(k)
    rest = sorted([k for k in used if k not in prop], key=lambda k: (len(cands(k, EXACT)), k))
    for k in rest:
        c = [p for p in cands(k, EXACT) if p not in taken]
        if c:
            prop[k] = c[0]
            taken.setdefault(c[0], []).append(k)
    for k in rest:
        if k in prop:
            continue
        # many to one: an exact tool already printing the same filament
        c = [p for p in cands(k, EXACT) if p in taken and all(same_filament(wants[k], wants[j]) for j in taken[p])]
        if c:
            prop[k] = c[0]
            taken[c[0]].append(k)
    for k in used:
        if k in prop:
            continue
        if own(k) in (OFF, UNKNOWN) and k not in taken:
            prop[k] = k
        else:
            c = [p for p in cands(k, OFF) if p not in taken]
            prop[k] = c[0] if c else -1
        if prop[k] >= 0:
            taken.setdefault(prop[k], []).append(k)
    ident = all(own(k) != NO for k in used)
    if all(prop[k] == k for k in used) and ident:
        state = "ok"
    elif any(prop[k] < 0 for k in used):
        state = "missing"
    else:
        state = "ask"
    level = {k: (lv[(k, prop[k])][0] if prop[k] >= 0 else NO) for k in used}
    # rows: what each slicer tool needs, the tool that prints it and a badge
    # (the INDX Suite interface draws them as a grid); lines: the same as one line each
    # for Mainsail and the console: "White PLA 0.40 mm (slicer T0) -> T1 name,
    # white PLA 0.40 mm: match"
    lines, rows, why, short = [], [], {}, {}
    for k in used:
        w, p = wants[k], prop[k]
        what = _desc(w["mat"], w["col"], w["noz"], "filament")
        What = what[:1].upper() + what[1:]
        if p < 0:
            own_why = ("T%d %s" % (k, lv[(k, k)][1])) if k in tools else ("T%d has no dock" % k)
            why[k] = "%s, and no other free tool has %s" % (own_why, what)
            lines.append("%s (slicer T%d) → no tool: %s" % (What, k, why[k]))
            rows.append({"slicer": k, "want": What, "col": w["col"], "tool": -1, "name": "", "has": "", "tcol": "",
                         "badge": "no tool", "kind": "no", "note": why[k]})
            continue
        t = tools[p]
        has = _desc(t["mat"], t["col"], t["noz"], "nothing recorded")
        if level[k] == OFF:
            badge, kind = "other color", "off"
        elif level[k] == UNKNOWN:
            badge, kind = "nothing recorded", "unknown"
        elif w["col"] and not t["col"]:
            # a match on material and nozzle only: the file names a color, the tool none
            badge, kind = "no color recorded", "unknown"
        else:
            badge, kind = "match", "exact"
        extra = []
        shared = [j for j in used if j != k and prop[j] == p]
        if shared:
            extra.append("shared with slicer %s" % ", ".join("T%d" % j for j in shared))
        if p in spools and w["g"] and spools[p] < w["g"] * margin:
            short[k] = (spools[p], w["g"])
            extra.append("its spool has %.0f g, the print needs %.0f g" % (spools[p], w["g"]))
        name = "T%d%s" % (p, (" " + t["name"]) if t["name"] else "")
        lines.append("%s (slicer T%d) → %s, %s: %s%s" % (What, k, name, has, badge, "".join(", " + x for x in extra)))
        rows.append({"slicer": k, "want": What, "col": w["col"], "tool": p, "name": clean(name, 40), "has": has,
                     "tcol": t["col"], "badge": badge, "kind": kind, "note": "; ".join(extra)})
    # why the dialog opened: the slicer tools whose own tool does not fit
    reason = ["T%d %s" % (k, lv[(k, k)][1]) for k in used if k in tools and own(k) == NO]
    return {"tools": used, "prop": prop, "level": level, "why": why, "short": short, "ident": 1 if ident else 0,
            "state": state, "lines": [clean(x, 160) for x in lines], "rows": rows, "reason": [clean(x, 80) for x in reason],
            "want": {k: {"mat": clean(wants[k]["mat"]), "col": wants[k]["col"], "noz": wants[k]["noz"] or 0.0,
                         "g": round(wants[k]["g"], 1)} for k in used}}


def meta_list(v):
    import json
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except ValueError:
            v = [x.strip() for x in v.split(";")]
    if v is None:
        return []
    return list(v) if isinstance(v, (list, tuple)) else [v]


def line_list(v):
    # a print start parameter: "a,b,,c" (the slicer's lists, a trailing comma too)
    return [x.strip() for x in str(v or "").split(",")]


def start_tool(tool, tools, ref):
    """The print's first slicer tool as _INDX_PRINT_START_RUN takes it: TOOL=
    when given, else the reference tool when TOOLS= has it (or there is no
    TOOLS=), else the first of TOOLS= [EL-PRI-062]"""
    if tool is not None:
        return max(tool, 0)
    tl = [int(x) for x in line_list(tools) if x.isdigit()]
    return ref if not tl or ref in tl else tl[0]


def file_wants(meta, line, first):
    """The slicer tools a print uses and what each wants: from the file's
    metadata, the print start line's MATERIALS=/COLORS=/NOZZLES= where the file
    has none. Returns (used, wants, src); used is empty when neither says.
    A line whose TOOLS= leaves out its first tool (the slicer's lists can
    disagree, as in print by object): the first tool is one of them, as
    _INDX_PRINT_START_RUN adds it [EL-PRI-062]"""
    lt = sorted({int(x) for x in line_list(line.get("TOOLS")) if x.isdigit()})
    if lt and first not in lt:
        lt = sorted(set(lt) | {first})
    lm, lc, ln = line_list(line.get("MATERIALS")), line_list(line.get("COLORS")), line_list(line.get("NOZZLES"))

    def at(lst, k):
        return lst[k] if k < len(lst) else ""
    if meta:
        types = meta_list(meta.get("filament_type"))
        weights = []
        for x in meta_list(meta.get("filament_weights")):
            try:
                weights.append(float(x or 0))
            except (TypeError, ValueError):
                weights.append(0.0)
        cols = meta_list(meta.get("filament_colors"))
        if not cols or all((c or "").upper() in ("#000000", "") for c in cols):
            cols = meta_list(meta.get("extruder_colors"))
        refs = [int(x) for x in meta_list(meta.get("referenced_tools")) if str(x).isdigit()]
        if types:
            if len(types) <= 1:
                # one filament: the print's first tool prints it
                used, idx = sorted({first} | set(lt)), {first: 0}
            else:
                used = sorted(set([t for t, g in enumerate(weights) if g > 0] or refs or range(len(types))) | set(lt))
                idx = {k: k for k in used}
            wants = {}
            for k in used:
                i = idx.get(k, k)
                wants[k] = want_record(types[i] if i < len(types) else at(lm, k),
                                       cols[i] if i < len(cols) else at(lc, k),
                                       at(ln, k) or nozzle_of(meta, i),
                                       weights[i] if i < len(weights) else 0.0)
            return used, wants, "file"
    if any(lm):
        used = lt or [first]
        return used, {k: want_record(at(lm, k), at(lc, k), at(ln, k) or None) for k in used}, "line"
    return [], {}, ""


class IndxRemap:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        self.remap_on = config.getboolean("remap", True)
        self.join_on = config.getboolean("spool_join", True)
        self.join_retract = config.getfloat("join_retract", 0.8, minval=0.0, maxval=5.0)
        self.sensor_names = [s.strip() for s in config.get("runout_sensors", "").split(",")]
        if not any(self.sensor_names):
            self.sensor_names = []
        self.sensors = {}            # dock -> the sensor's runout helper (or None)
        self.dock_of = {}            # sensor name -> dock
        self._reset()
        self.routed = {}             # T<n> -> the command it replaced (stock T<n> macros)
        self.extra_t = set()         # T<n> added for a slicer tool with no dock of its own
        self.last_state = None
        self.last_busy = False
        self.done = {}               # the last print's map and joins, for its record in the support log
        self.printer.register_event_handler("klippy:ready", self._ready)
        self.printer.register_event_handler("filament:runout", self._ev_runout)
        self.printer.register_event_handler("filament:insert", self._ev_insert)
        g = self.gcode
        g.register_command("INDX_REMAP", self.cmd_REMAP, desc="The tool mapping: ENABLE=0|1 (remap at print start), JOIN=0|1 (spool join on a runout), both saved. No parameters: this print's map")
        g.register_command("INDX_RUNOUT", self.cmd_RUNOUT, desc="A spool ran out in DOCK=<n> (PRESENT=1: it was loaded again): the spool join, or a pause without a partner. A sensor's runout_gcode / insert_gcode can call it")
        g.register_command("INDX_REMAP_PLAN", self.cmd_PLAN, desc="Inner - INDX_PRINT_START: match the file's slicer tools to the loaded tools before anything heats")
        g.register_command("_INDX_REMAP_GO", self.cmd_GO, desc="Inner - the tool mapping dialog's answer: CHOICE=map (the proposal) or numbered, then the print start")
        g.register_command("_INDX_REMAP_JOINED", self.cmd_JOINED, desc="Inner - a spool join's change is back at the print point")
        g.register_command("_INDX_REMAP_HOME_HOLD", self.cmd_HOME_HOLD, desc="Inner - INDX_PRINT_START: the homing in use is not INDX's, the print waits for the question (keeps the print start's parameters)")
        g.register_command("_INDX_REMAP_HOME_GO", self.cmd_HOME_GO, desc="Inner - the homing question's Proceed anyway: REMEMBER=1 saves the choice, then the print start goes on")

    def _reset(self):
        self.state = ""              # "", off, ok, ask, missing
        self.pending = False         # the print waits for the dialog
        self.hold = ""               # "homing": the print waits for the homing question [EL-HOM-039]
        self.start_failed = False    # the print start after a dialog stopped: no RESUME [EL-PRI-064]
        self.plan = {}
        self.map = {}                # slicer tool -> dock, this print (identity for a tool not in it)
        self.args = ""               # INDX_PRINT_START's parameters, for the print start after the dialog
        self.file = ""
        self.ran_out = []
        self.joins = []
        self.join = {}               # the spool join in progress (its redo reads it)
        self.join_due = None         # (from, to) ran out while paused: switch after RESUME
        self.join_busy = []          # [(from, to)] ran out during a tool change: decided when the change ends
        self.join_next = {}          # a second join queued during _INDX_SPOOL_JOIN_BACK

    # ---- start ----
    def _ready(self):
        sv = self._sv()
        if "indx_remap" in sv:
            self.remap_on = bool(int(sv.get("indx_remap") or 0))
        if "indx_spool_join" in sv:
            self.join_on = bool(int(sv.get("indx_spool_join") or 0))
        for d, name in enumerate(self.sensor_names):
            if not name:
                continue
            obj = (self.printer.lookup_object("filament_switch_sensor " + name, None)
                   or self.printer.lookup_object("filament_motion_sensor " + name, None))
            if obj is None:
                raise self.printer.config_error(
                    "[indx_remap] runout_sensors: no [filament_switch_sensor %s] or [filament_motion_sensor %s] for T%d" % (name, name, d))
            helper = getattr(obj, "runout_helper", None)
            self.sensors[d] = helper
            self.dock_of[name] = d
            if self._manager() is not None:
                continue
            if helper is not None and getattr(helper, "runout_pause", False):
                self.gcode.respond_info(
                    "INDX spool join: the T%d runout sensor (%s) has pause_on_runout on, so Klipper pauses the print before INDX can switch to "
                    "a tool with the same filament. Set pause_on_runout: False in its section." % (d, name))
        if not self._manager():
            self._route_tool_commands()
        elif self.sensors:
            # the tool manager handles runouts (its own spool handling): INDX
            # neither joins nor pauses, or both would react to one runout
            # [EL-API-008]
            self.gcode.respond_info(
                "INDX spool join: [indx_remap] runout_sensors are not used while a tool manager (%s) is registered: it handles "
                "runouts itself. INDX does not pause or switch tools on them. Remove runout_sensors to make this line go away."
                % getattr(self._manager(), "name", "a tool manager"))
        self._wrap_resume()
        self.reactor.register_timer(reactor_safe(self.printer, "indx_remap: watch", self._watch, 0.5),
                                    self.reactor.monotonic() + 1.0)

    def _wrap_resume(self):
        # RESUME while the dialog waits would run the file on without its print
        # start: refused here, whatever the printer's own RESUME macro does
        # (the answer resumes through the base RESUME itself)
        prev = self.gcode.register_command("RESUME", None)
        if prev is None:
            return
        self.resume_prev = prev

        def cmd(gcmd):
            why = self.resume_refusal()
            if why:
                raise gcmd.error(why)
            return prev(gcmd)
        self.gcode.register_command("RESUME", cmd, desc="Resume the print (INDX: not while a print start dialog waits, nor after its print start stopped)")

    # the texts _INDX_RESUME_HOOK says too (macros/indx_prime.cfg)
    TXT_PENDING = ("INDX: this print waits for the tool mapping dialog (nothing is heated or homed yet). Answer it: "
                   "_INDX_REMAP_GO CHOICE=map (the proposal) or CHOICE=numbered, or CANCEL_PRINT.")
    TXT_HOLD = ("INDX: this print waits for the homing question (nothing is heated or homed yet): the homing in use is not INDX's. "
                "Answer the dialog: CANCEL_PRINT, or _INDX_HOME_GATE_GO to print with that homing.")
    TXT_FAILED = ("INDX: the print start did not run (it stopped, see above), so RESUME would print the file with no bed heat, "
                  "homing, levelling, mesh or prime. RESUME is refused: run CANCEL_PRINT, fix what stopped it, then start the print again.")

    def resume_refusal(self):
        """Why RESUME must not run the file now, or "" [EL-PRI-064] [EL-HOM-039]"""
        if self.pending:
            return self.TXT_PENDING
        if self.hold:
            return self.TXT_HOLD
        if self.start_failed:
            return self.TXT_FAILED
        return ""

    def _sv(self):
        o = self.printer.lookup_object("save_variables", None)
        return o.allVariables if o is not None else {}

    def _manager(self):
        api = self.printer.lookup_object("indx_api", None)
        return getattr(api, "manager", None) if api is not None else None

    def _tp(self):
        m = self.printer.lookup_object("gcode_macro TOOL_POSITIONS", None)
        return m.get_status(self.reactor.monotonic()) if m is not None else {}

    def _print_state(self):
        ps = self.printer.lookup_object("print_stats", None)
        return ps.get_status(self.reactor.monotonic()).get("state") if ps is not None else None

    def _active_tool(self):
        try:
            return int(self._sv().get("active_tool", -1))
        except (TypeError, ValueError):
            return -1

    def _change_busy(self):
        """True while a tool change is in flight (_TOOLCHANGE_VARS.change_busy)."""
        tcv = self.printer.lookup_object("gcode_macro _TOOLCHANGE_VARS", None)
        if tcv is None:
            return False
        try:
            return bool(int(tcv.variables.get("change_busy", 0)))
        except (TypeError, ValueError):
            return False

    # ---- the map, where a slicer tool number enters INDX ----
    def active(self):
        return self.state == "ok" and self._print_state() in ("printing", "paused")

    def slicer_to_dock(self, k):
        if not self.active():
            return k
        return self.map.get(k, k)

    def _route_tool_commands(self):
        # The stock T<n> macros (gcode: CHANGE_TOOL TOOL=n or _INDX_CHANGE_TOOL
        # TOOL=n): routed through the map. A T<n> of your own is left alone.
        try:
            settings = self.printer.lookup_object("configfile").get_status(self.reactor.monotonic()).get("settings", {})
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
                self.gcode.register_command(alias, prev)
                continue
            self.routed[alias] = prev
            self.gcode.register_command(alias, self._t_cmd(n, prev), desc="Change to T%d (CHANGE_TOOL TOOL=%d); in a remapped print, the tool slicer T%d is mapped to" % (n, n, n))

    def _t_cmd(self, n, prev):
        def cmd(gcmd):
            d = self.slicer_to_dock(n)
            if d == n and prev is not None:
                return prev(gcmd)
            # KEEP_F=1: as CHANGE_TOOL, the feedrate of the call back at the end [EL-TC-117]
            self.gcode.run_script_from_command("_INDX_CHANGE_TOOL TOOL=%d KEEP_F=1" % d)
        return cmd

    def _routable(self, k):
        # can the slicer's T<k> follow the map?
        name = "T%d" % k
        if name in self.routed or name in self.extra_t:
            return True
        clog = self.printer.lookup_object("indx_clog", None)
        if clog is not None and name in getattr(clog, "t_cmds", ()):
            return True
        return name not in self.gcode.ready_gcode_handlers

    def _add_extra_t(self):
        # a T<k> for a mapped slicer tool with no dock (and no command) of its own
        for k in self.map:
            name = "T%d" % k
            if name in self.gcode.ready_gcode_handlers:
                continue
            self.gcode.register_command(name, self._t_cmd(k, None), desc="Slicer T%d in this remapped print" % k)
            self.extra_t.add(name)

    def _drop_extra_t(self):
        for name in sorted(self.extra_t):
            try:
                self.gcode.register_command(name, None)
            except Exception:
                pass
        self.extra_t = set()

    def _callback(self, fn):
        # PAUSE, the spool join and the runout run from reactor callbacks:
        # one that raises must not take Klipper's main loop down [EL-PY-029]
        self.reactor.register_callback(reactor_safe(self.printer, "indx_remap: callback", fn))

    def _watch(self, eventtime):
        st = self._print_state()
        if st not in ("printing", "paused") and (self.state or self.pending or self.hold or self.start_failed):
            # the print ended (or never really started): its map goes with it
            self.done = self.record()
            self._drop_extra_t()
            self._reset()
        elif self.last_state == "paused" and st == "printing" and self.join_due is not None:
            frm, to = self.join_due
            self.join_due = None
            self._callback(lambda e: self._start_join(frm, to))
        busy = self._change_busy()
        # A runout held during a tool change (join_busy) is decided now that
        # the change has ended, by where the empty tool is. In its dock (the
        # change parked it, or it was never part of the change): its slicer
        # uses go to the partner. On the head (the change picked it up): it
        # would print on with no filament, so the spool join starts, or waits
        # for RESUME when the print is paused. Not tied to having seen the
        # change busy: one that ended between two looks is decided too [EL-PRI-054]
        if not busy and self.join_busy:
            held, self.join_busy = self.join_busy, []
            act = self._active_tool()
            for frm, to in held:
                if act == frm and st == "printing":
                    self._callback(lambda e, frm=frm, to=to: self._start_join(frm, to))
                elif act == frm and st == "paused":
                    self.join_due = (frm, to)
                else:
                    self._move_map(frm, to)
                    self._notify("info", "T%d spool ran out" % frm,
                                 "Its future changes go to T%d (same filament)." % to)
        self.last_busy = busy
        self.last_state = st
        return eventtime + 0.5

    # ---- the plan, at print start ----
    def _tools(self):
        tp = self._tp()
        n = int(tp.get("tool_count", 0) or 0)
        noheat = [int(x) for x in (tp.get("no_heat_tools") or [])]
        sv = self._sv()
        return n, {p: tool_record(sv, p, n, noheat) for p in range(n)}

    def cmd_PLAN(self, gcmd):
        self._drop_extra_t()
        self._reset()
        self.args = gcmd.get_raw_command_parameters()
        if self._manager() is not None or gcmd.get("DOCKS", ""):
            self.state = "off"
            return
        if gcmd.get_int("DRY", 0):
            self.state = "off"
            return
        sv = self._sv()
        first = start_tool(gcmd.get_int("TOOL", None), gcmd.get("TOOLS", ""), int(sv.get("ref_tool", 0) or 0))
        if not self.remap_on:
            self.state = "ok"
            return
        line = {k: gcmd.get(k, "") for k in ("TOOLS", "MATERIALS", "COLORS", "NOZZLES")}
        ps = self.printer.lookup_object("print_stats", None)
        filename = gcmd.get("FILE", None) or (ps.get_status(self.reactor.monotonic()).get("filename") if ps else "") or ""
        self.file = filename
        n, tools = self._tools()
        spools = {t: int(sv.get("t%d_spool" % t)) for t in range(n) if sv.get("t%d_spool" % t)}
        res = {"meta": None, "spools": {}, "error": "no file"}
        pre = self.printer.lookup_object("indx_preflight", None)
        if pre is not None and filename:
            res = pre._fetch_blocking(filename, spools)
            # the preflight check right after reads the same file: no second fetch
            pre.cache = (filename, self.reactor.monotonic(), res)
        try:
            used, wants, src = file_wants(res.get("meta"), line, first)
            pl = plan(used, wants, tools, res.get("spools", {}), getattr(pre, "margin", 1.0)) if used else None
        except Exception:
            logging.exception("indx_remap: plan")
            gcmd.respond_info("INDX remap: the file's metadata cannot be read; the tools as numbered")
            self.state = "ok"
            return
        if pl is None:
            self.state = "ok"
            return
        pl["src"] = src
        pl["file"] = clean(filename.split("/")[-1], 80)
        self.plan = pl
        if pl["state"] != "ok":
            stuck = [k for k in pl["tools"] if pl["prop"][k] >= 0 and pl["prop"][k] != k and not self._routable(k)]
            if stuck:
                gcmd.respond_info("INDX remap: %s %s your own macro, so it cannot follow a mapping; the tools as numbered"
                                  % (", ".join("T%d" % k for k in stuck), "is" if len(stuck) == 1 else "are"))
                self.plan = {}
                self.state = "ok"
                return
            self.state = pl["state"]
            self.pending = True
            self._log("remap", "%s: %s" % (pl["state"], ", ".join(
                "slicer T%d on %s" % (k, ("T%d" % p) if p >= 0 else "none") for k, p in sorted(pl["prop"].items()))),
                slicer_to_tool={str(k): p for k, p in pl["prop"].items()}, src=src)
            return
        self.state = "ok"

    def cmd_GO(self, gcmd):
        choice = gcmd.get("CHOICE", "").lower()
        if not self.pending:
            raise gcmd.error("INDX remap: no print is waiting for a tool mapping")
        if choice not in ("map", "numbered"):
            raise gcmd.error("_INDX_REMAP_GO: CHOICE=map or numbered")
        pr = self.printer.lookup_object("pause_resume", None)
        if pr is not None and not pr.get_status(0.0).get("is_paused"):
            raise gcmd.error("INDX remap: the print is not paused, so it cannot start from the dialog. Cancel it and start it again.")
        pl = self.plan
        if choice == "map":
            if any(p < 0 for p in pl.get("prop", {}).values()):
                raise gcmd.error("INDX remap: %s has no tool, so this mapping cannot print. Print as numbered, or cancel."
                                 % ", ".join("slicer T%d" % k for k, p in sorted(pl["prop"].items()) if p < 0))
            self.map = {k: p for k, p in pl["prop"].items() if p != k}
        else:
            n = int(self._tp().get("tool_count", 0) or 0)
            nodock = [k for k in pl.get("tools", []) if k >= n]
            if nodock:
                raise gcmd.error("INDX remap: %s has no dock, so the print cannot run as numbered. Use the mapping, or cancel."
                                 % ", ".join("slicer T%d" % k for k in nodock))
            self.map = {}
        self.pending = False
        self.state = "ok"
        self._add_extra_t()
        text = ", ".join("slicer T%d on T%d" % kv for kv in sorted(self.map.items())) or "the tools as numbered"
        self._log("remap", "accepted: " + text, slicer_to_tool={str(k): v for k, v in self.map.items()})
        gcmd.respond_info("INDX remap: %s. The print start goes on." % text)
        self._run_start(gcmd)

    def _paused(self):
        pr = self.printer.lookup_object("pause_resume", None)
        return pr is None or bool(pr.get_status(0.0).get("is_paused"))

    def _run_start(self, gcmd):
        """After a dialog's answer: resume, then the print start, as in any
        print (the file waits for it). Nothing has moved since the pause, so
        the resume's return is no move. [EL-PRI-047]
        An error here does not end the print as it does in the file (this
        is a console command): the print is cancelled, as the dialog's own
        Cancel does, and RESUME is refused until it ends (start_failed). A
        cancel that does not end the print leaves today's pause
        (_INDX_REMAP_STOPPED). [EL-PRI-064]"""
        self.gcode.run_script_from_command("_INDX_REMAP_RESUME")
        try:
            self.gcode.run_script_from_command("_INDX_PRINT_START_RUN " + self.args)
        except Exception as e:
            self.start_failed = True
            self._log("remap", "the print start after the dialog stopped: %s" % e)
            # CANCEL_PRINT right after the base RESUME: virtual_sdcard's
            # cancel pauses the file reader first, and the reader checks
            # must_pause_work before it waits for the G-code lock this
            # command holds, so it stops before its first line and the
            # cancel ends the print (print_stats: cancelled)
            try:
                self.gcode.run_script_from_command("CANCEL_PRINT")
            except Exception:
                logging.exception("indx_remap: cancel after a failed print start")
            if self._print_state() in ("printing", "paused"):
                try:
                    self.gcode.run_script_from_command("_INDX_REMAP_STOPPED")
                except Exception:
                    logging.exception("indx_remap: pause after a failed print start")
                raise gcmd.error("INDX: the print start stopped (%s). The print could not be cancelled, so it is paused and RESUME "
                                 "is refused: run CANCEL_PRINT, fix what stopped it, then start the print again." % e)
            self._notify("stop", "Print start stopped",
                         "The print start after the dialog stopped (see the console), so the print is cancelled. Fix what stopped it, then start the print again.")
            raise gcmd.error("INDX: the print start stopped (%s). The print is cancelled: fix what stopped it, then start the print again." % e)

    # ---- the homing question [EL-HOM-039] ----
    def cmd_HOME_HOLD(self, gcmd):
        # INDX_PRINT_START, before anything heats: the homing in use is not
        # INDX's and no choice lets this print through. A fresh print: no
        # earlier state, the print start's parameters kept for the answer
        self._drop_extra_t()
        self._reset()
        self.args = gcmd.get_raw_command_parameters()
        self.hold = "homing"
        self._log("remap", "the print waits for the homing question")

    def cmd_HOME_GO(self, gcmd):
        if self.hold != "homing":
            raise gcmd.error("INDX: no print is waiting for the homing question")
        if not self._paused():
            raise gcmd.error("INDX: the print is not paused, so it cannot start from the dialog. Cancel it and start it again.")
        remember = gcmd.get_int("REMEMBER", 0)
        args = self.args
        self.hold = ""
        try:
            if remember:
                self.gcode.run_script_from_command("INDX_SETTING MACRO=_INDX_HOME_OWNER VAR=allow_print VALUE=1")
            self._log("remap", "the homing question: proceed%s" % (", remembered" if remember else ", this print only"))
            self.gcode.run_script_from_command("_INDX_HOME_GATE_PASSED REMEMBER=%d" % (1 if remember else 0))
            # as INDX_PRINT_START goes on: the tool mapping, then the print start
            self.gcode.run_script_from_command("INDX_REMAP_PLAN " + args)
            self.args = args
            if self.pending:
                # the tool mapping dialog next; the print stays paused
                self.gcode.run_script_from_command("_INDX_REMAP_HOLD")
                return
        except Exception as e:
            # a step between the answer and the print start stopped: the
            # print is still paused and nothing holds it any more, so a
            # RESUME would run the file without its print start [EL-PRI-064]
            self.pending = False
            self.start_failed = True
            self._log("remap", "the homing answer stopped before the print start: %s" % e)
            raise gcmd.error("INDX: the print could not go on after the homing question (%s). It is paused and RESUME is refused: "
                             "run CANCEL_PRINT, fix what stopped it, then start the print again." % e)
        self._run_start(gcmd)

    # ---- the spool join ----
    def _ev_runout(self, eventtime, name):
        d = self.dock_of.get(name)
        if d is not None:
            self._callback(lambda e: self._runout(d))

    def _ev_insert(self, eventtime, name):
        d = self.dock_of.get(name)
        if d is not None and d in self.ran_out:
            self.ran_out.remove(d)
            self._log("runout", "T%d loaded again" % d, tool=d, present=1)

    def cmd_RUNOUT(self, gcmd):
        d = gcmd.get_int("DOCK", minval=0)
        if gcmd.get_int("PRESENT", 0):
            if d in self.ran_out:
                self.ran_out.remove(d)
            gcmd.respond_info("INDX: T%d loaded again" % d)
            return
        # After this command, as the sensor event does: _runout can start the
        # spool join or PAUSE with run_script, and run_script inside a command
        # waits for the G-code lock that command holds, for ever (a sensor's
        # runout_gcode and a console line both run inside it) [EL-PRI-054]
        self._callback(lambda e, d=d: self._runout(d))

    def _used_docks(self):
        ks = self.plan.get("tools") or []
        return sorted({self.map.get(k, k) for k in ks} | set(self.map.values()))

    # Dual-runout serialization: if two sensors fire in the same reactor
    # callback round the second _runout call sees the first tool already in
    # ran_out and finds the remaining candidate pool reduced, so it picks a
    # different partner (or none).  _start_join's join/join_next queue then
    # keeps the two spool joins ordered and sequential rather than concurrent.
    def _partner(self, d):
        n, tools = self._tools()
        if d not in tools:
            return None
        used = self._used_docks()
        cands = []
        for q in sorted(tools):
            if q == d or q in self.ran_out or not join_partner(tools[d], tools[q]):
                continue
            h = self.sensors.get(q)
            if h is not None and not getattr(h, "filament_present", True):
                continue
            cands.append((1 if q in used else 0, rgb_dist(tools[d]["rgb"], tools[q]["rgb"]) or 0.0, q))
        return min(cands)[2] if cands else None

    def _runout(self, d):
        """T<d>'s spool ran out. Called from a reactor callback only, never
        from inside a G-code command: it can run PAUSE or the spool join."""
        say = self.gcode.respond_info
        st = self._print_state()
        if st not in ("printing", "paused"):
            say("INDX: T%d's runout sensor reads empty (no print running)" % d)
            return
        mgr = self._manager()
        if mgr is not None:
            # the tool manager's runout: no PAUSE and no join from INDX; noted
            # once for each tool in a print [EL-API-008]
            if d not in self.ran_out:
                self.ran_out.append(d)
                name = getattr(mgr, "name", "the tool manager")
                say("INDX: T%d's runout sensor reads empty. Left to the tool manager (%s): INDX does not pause or switch tools." % (d, name))
                self._log("runout", "T%d ran out: left to the tool manager %s" % (d, name), tool=d)
            return
        if d not in self.ran_out:
            self.ran_out.append(d)
        used = self._used_docks()
        if used and d not in used:
            say("INDX: T%d's spool ran out; this print does not use T%d" % (d, d))
            self._log("runout", "T%d ran out, not used by this print" % d, tool=d)
            return
        on = self.join_on and self.state == "ok"
        to = self._partner(d) if on else None
        if to is None:
            why = ("no other tool holds the same filament (same material and nozzle, color recorded and close)" if on
                   else "the spool join is off" if self.state == "ok" else "the tool mapping is off for this print")
            self._log("runout", "T%d ran out: %s" % (d, why), tool=d)
            self._notify("stop", "T%d spool ran out" % d, "Load T%d, then RESUME. No spool join: %s." % (d, why))
            if st == "printing" and not self._klipper_pauses(d):
                self.gcode.run_script("PAUSE")
            return
        act = self._active_tool()
        if st == "printing" and self._change_busy():
            # The runout arrived during a tool change. The head is not at
            # the print point, and active_tool does not say yet which tool
            # the change leaves on the head (the incoming tool is recorded
            # only after its pickup): held, and decided when the change ends
            # (_watch) [EL-PRI-054]
            if not any(f == d for f, _t in self.join_busy):
                self.join_busy.append((d, to))
            self._notify("warn", "T%d spool ran out" % d,
                         "INDX completes the tool change; T%d (same filament) takes over from T%d." % (to, d))
        elif act == d and st == "printing":
            self._start_join(d, to)
        elif act == d:
            self.join_due = (d, to)
            self._notify("warn", "T%d spool ran out" % d,
                         "Paused: load T%d, or RESUME and INDX goes on with T%d (same filament)." % (d, to))
        else:
            self._move_map(d, to)
            self._notify("info", "T%d spool ran out" % d, "Its next change goes to T%d (same filament)." % to)

    def _klipper_pauses(self, d):
        h = self.sensors.get(d)
        return h is not None and getattr(h, "runout_pause", False)

    def _move_map(self, d, to):
        ks = [k for k in (self.plan.get("tools") or []) if self.map.get(k, k) == d]
        ks = sorted(set(ks) | {k for k, v in self.map.items() if v == d} | ({d} if d not in self.map else set()))
        for k in ks:
            self.map[k] = to
        self._add_extra_t()
        self.joins.append({"at": round(time.time(), 1), "from": d, "to": to, "slicer": ks})
        self._log("spool_join", "T%d ran out: slicer %s on T%d" % (d, ", ".join("T%d" % k for k in ks), to),
                  tool=d, to=to, slicer=ks)

    def _start_join(self, d, to):
        """Start the spool join of T<d> to T<to>, the tool on the head. From a
        reactor callback only: it runs _INDX_SPOOL_JOIN with run_script."""
        if d in self.ran_out and self._active_tool() == d and self._print_state() == "printing":
            gm = self.printer.lookup_object("gcode_move")
            g = gm.get_status(self.reactor.monotonic())
            pos = g.get("gcode_position")
            self._move_map(d, to)
            ext = self.printer.lookup_object("toolhead").get_extruder()
            temp = ext.get_heater().get_status(self.reactor.monotonic()).get("target", 0.0) if hasattr(ext, "get_heater") else 0.0
            # gcode_move's speed is the G-code feedrate as given, in mm/min
            rec = {"from": d, "to": to, "x": round(pos[0], 4), "y": round(pos[1], 4), "z": round(pos[2], 4),
                   "e": round(pos[3], 5), "absc": 1 if g.get("absolute_coordinates") else 0,
                   "abse": 1 if g.get("absolute_extrude") else 0, "f": round(float(g.get("speed", 3000.0)), 1),
                   "r": self.join_retract, "temp": round(float(temp), 1)}
            if self.join:
                # a spool join is already running (back-to-print-point phase);
                # queue this one so cmd_JOINED can promote it when the first finishes
                self.join_next = rec
                self._notify("warn", "Spool join queued: T%d to T%d" % (d, to),
                             "T%d ran out during the first join; INDX will switch to T%d next." % (d, to))
                return
            self.join = rec
            self._notify("warn", "Spool join: T%d to T%d" % (d, to), "T%d's spool ran out; INDX goes on with T%d (same filament)." % (d, to))
            try:
                self.gcode.run_script("_INDX_SPOOL_JOIN")
            except Exception:
                logging.exception("indx_remap: spool join")

    def record(self):
        # this print's mapping for the support log: slicer tool -> tool, the
        # spool joins (empty: the tools as numbered, no join)
        if not self.state:
            return dict(self.done)
        if not self.map and not self.joins:
            return {}
        return {"map": {str(k): v for k, v in self.map.items()}, "joins": list(self.joins), "ran_out": list(self.ran_out)}

    def cmd_JOINED(self, gcmd):
        j = self.join
        nxt = self.join_next
        self.join = {}
        self.join_next = {}
        if j:
            gcmd.respond_info("INDX spool join: T%d took over from T%d" % (j["to"], j["from"]))
        if nxt:
            # A second runout arrived while the first join was on its way
            # back. It starts after this command (run_script here would wait
            # for the G-code lock this command holds), and _start_join takes
            # the print point as it is then: the queued record was taken on
            # the way back from the dock [EL-PRI-054]
            self._callback(
                lambda e, frm=nxt["from"], to=nxt["to"]: self._start_join(frm, to))

    # ---- settings and status ----
    def cmd_REMAP(self, gcmd):
        save = []
        if gcmd.get("ENABLE", None) is not None:
            self.remap_on = bool(gcmd.get_int("ENABLE", minval=0, maxval=1))
            save.append(("indx_remap", int(self.remap_on)))
        if gcmd.get("JOIN", None) is not None:
            self.join_on = bool(gcmd.get_int("JOIN", minval=0, maxval=1))
            save.append(("indx_spool_join", int(self.join_on)))
        for k, v in save:
            self.gcode.run_script_from_command("SAVE_VARIABLE VARIABLE=%s VALUE=%d" % (k, v))
        lines = ["INDX remap at print start: %s; spool join: %s (runout sensors: %s)" % (
            "on" if self.remap_on else "off", "on" if self.join_on else "off",
            ", ".join("T%d %s" % (d, n) for d, n in enumerate(self.sensor_names) if n) or "none")]
        if self.active():
            lines.append("This print: %s" % (", ".join("slicer T%d on T%d" % kv for kv in sorted(self.map.items())) or "the tools as numbered"))
            if self.ran_out:
                lines.append("Ran out: %s" % ", ".join("T%d" % d for d in self.ran_out))
        elif self.pending:
            lines.append("A print waits for the tool mapping dialog")
        elif self.hold:
            lines.append("A print waits for the homing question")
        if self.start_failed:
            lines.append("This print's start stopped: RESUME is refused, CANCEL_PRINT ends it")
        gcmd.respond_info("\n".join(lines))

    def _log(self, kind, text, **extra):
        log = self.printer.lookup_object("indx_clog", None)
        if log is not None and hasattr(log, "log_event"):
            try:
                log.log_event(kind, text, force=True, **extra)
            except Exception:
                logging.exception("indx_remap: log")

    def _notify(self, level, title, msg):
        pre = self.printer.lookup_object("indx_preflight", None)
        if pre is not None and hasattr(pre, "_notify"):
            pre._notify(level, title, msg)
        else:
            self.gcode.respond_info("INDX: %s: %s" % (title, msg))

    def get_status(self, eventtime):
        act = self.state == "ok" and self._print_state() in ("printing", "paused")
        # a template's copy reads the keys it reads (indx_vars.Status) [EL-PY-032]
        return _Status({"enabled": self.remap_on, "spool_join": self.join_on, "state": self.state, "pending": self.pending,
                        "hold": self.hold, "start_failed": self.start_failed,
                        "map": dict(self.map) if act else {}, "plan": self.plan, "file": self.file,
                        "ran_out": list(self.ran_out), "joins": list(self.joins), "join": dict(self.join),
                        "sensors": {d: n for d, n in enumerate(self.sensor_names) if n}})


def load_config(config):
    return IndxRemap(config)
