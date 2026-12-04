# INDX retraction guard (full install): a retraction that does not come from
# INDX is held back while the latch of a tool just picked up is still in mesh
# with the extruder motor. Loaded by indx_clog; no section of its own needed.
# [indx_clog] retract_guard: False leaves it out. [EL-TC-105]
#
# Why: the extruder motor also drives the latch. Right after a lock the latch
# is in mesh until the filament has been pushed clear_e mm forward
# (_INDX_LOCK_MARK); a retraction in that window drives the latch open and the
# tool comes loose. INDX's own retractions check that (_INDX_RETRACT), but a
# client's CANCEL_PRINT (5 mm) or PAUSE (1 mm) and a slicer's own lines do not.
#
# Where: a G-code move transform (gcode_move.set_move_transform), installed at
# klippy:ready with force, chained to the transform it replaces as bed_mesh
# and firmware_retraction do. Every G1 passes through it. The fast path (no
# offset pending and E not moving backwards) is two comparisons and one call
# through; everything else is rare.
#
# When a backward E move is held (all must hold, else it runs as sent):
#   - the guard is on and INDX's macro names were read at the start
#   - a tool is recorded on the head (active_tool) and the latch is locked
#     (_TOOLCHANGE_VARS.toolhead_state 0)
#   - its lock is not cleared: lock_clear_e (saved) > 0, _INDX_LOCK_MARK
#     cleared 0, and the extruder has moved less than clear_e forward since
#     lock_e (the rule of _INDX_RETRACT, on the toolhead's E)
#   - no INDX routine runs: _TOOLCHANGE_VARS change_busy and homing_busy 0,
#     tc_busy (saved) 0, and the move does not come from INDX: the innermost
#     G-code macro (or delayed_gcode, or INDX Python module) on the call
#     stack is not one of INDX's. INDX's macro names are read from its macro
#     files at the start (the repository's macros/ and extensions/, and the
#     config's indx/ folder), so no INDX routine has to switch the guard off.
#     A client's _CLIENT_RETRACT inside CANCEL_PRINT or PAUSE, a slicer line
#     and a typed G1 are not INDX's; INDX's latch moves, unloads, tip shaping
#     and cold pulls are. SG_HOME_E, SG_LOG_MOVE and INDX_EXTRUDER_MOVE move
#     the extruder past gcode_move and never reach this transform.
# Any state that cannot be read: nothing is held (fail open).
# A Klipper whose macro classes are not the ones the call stack test knows:
# the guard does not install (_knows_klipper), so INDX's own moves are never
# taken for someone else's.
#
# Held: the E part of the move is not executed (X, Y and Z are). gcode_move
# goes on believing E moved, so the difference is kept here as an offset
# (self.d, mm, never positive): later forward E motion consumes it first, so
# the matching unretraction is skipped too and nothing extra is extruded.
# get_position adds the offset, so gcode_move's position stays consistent.
# The offset is settled (dropped, with gcode_move's E and E base shifted
# together so the G-code E coordinate does not jump) when:
#   - a move comes from INDX or while INDX is busy: INDX's latch moves are
#     computed from real E positions, so they run exactly as sent
#   - the print changed (print_stats.print_start_time: a cancel, a new print)
#   - the extruder was moved past this transform (SG_HOME_E sets gcode_move's
#     E itself; a manual move resets it through get_position): the offset is
#     then stale and only forgotten
# Nothing here waits, flushes or reads the config at run time.
#
# The console says it once per held retraction, and the support log
# (indx_clog log_event) gets an event with the tool, the mm and the print
# state.
#
# printer["indx_retract_guard"]: enabled, held_mm (pending offset).
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
import glob
import logging
import os
import re
import sys

THIS = os.path.basename(__file__).replace(".pyc", ".py")
# INDX's own Python modules (install.sh links the same set)
INDX_PY = ("tmc_sg_log.py", "xy_dual_stall.py", "scanner_z_seek.py")
# the tool macros (T0, T1 ...) are INDX's, also those a user adds in printer.cfg
TOOL_RX = re.compile(r"^T\d+$")
SECTION_RX = re.compile(r"^\[(?:gcode_macro|delayed_gcode)\s+([^\]\s]+)\s*\]", re.M)
# without these INDX's macro files were not found: the guard stays off
CORE = ("_TC_LATCH_MOVE", "_INDX_LOCK_MARK", "_TOOLCHANGE_VARS", "_INDX_RETRACT")
EPS = 1e-9
# less than this backwards is float rounding (a split bed mesh move), not a retraction
EPS_E = 1e-6
FRAMES_MAX = 400


