# Faster INDX tool changes, every check kept (full install).
#
# SET_TMC_CURRENT / SET_TMC_FIELD and a load cell reading after M400 drain
# the move queue, and each restart of an empty queue waits 0.25 s. This
# module lets the tool change macros do the same things without draining the
# queue. The macros use it only when it is loaded. [EL-PY-014]
#
#   [indx_tc_fast]
#   #stepper: extruder         # the latch motor (a [tmcXXXX <stepper>] section)
#
#   INDX_TMC_AT [CURRENT=<A>] [STEALTH=0|1] [RESTORE=1]
#     Run current and/or stealthChop of the latch driver, applied at the print
#     time the queued moves end. The write is the same verified SPI write as
#     SET_TMC_CURRENT, done from a reactor callback so the gcode does not wait
#     for it. A failed write shuts Klipper down at once (the latch must not
#     move at a current nobody set); INDX_TMC_CHECK and SG_HOME_E also raise
#     on a recorded error. STEALTH=1 remembers the driver's mode,
#     STEALTH=0 puts it back. RESTORE=1 (stops): run current and the
#     driver's own mode back at once.
#   INDX_TMC_CHECK [WAIT=0|1]
#     Raise if a scheduled write failed. WAIT=1 first waits for the queue and
#     the pending writes.
#   INDX_LC_WINDOW NAME=<n> [DURATION=0.25] [SETTLE=0.15]
#     The load cell over a window that starts where the queued moves end:
#     follow it with G4 P<DURATION in ms> so the head stands still in it. The
#     timestamped samples from start + SETTLE to start + DURATION are averaged.
#   INDX_LC_WINDOW NAME=<n> OPEN=1 [STAT=mean|max|p<1..99>]
#     A window over moves: it starts where the queued moves end (queue the
#     moves to measure right after it) and ends at INDX_LC_WINDOW_END NAME=<n>,
#     called after those moves are queued: their end is the window's end.
#     STAT= what GET publishes: the mean (default), the peak, or a
#     percentile (p95: a high reading that one spike cannot make).
#   INDX_LC_WINDOW_END NAME=<n>
#     Close an OPEN window at the print time the queued moves end.
#   INDX_LC_WINDOW_GET NAME=<n> [TIMEOUT=1.0] [SOFT=0]
#     Wait for that window's samples and publish the mean (or STAT=; grams,
#     same zero as load_cell_probe force_g) as
#     printer.indx_tc_fast.windows[n]. SOFT=1: no samples publishes None
#     instead of stopping (the caller decides). The window keeps collecting
#     after GET took it until a sample past its end has come in.
#   INDX_HEATER_OFF_AT_END
#     Heater target 0 at the print time the queued moves end (instead of
#     M400 + M104 S0: the same moment, without draining the queue).
#   INDX_MOVES_MARK NAME=<n> / INDX_MOVES_MARK_WAIT NAME=<n>
#     MARK notes the print time the moves queued so far end; WAIT holds the
#     G-code until the motion has reached it (the moves queued after the
#     mark keep running, nothing is drained). No mark: WAIT does nothing.
#     A race mode pickup records its tool and heats only once its lock has
#     run. [EL-TC-157]
#   SAVE_VARIABLE (wrapped)
#     Kalico writes the whole variables file in Klipper's main loop, and a
#     slow SD card can stall motion past the queued moves. [EL-PY-003]
#     Every save updates the value at once (macros read it) and a background
#     thread writes the file (the newest values, atomically through a
#     temporary file). A shutdown can drop the last unwritten save;
#     the tool change marker (tc_busy) makes INDX ask before moving after a
#     cut-off change. A restart (RESTART, FIRMWARE_RESTART, SAVE_CONFIG)
#     writes what is queued and held, then the thread ends with its
#     printer. [EL-PY-037]
#   SAVE_CONFIG (wrapped)
#     One at a time: once a SAVE_CONFIG has written printer.cfg and asked
#     for its restart, another is skipped with one line. [EL-PY-038]
#   INDX_SAVE_NOW VARIABLE= VALUE=
#     A save that is on the card before the command returns (the tool change
#     marker); it waits for the thread without blocking the main loop.
#   INDX_SAVE_LATER VARIABLE= VALUE=   (and save_later() for INDX's modules)
#     A learned record or a counter (a park record, a pickup position
#     history, the tool change counter): in memory at once, written with the
#     next save that writes the file anyway or once the printer stands
#     still (printer.idle_timeout not "Printing"), never on its own while
#     the printer moves. [EL-PY-032]
#   INDX_PA_SET ADVANCE=<value>
#     Pressure advance of the active extruder, as SET_PRESSURE_ADVANCE
#     ADVANCE= (the smooth time kept), without its console lines: INDX sets
#     it around every park, pickup and bucket flush. [EL-UI-014]
#   SET_PRESSURE_ADVANCE (wrapped)
#     The slicer sets the filament's pressure advance after every tool
#     change: two console lines per change, thousands in a print. Without
#     EXTRUDER=, a set to the values the active extruder already has does
#     nothing, and during a file print any other set is applied without
#     console lines (klippy.log keeps them). With EXTRUDER= it runs as
#     before. [EL-UI-014]
#   The pressure advance gate (INDX_PA_GATE) [EL-TC-079]
#     Pressure advance and its smoothing on moves that are not printing made
#     the extruder step back and forth a few clock ticks apart: the INDX MCU
#     shut down with "Timer too close" (a park, EL-TC-076; PRIME_CLEAN's
#     retraction at the bed contact). So pressure advance
#     applies only while the print file prints: the print is printing (not
#     paused), its print start has finished (START=1 to START=0), its end has
#     not begun (END=1), and no INDX routine holds it (_INDX_PA_HOLD's owner:
#     a tool change, park, pickup, a station). Everything else runs at 0:
#     loads, unloads, primes, PRIME_CLEAN, Z checks, hot cleaning, tip
#     shaping, whatever is typed. SET_PRESSURE_ADVANCE (no EXTRUDER=) sets
#     the wanted value, applied when the gate is open; INDX_PA_SET ADVANCE=0
#     closes it for a moment, any other value opens it as far as the gate
#     allows. PAUSE closes it before the printer's PAUSE macro moves
#     (indx_api.py); a 0.25 s watch follows the print's state. A change
#     that raises the smooth time (0 to on) first takes the step generation
#     past the extruder's last motion by half the smooth time: right after
#     extruder motion, Kalico's change could compute the next steps past the
#     start of the extruder's move queue ("Internal error in stepcompress").
#     [EL-TC-130]
#   INDX_LATCH_E E=<mm> F=<mm/min>
#     A latch move queued as a plain G1 E with the cold extrusion check let
#     past for that one move: a latch move is not extrusion. Kalico's
#     INDX_EXTRUDER_MOVE (the cold fallback) waits for the queue before and
#     after every move; with min_extrude_temp 170 every cold park and pickup
#     stood still 0.3 to 1.3 s between its steps. The
#     heater's min_extrude_temp is lowered only while the G1 is checked and
#     queued, then put back and can_extrude set from the temperature again.
#     [EL-TC-080]
#   INDX_PA_GATE [START=0|1] [END=0|1]
#     Apply the gate now (the print start and the print end mark themselves).
#   SET_TMC_CURRENT (wrapped)
#     A call that sets a current (CURRENT=, HOLDCURRENT=, HOMECURRENT=)
#     applies it as before without its console line (klippy.log keeps it):
#     homing, the reference touch and every latch move set currents, a few
#     lines each. Without those parameters (the values asked for) it answers
#     as before. [EL-UI-014]
#   INDX_TC_FAST [ENABLE=0|1]
#     On or off until a restart, between tool changes.
#   INDX_SETUP_FRESH_WRITE REV=<n> | RESTORE=<file name> [CHECK=1] | LIST=1
#     What INDX_SETUP_FRESH runs after its question: start the setup over.
#     This module owns the variables file writing, so the reset goes through
#     it: a write of its own beside the writer thread could be overwritten by
#     a snapshot the thread still holds. SAVE_VARIABLE cannot remove a key,
#     and a setup value set to None counts as measured in several checks (a
#     trigger offset or a Z offset of 0), so the setup's keys are removed
#     here. In order, and nothing changes until the copy is good:
#       refused while a print runs or is paused, before INIT_STATE, while a
#       tool change or G28 runs or one was cut off, while a heater has a
#       target, with a tool (or a tool not certain) on the head (the setup
#       starts with every tool in its dock), and with docks_calibrated True
#       (the indx.cfg docks would count as measured once the saved ones are
#       gone);
#       the pending writes finish, the file on the card must hold what is
#       in memory, and a copy of the whole file is written next to it
#       (<file>.<YYYYMMDD-HHMMSS>.before-fresh.txt: sorts by date, never a
#       .cfg name an [include *.cfg] could load, never overwrites: a second
#       one in the same second gets _01, _02), read back and compared;
#       the setup's keys (SETUP_KEYS, SETUP_TOOL_KEYS) are left out of the
#       file and of memory, the rest is kept as it is, the setup revision
#       is stamped REV= (a fresh setup is made with this release) and
#       indx_cal holds only the marker that opens the setup after the
#       restart and the part cooling the heater model in printer.cfg was
#       measured with;
#       Klipper restarts at once: every macro variable and module that
#       copied a cleared value starts over from the file, and the printer
#       is no longer homed, so nothing can drive to a cleared dock.
#     RESTORE= a copy of the folder: the setup's keys of that copy replace
#     the ones saved now (the head, the filament and the rest stay as they
#     are now), after a copy of the file as it is now (.before-restore.txt),
#     then the restart. CHECK=1: the refusals and the name only, nothing
#     written. LIST=1: the copies in the folder. [EL-SET-053]
#   Stops raised by INDX's macros
#     action_raise_error in a macro reaches the console as "Error evaluating
#     'gcode_macro <name>:gcode': klippy.gcode.CommandError: <message>"
#     (Kalico's macro template wrapper). For the macros in INDX's own files
#     (macros/, extensions/) only the message is shown; klippy.log keeps the
#     full line. Other macros are left as they are. [EL-UI-015]
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
import ast
import glob
import logging
import math
import os
import re
import sys
import threading
import time

