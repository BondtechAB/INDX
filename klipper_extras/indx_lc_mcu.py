# MCU-side latch stop on the load cell: the pieces SG_HOME_E (tmc_sg_log)
# uses to arm the load cell probe's MCU trigger on its own trsync, for the
# sensed latch moves (force lock, lock past, push check). Not a printer
# object: no config section, imported by tmc_sg_log. Plain Python with no
# Klipper imports at module level, so the math and the checks can be tested
# off the printer (tools/test_lc_mcu.py).
#
# Modes (SG_HOME_E LC_MCU=):
#   0 / OFF   the host rule only, nothing armed
#   SHADOW    the MCU trigger is armed on a second trsync that holds no
#             stepper: it stops nothing and only records where it would
#             have stopped; the host rule stops the move
#   1 / LIVE  the MCU trigger is armed on the latch's own trsync and stops
#             the motor; the host keeps a backstop that stops and raises
#   AUTO      the saved variable lc_mcu_mode (off, shadow or live)
#
# How it arms (the full design: engineering log, reference/lc-mcu-stop.md) [EL-LC-007]:
# - c0: the mean raw counts of 50 ms of standing samples just before the move
# - the MCU trigger is two-sided (abs(grams) >= trigger_grams); a tare shift
#   makes it trip at exactly D grams in the clamp direction and only at R
#   grams or more the other way
# - the probe's safety window is narrowed to a force cap around c0
# - set_range arguments are validated here first: bad ones shut the MCU down
# - afterwards the probe's own range is put back from the host's unchanged
#   tare (McuLoadCellProbe.set_endstop_range), always
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
import inspect
import logging
import math
import types

# Kalico builds whose internals were checked against this module (the
# commit hash in software_version, "v<version>-<n>-g<hash>-dirty" style).
# [EL-LC-003]
# LIVE needs one of these; SHADOW runs on any build that passes the
# structural checks, so a new build can be validated before it is added.
# 0057b6a1: Kalico main with #1011 fixed upstream (c127b54); 71085033: the
# same with the local Kalico commits (none in the load cell or
# latch stop path). [EL-LC-006]
TESTED_KALICO = ("71498bf6", "0057b6a1", "71085033")

# MCU command and response formats relied on (src/load_cell_probe.c). The
# lookups raise when the firmware's data dictionary differs.
FMT_SET_RANGE = ("load_cell_probe_set_range oid=%c safety_counts_min=%i"
                 " safety_counts_max=%i tare_counts=%i trigger_grams=%u"
                 " grams_per_count=%i")
FMT_HOME = ("load_cell_probe_home oid=%c trsync_oid=%c trigger_reason=%c"
            " error_reason=%c clock=%u rest_ticks=%u timeout=%u")
FMT_QUERY = "load_cell_probe_query_state oid=%c"
FMT_STATE = "load_cell_probe_state oid=%c is_homing_trigger=%c trigger_ticks=%u"

# mcu.MCU_trsync reasons and McuLoadCellProbe's error reasons
REASON_ENDSTOP_HIT = 1
REASON_HOST_REQUEST = 2
REASON_PAST_END_TIME = 3
REASON_COMMS_TIMEOUT = 4
ERROR_BASE = REASON_COMMS_TIMEOUT + 1      # error_reason sent with home
WATCHDOG_MAX = 3
REASON_TEXT = {
    REASON_ENDSTOP_HIT: "force",
    REASON_HOST_REQUEST: "host stop",
    REASON_PAST_END_TIME: "move end",
    REASON_COMMS_TIMEOUT: "trsync timeout",
    ERROR_BASE + 0: "force cap (safety window)",
    ERROR_BASE + 1: "fixed point overflow",
    ERROR_BASE + 2: "sensor timeout (watchdog)",
}