def lock_open(active_tool, toolhead_state, lock_clear_e, cleared):
    """A lock's retraction window may be open: a tool recorded on the head,
    the latch locked (toolhead_state 0), an uncleared lock saved
    (lock_clear_e > 0, _INDX_LOCK_MARK cleared 0). The guard's rule, which
    printer.indx_api.latch_guard publishes too (indx_api.py) [EL-API-010]"""
    return active_tool >= 0 and toolhead_state == 0 and lock_clear_e > 0.0 and not cleared


def lock_left(lock_e, clear_e, e):
    """mm of forward extruder motion still needed before a retraction is
    allowed: clear_e less the forward motion since lock_e (toolhead E);
    0 or less: clear"""
    return clear_e - (e - lock_e)


def indx_macro_names(dirs):
    """The gcode_macro and delayed_gcode names in every .cfg under dirs, upper case."""
    names = set()
    for d in dirs:
        if not d or not os.path.isdir(d):
            continue
        for path in glob.glob(os.path.join(d, "**", "*.cfg"), recursive=True):
            try:
                with open(path, encoding="utf-8", errors="replace") as f:
                    text = f.read()
            except OSError:
                continue
            names.update(m.group(1).upper() for m in SECTION_RX.finditer(text))
    return names


def macro_dirs(module_file, config_file):
    """Where INDX's macros are: the repository this module is linked from
    (macros/, extensions/) and the config's indx/ folder (indx.cfg, ext/)."""
    out = []
    root = os.path.dirname(os.path.dirname(os.path.realpath(module_file)))
    out += [os.path.join(root, "macros"), os.path.join(root, "extensions")]
    if config_file:
        out.append(os.path.join(os.path.dirname(os.path.abspath(config_file)), "indx"))
    return out


def is_indx_py(filename):
    b = os.path.basename(filename or "")
    if b.endswith(".pyc"):
        b = b[:-1]
    return b != THIS and (b.startswith("indx_") or b in INDX_PY)