# the old pickup position histories, gone with that check [EL-TC-167]
POS_HIST_RE = re.compile(r"^t\d+_pos_hist$")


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


STEALTH_FIELDS = ("en_pwm_mode", "tpwmthrs")
# an OPEN window that is never closed stops collecting after this long (s)
OPEN_MAX_S = 30.0
# a restart waits at most this long (s) for the variables file writer to end:
# a write is a few kB, milliseconds on a good card; a slow card's write goes
# on in the background and the next printer's writer waits for it first
CLOSE_JOIN_S = 2.0
# that late writer, handed to the next printer's (the thread only, one at most:
# a thread lets its target go when it ends)
_LATE = {}
# a macro's action_raise_error as Kalico's template wrapper words it
RAISE_RE = re.compile(r"^Error evaluating '([^']*)': (?:klippy\.)?gcode\.CommandError: (.*)$", re.S)


def indx_macro_names(root=None):
    """The template names ("gcode_macro <name>:gcode", lower case) of the
    macros in INDX's own files, found from this module's real path."""
    if root is None:
        root = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    names = set()
    for pat in ("macros/*.cfg", "extensions/*/*.cfg"):
        for path in glob.glob(os.path.join(root, pat)):
            try:
                src = open(path, encoding="utf-8").read()
            except OSError:
                continue
            for m in re.finditer(r"^\[gcode_macro\s+(\S+)\s*\]", src, re.M):
                names.add("gcode_macro %s:gcode" % m.group(1).lower())
    return names


def clean_macro_error(msg, names):
    """The message alone for a stop raised by one of INDX's macros, else None."""
    m = RAISE_RE.match(msg)
    if m is None or m.group(1).lower() not in names:
        return None
    return m.group(2).rstrip("\n")


def patch_macro_errors(printer):
    """Kalico's Jinja template wrapper (TemplateWrapper in mainline) raises
    INDX's stops without its prefix (see the header). The names are renewed
    at every connect; the wrap is put on once per process."""
    gm = printer.lookup_object("gcode_macro", None)
    mod = sys.modules.get(type(gm).__module__) if gm is not None else None
    names = indx_macro_names()
    for cname in ("TemplateWrapperJinja", "TemplateWrapper"):
        cls = getattr(mod, cname, None)
        if cls is None or not hasattr(cls, "render"):
            continue
        cls._indx_names = names
        if getattr(cls, "_indx_clean_raise", False):
            continue

        def render(self, context=None, _orig=cls.render):
            try:
                return _orig(self, context)
            except self.gcode.error as e:
                clean = clean_macro_error(str(e), getattr(type(self), "_indx_names", ()))
                if clean is None:
                    raise
                raise self.gcode.error(clean)
        cls.render = render
        cls._indx_clean_raise = True


# ---- the variables file, and starting the setup over [EL-SET-053] ----
# Every saved key in one of three groups (SHOW_VARIABLES lists them; the
# tools/test_setup_fresh.py check fails on a key it lists that is in none).
# a: what a setup step measured or decided: set aside by INDX_SETUP_FRESH.
SETUP_KEYS = frozenset((
    "indx_cal",            # step marks, soak times, redo marks (indx_cal is written new)
    "indx_setup_rev",      # the setup revision (stamped new)
    "indx_src",            # which values were measured or typed in
    "indx_pending",        # a measured result waiting for Save
    "indx_homing_check",   # the machine checks (endstops)
    "indx_probe_check",    # the machine checks (probe accuracy)
    "tool_count",          # the dock count the setup counted
    "indx_clearance",      # the clearance line the setup set
    "lc_trigger_offset",   # the load cell trigger offset
    "latch_sg_stop", "latch_sg_band",      # latch homing
    "lock_motion_v", "lock_motion_a",      # the speed the lock force was measured at
    "sensor_ref_z",        # the XY sensor Z reference
    "xy_sensor_found",     # the XY sensor position the setup found, until SAVE_CONFIG writes it
    "cam_pos_x", "cam_pos_y", "cam_pos_z", "cam_clear_z",  # the camera reference
    # the prime bucket's position (its optional setup step)
    "bucket_x", "bucket_y", "bucket_layout", "bucket_orient", "bucket_line_dy", "bucket_wall_dy",
    "bucket_purge_dx", "bucket_purge_dy",
    "indx_dock_test",      # the dock sensors' setup step
    "pause_park_ok",       # INDX Macros: the setup's PAUSE park step
))
# a, per tool or dock: t<n>_<suffix>
SETUP_TOOL_KEYS = frozenset((
    "dock_x", "dock_y", "dock_y_meas", "dock_new",
    "offset_x", "offset_y", "offset_z", "sensor_dz",
    "lock_g", "pass_g", "lock_clamp_g", "seat_g", "confirm_g", "seat_weak", "close_peak_g", "cal_out",
    "park_g",              # what the park check learned at that dock
    "latch_late",          # its last parks' latch stops, late or not
    "latch_stop",          # an older version's record of them, read by nothing
    "expansion",           # the tool's measured expansion profile
))
# b: the machine as it is now, the user's choices and history: kept.
KEEP_KEYS = frozenset((
    "active_tool", "seat_suspect", "tool_unverified", "toolhead_state", "tc_busy",
    "lock_clear_e", "lock_short", "lock_assumed", "z_home_tool", "latch_rest",
    "tc_mode", "race_history", "race_dropped", "toolchange_count", "global_z_offset", "zero_z_shift", "ref_tool",
    "indx_settings", "indx_tools_db", "indx_archive", "indx_print", "indx_print_s", "indx_health",
    "indx_telemetry_id", "indx_clog_mode", "indx_preflight_mode",
    "indx_remap", "indx_spool_join", "indx_suite_notice_off", "indx_park_station",
    "indx_dock_sensor_off",
    "cam_on_bed",          # the camera noted on the bed: where it is now, not a setup result [EL-CAL-023]
    "indx_clash_ok",       # macros of the printer's own that replace an INDX macro on purpose
    # the load cell calibration in printer.cfg is not touched: the counts
    # per gram the tool library's gram values belong to stay with it
    "lc_cpg", "lc_cpg_src",
    "lc_mcu_mode", "lc_mcu_live_loaded",
    # the heater model per nozzle kind: kept with the heater model in [indx],
    # which a fresh setup does not touch either [EL-SET-092]
    "heater_models", "heater_models_cfg",
    # the filament measurements per material, the provisional term of a
    # MEASURE=1 load [EL-HEAT-015]
    "fil_measured",
    "bucket_tap_force", "bucket_tap_speed", "bucket_pellets", "bucket_flow", "bucket_g",
))
KEEP_TOOL_KEYS = frozenset((
    "fil_density", "fil_hc", "fil_meas", "retracted", "material", "temp", "color", "load_tc",
    "last_material", "clean", "clean_note", "misload", "nozzle", "name", "abrasive",
    "cht", "spool", "tip_shaped", "ooze_stopper", "refill_adj_mm", "park_retract_mm",
    "purge_extra_mm",
    # the tool's own heater model, kept with the models per kind [EL-HEAT-011]
    "heater_model",
))
# c: not placed with confidence: kept as they are, listed for review.
UNSURE_KEYS = frozenset(("z_touch_hist", "z_scan_touch_clean", "scanner_scans", "scanner_twist",
                         "scanner_meshes"))
UNSURE_PREFIXES = ("xy_touch_phase_", "v2z_")
# indx_cal keys that describe printer.cfg (the heater model), carried over
CAL_KEEP = ("heater_pc", "fan_assumed")
TOOL_KEY_RE = re.compile(r"^t(\d+)_(.+)$")
COPY_RE = re.compile(r"^(\d{8}-\d{6})(_\d{2})?\.before-(fresh|restore)\.txt$")


def _get_ffi():
    """Klipper's C helper (ffi_main, ffi_lib): Kalico's package layout, then
    Klipper's; (None, None) when neither loads. [EL-TC-130]"""
    try:
        from klippy import chelper
    except Exception:
        try:
            import chelper
        except Exception:
            return None, None
    try:
        return chelper.get_ffi()
    except Exception:
        return None, None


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


