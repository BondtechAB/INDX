# INDX heat watch: a soft stop on heater deviation, before verify_heater.
#
# verify_heater and the INDX toolboard heater's model check in Kalico
# (klippy/extras/indx/heater.py, max_model_error) shut Klipper down and the
# print is lost. This module watches the same heaters once a second and
# pauses first, through INDX's safe PAUSE (indx_api.py), with a console line,
# an INDX_NOTIFY and an INDX log entry. [EL-HEAT-001]
#
# Watched: every [extruder*] heater, and [heater_bed] with include_bed, only
# while its target is above 0 and once it has settled at that target (within
# verify_heater's hysteresis). A new target starts over. Not watched while
# Kalico calibrates the INDX heater model (max_model_error infinite). During a
# tool change or homing (change_busy / homing_busy) rule A rests and re-arms
# once the heater has settled again.
#
# Three rules, any one stops:
#   A. deviation: |temperature - target| above max_deviation for hold_s in a
#      row. With Kalico's MPC also |temperature - model| (its sensor
#      temperature). With the INDX heater's model only a reading above the
#      model: a model above the reading is rule M's, and a healthy printer
#      holds one of 15 to 36 C in a print (a filament or fan term that does
#      not fit), which stopped prints at 30 C. [EL-HEAT-003]
#   M. the INDX heater model's shutdown ahead: model - temperature above
#      max_model_error - MODEL_GUARD on one reading, settled or heating up,
#      in a tool change or not. From max_model_error - MODEL_MARGIN on a
#      settled heater in a print it warns once per print and stops nothing.
#      [EL-HEAT-003]
#   B. verify_heater's shutdown ahead: a copy of its error count (with the
#      heater's own verify_heater settings) reaches max_error within
#      stop_ahead_s at the present rate, on two readings in a row (one within
#      guard_s). Settled heaters only. [EL-HEAT-002]
#
# Heater off guard (heater_off_guard): after a stop, once the print is paused
# or none runs, a heater whose shutdown is within guard_s, or whose model gap
# is within MODEL_GUARD of max_model_error, gets target 0 (the state the
# shutdown would leave, without the shutdown). verify_heater and the model
# check keep running. [EL-HEAT-002]
#
# Settings: _INDX_HEAT_WATCH macro variables (indx_heat_watch.cfg), changed
# from Settings, Machine, Safety watches or with INDX_SETTING:
#   enabled (True), max_deviation (30 C), hold_s (3 s), include_bed (True)
#
# [indx_heat_watch] options (indx_heat_watch.cfg, rarely changed):
#   stop_ahead_s: 5.0        rule B horizon (s)
#   guard_s: 2.0             heater off this long before the shutdown (s)
#   heater_off_guard: True
#   use_model: True          rule M, and rule A on the MPC model
#
#   INDX_HEAT_WATCH                       each heater: state, verify_heater
#                                         settings, the race against it
#   INDX_HEAT_WATCH SIMULATE=<heater> DEV=<C>   test: rule A reads the heater
#       DEV off for hold_s + 3 s (the reading only; nothing heats or cools,
#       rule B and the heater off guard never see it). Settled heater only.
#
# Each heater's largest deviation and model gap while watched (from 2 C of
# its target on) go into the INDX log as a heat_watch event when a print ends.
# Every heat_watch event also carries the part fan's speed, the material on
# the head and the filament density and heat capacity in use (_context).
# [EL-DATA-013]
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
import logging
import re

INTERVAL = 1.0
EXTRUDER_RE = re.compile(r"^extruder\d*$")
# rule M warns this far short of the INDX heater model's own shutdown (C)
MODEL_MARGIN = 15.0
# rule M stops this far short of it, and after a stop the heater off guard
# sets the target to 0 there (the INDX heater resets its model to the reading
# while off)
MODEL_GUARD = 10.0
# verify_heater's defaults (Kalico klippy/extras/verify_heater.py)
VH_DEFAULTS = {"hysteresis": 5.0, "max_error": 120.0, "heating_gain": 2.0, "check_gain_time": 20.0}
SETTING_DEFAULTS = {"enabled": True, "max_deviation": 30.0, "hold_s": 3.0, "include_bed": True}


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


def _num(v, d):
    try:
        if isinstance(v, str):
            v = v.strip().strip('"').strip("'")
            if v.lower() in ("true", "false"):
                return 1.0 if v.lower() == "true" else 0.0
        return float(v)
    except (TypeError, ValueError):
        return d


