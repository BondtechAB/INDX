# INDX dock sensors: [indx_dock_sensor]
#
# Stage 2 of the INDX extension API (internal/extension-api.md, section 5
# "Dock sensors (core)" and section 6 "Stops and severity"). A switch per
# dock, optional and never required: a printer without this section runs
# on the load cell checks alone (every call into it from the INDX macros is guarded by
# "indx_dock_sensor" in printer). With it, every park and pickup gets a
# second, independent check next to the load cell, every tool change and
# print start checks the docks first, and a print is watched for a docked
# tool leaving its dock with no tool change running.
#
#   [indx_dock_sensor]
#   t0: gcode_button DOCK_DETECT_T0   # any object with a PRESSED/RELEASED state, or
#   t1_pin: ^!docks:PA4               # a pin INDX reads itself, or
#   pins: ^!docks:PA3, ^!docks:PA4, -, ^!docks:PB8   # a pin per dock, dock 0 first (- none)
#   present_when: pressed             # pressed (default) or released
#   mcu: docks                        # optional: the MCU the switches are on (default: from the pins)
#   debounce_ms: 50                   # a state counts once it has held this long
#   stable_ms: 100                    # a check reads a dock only after it held this long
#   recheck_ms: 500                   # a check that reads the wrong state reads again after this
#   read_timeout_ms: 1000             # no stable reading within this: unstable, never a stop
#   watch_ms: 1000                    # during a print: a docked tool out this long stops
#   boot_delay_s: 3                   # the scan after a Klipper start
#   severity_dock_park: pause         # pause (default) or warn, per check (INDX_SET_SEVERITY)
#
# Switch-lit LEDs (Demon Docks: the switch's common contact is the signal and
# the LED anode, NC to 5 V, NO to ground and the LED cathode, 3 wires a dock)
# work as they are: the signal is driven both ways, so INDX only reads it.
# With that wiring the pin is low with a tool in the dock: "^!docks:PA3" and
# present_when: pressed. A broken wire floats to the pull-up and reads "no
# tool", which fails safe. The pin must take 5 V (an FT pin on STM32).
#
# Rules (the cross-checks; internal/extension-api.md section 5):
#   park      after the release, the exit and the park check's settle: the
#             load cell park check passed and the dock reads the tool present
#   pickup    after the seat check: the seat check passed and the dock reads
#             empty
#   before    a tool change, before anything moves: the next tool's dock reads
#             present, the dock of the tool on the head reads empty (else the
#             park would drive into an occupied dock), and every other dock the
#             print uses reads present
#   print     the print start, before anything heats: every dock the print
#             uses reads present, the dock of the tool on the head empty
#   watch     during a print, no tool change or homing running: a dock that
#             should hold a tool reads empty for watch_ms: stop
# Disagreement rule: a read needs the state unchanged for stable_ms. A wrong
# state is read once more recheck_ms later; only two stable wrong readings
# stop, with both readings (and the load cell's) in the message. A switch
# that does not hold still for stable_ms within read_timeout_ms is unstable:
# a warning and the support log, never a stop (the load cell decides). A dock
# whose MCU is gone falls back to the load cell alone, with one notification
# per dropout, and each check records that it skipped the dock.
# Severity: pause (the default) or warn per dock check, set in the config
# (severity_<check>) or at runtime (INDX_SET_SEVERITY CHECK= LEVEL=), every
# change written to the support log. The load cell checks (park, seat, lock)
# always pause and cannot be set. What a stop does (_INDX_DSENS_STOP in
# indx_ext_docks.cfg): in a running print inside a tool change, the change is
# held like a failed pickup (heater off, PAUSE, RESUME redoes it); the watch
# pauses the print; anything else (outside a print, the print start, G28, the
# print start prime) stops with an error, heater off.
#
# The extension API (printer.indx_api, indx_api.py) reads dock_present(n)
# (True, False, or None when the dock has no usable sensor) for
# tools[n].dock_present and the severity table for its severity field; it
# owns INDX_SET_SEVERITY and routes the dock checks to set_severity() here.
# dock_state events go through indx_api's post() (its event delivery: held
# inside a change, else on the gcode stream). Without [indx_api] this module
# registers INDX_SET_SEVERITY itself and sends indx:dock_state directly.

import collections
import logging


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


CHECKS = ("dock_park", "dock_pickup", "dock_before_change", "dock_before_print", "dock_watch")
LC_CHECKS = ("park", "seat", "lock")
LEVELS = ("pause", "warn")
MAX_DOCKS = 64
BOUNCE_WINDOW = 60.0
BOUNCE_COUNT = 10
BOUNCE_QUIET = 600.0

# read results
PRESENT, EMPTY, UNSTABLE = "present", "empty", "unstable"
UNAVAILABLE, OFF, UNUSED, NONE = "unavailable", "off", "unused", "none"
SKIPS = (UNAVAILABLE, OFF, UNUSED, NONE)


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


def pin_mcu(pin):
    """The MCU name of a Klipper pin ("^!docks:PA3" -> "docks", "PA3" -> "mcu")."""
    p = (pin or "").strip()
    while p and p[0] in "^~!":
        p = p[1:].strip()
    return p.split(":", 1)[0].strip() if ":" in p else "mcu"


def decide(expect, first, second=None):
    """The disagreement rule for one dock. expect: PRESENT or EMPTY; first,
    second: the two reads (second only when first was the other definite
    state). Returns ok, late (wrong once, right at the re-read), stop (wrong
    twice), unstable (never a stop) or skip (no usable sensor)."""
    if first in SKIPS:
        return "skip"
    if first == expect:
        return "ok"
    if first == UNSTABLE:
        return "unstable"
    if second is None:
        return "recheck"
    if second == expect:
        return "late"
    if second in SKIPS:
        return "skip"
    if second == UNSTABLE:
        return "unstable"
    return "stop"


def clean(text):
    # the message goes into RESPOND MSG="..." lines: no double quotes, and no
    # ; (a G-code comment would cut it)
    return str(text).replace('"', "'").replace(";", ",").replace("\n", " ")