def _int(v, default):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def key_group(key, strict=False):
    """a (setup, set aside), b (kept) or c (unsure, kept). strict: None for a
    key none of the lists names (else c)."""
    k = str(key).lower()
    m = TOOL_KEY_RE.match(k)
    if m:
        if m.group(2) in SETUP_TOOL_KEYS:
            return "a"
        if m.group(2) in KEEP_TOOL_KEYS:
            return "b"
    elif k in SETUP_KEYS:
        return "a"
    elif k in KEEP_KEYS:
        return "b"
    if k in UNSURE_KEYS or k.startswith(UNSURE_PREFIXES):
        return "c"
    return None if strict else "c"


def vars_text(data):
    """The variables file as Klipper's save_variables writes it."""
    import configparser
    import io
    varfile = configparser.ConfigParser()
    varfile.add_section("Variables")
    for name, val in sorted(data.items()):
        varfile.set("Variables", name, repr(val))
    buf = io.StringIO()
    varfile.write(buf)
    return buf.getvalue()


def parse_vars(text):
    """Read a variables file as Klipper's save_variables does (raises on a
    file it would refuse)."""
    import configparser
    varfile = configparser.ConfigParser()
    varfile.read_string(text)
    out = {}
    if varfile.has_section("Variables"):
        for name, val in varfile.items("Variables"):
            out[name] = ast.literal_eval(val)
    return out


def write_vars(fn, data):
    """Write the whole file atomically: a temporary file, synced, renamed."""
    tmp = fn + ".tmp"
    with open(tmp, "w") as f:
        f.write(vars_text(data))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, fn)


def fresh_plan(data, rev):
    """The variables after INDX_SETUP_FRESH: every key of group a left out,
    the rest as it is, indx_setup_rev = rev, and indx_cal with the marker
    that opens the setup after the restart and what describes the heater
    model in printer.cfg. Returns (new, removed keys)."""
    new = {k: v for k, v in data.items() if key_group(k) != "a"}
    removed = sorted(k for k in data if key_group(k) == "a")
    old_cal = data.get("indx_cal") if isinstance(data.get("indx_cal"), dict) else {}
    cal = {"after_restart": "setup"}
    for k in CAL_KEEP:
        if k in old_cal:
            cal[k] = old_cal[k]
    new["indx_cal"] = cal
    new["indx_setup_rev"] = int(rev)
    return new, removed


def restore_plan(data, old):
    """The variables after RESTORE=: the setup's keys of the copy (old)
    replace the setup's keys saved now; the rest stays as it is now."""
    new = {k: v for k, v in data.items() if key_group(k) != "a"}
    new.update({k: v for k, v in old.items() if key_group(k) == "a"})
    return new


def copy_names(fn):
    """The copies INDX_SETUP_FRESH made next to the variables file, oldest
    first."""
    d, base = os.path.split(fn)
    try:
        names = os.listdir(d or ".")
    except OSError:
        return []
    return sorted(n for n in names if n.startswith(base + ".") and COPY_RE.match(n[len(base) + 1:]))