class IndxRetractGuard:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode_move = self.printer.load_object(config, "gcode_move")
        self.toolhead = None
        self.next_transform = None
        self.next_move = None
        self.next_get_position = None
        self.enabled = False
        self.names = set()
        # the offset (mm, <= 0): G-code E minus toolhead E
        self.d = 0.0
        self._real = 0.0       # toolhead E when the offset was last set
        self._g = 0.0          # G-code E (gcode_move) when the offset was last set
        self._token = None     # the print the offset belongs to
        self._ep = None        # the held retraction being reported
        self._said_error = False
        self.printer.register_event_handler("klippy:connect", self._connect)
        self.printer.register_event_handler("klippy:ready", self._ready)

    # ---- start -------------------------------------------------------------
    def _connect(self):
        try:
            cfg = (self.printer.get_start_args() or {}).get("config_file")
            self.names = indx_macro_names(macro_dirs(__file__, cfg))
        except Exception:
            logging.exception("indx_retract_guard: reading INDX's macro names")
            self.names = set()
        missing = [n for n in CORE if n not in self.names]
        if missing:
            logging.info("indx_retract_guard: off, INDX's macro files were not found (%s)", ", ".join(missing))
        else:
            self.enabled = True
            logging.info("indx_retract_guard: %d INDX macro names", len(self.names))

    def _knows_klipper(self):
        """The call stack test (_from_indx) tells INDX's moves from others by
        Klipper's own classes: a macro runs in a method named cmd of an
        object with alias and template, a delayed_gcode in
        _gcode_timer_event of an object with name and timer_gcode. On a
        Klipper where that is not so, INDX's own latch moves outside a tool
        change (a release by hand, a calibration) would look like someone
        else's and be held back. Then the guard stays off. None, or why not."""
        mo = self.printer.lookup_object("gcode_macro _TC_LATCH_MOVE", None)
        if mo is None:
            return "no gcode_macro _TC_LATCH_MOVE object"
        fn = getattr(type(mo), "cmd", None)
        if getattr(getattr(fn, "__code__", None), "co_name", None) != "cmd" or not hasattr(mo, "alias") or not hasattr(mo, "template"):
            return "gcode_macro objects have no cmd method with alias and template"
        if str(mo.alias).upper() != "_TC_LATCH_MOVE":
            return "a gcode_macro's alias is not its name"
        for name, dg in self.printer.lookup_objects("delayed_gcode"):
            fn = getattr(type(dg), "_gcode_timer_event", None)
            if (getattr(getattr(fn, "__code__", None), "co_name", None) != "_gcode_timer_event"
                    or not hasattr(dg, "timer_gcode") or not hasattr(dg, "name")):
                return "delayed_gcode objects have no _gcode_timer_event with name and timer_gcode"
            break
        return None

    def _ready(self):
        if not self.enabled:
            return
        try:
            why = self._knows_klipper()
        except Exception as e:
            why = "the check failed (%s)" % (e,)
        if why:
            self.enabled = False
            logging.info("indx_retract_guard: off, this Klipper is not as the guard knows it: %s", why)
            return
        try:
            self.toolhead = self.printer.lookup_object("toolhead")
            self.toolhead.commanded_pos[3]
            nxt = self.gcode_move.set_move_transform(self, force=True)
            self.next_transform = nxt
            self.next_move = nxt.move
            self.next_get_position = nxt.get_position
        except Exception:
            self.enabled = False
            logging.exception("indx_retract_guard: not installed")

    def get_status(self, eventtime=None):
        return {"enabled": self.enabled, "held_mm": round(-self.d, 3) or 0.0}

    # ---- the transform -----------------------------------------------------
    def get_position(self):
        pos = self.next_get_position()
        if self.d:
            try:
                if self.toolhead.commanded_pos[3] != self._real:
                    # the extruder was moved past this transform: stale
                    self._end()
                else:
                    pos[3] += self.d
                    self._g = pos[3]
            except Exception:
                self._end()
        return pos

    def move(self, newpos, speed):
        if not self.d and newpos[3] >= self.toolhead.commanded_pos[3]:
            return self.next_move(newpos, speed)
        try:
            pos, commit = self._plan(newpos)
        except Exception:
            # as gcode_move sent it, the offset settled (no E jump)
            self._oops("plan")
            commit = None
            target = newpos[3] - self.d
            try:
                if self.d:
                    self._settle()
            except Exception:
                self._end()
            pos = self._with_e(newpos, target)
        self.next_move(pos, speed)
        if commit is not None:
            try:
                commit()
            except Exception:
                self._oops("commit")
                self._end()

    # ---- the slow path -----------------------------------------------------
    def _plan(self, newpos):
        """(position to send on, what to record after it ran or None)."""
        c = self.toolhead.commanded_pos[3]
        g = newpos[3]
        if self.d and c != self._real:
            # moved past this transform (gcode_move's E reset by whoever did
            # it): the offset no longer applies
            self._end()
        if self.d:
            delta = g - self._g
            if abs(delta) <= EPS:
                # no E in this move: E stays where it is
                return self._with_e(newpos, c), self._keep(g)
            if self._token_now() != self._token or self._busy():
                # INDX's own move, or another print: settle, then the move
                # as sent (its E delta in full)
                g = c + delta
                self._settle()
            elif delta > 0:
                # forward: the held retraction is consumed first
                return self._with_e(newpos, max(c, g)), self._keep(g)
            else:
                # backward again
                tool = self._guard_reason()
                if tool is not None:
                    return self._hold(newpos, c, c + delta, g, tool)
                return self._with_e(newpos, c + delta), self._keep(g)
        # no offset (any more)
        if g > c - EPS_E:
            return self._with_e(newpos, g), None
        tool = self._guard_reason()
        if tool is not None:
            return self._hold(newpos, c, g, g, tool)
        return self._with_e(newpos, g), None

    def _with_e(self, newpos, e):
        if newpos[3] == e:
            return newpos
        p = list(newpos)
        p[3] = e
        return p

    def _keep(self, g):
        def commit():
            self._real = self.toolhead.commanded_pos[3]
            self._g = g
            self.d = g - self._real
            if self.d > -EPS:
                self._end()
        return commit

    def _hold(self, newpos, c, r, g, tool):
        """Hold back the move's E (from c to r): E stays at c."""
        held = c - r

        def commit():
            first = not self.d
            self._real = self.toolhead.commanded_pos[3]
            self._g = g
            self.d = g - self._real
            if first:
                self._token = self._token_now()
            self._note(held, tool)
        return self._with_e(newpos, c), commit

    def _settle(self):
        """Drop the offset without a jump of the G-code E coordinate:
        gcode_move's E and its E base shift together."""
        d = self.d
        gm = self.gcode_move
        gm.last_position[3] -= d
        gm.base_position[3] -= d
        self._end()

    def _end(self):
        self.d = 0.0
        self._ep = None

    # ---- the conditions (rare path, never raise) -----------------------------
    def _token_now(self):
        ps = self.printer.lookup_object("print_stats", None)
        return getattr(ps, "print_start_time", None) if ps is not None else None

    def _vars(self, name):
        obj = self.printer.lookup_object("gcode_macro " + name, None)
        return getattr(obj, "variables", None) if obj is not None else None

    def _svv(self):
        sv = self.printer.lookup_object("save_variables", None)
        return getattr(sv, "allVariables", None) if sv is not None else None

    def _busy(self):
        """INDX runs a routine, or this move comes from INDX. Unknown: busy."""
        try:
            tv = self._vars("_TOOLCHANGE_VARS")
            if tv is None or int(tv.get("change_busy", 0) or 0) or int(tv.get("homing_busy", 0) or 0):
                return True
            svv = self._svv()
            if svv is None or int(svv.get("tc_busy", 0) or 0):
                return True
            return self._from_indx()
        except Exception:
            self._oops("busy")
            return True

    def _from_indx(self):
        """The innermost G-code macro, delayed_gcode or INDX Python module on
        the call stack is INDX's. Nothing found: a top level line (a slicer
        line, a typed command), not INDX's."""
        f = sys._getframe(1)
        n = 0
        names = self.names
        while f is not None and n < FRAMES_MAX:
            code = f.f_code
            name = code.co_name
            if name == "cmd" or name == "_gcode_timer_event":
                obj = f.f_locals.get("self")
                if name == "cmd" and hasattr(obj, "alias") and hasattr(obj, "template"):
                    alias = str(obj.alias).upper()
                    return alias in names or bool(TOOL_RX.match(alias))
                if name == "_gcode_timer_event" and hasattr(obj, "timer_gcode"):
                    return str(getattr(obj, "name", "")).upper() in names
            if is_indx_py(code.co_filename):
                return True
            f = f.f_back
            n += 1
        return False

    def _guard_reason(self):
        """The tool whose latch is still in mesh, or None (hold nothing).
        indx_api.py _latch_guard publishes the same rule as
        printer.indx_api.latch_guard: a change here goes there too
        [EL-API-010]"""
        if not self.enabled:
            return None
        try:
            svv = self._svv()
            m = self._vars("_INDX_LOCK_MARK")
            tv = self._vars("_TOOLCHANGE_VARS")
            if svv is None or m is None or tv is None:
                return None
            act = int(svv.get("active_tool", -1))
            ths = int(tv.get("toolhead_state", 2))
            saved = float(svv.get("lock_clear_e", 0.0) or 0.0)
            cleared = int(m.get("cleared", 1))
            if not lock_open(act, ths, saved, cleared):
                return None
            if lock_left(float(m["lock_e"]), float(m["clear_e"]), self.toolhead.commanded_pos[3]) <= 0.0:
                return None
            if self._busy():
                return None
            return act
        except Exception:
            self._oops("state")
            return None

    # ---- telling ------------------------------------------------------------
    def _note(self, held, tool):
        ep = self._ep
        if ep is None:
            ps = self.printer.lookup_object("print_stats", None)
            ep = self._ep = {"tool": tool, "mm": 0.0,
                             "state": getattr(ps, "state", None) if ps is not None else None}
            logging.info("indx_retract_guard: holding back a retraction of T%d", tool)
            self.reactor.register_callback(lambda e, ep=ep: self._report(ep))
        ep["mm"] += held

    def _report(self, ep):
        try:
            text = ("A retraction of %.1f mm was held back. T%d's latch is still in mesh after the pickup. "
                    "The tool stays clamped." % (ep["mm"], ep["tool"]))
            self.printer.lookup_object("gcode").respond_info("INDX > " + text)
            clog = self.printer.lookup_object("indx_clog", None)
            if clog is not None and hasattr(clog, "log_event"):
                clog.log_event("retract_held", text, level="warning", force=True, tool=ep["tool"],
                               held_mm=round(ep["mm"], 3), print_state=ep["state"])
        except Exception:
            logging.exception("indx_retract_guard: report")

    def _oops(self, where):
        if not self._said_error:
            self._said_error = True
            logging.exception("indx_retract_guard: %s (the guard holds nothing back on an error)", where)


def load_config(config):
    return IndxRetractGuard(config)