# limits of the MCU side (src/load_cell_probe.c)
MAX_TRIGGER_GRAMS = (1 << 16) - 1          # trigger_grams > this: shutdown
Q2_FRAC_BITS = 29                          # grams_per_count in Q2.29
INT32_MIN = -(1 << 31)
INT32_MAX = (1 << 31) - 1

SAMPLE_RATE = 500        # the sample rate the margins were worked out for
NO_FORCE_RULE_G = 10000.0  # LC_DELTA at or over this: a run to the limit
BASELINE_S = 0.05        # c0 window: 25 samples at 500 sps
BASELINE_MIN_N = 20
SETTLE_S = 0.01          # c0 window starts this long after the last motion
MARGIN_SD = 6.3          # D must be this many standing sd (99.999 %, n = 50)


class ArmError(Exception):
    pass


def clamp_dir(invert, lc_sign):
    """Which way the raw counts move when the force moves in LC_SIGN (host
    grams are invert x (counts - tare) / counts_per_gram)."""
    if lc_sign == 0:
        return 0
    return (1 if invert >= 0 else -1) * (1 if lc_sign > 0 else -1)


def trigger_level(delta, opposite):
    """MCU trigger_grams G for a one-sided trip at delta: G = max(D, (D+R)/2),
    so the far side trips only at 2G - D >= R. Whole grams, rounded up."""
    g = max(delta, (delta + opposite) / 2.0)
    return int(math.ceil(g - 1e-9))


def validate_set_range(safety_min, safety_max, tare_counts, trigger_grams,
                       grams_per_count, sensor_range=None):
    """Every condition under which load_cell_probe_set_range shuts the MCU
    down, plus the int32 limits of its %i/%u fields. Raises ArmError."""
    for name, v in (("safety_counts_min", safety_min), ("safety_counts_max", safety_max),
                    ("tare_counts", tare_counts), ("grams_per_count", grams_per_count)):
        if not isinstance(v, int) or isinstance(v, bool):
            raise ArmError("%s is not an integer" % name)
        if v < INT32_MIN or v > INT32_MAX:
            raise ArmError("%s %d outside int32" % (name, v))
    if not isinstance(trigger_grams, int) or isinstance(trigger_grams, bool):
        raise ArmError("trigger_grams is not an integer")
    if not safety_max >= safety_min:
        raise ArmError("safety range reversed (%d > %d)" % (safety_min, safety_max))
    if trigger_grams < 1 or trigger_grams > MAX_TRIGGER_GRAMS:
        raise ArmError("trigger_grams %d outside 1..%d" % (trigger_grams, MAX_TRIGGER_GRAMS))
    if grams_per_count < 0 or grams_per_count >= (1 << Q2_FRAC_BITS):
        raise ArmError("grams_per_count %d outside [0, 2^29)" % grams_per_count)
    if grams_per_count == 0:
        raise ArmError("grams_per_count is 0 (no force reading)")
    if sensor_range is not None:
        lo, hi = sensor_range
        if safety_min <= lo or safety_max >= hi:
            raise ArmError("safety window outside the sensor range")
        if not lo < tare_counts < hi:
            raise ArmError("tare_counts outside the sensor range")


def mcu_grams_q15(counts, tare_counts, grams_per_count):
    """The MCU's counts_to_grams: (counts - tare) x grams_per_count (Q2.29),
    shifted to Q16.15 (arithmetic shift, as on the ARM build)."""
    return ((counts - tare_counts) * grams_per_count) >> (Q2_FRAC_BITS - 15)


def mcu_would_trigger(counts, plan):
    """What the MCU does with one raw sample under plan (empty filter):
    'safety', 'overflow', 'trigger' or None."""
    if counts <= plan["safety_min"] or counts >= plan["safety_max"]:
        return "safety"
    g = mcu_grams_q15(counts, plan["tare_counts"], plan["grams_per_count"])
    if g > INT32_MAX or g < INT32_MIN:
        return "overflow"
    if abs(g) >= (plan["trigger_grams"] << 15):
        return "trigger"
    return None