class IndxTcFast:
    # the failed write came after the printer shut down (not a driver fault)
    error_down = False
    # the writer's stop and the SAVE_CONFIG guard (set in __init__ too)
    save_stop = cfg_saving = cfg_saved = False

    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.stepper_name = config.get("stepper", "extruder")
        self.tmc = self.current_helper = self.lc_stream = self.toolhead = None
        self.pending = 0
        self.error = None
        # mode of the driver before STEALTH=1 (None: not switched by us)
        self.saved_mode = None
        self.stealth_pt = None
        self.windows = {}
        self.open = {}
        # INDX_MOVES_MARK: name -> the print time its queued moves end (None
        # until the lookahead has planned them) [EL-TC-157]
        self.marks = {}
        # INDX_TC_FAST ENABLE=0 makes the macros run the normal way until
        # ENABLE=1 or a restart (comparisons, or a fallback without editing
        # the config); enabled: False in the config starts it off
        self.enabled = config.getboolean("enabled", True)
        # the pressure advance gate (see the header)
        self.pa_want = None            # (advance, smooth_time) wanted for printing
        self.pa_start = False          # INDX_PRINT_START running
        self.pa_end = False            # INDX_PRINT_END running
        self.pa_paused = False         # PAUSE came: closed until the print prints again
        self.pa_state = None           # print_stats state at the last watch
        # variables file writer thread (see the header)
        self.save_orig = None
        self.save_cv = threading.Condition()
        self.save_snapshot = None      # (generation, dict) to write next
        self.save_gen = 0              # last generation handed to the thread
        self.save_done = 0             # last generation on the card
        self.save_error = None
        self.save_late = 0             # an INDX_SAVE_NOW generation that was not on the card in time
        self.save_thread = None
        # saves of learned records and counters held for a moment the
        # printer stands still (INDX_SAVE_LATER, save_later) [EL-PY-032]
        self.later = set()             # their names, values already in memory
        self.later_timer = None
        self.later_writes = 0          # how many times they went to the writer (tests)
        # the writer ends with this printer (see _save_close)
        self.save_stop = False
        # SAVE_CONFIG one at a time (see cmd_SAVE_CONFIG)
        self.cfg_orig = None
        self.cfg_saving = self.cfg_saved = False
        self.printer.register_event_handler("klippy:connect", self._connect)
        self.printer.register_event_handler("klippy:disconnect", self._save_close)
        self.printer.register_event_handler("gcode:request_restart", self._restart_requested)
        gcode = self.printer.lookup_object("gcode")
        for cmd, desc in (
                ("INDX_TMC_AT", "Latch driver current/stealthChop at the end of the queued moves, without waiting"),
                ("INDX_TMC_CHECK", "Raise if a scheduled latch driver write failed"),
                ("INDX_LC_WINDOW", "Average the load cell over a window starting at the end of the queued moves"),
                ("INDX_LC_WINDOW_END", "Close an OPEN load cell window where the queued moves end"),
                ("INDX_LC_WINDOW_GET", "Wait for a load cell window and publish its mean"),
                ("INDX_HEATER_OFF_AT_END", "Heater off when the queued moves end"),
                ("INDX_MOVES_MARK", "Mark where the queued moves end: NAME="),
                ("INDX_MOVES_MARK_WAIT", "Wait until the motion has reached an INDX_MOVES_MARK, without draining the moves queued after it: NAME="),
                ("INDX_PA_SET", "Pressure advance of the active extruder without console lines: ADVANCE="),
                ("INDX_LATCH_E", "A latch move queued as G1 E past the cold extrusion check (a latch move is not extrusion): E= F="),
                ("INDX_PA_GATE", "Pressure advance only while the print file prints: apply the gate now (START=, END= mark the print start and end)"),
                ("INDX_TC_FAST", "Fast tool changes on or off until a restart: ENABLE=0|1 (without: show)"),
                ("INDX_SAVE_NOW", "SAVE_VARIABLE written before returning, at a moment the motion queue can afford it"),
                ("INDX_SAVE_LATER", "A learned record or counter: in memory now, written to the variables file once the printer stands still (VARIABLE= VALUE= as SAVE_VARIABLE)"),
                ("INDX_SETUP_FRESH_WRITE", "Start the setup over (INDX_SETUP_FRESH runs it after its question): REV=, RESTORE=<copy>, CHECK=1, LIST=1")):
            gcode.register_command(cmd, getattr(self, "cmd_" + cmd), desc=desc)

    def _connect(self):
        self.toolhead = self.printer.lookup_object("toolhead")
        for drv in ("tmc2240", "tmc2209", "tmc5160", "tmc2130", "tmc2660"):
            self.tmc = self.printer.lookup_object("%s %s" % (drv, self.stepper_name), None)
            if self.tmc is not None:
                break
        if self.tmc is None:
            raise self.printer.config_error("indx_tc_fast: no TMC driver for %s" % self.stepper_name)
        cfg = self.printer.lookup_object("configfile").get_status(self.reactor.monotonic())["settings"]
        self.run_current = float(cfg["%s %s" % (drv, self.stepper_name)]["run_current"])
        # The current helper is only reachable through its SET_TMC_CURRENT
        # handler. Not found: currents fall back to plain SET_TMC_CURRENT.
        gcode = self.printer.lookup_object("gcode")
        mux = getattr(gcode, "mux_commands", {}).get("SET_TMC_CURRENT")
        func = mux[1].get(self.stepper_name) if mux else None
        self.current_helper = getattr(getattr(func, "__self__", None), "current_helper", None)
        if self.current_helper is None:
            logging.warning("indx_tc_fast: no current helper for %s;"
                            " current changes fall back to SET_TMC_CURRENT",
                            self.stepper_name)
        # INDX's stops without Kalico's prefix (see the header)
        patch_macro_errors(self.printer)
        # SET_TMC_CURRENT: a set is silent (see the header)
        if getattr(self, "tmc_cur_orig", None) is None:
            self.tmc_cur_orig = gcode.register_command("SET_TMC_CURRENT", None)
            if self.tmc_cur_orig is not None:
                gcode.register_command("SET_TMC_CURRENT", self.cmd_SET_TMC_CURRENT,
                                       desc="Set the current of a TMC driver")
        # the pressure advance gate: closed until a print prints (see the header)
        self.printer.register_event_handler("klippy:ready", self._pa_ready)
        # SET_PRESSURE_ADVANCE: an unchanged value is silent (see the header)
        if getattr(self, "pa_orig", None) is None:
            self.pa_orig = gcode.register_command("SET_PRESSURE_ADVANCE", None)
            if self.pa_orig is not None:
                gcode.register_command("SET_PRESSURE_ADVANCE", self.cmd_SET_PRESSURE_ADVANCE,
                                       desc="Set pressure advance parameters")
        # SAVE_VARIABLE through the deferral (see the header)
        self.save_vars = self.printer.lookup_object("save_variables", None)
        if self.save_vars is not None and self.save_orig is None:
            self.save_orig = gcode.register_command("SAVE_VARIABLE", None)
            gcode.register_command("SAVE_VARIABLE", self.cmd_SAVE_VARIABLE,
                                   desc="Save arbitrary variables to disk")
            self.save_thread = threading.Thread(target=self._save_worker, args=(_LATE.pop("indx-save", None),),
                                                name="indx-save", daemon=True)
            self.save_thread.start()
        # SAVE_CONFIG: a second one while the first restarts is skipped (see cmd_SAVE_CONFIG)
        if self.cfg_orig is None:
            self.cfg_orig = gcode.register_command("SAVE_CONFIG", None)
            if self.cfg_orig is not None:
                gcode.register_command("SAVE_CONFIG", self.cmd_SAVE_CONFIG,
                                       desc="Overwrite config file and restart")
        lc = self.printer.lookup_object("load_cell_probe", None)
        if lc is not None:
            self.lc_stream = getattr(lc, "_load_cell", None) or getattr(lc, "load_cell", None)
            if self.lc_stream is None and hasattr(lc, "get_load_cell"):
                self.lc_stream = lc.get_load_cell()

    # ---- saves in a writer thread (never in the main loop) ----
    def _save_worker(self, prev=None):
        if prev is not None:
            # the writer of the printer before a restart had not finished in
            # time: its write first, never two at once on one file
            prev.join()
        while True:
            with self.save_cv:
                while self.save_snapshot is None and not self.save_stop:
                    self.save_cv.wait()
                if self.save_snapshot is None:
                    return                 # stopped, and nothing left to write
                gen, data = self.save_snapshot
                self.save_snapshot = None
            try:
                write_vars(self.save_vars.filename, data)
                err = None
            except Exception as e:
                logging.exception("indx_tc_fast: saving variables")
                err = str(e)
            with self.save_cv:
                self.save_done = gen
                self.save_error = err

    def _save_close(self):
        """klippy:disconnect (RESTART, FIRMWARE_RESTART, SAVE_CONFIG, an
        exit): Klipper builds a new printer in the same process, and a thread
        that never ends keeps this whole printer in memory, one more at every
        restart. The held saves go to the writer with the last queued one,
        the writer writes it and ends, and is joined for at most CLOSE_JOIN_S
        (the loop has already ended: nothing waits on it but the restart).
        Not at a shutdown: the printer lives on until a restart. [EL-PY-037]"""
        th = self.save_thread
        if th is None:
            return
        self.save_thread = None
        if self.later:
            # held saves were lost at a restart before: written now, while
            # nothing moves, so the new printer reads them
            self._queue_save()
        with self.save_cv:
            self.save_stop = True
            self.save_cv.notify()
        th.join(CLOSE_JOIN_S)
        if th.is_alive():
            # a slow card: the write goes on, the next printer's writer waits for it
            _LATE["indx-save"] = th
            logging.warning("indx_tc_fast: the variables file writer did not end within %.0f s of the restart;"
                            " it finishes in the background", CLOSE_JOIN_S)

    def _queue_save(self):
        with self.save_cv:
            self.save_gen += 1
            # the dictionary itself, not a copy of it: every save hands
            # Klipper's [save_variables] a new one (_set_var, as Klipper's
            # own SAVE_VARIABLE does) and nothing changes one in place, so
            # the thread writes exactly what was saved, and a save's main
            # loop cost does not grow with the number of saved variables
            # twice over [EL-PY-032]
            self.save_snapshot = (self.save_gen, self.save_vars.allVariables)
            self.save_cv.notify()
            # the snapshot holds every value in memory, the held ones too
            if getattr(self, "later", None):
                self.later.clear()
            return self.save_gen

    # ---- learned records and counters: saved once the printer stands still ----
    # [EL-PY-032] A park record, a pickup position history, the tool change
    # counter, the scanner's touch history: each only refines a later
    # judgement, so it is not written while the printer moves. Its value is
    # in memory at once (every macro, module and the interface read it there),
    # and the file gets it with the next save that writes the file anyway
    # (a tool change's own saves) or, at the latest, once
    # printer.idle_timeout is not "Printing" (the print's end, a cancel, a
    # pause, INDX_STOP: the printer stands still): a reactor timer looks
    # every LATER_S seconds while anything is held and hands the file to the
    # writer thread. A restart writes them as the printer goes
    # (_save_close); a service stop, a crash or a power cut before that loses those
    # records of the print, never the state that keeps the printer safe
    # (tc_busy, active_tool, toolhead_state, seat_suspect: SAVE_VARIABLE and
    # INDX_SAVE_NOW as before).
    LATER_S = 2.0

    def _idle_state(self, eventtime):
        it = self.printer.lookup_object("idle_timeout", None)
        try:
            return it.get_status(eventtime).get("state") if it is not None else None
        except Exception:
            return None

    def _later_tick(self, eventtime):
        if not self.later:
            return self.reactor.NEVER
        if self._idle_state(eventtime) == "Printing":
            return eventtime + self.LATER_S
        self.later_writes += 1
        self._queue_save()
        return self.reactor.NEVER

    def _later_arm(self):
        if self.later_timer is None:
            self.later_timer = self.reactor.register_timer(
                reactor_safe(self.printer, "INDX: held saves", self._later_tick, self.LATER_S),
                self.reactor.monotonic() + self.LATER_S)
        else:
            self.reactor.update_timer(self.later_timer, self.reactor.monotonic() + self.LATER_S)

    def save_later(self, varname, value):
        """A SAVE_VARIABLE of a learned record or counter held for a moment
        the printer stands still: VALUE as SAVE_VARIABLE takes it (a literal
        in text), or for INDX's modules the value itself (plain dicts,
        lists, numbers and strings, as literal_eval would give: no parse in
        a pickup [EL-TC-128]). False without [save_variables] (the caller
        saves as before)."""
        if self.save_vars is None or self.save_orig is None:
            return False
        if not isinstance(value, str):
            v = value
        else:
            try:
                v = ast.literal_eval(value)
            except (ValueError, SyntaxError):
                raise self.printer.command_error("Unable to parse '%s' as a literal" % (value,))
        self.save_vars.allVariables = dict(self.save_vars.allVariables, **{varname: v})
        self.later.add(varname)
        self._later_arm()
        return True

    def cmd_INDX_SAVE_LATER(self, gcmd):
        if self.save_vars is None or self.save_orig is None:
            raise gcmd.error("INDX_SAVE_LATER: no [save_variables] section")
        self.save_later(gcmd.get("VARIABLE"), gcmd.get("VALUE"))

    def _set_var(self, gcmd):
        varname = gcmd.get("VARIABLE")
        value = gcmd.get("VALUE")
        try:
            value = ast.literal_eval(value)
        except ValueError:
            raise gcmd.error("Unable to parse '%s' as a literal" % (value,))
        # visible at once to every macro and the interface
        self.save_vars.allVariables = dict(self.save_vars.allVariables, **{varname: value})
        return varname

    def cmd_SAVE_VARIABLE(self, gcmd):
        self._set_var(gcmd)
        self._queue_save()
        if self.save_error:
            err, self.save_error = self.save_error, None
            gcmd.respond_raw("!! INDX: writing variables.cfg failed: %s (the values stay in memory)" % err)

    # ---- SAVE_CONFIG one at a time [EL-PY-038] ----
    # A second SAVE_CONFIG sent while one runs (a dialog's save button
    # pressed twice, or while the setup's own save runs) waits for the gcode
    # lock, writes printer.cfg once more and is cut off by the first one's
    # restart: "Internal error on command SAVE_CONFIG" and a shutdown. Once a
    # SAVE_CONFIG has written printer.cfg and asked for its restart, another
    # is skipped with one line. A SAVE_CONFIG that failed asked for no
    # restart, so the next one runs; one waiting behind a plain RESTART runs
    # as before (its values are not written yet).
    def _restart_requested(self, print_time=None):
        if self.cfg_saving:
            self.cfg_saved = True

    def cmd_SAVE_CONFIG(self, gcmd):
        if self.cfg_saved:
            gcmd.respond_info("INDX ok A SAVE_CONFIG is already running: printer.cfg is written and Klipper "
                              "restarts. This one is skipped.")
            return
        self.cfg_saving = True
        try:
            self.cfg_orig(gcmd)
        finally:
            self.cfg_saving = False

    # [EL-PY-039] A write that is not on the card within SAVE_NOW_S, or that
    # failed, does not stop what called it (the marker of a tool change in
    # progress, at the change's start): slow storage or a busy host ended a
    # print 66 minutes in that way. The value is in memory, where every macro
    # and module reads it, and the write stays queued; what is lost until it
    # lands is only the restart's knowledge of a change in progress, should
    # the power go in exactly that change. So: one error line, and the caller
    # goes on. While that late write is still not on the card, later calls do
    # not wait again (a card that hangs must not add SAVE_NOW_S to every tool
    # change) and say nothing more; once it has landed, the next call waits
    # as before.
    SAVE_NOW_S = 10.0

    def cmd_INDX_SAVE_NOW(self, gcmd):
        varname = self._set_var(gcmd)
        gen = self._queue_save()
        late = getattr(self, "save_late", 0)
        if late and self.save_done < late:
            return
        self.save_late = 0
        until = self.reactor.monotonic() + self.SAVE_NOW_S
        while self.save_done < gen and self.reactor.monotonic() < until:
            self.reactor.pause(self.reactor.monotonic() + 0.01)
        if self.save_done < gen:
            self.save_late = gen
            logging.warning("indx_tc_fast: INDX_SAVE_NOW %s not written to storage after %.0f s; going on", varname, self.SAVE_NOW_S)
            gcmd.respond_raw("!! INDX: the variables file is slow to write: %s was not written to storage after %.0f s. "
                             "INDX goes on (the value is in memory and the write is still queued). Until it lands, "
                             "a power cut would lose it. The storage or the host was slow or busy: check the drive "
                             "and what else writes on the host." % (varname, self.SAVE_NOW_S))
        elif self.save_error:
            err, self.save_error = self.save_error, None
            gcmd.respond_raw("!! INDX: writing the variables file failed: %s. INDX goes on (%s is in memory); the file "
                             "on disk is behind until a write succeeds. Check the drive (full, read-only or failing)."
                             % (err, varname))

    # ---- starting the setup over (INDX_SETUP_FRESH) [EL-SET-053] ----
    def _macro_vars(self, name):
        m = self.printer.lookup_object("gcode_macro " + name, None)
        return getattr(m, "variables", None) or {}

    def fresh_refusal(self):
        """Why the setup cannot be set aside now, else None."""
        et = self.reactor.monotonic()
        ps = self.printer.lookup_object("print_stats", None)
        state = ps.get_status(et).get("state") if ps is not None else None
        if state in ("printing", "paused"):
            return "a print is %s. Start the setup over between prints." % ("running" if state == "printing" else "paused")
        sd = self.printer.lookup_object("virtual_sdcard", None)
        if sd is not None and getattr(sd, "is_active", lambda: False)():
            return "a file is printing. Start the setup over between prints."
        tv = self._macro_vars("_TOOLCHANGE_VARS")
        if not _int(tv.get("init_done"), 1):
            return "INDX is still starting up (it restores its saved state 5 s after a restart). Try again in a few seconds."
        if _int(tv.get("change_busy"), 0) or _int(tv.get("homing_busy"), 0):
            return "a tool change or G28 is running. Try again when it has finished."
        sv = self.save_vars.allVariables
        if _int(sv.get("tc_busy"), 0):
            return ("a tool change was cut off before the last restart, and what is on the head is not known. "
                    "Look at the head and record what you see first (INDX_SEAT_TOOL_BY_HAND, "
                    "INDX_RELEASE_TOOL_BY_HAND or INDX_FORGET_TOOL).")
        hot = []
        pheaters = self.printer.lookup_object("heaters", None)
        for name, h in sorted((getattr(pheaters, "heaters", None) or {}).items()):
            try:
                target = float(h.get_status(et).get("target") or 0.0)
            except Exception:
                target = 0.0
            if target > 0.0:
                hot.append("%s %.0f C" % (name, target))
        if hot:
            return "a heater is on (%s). Turn the heaters off first (TURN_OFF_HEATERS)." % ", ".join(hot)
        act = _int(sv.get("active_tool"), -1)
        if act >= 0:
            return ("T%d is on the head. The setup starts with every tool in its dock and the head empty. "
                    "Park it (PARK_TOOL) if its dock has not moved. If the docks moved, take it off by hand "
                    "(Head: by hand in the INDX Suite interface, or INDX_RELEASE_TOOL_BY_HAND), put it in its dock, "
                    "then start over again." % act)
        sus = _int(sv.get("seat_suspect"), -1)
        if sus >= 0 or _int(sv.get("tool_unverified"), 0):
            return ("INDX is not sure what is on the head%s. Look at the head and record what you see first "
                    "(INDX_RELEASE_TOOL_BY_HAND, or INDX_FORGET_TOOL when it is empty)."
                    % ((" (T%d may hang on it)" % sus) if sus >= 0 else ""))
        dc = self._macro_vars("TOOL_POSITIONS").get("docks_calibrated", False)
        if dc is True or str(dc).strip().lower() in ("true", "1"):
            return ("indx.cfg has docks_calibrated: True, so its dock positions would count as measured once the "
                    "saved ones are set aside, and tool changes would drive to them. Set it to False in indx.cfg, "
                    "restart Klipper, then start over again.")
        return None

    def _flush(self, timeout=10.0):
        """Wait until every queued save is on the card; True when it is."""
        # [EL-PY-034] held saves (save_later) are in memory only: hand them
        # to the writer first, or the card differs from memory for up to
        # LATER_S after a tool change and a caller that compares the two
        # (the fresh setup, a restore) refuses and advises a restart, which
        # would lose them
        if getattr(self, "later", None):
            self._queue_save()
        until = self.reactor.monotonic() + timeout
        while True:
            with self.save_cv:
                idle = self.save_snapshot is None and self.save_done >= self.save_gen
            if idle or self.reactor.monotonic() >= until:
                return idle
            self.reactor.pause(self.reactor.monotonic() + 0.01)

    def _now(self):
        return getattr(self, "now", None) or time.time()

    def _write_copy(self, fn, raw, kind):
        """A copy of raw (the whole file) next to fn, never over another
        file: <file>.<date>-<time>[_nn].before-<kind>.txt. Read back and
        compared. Returns its name; raises OSError (a partial copy removed)."""
        d, base = os.path.split(fn)
        stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(self._now()))
        for i in range(100):
            name = "%s.%s%s.before-%s.txt" % (base, stamp, ("_%02d" % i) if i else "", kind)
            path = os.path.join(d, name)
            try:
                f = open(path, "xb")
            except FileExistsError:
                continue
            try:
                with f:
                    f.write(raw)
                    f.flush()
                    os.fsync(f.fileno())
                with open(path, "rb") as f2:
                    back = f2.read()
                if back != raw:
                    raise OSError("the copy reads back different from the file")
                parse_vars(back.decode("utf-8"))
            except Exception as e:
                try:
                    os.remove(path)
                except OSError:
                    pass
                raise OSError(str(e))
            return name
        raise OSError("100 copies in the same second")

    def _fresh_start(self, gcmd, what):
        """The refusals, then the pending saves on the card and the file
        checked against memory. Returns (file name, its bytes, its values)."""
        if self.save_vars is None:
            raise gcmd.error("%s: no [save_variables] in printer.cfg. Nothing changed." % what)
        why = self.fresh_refusal()
        if why:
            raise gcmd.error("%s: %s Nothing changed." % (what, why))
        if not self._flush():
            raise gcmd.error("%s: the variables file is still being written. Try again in a moment. Nothing changed." % what)
        if self.save_error:
            raise gcmd.error("%s: the last write of the variables file failed (%s). Restart Klipper and try again. Nothing changed."
                             % (what, self.save_error))
        fn = self.save_vars.filename
        try:
            with open(fn, "rb") as f:
                raw = f.read()
            disk = parse_vars(raw.decode("utf-8"))
        except Exception as e:
            raise gcmd.error("%s: the variables file %s cannot be read (%s). Nothing changed." % (what, fn, e))
        # [EL-PY-042] the old pickup position histories (t<n>_pos_hist) are
        # dropped from memory at every start (indx_pickup_pos) and leave the
        # file with the next save; until then the file still holds them, and
        # a restart drops them again before any save. Left out of the
        # comparison so that file is not taken for one that differs.
        if {k: v for k, v in disk.items() if not POS_HIST_RE.match(str(k))} != \
                {k: v for k, v in self.save_vars.allVariables.items() if not POS_HIST_RE.match(str(k))}:
            raise gcmd.error("%s: the variables file on disk does not hold what INDX has in memory. "
                             "Restart Klipper and try again. Nothing changed." % what)
        return fn, raw, disk

    def _old_copy(self, gcmd, fn, name):
        """RESTORE=: the copy's values, after checking its name."""
        d, base = os.path.split(fn)
        if (not name or os.path.basename(name) != name or not name.startswith(base + ".")
                or not COPY_RE.match(name[len(base) + 1:])):
            raise gcmd.error("INDX_SETUP_FRESH: RESTORE=%s is not a copy INDX_SETUP_FRESH made next to %s "
                             "(INDX_SETUP_FRESH LIST=1 lists them). Nothing changed." % (name, base))
        try:
            with open(os.path.join(d, name), "rb") as f:
                return parse_vars(f.read().decode("utf-8"))
        except Exception as e:
            raise gcmd.error("INDX_SETUP_FRESH: %s cannot be read as a variables file (%s). Nothing changed." % (name, e))

    def _restart(self):
        gcode = self.printer.lookup_object("gcode")
        if hasattr(gcode, "request_restart"):
            gcode.request_restart("restart")
        else:
            self.printer.request_exit("restart")

    def cmd_INDX_SETUP_FRESH_WRITE(self, gcmd):
        if gcmd.get_int("LIST", 0):
            if self.save_vars is None:
                raise gcmd.error("INDX_SETUP_FRESH: no [save_variables] in printer.cfg.")
            names = copy_names(self.save_vars.filename)
            gcmd.respond_info("INDX > Copies of %s (oldest first): %s" % (
                os.path.basename(self.save_vars.filename), ", ".join(names) if names else "none")
                + (". INDX_SETUP_FRESH RESTORE=<name> puts the setup of one back." if names else "."))
            return
        rest = gcmd.get("RESTORE", "").strip()
        check = gcmd.get_int("CHECK", 0)
        what = "INDX_SETUP_FRESH"
        if check:
            if self.save_vars is None:
                raise gcmd.error("%s: no [save_variables] in printer.cfg. Nothing changed." % what)
            why = self.fresh_refusal()
            if why:
                raise gcmd.error("%s: %s Nothing changed." % (what, why))
            if rest:
                self._old_copy(gcmd, self.save_vars.filename, rest)
            return
        if rest:
            fn, raw, disk = self._fresh_start(gcmd, what)
            old = self._old_copy(gcmd, fn, rest)
            new = restore_plan(disk, old)
            kind = "restore"
        else:
            rev = gcmd.get_int("REV", minval=0)
            fn, raw, disk = self._fresh_start(gcmd, what)
            new, removed = fresh_plan(disk, rev)
            kind = "fresh"
        try:
            name = self._write_copy(fn, raw, kind)
        except OSError as e:
            raise gcmd.error("%s: the copy of %s could not be written next to it (%s). Nothing changed."
                             % (what, os.path.basename(fn), e))
        try:
            write_vars(fn, new)
        except Exception as e:
            raise gcmd.error("%s: the variables file could not be written (%s). It is unchanged; the copy %s is kept."
                             % (what, e, name))
        # memory follows the file: any save from here on writes from it
        self.save_vars.allVariables = new
        logging.info("INDX: %s: %s, copy %s", what, ("restored the setup of " + rest) if rest
                     else "set aside %d setup values" % len(removed), name)
        if rest:
            gcmd.respond_info("INDX ok The setup of %s is back. The file as it was is kept as %s. "
                              "Klipper restarts now." % (rest, name))
        else:
            gcmd.respond_info("INDX ok The setup is set aside (%d values). The whole file as it was is kept as %s, "
                              "next to %s: INDX_SETUP_FRESH RESTORE=%s puts it back. Klipper restarts now, "
                              "then the setup starts from the first step."
                              % (len(removed), name, os.path.basename(fn), name))
        self._restart()

    # ---- scheduled driver writes ----
    def _not_past(self, print_time, margin=0.1):
        # With nothing queued, the end of the last move is in the past and a
        # write scheduled there shuts the MCU down. Never less than margin
        # ahead of now; an idle toolhead starts its next move 0.25 s ahead,
        # so the write still comes first. [EL-PY-004]
        mcu = self.printer.lookup_object("mcu")
        return max(print_time, mcu.estimated_print_time(self.reactor.monotonic()) + margin)

    def schedule(self, print_time, current=None, stealth=None):
        """Write current and/or mode at print_time without waiting for it."""
        print_time = self._not_past(print_time)
        if stealth == 1 and self.saved_mode is None:
            f = self.tmc.fields
            self.saved_mode = tuple(f.get_field(n) for n in STEALTH_FIELDS)
            self.stealth_pt = print_time
            mode = (1, 0)
        elif stealth == 0 and self.saved_mode is not None:
            mode, self.saved_mode, self.stealth_pt = self.saved_mode, None, None
        else:
            mode = None
        if current is None and mode is None:
            return
        self.pending += 1

        def write(eventtime):
            try:
                # the callback can run late: still not in the past
                pt = self._not_past(print_time, 0.05)
                if current is not None:
                    ch = self.current_helper
                    ch.set_current(current, ch.get_current()[2], pt)
                if mode is not None:
                    f = self.tmc.fields
                    names = STEALTH_FIELDS if stealth else STEALTH_FIELDS[::-1]
                    vals = dict(zip(STEALTH_FIELDS, mode))
                    for n in names:
                        self.tmc.mcu_tmc.set_register(f.lookup_register(n), f.set_field(n, vals[n]), pt)
            except Exception as e:
                # also an MCU that reported its shutdown before the host made
                # it the printer's: INDX must not shut down first and give
                # it as its own fault [EL-PY-029]
                if printer_down(self.printer):
                    # The MCU shut down first (Timer too close, a lost
                    # connection): the write fails as a result of it. Not a
                    # driver fault, and there is nothing left to shut down.
                    logging.info("indx_tc_fast: driver write not done, the printer is shut down (%s)", e)
                    self.error = "the printer shut down"
                    self.error_down = True
                    self.pending -= 1
                    return
                logging.exception("indx_tc_fast: driver write")
                self.error = str(e)
                # the latch must not move at a current nobody set: stop now
                self.printer.invoke_shutdown("INDX: latch driver write failed (%s)" % e)
            self.pending -= 1
        self.reactor.register_callback(write)

    def stealth_ready(self, current):
        """stealthChop and current were switched by INDX_TMC_AT: print time
        of the switch, else None."""
        if self.saved_mode is None or self.current_helper is None or self.pending:
            return None
        f = self.tmc.fields
        if f.get_field("en_pwm_mode") != 1 or f.get_field("tpwmthrs") != 0:
            return None
        if abs(self.current_helper.get_current()[0] - current) > 0.05:
            return None
        return self.stealth_pt

    def check_writes(self, timeout=0.5):
        end = self.reactor.monotonic() + timeout
        while self.pending and self.reactor.monotonic() < end:
            self.reactor.pause(self.reactor.monotonic() + 0.005)
        if self.error:
            err, self.error = self.error, None
            if self.error_down:
                self.error_down = False
                raise self.printer.command_error(
                    "INDX: the latch driver was not written because the printer shut down "
                    "(see the shutdown message, this is not a latch driver fault)")
            raise self.printer.command_error("INDX: a latch driver write failed (%s)" % err)
        if self.pending:
            raise self.printer.command_error("INDX: latch driver writes still pending")

    def restore_now(self):
        """Run current and the driver's own mode back, written before this
        returns (after latch homing and on stops): the next latch move must
        not start at the homing current. [EL-PY-005]"""
        if self.current_helper is not None:
            current = self.run_current
        else:
            # No current helper: fall back to SET_TMC_CURRENT so the current
            # is still restored even without the Kalico helper.
            self.printer.lookup_object("gcode").run_script_from_command(
                "SET_TMC_CURRENT STEPPER=%s CURRENT=%.3f" % (self.stepper_name, self.run_current))
            current = None
        self.schedule(self.toolhead.get_last_move_time(), current, 0)
        self.check_writes(2.0)

    def cmd_INDX_TMC_AT(self, gcmd):
        if gcmd.get_int("RESTORE", 0):
            self.restore_now()
            return
        current = gcmd.get_float("CURRENT", None, above=0.0)
        stealth = gcmd.get_int("STEALTH", None, minval=0, maxval=1)
        if current is not None and self.current_helper is None:
            self.printer.lookup_object("gcode").run_script_from_command(
                "SET_TMC_CURRENT STEPPER=%s CURRENT=%.3f" % (self.stepper_name, current))
            current = None
        self.toolhead.register_lookahead_callback(
            lambda pt: self.schedule(pt, current, stealth))

    def cmd_INDX_TMC_CHECK(self, gcmd):
        if gcmd.get_int("WAIT", 0):
            self.toolhead.wait_moves()
            self.check_writes()
        elif self.error:
            self.check_writes(0.0)

    # ---- load cell windows ----
    def cmd_INDX_LC_WINDOW(self, gcmd):
        name = gcmd.get("NAME").lower()
        opened = gcmd.get_int("OPEN", 0, minval=0, maxval=1)
        dur = gcmd.get_float("DURATION", 0.25, above=0.0)
        settle = 0.0 if opened else gcmd.get_float("SETTLE", 0.15, minval=0.0, below=dur)
        stat = gcmd.get("STAT", "mean").strip().lower()
        if stat not in ("mean", "max") and not (stat[:1] == "p" and stat[1:].isdigit() and 0 < int(stat[1:]) < 100):
            raise gcmd.error("INDX_LC_WINDOW: STAT=%s, use mean, max or p<1..99>" % stat)
        if self.lc_stream is None:
            # no load cell: no window, the macros fall back to what they do
            # without one (the checks that need the load cell are skipped)
            return
        # vals: only kept for a peak or a percentile (an OPEN window over an
        # eject: a few seconds of samples)
        # drop: nobody reads this window any more (replaced by a new one of
        # the same name, or its GET gave up): stop collecting
        w = {"t0": None, "t1": None, "sum": 0.0, "n": 0, "done": False, "drop": False,
             "stat": stat, "vals": [] if stat != "mean" else None}
        old = self.open.get(name)
        if old is not None:
            old["drop"] = True
        self.open[name] = w

        def at(pt):
            # nothing queued: the head already stands still, the window starts
            # now instead of at a past move end (no samples would come)
            pt = self._not_past(pt, 0.0)
            w["t0"] = pt + settle
            if not opened:
                w["t1"] = pt + dur

        def client(msg):
            if w["t0"] is not None:
                for row in msg.get("data") or []:
                    if w["t1"] is not None and row[0] > w["t1"]:
                        w["done"] = True
                    elif w["t1"] is None and row[0] > w["t0"] + OPEN_MAX_S:
                        # never closed (a stop between OPEN and END): drop it
                        w["done"], w["vals"] = True, None
                        w["n"] = 0
                    elif row[1] is None:
                        # no force yet: the load cell is not calibrated
                        continue
                    elif row[0] >= w["t0"]:
                        w["sum"] += row[1]
                        w["n"] += 1
                        if w["vals"] is not None:
                            w["vals"].append(row[1])
            # Not tied to self.open: GET takes the window out of it before it
            # waits, and the samples past the window's end can still be on
            # their way (a batch every 0.1 s). [EL-PY-006]
            return not w["done"] and not w["drop"]
        self.toolhead.register_lookahead_callback(at)
        self.lc_stream.add_client(client)

    def cmd_INDX_LC_WINDOW_END(self, gcmd):
        w = self.open.get(gcmd.get("NAME").lower())
        if w is None:
            return

        def at(pt):
            # never before its start (nothing was queued in between)
            w["t1"] = max(pt, w["t0"] if w["t0"] is not None else pt)
        self.toolhead.register_lookahead_callback(at)

    @staticmethod
    def _stat(w):
        if w["vals"] is None:
            return w["sum"] / w["n"]
        v = sorted(w["vals"])
        if w["stat"] == "max":
            return v[-1]
        q = int(w["stat"][1:]) / 100.0
        return v[min(len(v) - 1, int(q * (len(v) - 1) + 0.5))]

    def cmd_INDX_LC_WINDOW_GET(self, gcmd):
        name = gcmd.get("NAME").lower()
        soft = gcmd.get_int("SOFT", 0, minval=0, maxval=1)
        w = self.open.pop(name, None)
        if w is None:
            if soft:
                self.windows[name] = None
                return
            raise gcmd.error("INDX_LC_WINDOW_GET: no window %s" % name)
        end = self.reactor.monotonic() + gcmd.get_float("TIMEOUT", 1.0, above=0.0)
        while not w["done"] and self.reactor.monotonic() < end:
            self.reactor.pause(self.reactor.monotonic() + 0.02)
        if not w["done"]:
            w["drop"] = True
        if not w["done"] or not w["n"]:
            if soft:
                self.windows[name] = None
                return
            # a stop: the check that needs this reading cannot run without it
            self.restore_now()
            raise gcmd.error("INDX: no load cell samples in the %s reading" % name)
        self.windows[name] = round(self._stat(w), 1)

    # ---- heater ----
    def cmd_INDX_HEATER_OFF_AT_END(self, gcmd):
        heaters = self.printer.lookup_object("heaters")
        heater = self.toolhead.get_extruder().get_heater()
        mcu = self.printer.lookup_object("mcu")
        timer = [None]

        def off(eventtime):
            try:
                heaters.set_temperature(heater, 0.0)
            except Exception:
                # [EL-PY-026] Kalico main refuses while the heater is being
                # calibrated; an error in a timer must not escape, and the
                # timer still ends
                logging.exception("INDX_HEATER_OFF_AT_END: heater not switched off")
            self.reactor.register_callback(lambda e: self.reactor.unregister_timer(timer[0]))
            return self.reactor.NEVER

        def at(pt):
            now = self.reactor.monotonic()
            timer[0] = self.reactor.register_timer(
                off, now + max(0.0, pt - mcu.estimated_print_time(now)))
        self.toolhead.register_lookahead_callback(at)

    # ---- a point in the queued moves, and a wait for it [EL-TC-157] ----
    # The G-code of a tool change runs up to about 2 s ahead of the motion.
    # A race mode pickup has no seat check, whose reads wait for the motion,
    # so its record of the tool and its heat came while the head was still
    # on its way to the dock: a shutdown then left a tool recorded that was
    # never picked up, and the heater started with no tool on the head.
    # MARK notes where the moves queued so far end (the lock); WAIT holds
    # the G-code until the motion is there. The moves queued after the mark
    # (the way out of the dock) keep running: nothing is drained.
    MARK_WAIT_S = 30.0

    def cmd_INDX_MOVES_MARK(self, gcmd):
        name = gcmd.get("NAME").lower()
        self.marks[name] = None

        def at(pt):
            if name in self.marks:
                self.marks[name] = pt
        self.toolhead.register_lookahead_callback(at)

    def cmd_INDX_MOVES_MARK_WAIT(self, gcmd):
        name = gcmd.get("NAME").lower()
        if name not in self.marks:
            # no mark (that step did not run): nothing to wait for
            return
        mcu = self.printer.lookup_object("mcu")
        end = self.reactor.monotonic() + self.MARK_WAIT_S
        try:
            while True:
                now = self.reactor.monotonic()
                pt = self.marks.get(name)
                if pt is not None and mcu.estimated_print_time(now) >= pt:
                    return
                if self.printer.is_shutdown():
                    return
                if now >= end:
                    # never planned: wait for all the queued moves instead
                    self.toolhead.wait_moves()
                    return
                self.reactor.pause(now + 0.005)
        finally:
            self.marks.pop(name, None)

    # ---- TMC currents, quiet ----
    def cmd_SET_TMC_CURRENT(self, gcmd):
        p = gcmd.get_command_parameters()
        if any(k in p for k in ("CURRENT", "HOLDCURRENT", "HOMECURRENT")):
            line = gcmd.get_commandline()

            def quiet(msg, log=True):
                logging.info("INDX: %s: %s (not in the console)", line, msg)
            gcmd.respond_info = quiet
        self.tmc_cur_orig(gcmd)

    # ---- pressure advance: quiet, and only while the print file prints ----
    def _es(self):
        ext = self.toolhead.get_extruder() if self.toolhead is not None else None
        return getattr(ext, "extruder_stepper", None) if ext is not None else None

    def _print_state(self):
        ps = self.printer.lookup_object("print_stats", None)
        return ps.get_status(self.reactor.monotonic()).get("state") if ps is not None else None

    def pa_open(self):
        if self._print_state() != "printing" or self.pa_paused or self.pa_start or self.pa_end:
            return False
        m = self.printer.lookup_object("gcode_macro _INDX_PA_HOLD", None)
        owner = m.variables.get("owner", "") if m is not None else ""
        return not owner

    def pa_sync(self, why=""):
        es = self._es()
        if es is None or self.pa_want is None:
            return
        pa, st = self.pa_want if self.pa_open() else (0.0, self.pa_want[1])
        if abs(pa - es.pressure_advance) > 1e-9 or abs(st - es.pressure_advance_smooth_time) > 1e-9:
            # a smooth time that grows (0 to on) needs the step generation
            # past the extruder's last motion first [EL-TC-130]
            old_st = es.pressure_advance_smooth_time if es.pressure_advance else 0.0
            if pa > 0.0 and st > 0.0 and st > old_st + 1e-9:
                self._pa_step_gen_past_extruder(0.5 * st)
            # a switch to or from 0 flushes the step generation once (EL-TC-076)
            es._set_pressure_advance(pa, st)
            # twice per tool change: debug level (Kalico logs its own
            # pressure advance changes; nothing reads this one) [EL-DATA-009]
            logging.debug("INDX: pressure advance %.6f (%s)", pa, why or ("printing" if pa else "not printing"))

    def _pa_step_gen_past_extruder(self, hst):
        """Before a pressure advance change that raises the smooth time:
        take the step generation past the extruder's newest move end plus
        half the new smooth time (and 1 ms). [EL-TC-130]

        Kalico (and Klipper) apply such a change after a full flush, from
        print time 0, and widen the extruder's step generation window to
        half the smooth time. The flush releases the extruder's queued moves
        with the old window (the input shaper's, about 10 ms), so when the
        extruder moved less than half the new smooth time before the end of
        the queued moves, its next steps can be computed past the start of
        its move queue (itersolve.c, the steps forced after stepper
        activity; kin_extruder.c pa_range_integrate): a burst of steps on
        one clock, "stepcompress ... Invalid sequence", "Internal error in
        stepcompress". With the generation past that point first, the window
        only covers moves still in the queue.

        Costs time only when the extruder moved in the last hst of the
        queued motion: then at most hst + 1 ms less the kin flush delay
        (about 11 ms with an input shaper, 20 ms without). Missing objects
        or functions on a Kalico or Klipper build: nothing, never an
        error."""
        try:
            th = getattr(self, "toolhead", None)
            lookup = getattr(getattr(self, "printer", None), "lookup_object", None)
            mq = lookup("motion_queuing", None) if lookup is not None else None
            if th is None or mq is None:
                return
            ext = th.get_extruder()
            get_trapq = getattr(ext, "get_trapq", None)
            note = getattr(mq, "note_mcu_movequeue_activity", None)
            flush_all = getattr(mq, "flush_all_steps", None)
            kfd = getattr(mq, "get_kin_flush_delay", None)
            fsg = getattr(th, "flush_step_generation", None)
            if None in (get_trapq, note, flush_all, kfd, fsg):
                return
            ffi_main, ffi_lib = _get_ffi()
            if ffi_main is None or not hasattr(ffi_lib, "trapq_extract_old"):
                return
            tq = get_trapq()
            if tq is None:
                return
            # the queued moves into the step generation (what Kalico's
            # change does first anyway: no flush is added)
            fsg()
            pull = ffi_main.new("struct pull_move[1]")
            # the newest extruder move (the released ones, newest first)
            if not ffi_lib.trapq_extract_old(tq, pull, 1, 0.0, 9999999999999999.9):
                return
            need = pull[0].print_time + pull[0].move_t + hst + 0.001
            # the step generation past it already (the usual case: the
            # change ended with moves without the extruder): nothing
            done = getattr(mq, "last_step_gen_time", None)
            if isinstance(done, (int, float)) and done >= need:
                return
            # marks the queue active to need (it adds the kin flush delay)
            note(need - kfd())
            flush_all()
        except Exception:
            logging.exception("INDX: step generation before a pressure advance change")

    def _pa_ready(self):
        # the configured value is the wanted one: read at ready, after the
        # extruder applied its config at connect (before it, Kalico's stepper
        # still has 0 and a smooth time of 0)
        es = self._es()
        if es is not None and self.pa_want is None:
            self.pa_want = (es.pressure_advance, es.pressure_advance_smooth_time)
        self.reactor.register_timer(reactor_safe(self.printer, "INDX: pressure advance watch", self._pa_watch, 0.25),
                                    self.reactor.NOW)

    def pa_pause(self):
        # indx_api.py, before the printer's PAUSE macro moves
        self.pa_paused = True
        self.pa_sync("pause")

    def _pa_watch(self, eventtime):
        st = self._print_state()
        if st != self.pa_state:
            if st == "printing":
                self.pa_paused = False
            if st not in ("printing", "paused"):
                # no print: the print start and end marks go with it
                self.pa_start = self.pa_end = self.pa_paused = False
            self.pa_state = st
            # as a command between two lines of the print, never in the
            # middle of the motion planning
            gcode = self.printer.lookup_object("gcode")
            self.reactor.register_callback(lambda e: self._pa_run(gcode))
        return eventtime + 0.25

    def _pa_run(self, gcode):
        try:
            # shut down: the print state changed because of it, and the gate
            # command could only fail (a traceback in klippy.log after every
            # shutdown) [EL-TC-130]
            if printer_down(self.printer):
                return
            gcode.run_script("INDX_PA_GATE")
        except Exception:
            logging.exception("INDX: pressure advance gate")

    def cmd_INDX_LATCH_E(self, gcmd):
        e = gcmd.get_float("E")
        f = gcmd.get_float("F", 1500.0, above=0.0)
        extruder = self.toolhead.get_extruder()
        heater = extruder.get_heater()
        # Klipper stops one extrude-only move over max_extrude_only_distance:
        # a longer move (the 65 mm unload pull) goes as equal parts, queued
        # back to back inside the same lowered check. One compare per move.
        lim = getattr(extruder, "max_e_dist", None)
        cmds = "G1 E%.5f F%.3f" % (e, f)
        if isinstance(lim, (int, float)) and lim - 0.5 > 0.0 and abs(e) > lim - 0.5:
            n = int(math.ceil(abs(e) / (lim - 0.5)))
            cmds = "\n".join(["G1 E%.5f F%.3f" % (e / n, f)] * n)
        # E= is a distance at 100 %: relative extrusion, no M221 factor. Its
        # caller (_TC_LATCH_MOVE) holds M83 and M221 S100 already, so nothing
        # is added there; called in absolute extrusion or under a factor, the
        # moves run in a saved G-code state with M83 and M221 S100, and
        # RESTORE_GCODE_STATE puts the mode and the factor back and keeps the
        # print's E position where it was [EL-TC-121]
        wrap = False
        gm = self.printer.lookup_object("gcode_move", None)
        if gm is not None:
            try:
                st = gm.get_status()
                wrap = bool(st.get("absolute_extrude")) or abs(float(st.get("extrude_factor", 1.0)) - 1.0) > 1e-9
            except Exception:
                logging.exception("INDX_LATCH_E: gcode_move state")
                wrap = True
        gcode = self.printer.lookup_object("gcode")
        if wrap:
            gcode.run_script_from_command("SAVE_GCODE_STATE NAME=_indx_latch_e\nM83\nM221 S100")
        lock = getattr(heater, "lock", None)
        old = heater.min_extrude_temp
        # the temperature callback (another thread) sets can_extrude from
        # min_extrude_temp: lowered too, so it cannot turn it off in between
        if lock is not None:
            with lock:
                heater.min_extrude_temp = -273.15
                heater.can_extrude = True
        else:
            heater.min_extrude_temp = -273.15
            heater.can_extrude = True
        try:
            gcode.run_script_from_command(cmds)
        finally:
            if lock is not None:
                with lock:
                    heater.min_extrude_temp = old
                    heater.can_extrude = heater.smoothed_temp >= old
            else:
                heater.min_extrude_temp = old
                heater.can_extrude = heater.smoothed_temp >= old
            if wrap:
                gcode.run_script_from_command("RESTORE_GCODE_STATE NAME=_indx_latch_e")

    def cmd_INDX_PA_GATE(self, gcmd):
        if gcmd.get("START", None) is not None:
            self.pa_start = bool(gcmd.get_int("START", minval=0, maxval=1))
            if self.pa_start:
                self.pa_end = False
        if gcmd.get("END", None) is not None:
            self.pa_end = bool(gcmd.get_int("END", minval=0, maxval=1))
        self.pa_sync()

    def cmd_SET_PRESSURE_ADVANCE(self, gcmd):
        if "EXTRUDER" not in gcmd.get_command_parameters():
            es = self._es()
            if es is not None:
                cur = self.pa_want or (es.pressure_advance, es.pressure_advance_smooth_time)
                pa = gcmd.get_float("ADVANCE", cur[0], minval=0.0)
                st = gcmd.get_float("SMOOTH_TIME", cur[1], minval=0.0)
                changed = self.pa_want is None or abs(pa - cur[0]) > 1e-9 or abs(st - cur[1]) > 1e-9
                self.pa_want = (pa, st)
                self.pa_sync("SET_PRESSURE_ADVANCE")
                sd = self.printer.lookup_object("virtual_sdcard", None)
                if changed and not (sd is not None and sd.is_active()):
                    gcmd.respond_info("pressure_advance: %.6f\npressure_advance_smooth_time: %.6f\n"
                                      "INDX applies it only while a print prints: %s." % (
                                          pa, st, "now" if self.pa_open() else "0 until then"))
                elif changed:
                    logging.info("INDX: pressure_advance %.6f smooth_time %.6f wanted (in a print, not in the console)", pa, st)
                return
        self.pa_orig(gcmd)

    def cmd_INDX_PA_SET(self, gcmd):
        # ADVANCE=0: pressure advance off now (a station's flush); any other
        # value: back to what the gate allows (the wanted value while the
        # print prints, else 0). Without console lines.
        pa = gcmd.get_float("ADVANCE", minval=0.0)
        es = self._es()
        if es is None:
            raise gcmd.error("INDX_PA_SET: the active extruder has no stepper")
        if pa <= 0.0:
            es._set_pressure_advance(0.0, es.pressure_advance_smooth_time)
        else:
            self.pa_sync("INDX_PA_SET")

    def cmd_INDX_TC_FAST(self, gcmd):
        en = gcmd.get_int("ENABLE", None, minval=0, maxval=1)
        if en is not None:
            # never between a switch and its restore, or with a reading open
            busy = self.pending or self.saved_mode is not None or self.open
            vars_ = self.printer.lookup_object("gcode_macro _TOOLCHANGE_VARS", None)
            if vars_ is not None and int(vars_.variables.get("change_busy", 0)):
                busy = True
            if busy:
                raise gcmd.error("INDX_TC_FAST: a tool change is running; switch between tool changes")
            self.enabled = bool(en)
        gcmd.respond_info("INDX fast tool changes: %s" % ("on" if self.enabled else "off (the normal way, every step waits for the queue)"))

    def get_status(self, eventtime):
        # a template's copy reads the keys it reads (indx_vars.Status) [EL-PY-032]
        return _Status({"enabled": self.enabled, "windows": dict(self.windows), "open": sorted(self.open),
                        "pending": self.pending, "error": self.error or "",
                        "stealth": self.saved_mode is not None,
                        "pa_want": self.pa_want[0] if self.pa_want else None,
                        "pa_gate": self.pa_open() if self.toolhead else False,
                        "save_config": self.cfg_saved})


def load_config(config):
    return IndxTcFast(config)