class _Watch:
    """One heater's watch state (plain attributes, reused every tick)."""
    __slots__ = ("name", "heater", "bed", "hyst", "max_error", "gain", "gain_time",
                 "v_err", "v_approach", "v_starting", "v_goal_temp", "v_goal_time", "v_last_target",
                 "target", "settled", "armed", "over_since", "b_count", "m_count", "fired", "guarded",
                 "temp", "model", "dev", "sim_dev", "sim_until", "peak_dev", "peak_gap", "close",
                 "m_warned", "by_model")

    def __init__(self, name, heater, vh):
        self.name = name
        self.heater = heater
        self.bed = name == "heater_bed"
        self.hyst = vh["hysteresis"]
        self.max_error = vh["max_error"]
        self.gain = vh["heating_gain"]
        self.gain_time = vh["check_gain_time"]
        self.v_err = 0.0
        self.v_approach = False
        self.v_starting = False
        self.v_goal_temp = 0.0
        self.v_goal_time = 0.0
        self.v_last_target = 0.0
        self.target = 0.0
        self.settled = False      # reached the band at this target (rule B)
        self.armed = False        # settled and no tool change since (rule A)
        self.over_since = None
        self.b_count = 0
        self.m_count = 0
        self.fired = False
        self.guarded = False
        self.temp = 0.0
        self.model = None
        self.dev = 0.0
        self.sim_dev = 0.0
        self.sim_until = 0.0
        self.peak_dev = 0.0       # the largest |deviation| and |model gap| while
        self.peak_gap = 0.0       # watched, since the print started (beta data)
        self.close = False        # within 2 C of the target since arming (peaks only then)
        self.m_warned = False     # the model gap warning, once per print
        self.by_model = False     # rule A fired on the MPC model, not the target

    def verify_step(self, now, temp, target):
        """verify_heater's check_event on the same reading (Kalico): the
        error count it keeps. Never faults: only counts."""
        if temp >= target - self.hyst or target <= 0.0:
            self.v_approach = self.v_starting = False
            if temp <= target + self.hyst:
                self.v_err = 0.0
            self.v_last_target = target
            return
        self.v_err += (target - self.hyst) - temp
        if not self.v_approach:
            if target != self.v_last_target:
                self.v_approach = self.v_starting = True
                self.v_goal_temp = temp + self.gain
                self.v_goal_time = now + self.gain_time
        elif temp >= self.v_goal_temp:
            self.v_starting = False
            self.v_err = 0.0
            self.v_goal_temp = temp + self.gain
            self.v_goal_time = now + self.gain_time
        elif now >= self.v_goal_time:
            self.v_approach = False
        elif self.v_starting:
            self.v_goal_temp = min(self.v_goal_temp, temp + self.gain)

    def shutdown_in(self, temp, target):
        """Seconds until verify_heater's count reaches max_error at the
        present rate, None when it is not counting toward a fault (near the
        target, or approaching a new one)."""
        if target <= 0.0 or self.v_approach or target != self.v_last_target:
            return None
        inc = (target - self.hyst) - temp
        if inc <= 0.0:
            return None
        return max(0.0, (self.max_error - self.v_err) / inc)