class Dock:
    def __init__(self, index, kind, source, mcu):
        self.index = index
        self.kind = kind            # "object" (polled state) or "pin" (button callback)
        self.source = source        # the object name or the pin
        self.mcu = mcu
        self.obj = None
        self.raw = None             # last raw reading: True present, False empty, None unknown
        self.raw_t = 0.0            # when raw last changed (or the sensor came back)
        self.stable = None          # debounced state, None until known
        self.stable_t = 0.0
        self.available = False
        self.seen = False           # was readable once since the Klipper start
        self.stale = False          # back after an MCU dropout: not trusted until the switch changes
        self.flips = collections.deque(maxlen=64)
        self.bounce_said = -1e9
        self.watch_fired = False
        self.unstable_run = 0


class IndxDockSensor:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.name = "indx_dock_sensor"
        self.present_when = config.getchoice("present_when", {"pressed": "pressed", "released": "released"}, "pressed")
        self.debounce_s = config.getint("debounce_ms", 50, minval=10, maxval=500) / 1000.0
        self.stable_s = config.getint("stable_ms", 100, minval=50, maxval=1000) / 1000.0
        self.recheck_s = config.getint("recheck_ms", 500, minval=200, maxval=3000) / 1000.0
        self.read_timeout_s = config.getint("read_timeout_ms", 1000, minval=300, maxval=5000) / 1000.0
        self.watch_s = config.getint("watch_ms", 1000, minval=500, maxval=10000) / 1000.0
        self.boot_delay_s = config.getfloat("boot_delay_s", 3.0, minval=1.0, maxval=30.0)
        self.poll_s = config.getint("poll_ms", 20, minval=5, maxval=100) / 1000.0
        if self.read_timeout_s < self.stable_s * 2:
            raise config.error("[indx_dock_sensor]: read_timeout_ms must be at least twice stable_ms")
        mcu_override = config.get("mcu", "").strip()
        # severity per dock check (pause by default)
        self.severity = {}
        for c in CHECKS:
            self.severity[c] = config.getchoice("severity_" + c, {l: l for l in LEVELS}, "pause")
        for opt in config.get_prefix_options("severity_"):
            if opt[len("severity_"):] not in CHECKS:
                raise config.error("[indx_dock_sensor]: %s: no such dock check (%s); the load cell checks (%s) always pause" % (opt, ", ".join(CHECKS), ", ".join(LC_CHECKS)))
        # the switches
        self.docks = {}
        pins = [p.strip() for p in config.get("pins", "").split(",")] if config.get("pins", "").strip() else []
        for i, p in enumerate(pins):
            if p and p.lower() not in ("-", "none"):
                self.docks[i] = Dock(i, "pin", p, mcu_override or pin_mcu(p))
        for i in range(MAX_DOCKS):
            obj = config.get("t%d" % i, None)
            pin = config.get("t%d_pin" % i, None)
            if obj is not None and pin is not None:
                raise config.error("[indx_dock_sensor]: t%d and t%d_pin: one or the other" % (i, i))
            if obj is not None:
                obj = " ".join(obj.split())
                if not config.has_section(obj):
                    raise config.error("[indx_dock_sensor]: t%d: no [%s] section" % (i, obj))
                bpin = config.getsection(obj).get("pin", "")
                self.docks[i] = Dock(i, "object", obj, mcu_override or pin_mcu(bpin))
            elif pin is not None:
                self.docks[i] = Dock(i, "pin", pin.strip(), mcu_override or pin_mcu(pin))
        if not self.docks:
            raise config.error("[indx_dock_sensor]: no dock switch given (t<n>: gcode_button <name>, t<n>_pin: or pins:)")
        pin_docks = [d for d in self.docks.values() if d.kind == "pin"]
        if pin_docks:
            buttons = self.printer.load_object(config, "buttons")
            for d in pin_docks:
                buttons.register_buttons([d.source], self._button_cb(d))
        self.mcu_names = sorted(set(d.mcu for d in self.docks.values()))
        self.mcus = {}
        self.mcu_ok = {m: False for m in self.mcu_names}
        self.mcu_said = {m: None for m in self.mcu_names}
        # runtime state
        self.ready = False
        self.scanned = False
        self.user_off = set()
        self.hold = False
        self.change = None          # the tool change in progress: {"tool", "temp"}
        self.print_tools = None     # the docks the print uses (INDX_PRINT_START), None unknown
        self.absent_ok = set()      # docks known empty at the print start and not used by it
        self.print_state = "standby"
        self.print_t = 0.0
        self.quiet = True
        self.quiet_t = 0.0
        self.in_read = False
        self.verdict = {"check": "", "result": "", "msg": "", "title": "", "lcd": "", "redo": "", "docks": [], "at": 0.0}
        self.test = None            # INDX_DOCK_SENSORS_TEST in progress
        self.timer = None
        self.gcode = self.printer.lookup_object("gcode")
        self.printer.register_event_handler("klippy:connect", self._connect)
        self.printer.register_event_handler("klippy:ready", self._ready)
        self.printer.register_event_handler("klippy:shutdown", self._shutdown)
        g = self.gcode
        g.register_command("INDX_DOCK_SENSORS", self.cmd_DOCK_SENSORS, desc="Dock sensors: each dock's switch reading and state. DOCK=n ENABLE=0|1 turns a dock's switch off or on (saved)")
        g.register_command("INDX_DOCK_SENSORS_TEST", self.cmd_TEST, desc="Dock sensors test: SECONDS= (60) of live readings while you lift each tool out of its dock and put it back. Moves: nothing")
        g.register_command("_INDX_DSENS_PARK", self.cmd_PARK, desc="Inner - dock sensors: the park cross-check (TOOL= LC= LC_G= CHANGE=)")
        g.register_command("_INDX_DSENS_PICKUP", self.cmd_PICKUP, desc="Inner - dock sensors: the pickup cross-check (TOOL= LC= LC_G=)")
        g.register_command("_INDX_DSENS_BEFORE", self.cmd_BEFORE, desc="Inner - dock sensors: the check before a tool change moves (TOOL= TEMP=)")
        g.register_command("_INDX_DSENS_PRINT", self.cmd_PRINT, desc="Inner - dock sensors: the print start check (TOOLS=)")
        g.register_command("_INDX_DSENS_WATCH", self.cmd_WATCH, desc="Inner - dock sensors: the print watch found a docked tool out (DOCK=)")
        g.register_command("_INDX_DSENS_HOLD", self.cmd_HOLD, desc="Inner - dock sensors: a dock check holds the tool change (VALUE=0|1)")
        self.severity_cmd = False

    # ---- Klipper hooks -------------------------------------------------

    def _connect(self):
        for d in self.docks.values():
            if d.kind == "object":
                d.obj = self.printer.lookup_object(d.source, None)
                if d.obj is None or not hasattr(d.obj, "get_status"):
                    raise self.printer.config_error("[indx_dock_sensor]: t%d: %s has no state to read" % (d.index, d.source))
        for m in self.mcu_names:
            self.mcus[m] = self.printer.lookup_object("mcu" if m == "mcu" else "mcu " + m, None)
        # INDX_SET_SEVERITY belongs to the extension API: [indx_api]
        # registers it and routes the dock checks here through set_severity().
        # Only without it does this module register its own
        if self.printer.lookup_object("indx_api", None) is not None:
            logging.info("indx_dock_sensor: INDX_SET_SEVERITY is indx_api's")
        else:
            try:
                self.gcode.register_command("INDX_SET_SEVERITY", self.cmd_SET_SEVERITY,
                                            desc="Set a check's severity: CHECK=<name> LEVEL=pause|warn (dock sensor checks; the load cell checks always pause). Logged in the support log")
                self.severity_cmd = True
            except Exception:
                logging.info("indx_dock_sensor: INDX_SET_SEVERITY is registered elsewhere")
        sv = self._saved()
        off = sv.get("indx_dock_sensor_off", [])
        try:
            self.user_off = set(int(x) for x in off)
        except Exception:
            self.user_off = set()

    def _ready(self):
        self.ready = True
        now = self.reactor.monotonic()
        self.quiet_t = now
        self.timer = self.reactor.register_timer(self._poll_timer, now + self.poll_s)
        self.reactor.register_timer(reactor_safe(self.printer, "indx_dock_sensor: boot scan", self._boot_scan,
                                                 self.reactor.NEVER), now + self.boot_delay_s)
        defaults = {c: l for c, l in self.severity.items() if l != "pause"}
        self._log("dock_sensor", "dock sensors: %d docks (%s)" % (len(self.docks), ", ".join("T%d %s" % (i, self.docks[i].source) for i in sorted(self.docks))),
                  force=True, docks=sorted(self.docks), severity=dict(self.severity), off=sorted(self.user_off))
        if defaults:
            self._log("severity", "dock check severity from the config: %s" % ", ".join("%s %s" % kv for kv in sorted(defaults.items())),
                      level="warning", force=True, source="config", severity=dict(self.severity))

    def _shutdown(self):
        self.ready = False

    def _button_cb(self, d):
        want = 1 if self.present_when == "pressed" else 0

        def cb(eventtime, state):
            raw = bool(state) == bool(want)
            if raw != d.raw:
                d.raw = raw
                d.raw_t = eventtime
                d.stale = False
                d.flips.append(eventtime)
        return cb

    # ---- state readers (INDX macros and saved variables) ---------------

    def _saved(self):
        sv = self.printer.lookup_object("save_variables", None)
        return getattr(sv, "allVariables", {}) if sv is not None else {}

    def _macro_var(self, macro, var, default=None):
        m = self.printer.lookup_object("gcode_macro " + macro, None)
        if m is None:
            return default
        return getattr(m, "variables", {}).get(var, default)

    def _active(self):
        try:
            return int(self._saved().get("active_tool", -1))
        except Exception:
            return -1

    def _tool_count(self):
        try:
            return int(self._macro_var("TOOL_POSITIONS", "tool_count", 0))
        except Exception:
            return 0

    def _print_state(self, eventtime):
        ps = self.printer.lookup_object("print_stats", None)
        if ps is None:
            return "standby"
        try:
            return ps.get_status(eventtime).get("state", "standby")
        except Exception:
            return "standby"

    def _busy(self):
        try:
            # a tool change or G28 running, or INDX holding the print (a failed
            # pickup may have left a tool half out of its dock: the hold says so)
            return bool(int(self._macro_var("_TOOLCHANGE_VARS", "change_busy", 0) or 0)
                        or int(self._macro_var("_TOOLCHANGE_VARS", "homing_busy", 0) or 0)
                        or int(self._saved().get("tc_busy", 0) or 0) or self.in_read
                        or int(self._macro_var("_PICKUP_SEAT_FAIL", "held", 0) or 0)
                        or int(self._macro_var("PRIME_GRID", "held", 0) or 0))
        except Exception:
            return True

    def _mcu_up(self, name, eventtime):
        m = self.mcus.get(name)
        if m is None:
            return False
        if getattr(m, "non_critical_disconnected", False):
            return False
        try:
            st = m.get_status(eventtime)
            if st.get("non_critical_disconnected"):
                return False
        except Exception:
            pass
        try:
            if m.is_shutdown():
                return False
        except Exception:
            pass
        return True

    def _usable(self, i):
        """Why dock i cannot be read (UNUSED, OFF, NONE, UNAVAILABLE), or None."""
        if i >= self._tool_count():
            return UNUSED
        if i not in self.docks:
            return NONE
        if i in self.user_off:
            return OFF
        d = self.docks[i]
        if not d.available or d.raw is None or d.stale:
            return UNAVAILABLE
        return None

    def dock_present(self, i):
        """For printer.indx_api (stage 1): True, False, or None (no usable sensor)."""
        if self._usable(i) is not None:
            return None
        return self.docks[i].stable

    # ---- the poll: debounce, MCU dropouts, the watch -------------------

    def _poll_timer(self, eventtime):
        try:
            self._poll(eventtime)
        except Exception:
            logging.exception("indx_dock_sensor: poll")
        return eventtime + self.poll_s

    def _poll(self, now):
        if not self.ready:
            return
        # the print and the quiet state (no change, no homing)
        st = self._print_state(now)
        if st != self.print_state:
            if st == "printing" and self.print_state not in ("printing", "paused"):
                self._print_started(now)
            if st == "printing":
                self.print_t = now
            if st not in ("printing", "paused"):
                self.hold = False
                self.print_tools = None
                self.absent_ok = set()
            self.print_state = st
        quiet = not self._busy()
        if quiet and not self.quiet:
            self.quiet_t = now
        self.quiet = quiet
        # MCUs
        for m in self.mcu_names:
            up = self._mcu_up(m, now)
            if up != self.mcu_ok[m]:
                self.mcu_ok[m] = up
                if self.scanned:
                    self._mcu_changed(m, up)
        # docks
        for d in self.docks.values():
            if not self.mcu_ok.get(d.mcu):
                if d.available:
                    d.available = False
                    d.stable = None
                continue
            if not d.available:
                d.available = True
                d.stable = None
                d.raw_t = now
                d.watch_fired = False
                if d.seen:
                    # Back after a dropout. Klipper's buttons report changes
                    # only, so a switch that changed while its MCU was gone
                    # may still show the old state: not trusted until it
                    # changes (a tool change through that dock) or Klipper
                    # restarts. The load cell carries that dock until then.
                    d.stale = True
                else:
                    d.seen = True
                    if d.kind == "pin" and d.raw is None:
                        # no report yet: the MCU reports a pin only once it
                        # differs from 0, so it reads 0 (not pressed)
                        d.raw = self.present_when == "released"
            if d.kind == "object":
                raw = self._object_present(d, now)
                if raw != d.raw:
                    d.raw = raw
                    d.raw_t = now
                    d.stale = False
                    d.flips.append(now)
            if d.stale:
                continue
            if d.raw is not None and d.raw != d.stable and now - d.raw_t >= self.debounce_s:
                prev = d.stable
                d.stable = d.raw
                d.stable_t = d.raw_t
                self._stable_changed(d, prev, now)
            self._bounce(d, now)
            self._watch(d, now)

    def _object_present(self, d, now):
        try:
            state = str(d.obj.get_status(now).get("state", "")).upper()
        except Exception:
            return None
        if state not in ("PRESSED", "RELEASED"):
            return None
        return (state == "PRESSED") == (self.present_when == "pressed")

    def _stable_changed(self, d, prev, now):
        if self.test is not None:
            self.test["seen"].setdefault(d.index, set()).add(d.stable)
            self.gcode.respond_info("INDX dock T%d: %s" % (d.index, "tool in" if d.stable else "tool out"))
        if prev is None:
            return
        if d.stable:
            d.watch_fired = False
        self._fire_dock_state(d.index, d.stable, quiet=self.quiet and self.test is None)

    def _fire_dock_state(self, dock, present, quiet=False):
        """The dock_state event (extension API section 3): DOCK, PRESENT.
        Called from the poll (a reactor timer): with [indx_api] it goes
        through indx_api.post(), INDX's event delivery (held inside a tool
        change, else on the gcode stream to the indx:dock_state handlers and
        the on_dock_state macros); without it, the Klipper event
        indx:dock_state directly. A console line outside tool changes."""
        params = {"DOCK": dock, "PRESENT": 1 if present else 0}
        api = self.printer.lookup_object("indx_api", None)
        post = getattr(api, "post", None) if api is not None else None
        if post is not None:
            try:
                post("dock_state", params)
            except Exception:
                logging.exception("indx_dock_sensor: dock_state through indx_api")
        else:
            self.printer.send_event("indx:dock_state", params)
        if quiet and dock < self._tool_count():
            self.gcode.respond_info("INDX dock T%d: %s" % (dock, "tool in" if present else "tool out"))

    def _bounce(self, d, now):
        # a switch that keeps changing with no tool change running: say so
        # (once per BOUNCE_QUIET), never a stop on its own
        if not self.quiet:
            return
        n = sum(1 for t in d.flips if now - t <= BOUNCE_WINDOW and t >= self.quiet_t)
        if n >= BOUNCE_COUNT and now - d.bounce_said > BOUNCE_QUIET:
            d.bounce_said = now
            msg = "The T%d dock switch changed %d times in a minute with no tool change running: check its wiring and its mount. It does not stop anything on its own." % (d.index, n)
            self._log("dock_bounce", msg, level="warning", force=True, dock=d.index, flips=n)
            self._run_later('RESPOND TYPE=error MSG="INDX ! %s"\n_INDX_NOTE LEVEL=warn TITLE="T%d dock switch" MSG="%s"' % (clean(msg), d.index, clean(msg)))

    def _expected_present(self, i):
        return (i < self._tool_count() and i in self.docks and i not in self.user_off
                and i != self._active() and i not in self.absent_ok)

    def _watch(self, d, now):
        if d.stable is not False or d.watch_fired or self.hold:
            return
        if self.print_state != "printing" or not self.quiet:
            return
        if not self._expected_present(d.index) or self._usable(d.index) is not None:
            return
        since = max(d.stable_t, self.quiet_t, self.print_t)
        if now - since < self.watch_s:
            return
        d.watch_fired = True
        self._run_later("_INDX_DSENS_WATCH DOCK=%d\n_INDX_DSENS_VERDICT" % d.index)

    def _run_later(self, script):
        def run(eventtime):
            try:
                self.gcode.run_script(script)
            except Exception:
                logging.exception("indx_dock_sensor: %s", script.split("\n")[0])
        self.reactor.register_callback(run)

    def _mcu_changed(self, m, up):
        docks = sorted(d.index for d in self.docks.values() if d.mcu == m)
        names = ", ".join("T%d" % i for i in docks)
        if up:
            msg = "The dock sensor MCU %s is back: the switches of %s are read again, each one after it changes (a tool change through that dock), or all after a Klipper restart. Until then the load cell carries them." % (m, names)
            self._log("dock_mcu", msg, force=True, mcu=m, up=1, docks=docks)
            self._run_later('RESPOND MSG="INDX > %s"' % clean(msg))
        else:
            msg = "The dock sensor MCU %s is not connected: %s fall back to the load cell alone (park and seat checks as without dock sensors) until it is back." % (m, names)
            self._log("dock_mcu", msg, level="warning", force=True, mcu=m, up=0, docks=docks)
            self._run_later('RESPOND TYPE=error MSG="INDX ! %s"\n_INDX_NOTE LEVEL=warn TITLE="Dock sensors offline" MSG="%s"' % (clean(msg), clean(msg)))
        self.mcu_said[m] = up

    def _print_started(self, now):
        # docks already empty when a print starts: the print start check
        # (INDX_PRINT_START) sorts them into used (stop) and not used (fine);
        # without it they are left out of the watch, and a tool change to one
        # still stops in the check before it moves
        self.absent_ok = set(i for i, d in self.docks.items()
                             if d.stable is False and i != self._active() and i < self._tool_count())

    def _boot_scan(self, eventtime):
        self._poll(eventtime)
        self.scanned = True
        act = self._active()
        n = self._tool_count()
        rows, finds = [], []
        # Wiring hint: a pull-up pin without inversion and present_when=pressed
        # will never fire the pressed callback (low pin = state 0 = not pressed).
        # The correct pin spelling for this wiring is "^!" (pull-up + invert).
        if self.present_when == "pressed":
            for d in self.docks.values():
                if d.kind == "pin":
                    p = str(d.source).strip()
                    has_pullup = "^" in p.lstrip("~")
                    has_invert = "!" in p
                    if has_pullup and not has_invert:
                        finds.append(
                            "T%d dock pin %s has a pull-up (^) but no inversion (!): "
                            "with present_when=pressed the switch will never read as "
                            "present; use ^! to also invert the pin" % (d.index, p))
        for m in self.mcu_names:
            self.mcu_said[m] = self.mcu_ok[m]
            if not self.mcu_ok[m]:
                docks = ", ".join("T%d" % d.index for d in self.docks.values() if d.mcu == m)
                finds.append("the dock sensor MCU %s is not connected: %s fall back to the load cell alone until it is" % (m, docks))
        for i in sorted(self.docks):
            d = self.docks[i]
            why = self._usable(i)
            if why == UNUSED:
                rows.append("T%d unused (no tool in the library)" % i)
            elif why == OFF:
                rows.append("T%d off" % i)
            elif why == UNAVAILABLE:
                rows.append("T%d not readable" % i)
            elif i == act:
                rows.append("T%d on the head (dock %s)" % (i, "empty" if d.raw is False else "reads a tool"))
                if d.raw:
                    finds.append("INDX has T%d on the head but the T%d dock switch reads a tool: check the head and the dock (a tool change stops before it parks into an occupied dock)" % (i, i))
            else:
                rows.append("T%d %s" % (i, "in its dock" if d.raw else "empty"))
                if not d.raw:
                    finds.append("the T%d dock switch reads empty, but the tool library has a tool there and INDX does not have it on the head: put T%d in its dock, or turn its switch off (INDX_DOCK_SENSORS DOCK=%d ENABLE=0)" % (i, i, i))
        no_sw = [i for i in range(n) if i not in self.docks]
        if no_sw:
            rows.append("no switch: %s (load cell only)" % ", ".join("T%d" % i for i in no_sw))
        self._log("dock_scan", "dock sensors at start: " + "; ".join(rows), level="warning" if finds else "info", force=True,
                  rows=rows, findings=finds)
        script = 'RESPOND MSG="INDX > Dock sensors: %s"' % clean(", ".join(rows))
        for f in finds:
            script += '\nRESPOND TYPE=error MSG="INDX ! Dock sensors: %s."' % clean(f)
        if finds:
            script += '\n_INDX_NOTE LEVEL=warn TITLE="Dock sensors" MSG="%s"' % clean("; ".join(finds))
        self._run_later(script)
        return self.reactor.NEVER

    # ---- reads -----------------------------------------------------------

    def _read(self, docks):
        """A stable read of each dock: the state unchanged for stable_ms
        (waiting for it up to read_timeout_ms). Returns {dock: result}."""
        res = {}
        start = self.reactor.monotonic()
        deadline = start + self.read_timeout_s
        while True:
            now = self.reactor.monotonic()
            self._poll(now)
            pending = []
            for i in docks:
                if i in res:
                    continue
                why = self._usable(i)
                if why is not None:
                    res[i] = why
                    continue
                d = self.docks[i]
                if now - d.raw_t >= self.stable_s:
                    res[i] = PRESENT if d.raw else EMPTY
                else:
                    pending.append(i)
            if not pending:
                return res
            if now >= deadline:
                for i in pending:
                    res[i] = UNSTABLE
                return res
            self.reactor.pause(now + self.poll_s)

    def _check(self, expect, wait_moves=False):
        """expect: {dock: PRESENT|EMPTY}. Reads every dock, reads the wrong
        ones again recheck_ms later. Returns {dock: (decision, first, second)}."""
        if wait_moves:
            self.printer.lookup_object("toolhead").wait_moves()
        self.in_read = True
        try:
            first = self._read(sorted(expect))
            out = {}
            again = []
            for i, e in expect.items():
                dec = decide(e, first[i])
                if dec == "recheck":
                    again.append(i)
                else:
                    out[i] = (dec, first[i], None)
            if again:
                self.reactor.pause(self.reactor.monotonic() + self.recheck_s)
                second = self._read(sorted(again))
                for i in again:
                    out[i] = (decide(expect[i], first[i], second[i]), first[i], second[i])
            return out
        finally:
            self.in_read = False

    def _verdict(self, check, result, msg="", title="", lcd="", redo="", docks=None, **extra):
        self.verdict = {"check": check, "result": result, "msg": clean(msg), "title": clean(title), "lcd": clean(lcd)[:40],
                        "redo": redo, "docks": docks or [], "at": self.reactor.monotonic()}
        if result != "ok" or extra.get("note"):
            level = {"stop": "error", "unstable": "warning"}.get(result, "info")
            self._log("dock_check", "%s %s: %s" % (check, result, msg or "-"), level=level, force=result in ("stop", "unstable"),
                      check=check, result=result, docks=docks or [], severity=self.severity.get(check), **extra)

    @staticmethod
    def _twice(first, second):
        return "%s, and again %s" % (first, second) if second else first

    def _skipped(self, out):
        return dict((i, r[1]) for i, r in out.items() if r[0] == "skip")

    def _unstable_note(self, check, out, what):
        bad = [i for i, r in out.items() if r[0] == "unstable"]
        for i in out:
            d = self.docks.get(i)
            if d is not None:
                d.unstable_run = d.unstable_run + 1 if i in bad else 0
        if not bad:
            return None
        names = ", ".join("T%d" % i for i in bad)
        runs = max(self.docks[i].unstable_run for i in bad if i in self.docks)
        return ("The %s dock switch did not hold still for %d ms within %d ms %s: not used for this check (%s).%s"
                % (names, int(self.stable_s * 1000), int(self.read_timeout_s * 1000), what, "the load cell decides" if check in ("dock_park", "dock_pickup") else "no stop on a switch alone",
                   (" %d checks in a row: check the switch and its mount." % runs) if runs >= 3 else " Check the switch if this repeats."))

    # ---- the checks --------------------------------------------------------

    def cmd_PARK(self, gcmd):
        t = gcmd.get_int("TOOL")
        lc = gcmd.get_int("LC", 0)
        lc_g = gcmd.get_float("LC_G", None)
        change = gcmd.get_int("CHANGE", 0)
        out = self._check({t: PRESENT}, wait_moves=True)
        dec, r1, r2 = out[t]
        redo = self._redo() if change else ""
        lc_txt = ("the load cell park check passed (%+.0f g: the tool left the head)" % lc_g if lc_g is not None else "the load cell park check passed") if lc else "the park was not checked by the load cell (race mode, or no load cell)"
        if dec == "stop":
            self._verdict("dock_park", "stop",
                          "T%d park: %s, but the T%d dock switch reads empty (%s, %d ms apart, after the release and a settle). T%d may have fallen or hang half out of its dock. The head is empty at the clearance line. Look at the T%d dock and put T%d in it. A faulty switch: INDX_DOCK_SENSORS DOCK=%d ENABLE=0." % (t, lc_txt, t, self._twice(r1, r2), int(self.recheck_s * 1000), t, t, t, t),
                          title="T%d not in its dock after the park" % t, lcd="T%d not in its dock: check it" % t, redo=redo, docks=[t],
                          lc=lc, lc_g=lc_g, first=r1, second=r2)
        elif dec == "unstable":
            self._verdict("dock_park", "unstable", self._unstable_note("dock_park", out, "after the T%d park" % t), docks=[t], lc=lc, first=r1, second=r2)
        elif dec == "skip":
            self._verdict("dock_park", "skip", "T%d park: dock switch %s, load cell only" % (t, r1), docks=[t], read=r1)
        else:
            self._unstable_note("dock_park", out, "")
            self._verdict("dock_park", "ok", "T%d park: dock reads the tool %s" % (t, "at the second read" if dec == "late" else "present"), docks=[t], note=dec == "late", first=r1, second=r2)

    def cmd_PICKUP(self, gcmd):
        t = gcmd.get_int("TOOL")
        lc = gcmd.get_int("LC", 0)
        lc_g = gcmd.get_float("LC_G", None)
        out = self._check({t: EMPTY}, wait_moves=True)
        dec, r1, r2 = out[t]
        lc_txt = ("the seat check passed (%+.0f g against the empty head)" % lc_g if lc_g is not None else "the seat check passed") if lc else "the seat was not checked (race mode)"
        if dec == "stop":
            self._verdict("dock_pickup", "stop",
                          "T%d pickup: %s, but the T%d dock switch still reads a tool (%s, %d ms apart). A stuck switch, dock switches wired to the wrong docks, or something else in the dock%s. T%d is recorded on the head. Check the head and the T%d dock. A faulty switch: INDX_DOCK_SENSORS DOCK=%d ENABLE=0." % (t, lc_txt, t, self._twice(r1, r2), int(self.recheck_s * 1000), "" if lc else ", or the tool is still in it", t, t, t),
                          title="T%d dock still reads a tool after the pickup" % t, lcd="T%d dock still full: check" % t, redo=self._redo(), docks=[t],
                          lc=lc, lc_g=lc_g, first=r1, second=r2)
        elif dec == "unstable":
            self._verdict("dock_pickup", "unstable", self._unstable_note("dock_pickup", out, "after the T%d pickup" % t), docks=[t], lc=lc, first=r1, second=r2)
        elif dec == "skip":
            self._verdict("dock_pickup", "skip", "T%d pickup: dock switch %s, load cell only" % (t, r1), docks=[t], read=r1)
        else:
            self._unstable_note("dock_pickup", out, "")
            self._verdict("dock_pickup", "ok", "T%d pickup: dock reads empty%s" % (t, " at the second read" if dec == "late" else ""), docks=[t], note=dec == "late", first=r1, second=r2)

    def _redo(self):
        c = self.change
        if not c:
            return ""
        return "_INDX_CHANGE_TOOL TOOL=%d TEMP=%s" % (c["tool"], c["temp"])

    def _docks_check(self, check, t, temp=None):
        """Before a change (t the next tool) or a print (t None, the print's
        tools in self.print_tools): the docks that must hold a tool, and the
        dock of the tool on the head that must be empty."""
        act = self._active()
        n = self._tool_count()
        expect = {}
        if t is not None and 0 <= t < n:
            expect[t] = PRESENT
        for i in (self.print_tools or []):
            if 0 <= i < n and i != act:
                expect.setdefault(i, PRESENT)
        if 0 <= act < n:
            expect[act] = EMPTY
        out = self._check(expect) if expect else {}
        stops = dict((i, r) for i, r in out.items() if r[0] == "stop")
        parts = []
        for i in sorted(stops):
            r = stops[i]
            if expect[i] == EMPTY:
                parts.append("INDX has T%d on the head, but the T%d dock switch reads a tool in the dock (%s), so a park would drive T%d into an occupied dock" % (i, i, self._twice(r[1], r[2]), i))
            else:
                parts.append("T%d is not in its dock: its switch reads empty (%s)" % (i, self._twice(r[1], r[2])))
        return out, stops, parts

    def cmd_BEFORE(self, gcmd):
        t = gcmd.get_int("TOOL")
        temp = gcmd.get("TEMP", "-1")
        # a new change: an earlier hold is over, and this is the change a hold would redo
        self.hold = False
        self.change = {"tool": t, "temp": temp}
        if self._active() == t:
            self._verdict("dock_before_change", "ok", "T%d already on the head" % t, docks=[])
            return
        out, stops, parts = self._docks_check("dock_before_change", t, temp)
        if stops:
            self._verdict("dock_before_change", "stop",
                          "Tool change to T%d: %s. Nothing moved (%d ms between the two readings). Put the tools where INDX has them. A faulty switch: INDX_DOCK_SENSORS DOCK=n ENABLE=0." % (t, "; ".join(parts), int(self.recheck_s * 1000)),
                          title="Tool change to T%d stopped by a dock sensor" % t, lcd="Dock check: T%d change stopped" % t, redo=self._redo(), docks=sorted(stops),
                          reads=dict((str(i), [r[1], r[2]]) for i, r in out.items()))
            return
        note = self._unstable_note("dock_before_change", out, "before the change to T%d" % t)
        if note:
            self._verdict("dock_before_change", "unstable", note, docks=[i for i, r in out.items() if r[0] == "unstable"])
            return
        skipped = self._skipped(out)
        self._verdict("dock_before_change", "skip" if skipped and len(skipped) == len(out) else "ok",
                      "before the change to T%d%s" % (t, (": not read " + ", ".join("T%s %s" % kv for kv in sorted(skipped.items()))) if skipped else ""),
                      docks=sorted(out), note=any(r[0] == "late" for r in out.values()))

    def cmd_PRINT(self, gcmd):
        raw = gcmd.get("TOOLS", "")
        tools = []
        for s in raw.replace(" ", "").split(","):
            if s.strip().lstrip("-").isdigit() and int(s) >= 0:
                tools.append(int(s))
        # the print state first: a print that just started resets the
        # print's dock lists, and this command sets them
        self._poll(self.reactor.monotonic())
        self.print_tools = sorted(set(tools))
        n = self._tool_count()
        act = self._active()
        out, stops, parts = self._docks_check("dock_before_print", None)
        # docks in the library, empty, not used by this print: fine, left out of the watch
        idle = [i for i in range(n) if i not in self.print_tools and i != act and self._usable(i) is None and self.docks[i].stable is False]
        self.absent_ok = set(idle)
        if stops:
            self._verdict("dock_before_print", "stop",
                          "Print start: %s. Nothing has heated or moved. Put the tools where INDX has them, then start the print again. A faulty switch: INDX_DOCK_SENSORS DOCK=n ENABLE=0." % "; ".join(parts),
                          title="Print stopped by a dock sensor", lcd="Dock check: print stopped", docks=sorted(stops),
                          tools=self.print_tools, reads=dict((str(i), [r[1], r[2]]) for i, r in out.items()))
            return
        note = self._unstable_note("dock_before_print", out, "at the print start")
        msg = "print start: docks %s" % (", ".join("T%d %s" % (i, r[1]) for i, r in sorted(out.items())) or "none to read")
        if idle:
            msg += "; empty and not used by this print: %s" % ", ".join("T%d" % i for i in idle)
        if note:
            self._verdict("dock_before_print", "unstable", note, docks=sorted(out), tools=self.print_tools)
        else:
            self._verdict("dock_before_print", "ok", msg, docks=sorted(out), note=bool(idle) or any(r[0] == "skip" for r in out.values()), tools=self.print_tools)

    def cmd_WATCH(self, gcmd):
        i = gcmd.get_int("DOCK")
        d = self.docks.get(i)
        now = self.reactor.monotonic()
        self._poll(now)
        # still out, still printing, still no change: otherwise nothing to do
        # (a change since then checked the docks before it moved)
        if (d is None or d.stable is not False or self.print_state != "printing" or self._busy() or self.hold
                or not self._expected_present(i)):
            self._verdict("dock_watch", "ok", "T%d watch: no longer applies" % i, docks=[i])
            return
        self._verdict("dock_watch", "stop",
                      "T%d left its dock during the print with no tool change running (its switch reads empty for %.1f s). It may have been knocked out. Put T%d back in its dock and check it, then RESUME. A faulty switch: INDX_DOCK_SENSORS DOCK=%d ENABLE=0." % (i, now - d.stable_t, i, i),
                      title="T%d left its dock" % i, lcd="T%d left its dock" % i, docks=[i], out_s=round(now - d.stable_t, 2))

    def cmd_HOLD(self, gcmd):
        self.hold = bool(gcmd.get_int("VALUE", 1))

    # ---- user commands -------------------------------------------------------

    def _report(self, now):
        act = self._active()
        rows = []
        n = max([self._tool_count()] + [i + 1 for i in self.docks])
        for i in range(n):
            why = self._usable(i)
            d = self.docks.get(i)
            if why == NONE:
                state = "no switch (load cell only)"
            elif why == UNUSED:
                state = "unused (no tool in the library)"
            elif why == OFF:
                state = "switch off (INDX_DOCK_SENSORS DOCK=%d ENABLE=1)" % i
            elif why == UNAVAILABLE:
                state = "not readable (MCU %s %s)" % (d.mcu, "connected, no reading yet" if self.mcu_ok.get(d.mcu) else "not connected")
            else:
                state = ("tool in its dock" if d.stable else "empty") + (" (T%d on the head)" % i if i == act else "")
                if d.raw != d.stable:
                    state += ", changing"
            rows.append("T%d: %s%s" % (i, state, (" [%s]" % d.source) if d else ""))
        return rows

    def cmd_DOCK_SENSORS(self, gcmd):
        i = gcmd.get_int("DOCK", None)
        en = gcmd.get_int("ENABLE", None, minval=0, maxval=1)
        if i is not None and en is not None:
            if i not in self.docks:
                raise gcmd.error("INDX_DOCK_SENSORS: T%d has no dock switch configured" % i)
            if en:
                self.user_off.discard(i)
            else:
                self.user_off.add(i)
            self.gcode.run_script_from_command("SAVE_VARIABLE VARIABLE=indx_dock_sensor_off VALUE=\"%s\"" % sorted(self.user_off))
            st = self._print_state(self.reactor.monotonic())
            self._log("dock_sensor_off" if not en else "dock_sensor_on", "T%d dock switch turned %s%s" % (i, "on" if en else "off", " during a print" if st in ("printing", "paused") else ""),
                      level="info" if en else "warning", force=True, dock=i, enabled=en, state=st)
            gcmd.respond_info("INDX ok T%d dock switch %s. %s" % (i, "on" if en else "off", "Checked at every park and pickup again." if en else "That dock is checked by the load cell alone until you turn it on again (saved, also after a restart)."))
            return
        now = self.reactor.monotonic()
        self._poll(now)
        sev = ", ".join("%s %s" % kv for kv in sorted(self.severity.items()))
        gcmd.respond_info("INDX dock sensors (present when %s):\n%s\nSeverity: %s" % (self.present_when, "\n".join(self._report(now)), sev))

    def cmd_TEST(self, gcmd):
        secs = gcmd.get_int("SECONDS", 60, minval=10, maxval=600)
        if self._print_state(self.reactor.monotonic()) in ("printing", "paused"):
            raise gcmd.error("INDX_DOCK_SENSORS_TEST: not during a print")
        n = self._tool_count()
        want = [i for i in range(n) if self._usable(i) is None]
        if not want:
            raise gcmd.error("INDX_DOCK_SENSORS_TEST: no dock switch can be read now (see INDX_DOCK_SENSORS)")
        self.test = {"seen": {}, "want": want, "end": self.reactor.monotonic() + secs}
        gcmd.respond_info("INDX > Dock sensors test for %d s: lift each tool (%s) out of its dock and put it back, one at a time. Every change shows here. Nothing moves.\n%s" % (secs, ", ".join("T%d" % i for i in want), "\n".join(self._report(self.reactor.monotonic()))))
        self.reactor.register_timer(reactor_safe(self.printer, "indx_dock_sensor: test end", self._test_end,
                                                 self.reactor.NEVER), self.test["end"])

    def _test_end(self, eventtime):
        t = self.test
        self.test = None
        if t is None:
            return self.reactor.NEVER
        done = [i for i in t["want"] if t["seen"].get(i, set()) >= {True, False}]
        miss = [i for i in t["want"] if i not in done]
        self._log("dock_test", "dock sensor test: %d of %d docks seen out and back" % (len(done), len(t["want"])), force=True, done=done, missing=miss)
        if miss:
            script = 'RESPOND TYPE=error MSG="INDX ! Dock sensors test: no out and back seen for %s. Check those switches (wiring, present_when, the pin), then run INDX_DOCK_SENSORS_TEST again."' % ", ".join("T%d" % i for i in miss)
        else:
            script = 'RESPOND MSG="INDX ok Dock sensors test: every dock switch (%s) read the tool out and back."\nSAVE_VARIABLE VARIABLE=indx_dock_test VALUE=1' % ", ".join("T%d" % i for i in done)
        self._run_later(script)
        return self.reactor.NEVER

    # ---- severity ---------------------------------------------------------------

    def set_severity(self, check, level, source="command"):
        """Set a dock check's severity; the load cell checks are not settable.
        Returns the old level. Raises ValueError on an unknown check or level."""
        check = check.strip().lower()
        level = level.strip().lower()
        if check in LC_CHECKS:
            raise ValueError("%s is a load cell check: it always pauses and cannot be set (extensions and settings never weaken an INDX check)" % check)
        if check not in self.severity:
            raise ValueError("no check %s (dock sensor checks: %s)" % (check, ", ".join(CHECKS)))
        if level not in LEVELS:
            raise ValueError("LEVEL is pause or warn")
        old = self.severity[check]
        self.severity[check] = level
        st = self._print_state(self.reactor.monotonic())
        self._log("severity", "%s: %s -> %s (%s%s)" % (check, old, level, source, ", during a print" if st in ("printing", "paused") else ""),
                  level="warning" if level == "warn" else "info", force=True, check=check, old=old, new=level, source=source, state=st)
        return old

    def cmd_SET_SEVERITY(self, gcmd):
        check = gcmd.get("CHECK", None)
        level = gcmd.get("LEVEL", None)
        if not check or not level:
            gcmd.respond_info("INDX_SET_SEVERITY CHECK=<check> LEVEL=pause|warn. Now: %s. The load cell checks (%s) always pause." % (", ".join("%s %s" % kv for kv in sorted(self.severity.items())), ", ".join(LC_CHECKS)))
            return
        try:
            old = self.set_severity(check, level)
        except ValueError as e:
            raise gcmd.error("INDX_SET_SEVERITY: %s" % e)
        gcmd.respond_info("INDX ok %s: %s (was %s), until the next restart (severity_%s: in [indx_dock_sensor] keeps it). Recorded in the support log." % (check.lower(), level.lower(), old, check.lower()))

    # ---- support log -------------------------------------------------------------

    def _log(self, kind, text, level="info", force=False, **extra):
        clog = self.printer.lookup_object("indx_clog", None)
        if clog is not None and hasattr(clog, "log_event"):
            try:
                clog.log_event(kind, text, level=level, force=force, **extra)
            except Exception:
                logging.exception("indx_dock_sensor: support log")
        else:
            logging.info("INDX dock sensor %s: %s", kind, text)

    # ---- status --------------------------------------------------------------------

    def get_status(self, eventtime):
        # Built key by key, when a key is read (STATUS_KEYS): a tool change
        # reads hold and verdict, not every dock's table [EL-PY-032]
        return _Lazy(self, eventtime, STATUS_KEYS, _status_whole)

    def _status_present(self):
        n = max([self._tool_count()] + [i + 1 for i in self.docks])
        return [self.dock_present(i) for i in range(n)]

    def _status_docks(self):
        docks = {}
        for i in sorted(self.docks):
            d = self.docks[i]
            docks[str(i)] = {"source": d.source, "mcu": d.mcu, "available": d.available, "raw": d.raw, "present": d.stable,
                             "usable": self._usable(i) is None, "why": self._usable(i) or "", "enabled": i not in self.user_off}
        return docks