def plan_arm(c0, counts_per_gram, invert, lc_sign, delta, opposite, cap,
             grams_per_count, sensor_range, sd=None, max_sd=None):
    """The set_range arguments for one sensed move. c0: standing raw counts
    before the move; delta (D): the clamp-direction change that stops it;
    opposite (R): the far-side change it must ignore; cap: grams past D on
    the clamp side where the MCU reports a force cap error. Raises ArmError
    with the reason when it cannot be armed safely."""
    if counts_per_gram is None or not counts_per_gram > 0:
        raise ArmError("load cell not calibrated (counts_per_gram)")
    if not delta > 0:
        raise ArmError("no force rule (LC_DELTA 0)")
    if delta >= NO_FORCE_RULE_G:
        raise ArmError("no force rule (LC_DELTA %.0f g is a run to the limit)" % delta)
    if opposite < 0 or cap <= 0:
        raise ArmError("bad R or cap")
    if sd is not None:
        if max_sd is not None and sd > max_sd:
            raise ArmError("latch not standing still before the move (sd %.1f g > %.0f g)" % (sd, max_sd))
        if sd > 0 and delta < MARGIN_SD * sd:
            raise ArmError("LC_DELTA %.0f g under %.1f standing sd (%.1f g)" % (delta, MARGIN_SD, sd))
    d = clamp_dir(invert, lc_sign)
    cpg = float(counts_per_gram)
    if d == 0:
        # either way (LC_SIGN=0): the MCU's own two-sided trigger
        g = trigger_level(delta, delta)
        tare = int(round(c0))
        clamp_g = far_g = g + cap
        cmin = c0 - clamp_g * cpg
        cmax = c0 + clamp_g * cpg
    else:
        g = trigger_level(delta, opposite)
        tare = int(round(c0 + d * (delta - g) * cpg))
        clamp_g = delta + cap                      # from c0, clamp side
        far_g = 2 * g - delta + 400.0              # from c0, far side
        edge_clamp = c0 + d * clamp_g * cpg
        edge_far = c0 - d * far_g * cpg
        cmin, cmax = min(edge_clamp, edge_far), max(edge_clamp, edge_far)
    smin = int(math.floor(cmin))
    smax = int(math.ceil(cmax))
    lo, hi = sensor_range
    # clipped inside the sensor range (the MCU only sees values inside it)
    smin = max(smin, int(lo) + 1)
    smax = min(smax, int(hi) - 1)
    if not smin < c0 < smax:
        raise ArmError("standing force outside the arm window")
    # MCU overflow: the grams at the window edges must fit Q16.15
    for edge in (smin, smax):
        if abs(mcu_grams_q15(edge, tare, grams_per_count)) >= (1 << 31) - (1 << 15):
            raise ArmError("window edge overflows the MCU's fixed point")
    validate_set_range(smin, smax, tare, g, grams_per_count, sensor_range)
    return {"tare_counts": tare, "trigger_grams": g, "safety_min": smin,
            "safety_max": smax, "grams_per_count": grams_per_count, "d": d,
            "c0": c0, "delta": delta, "opposite": opposite,
            "far_trip_g": (2 * g - delta) if d else g, "clamp_g": clamp_g,
            "far_g": far_g}


def baseline(samples, t_hi, span=BASELINE_S, min_n=BASELINE_MIN_N):
    """c0 and its sd from the raw counts of the samples in (t_hi - span,
    t_hi]. samples: (time, force_g, counts). Returns (c0, sd_counts, n)."""
    vals = [c for t, f, c in samples if t_hi - span < t <= t_hi and c is not None]
    n = len(vals)
    if n < min_n:
        raise ArmError("only %d standing samples before the move (need %d)" % (n, min_n))
    m = sum(vals) / float(n)
    sd = math.sqrt(sum((v - m) ** 2 for v in vals) / (n - 1)) if n > 1 else 0.0
    return m, sd, n