class IndxHeatWatch:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        self.stop_ahead_s = config.getfloat("stop_ahead_s", 5.0, minval=2.0, maxval=30.0)
        self.guard_s = config.getfloat("guard_s", 2.0, minval=1.0, maxval=10.0)
        self.heater_off_guard = config.getboolean("heater_off_guard", True)
        self.use_model = config.getboolean("use_model", True)
        self.watches = []
        self.macro = None
        self.tcv = None
        self.print_stats = None
        self.timer = None
        self.last = None          # the last stop, for the status
        self.stops = 0
        self.last_state = None
        self.printer.register_event_handler("klippy:ready", self._ready)
        self.printer.register_event_handler("klippy:shutdown", self._shutdown)
        self.gcode.register_command("INDX_HEAT_WATCH", self.cmd_INDX_HEAT_WATCH,
                                    desc="Heater soft stop: each watched heater, its verify_heater settings and the race against it. SIMULATE=<heater> DEV=<C>: a test, the deviation check reads the heater DEV off for hold_s + 3 s (nothing heats or cools). Moves: nothing (the test pauses a running print)")

    # ---- setup ----
    def _vh(self, name):
        """The heater's verify_heater settings: the object's, else the config
        section's, else verify_heater's defaults."""
        vh = dict(VH_DEFAULTS)
        if name == "heater_bed":
            vh["check_gain_time"] = 60.0
        obj = self.printer.lookup_object("verify_heater " + name, None)
        sec = {}
        try:
            sec = self.printer.lookup_object("configfile").get_status(None)["settings"].get("verify_heater " + name, {}) or {}
        except Exception:
            sec = {}
        for k in vh:
            v = getattr(obj, k, None) if obj is not None else None
            if v is None:
                v = sec.get(k)
            vh[k] = _num(v, vh[k])
        return vh

    def _ready(self):
        self.macro = self.printer.lookup_object("gcode_macro _INDX_HEAT_WATCH", None)
        self.tcv = self.printer.lookup_object("gcode_macro _TOOLCHANGE_VARS", None)
        self.print_stats = self.printer.lookup_object("print_stats", None)
        pheaters = self.printer.lookup_object("heaters", None)
        names = []
        try:
            names = list(pheaters.get_all_heaters())
        except Exception:
            logging.exception("INDX heat watch: heater list")
        # A klippy reconnect during an active SIMULATE run cuts it short.
        now = self.reactor.monotonic()
        if any(w.sim_until > now for w in self.watches):
            self.gcode.respond_info(
                "INDX heat watch: a SIMULATE run was cut short by a klippy reconnect.")
        self.watches = []
        for full in names:
            name = full.split()[-1]
            if not (EXTRUDER_RE.match(name) or name == "heater_bed") or " " in full.strip():
                continue
            try:
                heater = pheaters.lookup_heater(name)
            except Exception:
                continue
            self.watches.append(_Watch(name, heater, self._vh(name)))
        if self.timer is None:
            self.timer = self.reactor.register_timer(self._tick, self.reactor.monotonic() + 2.0)

    def _shutdown(self):
        if self.timer is not None:
            self.reactor.update_timer(self.timer, self.reactor.NEVER)

    # ---- settings and states ----
    def _setting(self, key):
        d = SETTING_DEFAULTS[key]
        if self.macro is None:
            return d
        v = self.macro.variables.get(key, d)
        if isinstance(d, bool):
            return bool(_num(v, 1.0 if d else 0.0))
        return _num(v, d)

    def _busy(self):
        """A tool change or homing runs (INDX's own heater and fan states)."""
        if self.tcv is None:
            return False
        v = self.tcv.variables
        return bool(_num(v.get("change_busy", 0), 0) or _num(v.get("homing_busy", 0), 0))

    def _print_state(self, now):
        if self.print_stats is None:
            return ""
        try:
            return self.print_stats.get_status(now).get("state", "")
        except Exception:
            return ""

    def _fan_term_assumed(self):
        """The heater model's part fan term is the assumed one: indx_cal
        heater_pc is "" until INDX_CAL_FAN measured it (or no fan)."""
        try:
            sv = self.printer.lookup_object("save_variables", None)
            cal = sv.allVariables.get("indx_cal") if sv is not None else None
            return isinstance(cal, dict) and "heater_pc" in cal and cal["heater_pc"] == ""
        except Exception:
            return False

    def _filament_state(self):
        """(tool on the head, state) for the heater model's filament: state
        "unmeasured" (no saved t<n>_fil_hc, or one equal to a LOAD_FILAMENT
        preset's heat capacity, which is what a TYPE= or INDX_SET_MATERIAL
        saves), "measured" (any other saved value: LOAD_FILAMENT MEASURE=1 or
        SET_TOOL_FILAMENT), or "unknown" (no tool on the head, or the saved
        variables cannot be read). A measured value that equals a preset to
        six decimals is not a thing. [EL-HEAT-004]"""
        try:
            sv = self.printer.lookup_object("save_variables", None)
            svv = sv.allVariables if sv is not None else None
            if not isinstance(svv, dict):
                return None, "unknown"
            act = int(_num(svv.get("active_tool", -1), -1))
            if act < 0:
                return None, "unknown"
            hc = _num(svv.get("t%d_fil_hc" % act), 0.0)
            if hc <= 0.0:
                return act, "unmeasured"
            lf = self.printer.lookup_object("gcode_macro LOAD_FILAMENT", None)
            pre = getattr(lf, "variables", {}).get("filament_presets") if lf is not None else None
            if isinstance(pre, dict):
                for p in pre.values():
                    if isinstance(p, dict) and abs(_num(p.get("hc"), -1.0) - hc) < 1e-6:
                        return act, "unmeasured"
            return act, "measured"
        except Exception:
            return None, "unknown"

    def _context(self, now=None):
        """[EL-DATA-013] What the heater model's fan and filament terms work
        with at a heat_watch event, for the support log: fan, the part fan's
        speed (0..1; left out without a part fan), material, the material
        recorded for the tool on the head (t<n>_material), and the filament
        density and heat capacity in use with their product (fil_dhc, the
        one the model uses). The source of truth for those is the live heater
        model (fil_src live: what the model runs with now); when it cannot be
        read, the saved t<n>_fil_* that every pickup restores (fil_src saved).
        Read only at an event, from objects already loaded; never raises."""
        out = {}
        if now is None:
            now = self.reactor.monotonic()
        try:
            mach = self.printer.lookup_object("gcode_macro _INDX_MACHINE", None)
            mv = getattr(mach, "variables", {}) if mach is not None else {}
            if str(mv.get("part_cooling", "")) != "none":
                pf = str(mv.get("part_fan", "") or "").strip()
                fan = self.printer.lookup_object("fan_generic " + pf, None) if pf else None
                if fan is None:
                    fan = self.printer.lookup_object("fan", None)
                if fan is not None:
                    out["fan"] = round(float(fan.get_status(now).get("speed", 0.0)), 2)
        except Exception:
            pass
        act = -1
        svv = {}
        try:
            sv = self.printer.lookup_object("save_variables", None)
            svv = sv.allVariables if sv is not None else {}
            if not isinstance(svv, dict):
                svv = {}
            act = int(_num(svv.get("active_tool", -1), -1))
        except Exception:
            svv = {}
        if act >= 0:
            out["material"] = str(svv.get("t%d_material" % act) or "").strip()[:20]
        dens = hc = None
        try:
            p = self.printer.lookup_object("indx", None).heater.thermal_model.params
            dens, hc = float(p.filament_density), float(p.filament_heat_capacity)
            out["fil_src"] = "live"
        except Exception:
            if act >= 0 and ("t%d_fil_hc" % act) in svv:
                dens = _num(svv.get("t%d_fil_density" % act), 0.0)
                hc = _num(svv.get("t%d_fil_hc" % act), 0.0)
                out["fil_src"] = "saved"
        if dens is not None and hc is not None:
            out["fil_density"] = round(dens, 4)
            out["fil_hc"] = round(hc, 4)
            out["fil_dhc"] = round(dens * hc, 4)
        return out

    def _kind_advice(self):
        """On a printer with more than one nozzle kind (t<n>_cht, named by
        _INDX_HEAT_MODEL kinds), the tool on the head whose kind has no heater
        model of its own (heater_models: none stored, or kept from before
        another kind was measured): one sentence naming INDX_CAL_HEATER on
        it, else "". Text only, read at an event. [EL-UI-047]"""
        try:
            sv = self.printer.lookup_object("save_variables", None)
            svv = sv.allVariables if sv is not None else None
            hm = self.printer.lookup_object("gcode_macro _INDX_HEAT_MODEL", None)
            tp = self.printer.lookup_object("gcode_macro TOOL_POSITIONS", None)
            if not isinstance(svv, dict) or hm is None or tp is None:
                return ""
            kinds = list(hm.variables.get("kinds") or [])
            # the kind table's names [EL-HEAT-010]; macros from before it
            # had a names table
            table = hm.variables.get("kind_table")
            names = dict(hm.variables.get("names") or {})
            if isinstance(table, dict):
                names.update({k: e.get("name", k) for k, e in table.items() if isinstance(e, dict)})
            act = int(_num(svv.get("active_tool", -1), -1))
            if act < 0 or not kinds:
                return ""

            def kind(i):
                n = int(_num(svv.get("t%d_cht" % i, 0), 0))
                return kinds[n] if 0 <= n < len(kinds) else kinds[0]
            nh = tp.variables.get("no_heat_tools") or []
            present = {kind(i) for i in range(int(_num(tp.variables.get("tool_count", 0), 0))) if i not in nh}
            mine = kind(act)
            if len(present) < 2:
                return ""
            # its own model, measured on it with the kind it has [EL-HEAT-011]
            own = svv.get("t%d_heater_model" % act)
            if isinstance(own, dict) and own.get("kind", mine) == mine:
                return ""
            rec = svv.get("heater_models")
            e = rec.get(mine) if isinstance(rec, dict) else None
            if isinstance(e, dict) and int(_num(e.get("tool", -1), -1)) >= 0:
                return ""
            nm = names.get(mine, mine)
            return "T%d has a %s nozzle and no heater model measured on one: INDX_CAL_HEATER TOOL=%d measures it. " % (act, nm, act)
        except Exception:
            return ""

    def _fix(self, w):
        """The next step for a heater model that does not fit, from what is
        known: a nozzle kind without its own heater model on a mixed printer
        named first, then the tool's filament not measured, then the part fan
        term, else the hardware. Text only. [EL-HEAT-004]"""
        kind = self._kind_advice()
        tool, fil = self._filament_state()
        fan = self._fan_term_assumed()
        if fil != "measured":
            lf = ("LOAD_FILAMENT TOOL=%d MEASURE=1" % tool) if tool is not None else "LOAD_FILAMENT TOOL=<n> MEASURE=1 for the tool on the head"
            return "%sRun %s to measure the filament%s." % (kind, lf, ", and INDX_CAL_FAN to measure the part fan" if fan else "")
        if fan:
            return "%sThe filament is measured. Run INDX_CAL_FAN to measure the part fan." % kind
        if kind:
            return "%sThe filament and the part fan are measured." % kind
        return "The filament and the part fan are measured, so check the heater, its thermistor and the tool's coupling."

    def _gap_advice(self, w):
        """The advice after a stop on the model gap. A reading far below its
        target (a tool heating up slower than its model) gets the same
        advice: a filament or fan the model does not know is the usual
        cause there too, and the hardware is named once both are measured."""
        return self._fix(w)

    def _calibrating(self, heater):
        """INDX_CALIBRATE and the fan calibration of the INDX toolboard heater
        run: Kalico sets its max_model_error to infinity meanwhile."""
        ih = getattr(getattr(heater, "control", None), "indx_heater", None)
        if ih is None:
            return False
        try:
            return float(getattr(ih, "max_model_error", 0.0)) > 1e6
        except (TypeError, ValueError):
            return False

    def _model(self, heater):
        """(model temperature, its own shutdown limit) or (None, None).
        The INDX toolboard heater (Kalico klippy/extras/indx/heater.py,
        control HeaterControlIndx): its thermal model's nozzle temperature
        (thermal_model.temperature, not in the status) and max_model_error,
        the gap model - measured at which Kalico shuts down on any single
        report. Kalico's MPC (control_mpc): the model's sensor temperature
        (state_sensor_temp, control_stats.temp_sensor in the status), no
        shutdown of its own. PID, watermark: (None, None)."""
        ctl = getattr(heater, "control", None)
        ih = getattr(ctl, "indx_heater", None)
        if ih is not None:
            tm = getattr(ih, "thermal_model", None)
            try:
                if tm is None or not tm.is_valid():
                    return None, None
                lim = float(getattr(ih, "max_model_error", 0.0) or 0.0)
                return float(tm.temperature), (lim if 0.0 < lim < 1e6 else None)
            except Exception:
                return None, None
        v = getattr(ctl, "state_sensor_temp", None)
        if v is None:
            return None, None
        try:
            return float(v), None
        except (TypeError, ValueError):
            return None, None

    # ---- the watch ----
    def _tick(self, eventtime):
        try:
            self._check(eventtime)
        except Exception:
            logging.exception("INDX heat watch")
        return eventtime + INTERVAL

    def _check(self, now):
        enabled = self._setting("enabled")
        max_dev = self._setting("max_deviation")
        hold = self._setting("hold_s")
        bed_on = self._setting("include_bed")
        busy = self._busy()
        # a stop fires once per heater and target; a RESUME (paused ->
        # printing) or a new target lets it fire again
        state = self._print_state(now)
        resumed = state == "printing" and self.last_state not in ("printing", None)
        started = state == "printing" and self.last_state not in ("printing", "paused")
        if self.last_state in ("printing", "paused") and state not in ("printing", "paused"):
            self._log_peaks(state)
        self.last_state = state
        for w in self.watches:
            if started:
                # per print, also for a heater that is still off at its start
                w.peak_dev = w.peak_gap = 0.0
                w.m_warned = False
            temp, target = w.heater.get_temp(now)
            w.verify_step(now, temp, target)
            w.temp = temp
            if target != w.target:
                # a new target (heating up, cooling down, off): start over
                w.target = target
                w.settled = w.armed = w.fired = w.guarded = False
                w.over_since = None
                w.sim_until = 0.0
            if not enabled or target <= 0.0 or (w.bed and not bed_on) or self._calibrating(w.heater):
                w.settled = w.armed = False
                w.over_since = None
                w.b_count = w.m_count = 0
                continue
            if resumed:
                w.fired = w.guarded = False
            if abs(temp - target) <= w.hyst:
                w.settled = True
                if not busy:
                    w.armed = True
            if busy:
                w.armed = False
                w.over_since = None
                w.b_count = 0
            if not w.armed:
                w.close = False
            elif abs(temp - target) <= 2.0:
                w.close = True
            model, mlim = self._model(w.heater) if self.use_model else (None, None)
            # rule M: one reading within MODEL_GUARD of Kalico's limit, which
            # acts on one report too. Settled or heating up (the model can
            # run 50 C ahead while heating, and Kalico shut down on heat-ups
            # after a tool change), in a tool change or not [EL-HEAT-002].
            # Short of that a gap stops nothing: prints at 260 C held 35 to
            # 36 C with the nozzle on its target and were stopped at a line
            # of 35 C. A settled heater's gap past that line warns, once per
            # print [EL-HEAT-003]
            mwarn = (mlim - MODEL_MARGIN) if mlim is not None else None
            gap = (model - temp) if (mlim is not None and model is not None) else None
            fast = gap is not None and gap > mlim - MODEL_GUARD
            w.m_count = (w.m_count + 1) if fast else 0
            if fast and not w.fired:
                w.model = model
                w.dev = temp - target
                self._fire(w, now, "M", None, limit=mlim - MODEL_GUARD, mlim=mlim)
            elif (gap is not None and w.settled and not busy and gap > mwarn and not w.m_warned and not w.fired
                  and state == "printing"):
                w.m_warned = True
                self._warn_gap(w, gap, mlim)
            # rule B: verify_heater's shutdown ahead (settled heaters only):
            # two readings in a row, one when it is within guard_s
            ahead = w.shutdown_in(temp, target) if w.settled else None
            w.b_count = (w.b_count + 1) if (ahead is not None and ahead <= self.stop_ahead_s) else 0
            if w.b_count and (w.b_count >= 2 or ahead <= self.guard_s) and not w.fired:
                w.model = model
                w.dev = temp - target
                self._fire(w, now, "B", ahead)
            # the heater off guard only once the print is paused (or there
            # is no print): why in _guard
            if state != "printing":
                self._guard(w, temp, ahead, model, mlim)
            if not w.armed or w.fired:
                w.over_since = None
                continue
            # rule A: deviation from the target (or the MPC model) for hold_s
            t = temp + (w.sim_dev if now < w.sim_until else 0.0)
            dev = t - target
            if w.close and abs(dev) > w.peak_dev:
                w.peak_dev = abs(dev)
            if w.close and model is not None and abs(t - model) > w.peak_gap:
                w.peak_gap = abs(t - model)
            # the model: either way with MPC, which has no shutdown of its
            # own; with the INDX heater only a reading above its model (the
            # other way is rule M's, and Kalico's check does not see this one)
            by_model = model is not None and (abs(t - model) if mlim is None else t - model) > max_dev
            over = abs(dev) > max_dev or by_model
            if not over:
                w.over_since = None
                continue
            if w.over_since is None:
                w.over_since = now
            if now - w.over_since >= hold - 0.05:
                w.model = model
                w.dev = dev
                w.temp = t
                w.by_model = by_model and abs(dev) <= max_dev
                self._fire(w, now, "A", w.shutdown_in(temp, target), held=now - w.over_since, limit=max_dev)

    def _log_peaks(self, state):
        """One INDX log line per print: the largest deviation and model gap
        each heater showed while watched (the data for the margins)."""
        clog = self.printer.lookup_object("indx_clog", None)
        if clog is None or not hasattr(clog, "log_event") or not self.watches:
            return
        text = "print %s, largest while watched: %s" % (state or "ended", ", ".join(
            "%s %.1f C from the target, %.1f C from the model" % (w.name, w.peak_dev, w.peak_gap) for w in self.watches))
        try:
            clog.log_event("heat_watch", text, force=True,
                           peaks={w.name: [round(w.peak_dev, 1), round(w.peak_gap, 1)] for w in self.watches},
                           **self._context())
        except Exception:
            logging.exception("INDX heat watch: log")

    # ---- the stop ----
    def _fire(self, w, now, rule, ahead, held=None, limit=None, mlim=None):
        w.fired = True
        w.over_since = None
        state = self._print_state(now)
        if state == "printing":
            action = "print paused, the heater left as the pause leaves it"
        elif state == "paused":
            action = "the print is already paused"
        else:
            action = "no print to pause"
        model = (", model %.1f C" % w.model) if w.model is not None else ""
        if rule == "A" and w.by_model and w.model is not None:
            why = "%+.1f C off its heater model for %.0f s (limit %.0f C)" % (w.temp - w.model, held or 0.0, limit or 0.0)
        elif rule == "A":
            why = "%+.1f C off for %.0f s (limit %.0f C)" % (w.dev, held or 0.0, limit or 0.0)
        elif rule == "M":
            gap = (w.model or 0.0) - w.temp
            tail = "INDX stops it at a gap of %.0f C, before Kalico's own shutdown at %.0f C." % (limit or 0.0, mlim or 0.0)
            if w.target - w.temp > w.hyst:
                head = ("%s reads %.1f C, %.1f C below its target of %.0f C, and the heater model expects it %.1f C hotter "
                        "(%.1f C) for the power it is giving. The nozzle heats slower than its model expects."
                        % (w.name, w.temp, w.target - w.temp, w.target, gap, w.model or 0.0))
            else:
                head = ("%s reads %.1f C, %s its target of %.0f C, but the heater model expects it %.1f C hotter "
                        "(%.1f C) for the power it is giving. The model does not fit this filament or fan."
                        % (w.name, w.temp, "at" if abs(w.temp - w.target) <= w.hyst else "above", w.target, gap, w.model or 0.0))
            # the fix before the limits: the support log keeps 300 characters
            text = "INDX heat watch: %s %s %s %s" % (head, self._gap_advice(w), tail, action[0].upper() + action[1:] + ".")
        else:
            why = "%+.1f C off, Klipper's verify_heater would shut down in about %.0f s" % (w.dev, ahead or 0.0)
        if rule != "M":
            text = "INDX heat watch: %s at %.1f C, target %.0f C%s, %s: %s" % (w.name, w.temp, w.target, model, why, action)
        if rule == "A" and ahead is not None:
            text += " (verify_heater shutdown in about %.0f s at this rate)" % ahead
        self.stops += 1
        self.last = {"heater": w.name, "rule": rule, "temp": round(w.temp, 1), "target": w.target,
                     "model": None if w.model is None else round(w.model, 1), "dev": round(w.dev, 1),
                     "state": state, "text": text}
        logging.info(text)
        gcode = self.gcode
        clog = self.printer.lookup_object("indx_clog", None)
        if clog is not None and hasattr(clog, "log_event"):
            try:
                clog.log_event("heat_watch", text, level="error", force=True, heater=w.name, rule=rule,
                               temp=round(w.temp, 1), target=w.target,
                               model=None if w.model is None else round(w.model, 1), dev=round(w.dev, 1),
                               **self._context(now))
            except Exception:
                logging.exception("INDX heat watch: log")
        self.reactor.register_callback(lambda e: gcode.respond_raw("!! " + text))
        if state == "printing":
            self.reactor.register_callback(reactor_safe(self.printer, "INDX heat watch: pause",
                                                        lambda e, w=w: self._pause(e, w)))
        msg = text.replace("INDX heat watch: ", "").replace('"', "'").replace(";", ",").replace("#", "")
        self.reactor.register_callback(reactor_safe(self.printer, "INDX heat watch: notice", lambda e: gcode.run_script(
            'INDX_NOTIFY LEVEL=stop TITLE="Heater soft stop" MSG="%s"' % msg) if "INDX_NOTIFY" in gcode.ready_gcode_handlers else None))

    def _warn_gap(self, w, gap, mlim):
        """A model gap past rule M's warning line: one console line and one
        INDX log line per heater and print, nothing stops."""
        # under the 300 characters the INDX log keeps of a text. Which fix to
        # name comes from what is measured: the tool's filament, then the part
        # fan term [EL-HEAT-003]
        text = ("INDX heat watch: %s holds %.0f C but the heater model expects it %.1f C hotter. The print goes on; INDX "
                "pauses at %.0f C (Kalico shuts down at %.0f C). %s"
                % (w.name, w.target, gap, mlim - MODEL_GUARD, mlim, self._fix(w)))
        logging.info(text)
        clog = self.printer.lookup_object("indx_clog", None)
        if clog is not None and hasattr(clog, "log_event"):
            try:
                clog.log_event("heat_watch", text, level="warn", heater=w.name, rule="M-warn",
                               temp=round(w.temp, 1), target=w.target, gap=round(gap, 1), **self._context())
            except Exception:
                logging.exception("INDX heat watch: log")
        gcode = self.gcode
        self.reactor.register_callback(lambda e: gcode.respond_info("INDX ! " + text.replace("INDX heat watch: ", "Heat watch: ")))

    def _pause(self, eventtime, w=None):
        if self._print_state(eventtime) != "printing":
            return
        try:
            self.gcode.run_script("PAUSE")
        except Exception as e:
            logging.exception("INDX heat watch: PAUSE")
            self.gcode.respond_raw("!! INDX heat watch: PAUSE failed: %s" % (str(e) or type(e).__name__))
            return
        # paused now: the heater off guard on the present reading, not a
        # second later at the next tick (a fast model gap)
        if w is None:
            return
        now = self.reactor.monotonic()
        if self._print_state(now) == "printing":
            return
        try:
            temp, target = w.heater.get_temp(now)
            if target != w.target:
                return
            w.temp = temp
            model, mlim = self._model(w.heater) if self.use_model else (None, None)
            self._guard(w, temp, w.shutdown_in(temp, target), model, mlim)
        except Exception:
            logging.exception("INDX heat watch: heater off guard")

    def _guard(self, w, temp, ahead, model, mlim):
        """The heater off guard, after a stop and only once the print is
        paused (or there is none): while it still prints, the queued PAUSE
        waits for the running macro and a heater set to 0 under it (a purge,
        a prime) would end in a cold extrusion error. Kalico's own checks stay
        on meanwhile."""
        if not w.fired or w.guarded or not self.heater_off_guard:
            return
        if ahead is not None and ahead <= self.guard_s:
            self._heater_off(w, "Klipper's verify_heater would have shut the printer down in about %.0f s" % ahead)
        elif mlim is not None and model is not None and model - temp > mlim - MODEL_GUARD:
            self._heater_off(w, "the heater model still expects it %.1f C hotter, Kalico shuts the printer down at %.0f C" % (model - temp, mlim),
                             advice=self._gap_advice(w))

    def _heater_off(self, w, why, advice=None):
        w.guarded = True
        try:
            w.heater.set_temp(0.0)
        except Exception:
            logging.exception("INDX heat watch: heater off")
            return
        text = ("INDX heat watch: %s target set to 0: it still drifts (%.1f C, target %.0f C), %s. %s "
                "RESUME reheats."
                % (w.name, w.temp, w.target, why,
                   advice or "Check the heater, its thermistor and the tool's coupling before going on."))
        logging.info(text)
        clog = self.printer.lookup_object("indx_clog", None)
        if clog is not None and hasattr(clog, "log_event"):
            try:
                clog.log_event("heat_watch", text, level="error", force=True, heater=w.name, rule="off",
                               temp=round(w.temp, 1), target=w.target, **self._context())
            except Exception:
                logging.exception("INDX heat watch: log")
        gcode = self.gcode
        self.reactor.register_callback(lambda e: gcode.respond_raw("!! " + text))

    # ---- command and status ----
    def cmd_INDX_HEAT_WATCH(self, gcmd):
        now = self.reactor.monotonic()
        sim = gcmd.get("SIMULATE", None)
        hold = self._setting("hold_s")
        max_dev = self._setting("max_deviation")
        if sim is not None:
            w = next((x for x in self.watches if x.name == sim.strip()), None)
            if w is None:
                raise gcmd.error("INDX_HEAT_WATCH: SIMULATE= takes a watched heater: %s" % ", ".join(x.name for x in self.watches))
            if not w.armed:
                raise gcmd.error("INDX_HEAT_WATCH: %s is not settled at a target (or a tool change runs, or the watch is off). Nothing simulated." % w.name)
            w.sim_dev = gcmd.get_float("DEV", -(max_dev + 5.0))
            w.sim_until = now + hold + 3.0
            gcmd.respond_info("INDX heat watch: %s reads %+.1f C off for rule A for the next %.0f s (a test: nothing heats or cools)."
                              % (w.name, w.sim_dev, hold + 3.0))
            return
        lines = ["INDX heat watch: %s, max_deviation %.0f C for %.0f s, include_bed %s, stop %.0f s before verify_heater, heater off guard %s"
                 % ("on" if self._setting("enabled") else "OFF", max_dev, hold, "on" if self._setting("include_bed") else "off",
                    self.stop_ahead_s, ("%.0f s before" % self.guard_s) if self.heater_off_guard else "off")]
        for w in self.watches:
            temp, target = w.heater.get_temp(now)
            model, mlim = self._model(w.heater)
            if self._calibrating(w.heater):
                st = "not watched (heater model calibration)"
            elif target <= 0:
                st = "off (target 0)"
            else:
                st = "watching" if w.armed else ("settled, a tool change runs" if w.settled else "heating to its target")
            # the race at a sustained step of max_deviation below the target
            inc = max_dev - w.hyst
            vh_s = (w.max_error / inc) if inc > 0 else None
            race = ("a steady %.0f C below the target trips verify_heater in %.1f s" % (max_dev, vh_s)) if vh_s else ""
            mtxt = ""
            if model is not None:
                mtxt = ", model %.1f" % model
                if mlim is not None:
                    mtxt += " (Kalico stops at %.0f C below it, the soft stop at %.0f, a warning from %.0f)" % (mlim, mlim - MODEL_GUARD, mlim - MODEL_MARGIN)
            lines.append("  %s: %.1f / %.0f C%s, %s; largest while watched since the print started: %.1f C from the target, %.1f C from the model; verify_heater max_error %.0f, hysteresis %.1f, check_gain_time %.0f s, count %.0f%s"
                         % (w.name, temp, target, mtxt, st, w.peak_dev, w.peak_gap, w.max_error, w.hyst, w.gain_time, w.v_err, ("; " + race) if race else ""))
        if self.last:
            lines.append("  last stop: " + self.last["text"])
        gcmd.respond_info("\n".join(lines))

    def get_status(self, eventtime=None):
        return {"enabled": bool(self._setting("enabled")), "stops": self.stops, "last": self.last,
                "heaters": [w.name for w in self.watches],
                "peak": {w.name: [round(w.peak_dev, 1), round(w.peak_gap, 1)] for w in self.watches}}


def load_config(config):
    return IndxHeatWatch(config)