# printer.indx_dock_sensor, key by key, in the order the status always had [EL-PY-032]
STATUS_KEYS = {
    "name": lambda o, st: "dock sensors",
    "version": lambda o, st: "api2",
    "present": lambda o, st: o._status_present(),
    "docks": lambda o, st: o._status_docks(),
    "mcus": lambda o, st: dict(o.mcu_ok),
    "severity": lambda o, st: dict(o.severity),
    "verdict": lambda o, st: dict(o.verdict),
    "hold": lambda o, st: 1 if o.hold else 0,
    "print_tools": lambda o, st: o.print_tools,
    "off": lambda o, st: sorted(o.user_off),
    "testing": lambda o, st: o.test is not None,
    "setup": lambda o, st: {"key": "dock_sensors", "label": "Dock sensors", "cmd": "INDX_DOCK_SENSORS_TEST",
                            "needs": "[indx_dock_sensor] with a switch per dock", "moves": "nothing", "time": "about 1 min",
                            "hand": "lift each tool out of its dock and put it back, one at a time", "done": "indx_dock_test=1",
                            "todo": "Dock sensors: not tested yet (optional, INDX_DOCK_SENSORS_TEST)"},
}


def _status_whole(o, st):
    # every key at once, as STATUS_KEYS builds them (a client subscribed to
    # the whole status pays what get_status cost before);
    # tools/test_module_status.py holds the two the same
    return {k: fn(o, st) for k, fn in STATUS_KEYS.items()}


def load_config(config):
    return IndxDockSensor(config)