def clamp_change(counts, plan, cpg):
    """Host-side force change from c0 in the clamp direction, in grams
    (LC_SIGN=0: the absolute change)."""
    x = (counts - plan["c0"]) / float(cpg)
    return abs(x) if plan["d"] == 0 else plan["d"] * x


def sample_trigger(samples, plan, cpg, t_from):
    """The first sample from t_from on that the MCU would trip on (the same
    integer math), from the stream: (time, side, change_g) or None. side is
    'clamp', 'far', 'cap' or 'overflow'."""
    for t, f, c in samples:
        if t < t_from or c is None:
            continue
        r = mcu_would_trigger(c, plan)
        if r is None:
            continue
        x = (c - plan["c0"]) / float(cpg) * (plan["d"] or 1)
        if r == "trigger":
            side = "clamp" if (plan["d"] == 0 or x > 0) else "far"
        else:
            side = "cap" if r == "safety" else r
        return t, side, x
    return None


def step_noise_g(samples, cpg, t_from, t_to):
    """Per-sample noise during a move, in grams: the sd of the sample to
    sample differences over sqrt(2) (a slow ramp drops out)."""
    vals = [c for t, f, c in samples if t_from <= t <= t_to and c is not None]
    if len(vals) < 10:
        return None
    diffs = [b - a for a, b in zip(vals, vals[1:])]
    m = sum(diffs) / float(len(diffs))
    sd = math.sqrt(sum((x - m) ** 2 for x in diffs) / (len(diffs) - 1))
    return sd / math.sqrt(2.0) / float(cpg)


def kalico_hash(version):
    """The commit hash in a Kalico software_version, or ''."""
    for part in str(version or "").split("-"):
        if len(part) >= 8 and part[0] == "g":
            h = part[1:]
            if all(ch in "0123456789abcdef" for ch in h):
                return h
    return ""


def version_tested(version, tested=TESTED_KALICO):
    h = kalico_hash(version)
    return bool(h) and any(h.startswith(t) or t.startswith(h) for t in tested if len(h) >= 7)


class LcMcu:
    """The load cell probe's MCU trigger, armed by SG_HOME_E. Built at
    config time (the shadow trsync must exist then); check() runs at
    klippy:connect and fails closed: any doubt leaves it not ready."""

    def __init__(self, printer, trigger_mcu, main_dispatch, shadow_dispatch, live_allowed):
        self.printer = printer
        self.trigger_mcu = trigger_mcu
        self.main = main_dispatch
        self.shadow = shadow_dispatch
        self.live_allowed = bool(live_allowed)
        self.shadow_ok = False     # structural checks passed
        self.ready = False         # and a tested Kalico build: LIVE possible
        self.why = "not checked yet"
        self.version = ""
        self.mlp = None
        self.lc = None
        self.cmds = {}             # queue name -> (set_range, home, query)
        self.armed = None          # the plan while armed
        self.homing_open = False
        self.notes = set()
        printer.register_event_handler("homing:homing_move_begin", self._homing_begin)
        printer.register_event_handler("homing:homing_move_end", self._homing_end)
        # a new homing session (G28) starts clean: a guard left set by a
        # session whose move start failed (no end event) goes
        printer.register_event_handler("homing:home_rails_begin", self._session_begin)

    def _homing_begin(self, hmove):
        self.homing_open = True

    def _homing_end(self, hmove):
        self.homing_open = False

    def _session_begin(self, *args):
        self.homing_open = False

    def probe_trsync_active(self):
        """The real state behind the guard: True while the load cell probe's
        own trsync is started and not yet triggered or stopped
        (MCU_trsync._trigger_completion, private), None when it cannot be
        read (then only the events count: fail closed)."""
        try:
            trsyncs = self.mlp.get_dispatch()._trsyncs
            return any(getattr(t, "_trigger_completion") is not None for t in trsyncs)
        except Exception:
            return None

    def homing_busy(self):
        """The homing guard. Set by homing_move_begin, cleared by its end,
        by a new homing session, and here when the probe's trsync is not
        actually active (a move whose start failed sends no end event; G-code
        runs one command at a time, so a homing move cannot be open while
        SG_HOME_E runs unless its trsync is). Unreadable state: stays set."""
        if not self.homing_open:
            return False
        if self.mlp is not None and self.probe_trsync_active() is False:
            logging.info("tmc_sg_log: homing guard cleared (no probe trsync active)")
            self.homing_open = False
            return False
        return True

    def status(self):
        return {"lc_mcu_ready": 1 if self.ready else 0,
                "lc_mcu_shadow_ok": 1 if self.shadow_ok else 0,
                "lc_mcu_live_allowed": 1 if self.live_allowed else 0,
                "lc_mcu_busy": 1 if (self.homing_busy() or self.armed is not None) else 0,
                "lc_mcu_why": self.why, "lc_mcu_version": self.version}

    # -- startup check -----------------------------------------------------
    def check(self, stepper):
        self.shadow_ok = self.ready = False
        try:
            self._check(stepper)
        except Exception as e:
            self.why = str(e) or e.__class__.__name__
            logging.info("tmc_sg_log: MCU latch stop not ready: %s", self.why)
            return
        self.shadow_ok = True
        try:
            self.version = str(self.printer.get_start_args().get("software_version", ""))
        except Exception:
            self.version = ""
        if not version_tested(self.version):
            self.why = "Kalico version not tested for the MCU latch stop (%s): SHADOW only" % (self.version or "unknown")
        else:
            self.ready = True
            self.why = "ready" if self.live_allowed else "ready (live not enabled in [tmc_sg_log])"
        logging.info("tmc_sg_log: MCU latch stop: %s", self.why)

    def _check(self, stepper):
        lcp = self.printer.lookup_object("load_cell_probe", None)
        if lcp is None:
            raise ArmError("no [load_cell_probe]")
        if lcp.__class__.__name__ != "LoadCellPrinterProbe":
            raise ArmError("load_cell_probe is a %s, not a LoadCellPrinterProbe" % lcp.__class__.__name__)
        mlp = getattr(lcp, "_mcu_load_cell_probe", None)
        if mlp is None or mlp.__class__.__name__ != "McuLoadCellProbe":
            raise ArmError("no McuLoadCellProbe at load_cell_probe._mcu_load_cell_probe")
        for name in ("get_oid", "get_mcu", "get_load_cell", "get_dispatch", "set_endstop_range"):
            if not callable(getattr(mlp, name, None)):
                raise ArmError("McuLoadCellProbe has no %s()" % name)
        for name, val in (("WATCHDOG_MAX", WATCHDOG_MAX), ("ERROR_SAFETY_RANGE", ERROR_BASE),
                          ("ERROR_OVERFLOW", ERROR_BASE + 1), ("ERROR_WATCHDOG", ERROR_BASE + 2)):
            if getattr(mlp, name, None) != val:
                raise ArmError("McuLoadCellProbe.%s is not %d" % (name, val))
        sos = getattr(mlp, "_sos_filter", None)
        helper = getattr(mlp, "_config_helper", None)
        if sos is None or helper is None:
            raise ArmError("McuLoadCellProbe has no _sos_filter or _config_helper")
        if not callable(getattr(helper, "get_grams_per_count", None)):
            raise ArmError("probe config helper has no get_grams_per_count()")
        if self.filter_sections(mlp) != 0:
            raise ArmError("a load cell probe filter is configured (drift, buzz or notch): not supported")
        pmcu = mlp.get_mcu()
        if pmcu is not self.trigger_mcu:
            raise ArmError("the load cell is not on the latch's trigger MCU")
        if stepper is None or stepper.get_mcu() is not self.trigger_mcu:
            raise ArmError("the latch stepper is not on the load cell's MCU")
        if mlp.get_dispatch().get_oid() == self.main.get_oid() or self.shadow.get_oid() == self.main.get_oid():
            raise ArmError("trsync oids collide")
        lc = mlp.get_load_cell()
        if getattr(lcp, "_load_cell", lc) is not lc:
            raise ArmError("probe and MCU probe see different load cells")
        for name in ("counts_per_gram", "invert", "tare_counts"):
            if not hasattr(lc, name):
                raise ArmError("LoadCell has no %s" % name)
        for name in ("is_calibrated", "add_client", "get_sensor"):
            if not callable(getattr(lc, name, None)):
                raise ArmError("LoadCell has no %s()" % name)
        if not lc.is_calibrated():
            raise ArmError("load cell not calibrated")
        if lc.invert not in (1.0, -1.0):
            raise ArmError("unexpected sensor orientation %r" % (lc.invert,))
        sensor = lc.get_sensor()
        if sensor.get_samples_per_second() != SAMPLE_RATE:
            raise ArmError("load cell sample rate %s, the MCU stop is set up for %d" % (sensor.get_samples_per_second(), SAMPLE_RATE))
        if sensor.get_channel_count() != 1:
            raise ArmError("load cell uses %d channels, the MCU stop needs one" % sensor.get_channel_count())
        lo, hi = sensor.get_range()
        if not (isinstance(lo, int) and isinstance(hi, int) and lo < 0 < hi):
            raise ArmError("odd sensor range")
        if sensor.get_mcu() is not self.trigger_mcu:
            raise ArmError("load cell sensor not on the trigger MCU")
        self.layout_check()
        gpc = helper.get_grams_per_count()
        if not 0 < gpc < (1 << Q2_FRAC_BITS):
            raise ArmError("grams_per_count %r out of range" % (gpc,))
        # the MCU commands in this firmware's data dictionary, one set per
        # trsync queue (set_range and home go out in order with trsync_start)
        oid = mlp.get_oid()
        cmds = {}
        for key, disp in (("main", self.main), ("shadow", self.shadow)):
            cq = disp.get_command_queue()
            cmds[key] = (self.trigger_mcu.lookup_command(FMT_SET_RANGE, cq=cq),
                         self.trigger_mcu.lookup_command(FMT_HOME, cq=cq),
                         self.trigger_mcu.lookup_query_command(FMT_QUERY, FMT_STATE, oid=oid, cq=cq))
        self.cmds = cmds
        self.mlp = mlp
        self.lc = lc

    @staticmethod
    def filter_sections(mlp):
        try:
            return int(mlp._sos_filter._filter.get_num_sections())
        except Exception:
            raise ArmError("cannot read the probe filter (_sos_filter._filter.get_num_sections)")

    @staticmethod
    def layout_check():
        # the sample rows the listener reads: [time, force_g, counts, tare, ...]
        try:
            from klippy.extras.load_cell.load_cell import SampleStructure
        except Exception:
            return  # not on a printer (tests); the source check covers it
        if (SampleStructure.TIME.value, SampleStructure.FORCE_G.value,
                SampleStructure.COUNTS.value) != (0, 1, 2):
            raise ArmError("load cell sample layout changed")

    # -- per move ----------------------------------------------------------
    def can_arm(self, live):
        """None when a move may be armed now, else the reason."""
        if not self.shadow_ok:
            return self.why
        if live and not self.ready:
            return self.why
        if live and not self.live_allowed:
            return "live not enabled ([tmc_sg_log] lc_mcu_live)"
        if self.homing_busy():
            return "a homing or probing move is open"
        if self.armed is not None:
            return "already armed"
        try:
            if self.filter_sections(self.mlp) != 0:
                return "a load cell probe filter is active"
        except ArmError as e:
            return str(e)
        if not self.lc.is_calibrated():
            return "load cell not calibrated"
        return None

    def plan(self, c0, sd_counts, lc_sign, delta, opposite, cap, max_sd):
        cpg = float(self.lc.counts_per_gram)
        gpc = self.mlp._config_helper.get_grams_per_count()
        return plan_arm(c0, cpg, self.lc.invert, lc_sign, delta, opposite, cap, gpc,
                        self.lc.get_sensor().get_range(), sd=sd_counts / cpg, max_sd=max_sd)

    def arm(self, plan, which, start_time):
        """Send set_range and home on the trsync queue of `which` ('main' or
        'shadow'). The dispatch must already be started (trsync_start goes
        first on the same queue). Marks armed before sending anything."""
        set_range, home, query = self.cmds[which]
        disp = self.main if which == "main" else self.shadow
        validate_set_range(plan["safety_min"], plan["safety_max"], plan["tare_counts"],
                           plan["trigger_grams"], plan["grams_per_count"],
                           self.lc.get_sensor().get_range())
        mcu = self.trigger_mcu
        clock = mcu.print_time_to_clock(start_time)
        rest_ticks = mcu.seconds_to_clock(1.0 / float(self.lc.get_sensor().get_samples_per_second()))
        self.armed = dict(plan, which=which)
        set_range.send([self.mlp.get_oid(), plan["safety_min"], plan["safety_max"],
                        plan["tare_counts"], plan["trigger_grams"], plan["grams_per_count"]])
        home.send([self.mlp.get_oid(), disp.get_oid(), REASON_ENDSTOP_HIT, ERROR_BASE,
                   clock, rest_ticks, WATCHDOG_MAX], reqclock=clock)

    def disarm(self):
        """Query the trigger, clear the probe's homing state and put its own
        range back. Every step is tried; returns (is_trigger, trigger
        print time or None, [errors])."""
        errors = []
        trig_pt = None
        is_trig = 0
        which = (self.armed or {}).get("which", "main")
        set_range, home, query = self.cmds[which]
        oid = self.mlp.get_oid()
        try:
            params = query.send([oid])
            is_trig = int(params["is_homing_trigger"])
            if is_trig:
                mcu = self.trigger_mcu
                trig_pt = mcu.clock_to_print_time(mcu.clock32_to_clock64(params["trigger_ticks"]))
        except Exception as e:
            logging.exception("tmc_sg_log: load cell probe query")
            errors.append("query: %s" % e)
        try:
            # error_reason 0 disables (as Kalico's clear_home)
            home.send([oid, 0, 0, 0, 0, 0, 0])
        except Exception as e:
            logging.exception("tmc_sg_log: load cell probe clear")
            errors.append("clear: %s" % e)
        try:
            # the probe's own range from the host's unchanged tare
            self._restore_range()
        except Exception as e:
            logging.exception("tmc_sg_log: load cell probe range restore")
            errors.append("restore: %s" % e)
        self.armed = None
        return is_trig, trig_pt, errors

    def _restore_range(self):
        # [EL-PY-026] older Kalico: set_endstop_range() takes no argument. Newer
        # (main): it takes a LoadCellTareParams and reads trigger_force and
        # drift_safety_limit from it. Pass the config's own values (a getter
        # called with no gcmd returns the [load_cell_probe] value). The form is
        # read from the signature, so a real error inside the call still raises.
        fn = self.mlp.set_endstop_range
        try:
            nparams = len([p for p in inspect.signature(fn).parameters.values()
                           if p.default is p.empty and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)])
        except (TypeError, ValueError):
            nparams = 0
        if nparams == 0:
            fn()
            return
        helper = self.mlp._config_helper
        fn(types.SimpleNamespace(trigger_force=helper.get_trigger_force_grams(None),
                                 drift_safety_limit=helper.get_drift_safety_limit(None)))

    def note_once(self, gcmd, key, msg):
        if key not in self.notes:
            self.notes.add(key)
            gcmd.respond_info(msg)
