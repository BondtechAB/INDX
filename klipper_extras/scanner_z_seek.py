# Find Z without touching anything, using the eddy current scanner.
#
# When Z is not homed its real height is unknown. SCANNER_Z_SEEK puts the
# scanner over the bed, descends with the scanner as a firmware endstop (the
# move stops when it reads the probe's z_offset height), then reads the actual
# height after the stop and sets Z from it. The load cell tap that follows only
# has a few millimetres to travel, slowly, instead of a blind descent.
#
# [scanner_z_seek]
# #probe: scanner           # name of the [probe_eddy_current] section
# #scanner: auto            # auto, indx, beacon or cartographer
# #x: -1                    # nozzle X/Y for the seek; -1 = bed center
# #y: -1                    #   (the scanner offset is added automatically)
# #speed: 10                # descent speed, mm/s
# #lift: 5                  # nozzle height to end at, mm
# #home_probe: load_cell_probe  # probe that LOAD_CELL_Z_HOME homes Z with
# #home_speed: 10           # its descent speed, mm/s (as stepper_z homing_speed)
# #overtravel: 0.5          # how far past the expected touch it may go, mm
# #miss_lift: 5             # lift right away when that finds no touch, mm
# #touch_tol: 0.25          # a touch this far from the median of recent homes
#                           # (relative to the expected height) is refused
#
# SCANNER_Z_SEEK [SPEED=]   requires X and Y homed; leaves Z homed (approx.),
#                           or unhomed after any failure
#
# The scanner [EL-PY-028]: one backend per kind, chosen at klippy:connect.
# probe: given (or scanner: indx) is Kalico's [probe_eddy_current <probe>];
# without either, the first of [probe_eddy_current scanner], [beacon] (its
# proximity probe only, never contact) and the Cartographer plugin's
# [cartographer] (scan mode only, never touch). scanner: picks one kind
# when a printer has two. Each backend gives the offsets, whether it is
# calibrated, the seek's descent, the samples for INDX_SCANNER_READ and the
# name Kalico's PROBE= takes. Every descent is the same bounded move: a
# probing move toward the Z minimum from a frame set to the Z maximum, so it
# never travels more than the Z range, stops where the scanner's MCU sees
# its trigger height and fails "No trigger" at the end of that travel. A
# Cartographer generation 1 ([scanner]) is not supported (it always takes
# the default probe, which the load cell has to be): the module loads,
# reports it in its status (supported False) and refuses its commands.
#
# LOAD_CELL_Z_HOME [OVERTRAVEL=]  G28 Z with a floor. G28 Z ignores the known
# Z and may descend about 1.5 times the whole Z range, so a head with no tool
# (nothing to touch the bed) drives into it. This makes the same load cell
# trigger move, but it ends overtravel mm past where the current Z (from
# SCANNER_Z_SEEK or the last home) says the touch should be; no touch by then
# lifts miss_lift mm at once and stops with an error. The result is the same Z frame as G28 Z (the trigger
# point is the probe's z_offset), so calibrated offsets do not change.
#
# INDX_SCANNER_READ [TIME=] reads the bed height under the scanner with the
# head standing still (status last_read).
#
# Scanner meshes and the scanner twist are Kalico's: BED_MESH_CALIBRATE
# PROBE=<probe> METHOD=rapid_scan with the [axis_twist_compensation] map of
# the scanner (INDX_SCANNER_MESH and INDX_CAL_SCANNER_TWIST, macros in
# indx_suite_addons.cfg). Kalico applies that map to every probing with the
# scanner, so this module applies no twist of its own. The seek's height
# only has to be good to a few tenths (the load cell home follows), so it
# is used as the scanner reads it.
#
# Touch history: LOAD_CELL_Z_HOME keeps the last 30 touches in z_touch_hist
# as [touch, bed C, kind]. kind is where the Z it was measured against came
# from: 1 a SCANNER_Z_SEEK with nothing setting Z since, 2 an earlier
# LOAD_CELL_Z_HOME (a re-home), 0 anything else (QGL, SET_KINEMATIC_POSITION,
# G28 Z). The kinds read differently and are never mixed [EL-SCN-001].
# The expected touch at a bed temperature (touch_expect) is the median of the
# homes within 5 C, else a line fitted over the bed temperatures, else the
# median of all [EL-SCN-003]. touch_ref (status, the G28 reference clean's Z
# correction) uses kind 1 only. The seat check uses the homes of the same kind
# once 5 are on record; before that a first home after a seek uses touch_ref,
# any other home its own kind and the untagged entries.
import inspect
import logging
import math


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



def _probing_move(phoming, endstop, pos, speed, gcmd):
    # Kalico's command rework (wip) adds a required gcmd [EL-PY-021]; checked,
    # not retried, so a move never runs twice
    if "gcmd" in inspect.signature(phoming.probing_move).parameters:
        return phoming.probing_move(endstop, pos, speed, gcmd)
    return phoming.probing_move(endstop, pos, speed)


def _multi_probe(method, gcmd):
    # the same rework passes a probing context to a probe's session begin/end
    if "context" in inspect.signature(method).parameters:
        from klippy.extras.probe import ProbingContext
        return method(ProbingContext(gcmd=gcmd))
    return method()


TOUCH_BIN_C = 5.0          # touches within this bed temperature share a median
TOUCH_KEEP = 30            # touches kept in z_touch_hist
TOUCH_OUTLIER = 0.1        # a touch this far from the others is dropped (a dirty tip)
KIND_OTHER = 0             # Z set by something else before the home
KIND_SEEK = 1              # Z from SCANNER_Z_SEEK right before the home
KIND_HOME = 2              # Z from an earlier LOAD_CELL_Z_HOME (a re-home)
OLD_MESH_OPTIONS = ("mesh_bin", "mesh_min_samples", "mesh_max_dev", "mesh_keep", "mesh_lag",
                    "mesh_max_range", "mesh_max_outlier", "mesh_max_spread", "mesh_max_dir")


def median(vals):
    s = sorted(vals)
    n = len(s)
    if not n:
        return None
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])


def spread(vals):
    """How far a bin's readings disagree: p90 - p10 (robust to a stray
    reading), max - min under 5 readings, None under 2."""
    s = sorted(vals)
    n = len(s)
    if n < 2:
        return None
    if n < 5:
        return s[-1] - s[0]
    return s[int(0.9 * (n - 1) + 0.5)] - s[int(0.1 * (n - 1) + 0.5)]


# ---- the load cell touch against the scanner, per bed temperature ----
def touch_items(raw):
    """z_touch_hist (or z_scan_touch_clean) as [(touch, bed C or None, kind
    or None)]: [touch, bed, kind] entries, or older [touch, bed] pairs and
    plain numbers."""
    out = []
    for e in raw if isinstance(raw, (list, tuple)) else []:
        try:
            if isinstance(e, (list, tuple)):
                k = None
                if len(e) > 2 and e[2] is not None:
                    k = int(e[2])
                out.append((float(e[0]), None if e[1] is None else float(e[1]), k))
            else:
                out.append((float(e), None, None))
        except (TypeError, ValueError, IndexError):
            continue
    return out


def touch_entries(raw, kinds=None):
    """touch_items as [(touch, bed C or None)], only those whose kind is in
    kinds (None in kinds: the untagged ones) when kinds is given."""
    return [(d, b) for d, b, k in touch_items(raw) if kinds is None or k in kinds]


def _drop_outliers(vals):
    """Each value further than TOUCH_OUTLIER from the median of the others
    goes (a dirty tip, a home without the scanner). [EL-SCN-004]"""
    keep = []
    for i, v in enumerate(vals):
        rest = vals[:i] + vals[i + 1:]
        if rest and abs(v - sorted(rest)[len(rest) // 2]) <= TOUCH_OUTLIER:
            keep.append(v)
    return keep


def touch_expect(entries, bed, method, min_any=5):
    """The expected touch at bed C from (touch, bed) entries by one method:
      bin: the median of the touches within TOUCH_BIN_C (3 or more)
      fit: a line over the recorded bed temperatures (5 or more touches
           spanning 10 C or more), evaluated within 15 C of their range
      any: the median of all touches (min_any or more), bed temperature
           ignored
    Returns {"dev", "n", "method", "lo", "hi"} or None."""
    if method == "bin":
        if bed is None:
            return None
        vals = _drop_outliers([d for d, b in entries
                               if b is not None and abs(b - bed) <= TOUCH_BIN_C])
        if len(vals) < 3:
            return None
        near = [b for d, b in entries if b is not None and abs(b - bed) <= TOUCH_BIN_C]
        return {"dev": sorted(vals)[len(vals) // 2], "n": len(vals), "method": "bin",
                "lo": min(near), "hi": max(near)}
    if method == "fit":
        pts = [(b, d) for d, b in entries if b is not None]
        if bed is None or len(pts) < 5:
            return None
        lo, hi = min(b for b, _ in pts), max(b for b, _ in pts)
        if hi - lo < 10.0 or not lo - 15.0 <= bed <= hi + 15.0:
            return None
        # least squares; the worst touch goes while it is further than
        # TOUCH_OUTLIER from the line (a dirty tip), one at a time
        while True:
            n = float(len(pts))
            mb = sum(b for b, _ in pts) / n
            md = sum(d for _, d in pts) / n
            sbb = sum((b - mb) ** 2 for b, _ in pts)
            if sbb <= 0:
                return None
            k = sum((b - mb) * (d - md) for b, d in pts) / sbb
            worst = max(range(len(pts)), key=lambda i: abs(pts[i][1] - (md + k * (pts[i][0] - mb))))
            if abs(pts[worst][1] - (md + k * (pts[worst][0] - mb))) <= TOUCH_OUTLIER:
                break
            if len(pts) <= 5:
                return None
            pts = pts[:worst] + pts[worst + 1:]
        if max(b for b, _ in pts) - min(b for b, _ in pts) < 10.0:
            return None
        return {"dev": md + k * (bed - mb), "n": len(pts), "method": "fit",
                "lo": lo, "hi": hi, "slope": k}
    vals = _drop_outliers([d for d, _ in entries])
    if len(vals) < min_any:
        return None
    return {"dev": sorted(vals)[len(vals) // 2], "n": len(vals), "method": "any"}


def touch_ref(clean, raw, bed):
    """The expected touch at bed C for the G28 reference clean's Z
    correction: the most temperature specific estimate first (bin, then
    fit, then any), the clean homes before all homes at each step. Only
    touches of a first home after a scanner seek count: the clean history
    holds nothing else (_INDX_Z_TOUCH_NOTE runs after scanner-Z homes only),
    z_touch_hist only its kind 1 entries [EL-SCN-001]. Returns {"dev",
    "src", ...}; dev None (with n, the usable count) when there is not
    enough."""
    lists = ((touch_entries(clean, (None, KIND_SEEK)), "clean homes"),
             (touch_entries(raw, (KIND_SEEK,)), "homes after a scanner seek"))
    for method in ("bin", "fit", "any"):
        for ent, name in lists:
            r = touch_expect(ent, bed, method)
            if r is None:
                continue
            if method == "bin":
                src = "the median touch of %d %s at a %.0f to %.0f C bed" % (r["n"], name, r["lo"], r["hi"])
            elif method == "fit":
                src = ("the touch of %d %s fitted over a %.0f to %.0f C bed (%+.3f mm per 10 C)"
                       % (r["n"], name, r["lo"], r["hi"], 10.0 * r["slope"]))
            elif bed is None:
                src = ("the median touch of %d %s at any bed temperature (the bed"
                       " temperature is unknown)" % (r["n"], name))
            else:
                # say why the bin was not used: nothing near this bed, or
                # touches there that are too few or disagree (more than
                # TOUCH_OUTLIER apart: dropped)
                near = sum(1 for ent, _n in lists for _d, b in ent
                           if b is not None and abs(b - bed) <= TOUCH_BIN_C)
                why = ("none recorded within %.0f C of %.0f C" % (TOUCH_BIN_C, bed) if not near
                       else "%d within %.0f C of %.0f C, too few or more than %.1f mm apart"
                       % (near, TOUCH_BIN_C, bed, TOUCH_OUTLIER))
                src = ("the median touch of %d %s at any bed temperature (%s)"
                       % (r["n"], name, why))
            r["src"] = src
            r["dev"] = round(r["dev"], 4)
            r["bed"] = None if bed is None else round(bed, 1)
            return r
    usable = max(len(_drop_outliers([d for d, _ in ent])) for ent, _ in lists)
    return {"dev": None, "n": usable, "src": "", "bed": None if bed is None else round(bed, 1)}


class _Stream:
    """A client of the scanner's sample stream (the same batches
    PROBE_EDDY_CURRENT_CALIBRATE reads): {"data": [(time, freq, z)], ...}."""
    def __init__(self):
        self.samples = []
        self.errors = 0
        self.done = False

    def __call__(self, msg):
        if self.done:
            return False
        self.samples.extend(msg.get("data", ()))
        self.errors = max(self.errors, int(msg.get("errors", 0) or 0))
        return True

    def last_time(self):
        return self.samples[-1][0] if self.samples else None


# ---- the scanner backends [EL-PY-028] ----
NAN = float("nan")
# a probing move started this close to the bed backs off 10 mm and tries again
BELOW_RANGE = "below the scanner's calibrated range"
SCANNER_CHOICES = ("auto", "indx", "beacon", "cartographer")
GEN1_REASON = ("a Cartographer generation 1 ([scanner]) is not supported: it always"
               " registers itself as the printer's default probe, which the load cell"
               " has to be. The Cartographer plugin (generation 2) is supported")
LEGACY_REASON = ("this [cartographer] is the old Cartographer module (no scan mode):"
                 " it always registers itself as the printer's default probe, which the"
                 " load cell has to be. The Cartographer plugin (generation 2) is supported")


class _NoScanner(Exception):
    pass


def _wait_samples(printer, stream, mcu, t_end, cmd):
    """Wait until the stream has samples up to t_end; an error when the
    scanner sends nothing for 2 s past it (the head is standing still)."""
    reactor = printer.get_reactor()
    while True:
        last = stream.last_time()
        if last is not None and last >= t_end:
            return
        systime = reactor.monotonic()
        if mcu.estimated_print_time(systime) > t_end + 2.0:
            raise printer.command_error(
                "%s: the scanner stopped sending samples" % cmd)
        reactor.pause(systime + 0.05)


class _Backend:
    """What scanner_z_seek needs from a scanner: kind, probe_name (Kalico's
    PROBE= name), offsets() -> (x, y, trigger height) or None, calibrated(),
    the seek's descent (begin, seek, end: seek returns the position whose Z
    is where the scanner reads its trigger height, as Kalico's probing_move
    of probe_eddy_current), and window()/read() for the height with the
    head still."""
    kind = ""
    probe_name = ""
    supported = True
    reason = ""
    range_hint = ""
    # a probing move refused for starting below the trigger height
    too_close_marks = ("prior to movement",)

    def __init__(self, printer):
        self.printer = printer

    def offsets(self):
        return None

    def calibrated(self):
        return False

    def mcu(self):
        raise NotImplementedError

    def attach(self, stream):
        """Feed the stream (time, freq, height) and return the call that
        stops it. A height that is no distance is NaN or +-inf."""
        raise NotImplementedError

    def seek_offsets(self, gcmd):
        """(x, y, trigger height) for the seek, or an error before any
        move when the scanner is not calibrated."""
        if not self.calibrated() or self.offsets() is None:
            raise gcmd.error("SCANNER_Z_SEEK: %s; run the scanner calibration"
                             " first" % self.no_cal_text())
        return self.offsets()

    def read_offsets(self, gcmd):
        o = self.offsets()
        if o is None or not self.calibrated():
            raise gcmd.error("INDX_SCANNER_READ: %s; run the scanner calibration"
                             " first" % self.no_cal_text())
        return o[:2]

    def no_cal_text(self):
        return "the scanner has no calibration"

    def begin(self, gcmd):
        pass

    def end(self, gcmd):
        pass

    def seek(self, pos, speed, gcmd):
        raise NotImplementedError

    def too_close(self, err):
        return any(m in str(err) for m in self.too_close_marks)

    def window(self, toolhead, settle, dur, cmd):
        """[(time, height)] over dur s after settle s, the head standing
        still; an error when the samples stop."""
        stream = _Stream()
        stop = self.attach(stream)
        try:
            toolhead.dwell(settle)
            t0 = toolhead.get_last_move_time()
            toolhead.dwell(dur)
            t1 = toolhead.get_last_move_time()
            toolhead.wait_moves()
            _wait_samples(self.printer, stream, self.mcu(), t1, cmd)
        finally:
            stop()
        return [(t, h) for t, _f, h in stream.samples if t0 <= t <= t1]

    def read(self, toolhead, dur, cmd="INDX_SCANNER_READ"):
        """The median height over dur s with the head still (None when no
        reading is in the scanner's range)."""
        return median([h for _t, h in self.window(toolhead, 0.2, dur, cmd)
                       if abs(h) < 99.0])

    def _precheck(self, gcmd):
        """Before a vendor's descent: the scanner has to answer, with a
        distance (+inf above its range is fine: the move goes down until it
        triggers); -inf (below its range) backs off like a move started
        below the trigger."""
        toolhead = self.printer.lookup_object("toolhead")
        hs = [h for _t, h in self.window(toolhead, 0.1, 0.1, "SCANNER_Z_SEEK")]
        good = [h for h in hs if not math.isnan(h)]
        if len(good) < 3 or len(good) * 2 < len(hs):
            raise gcmd.error("SCANNER_Z_SEEK: the scanner gives no distance (%d of"
                             " %d readings); Z not set" % (len(good), len(hs)))
        m = sorted(good)[len(good) // 2]
        if m == float("-inf"):
            raise self.printer.command_error("SCANNER_Z_SEEK: " + BELOW_RANGE)


class _EddyBackend(_Backend):
    """Kalico's probe_eddy_current (the INDX scanner): the code of
    SCANNER_Z_SEEK and INDX_SCANNER_READ from before the backends."""
    kind = "indx"
    range_hint = " (0 to 4 mm)"

    def __init__(self, printer, name):
        _Backend.__init__(self, printer)
        self.eddy = printer.lookup_object("probe_eddy_current " + name)
        self.probe_name = name

    def _pprobe(self):
        return getattr(self.eddy.calibration, "pprobe", None)

    def offsets(self):
        pprobe = self._pprobe()
        return None if pprobe is None else tuple(pprobe.get_offsets()[:3])

    def calibrated(self):
        if self._pprobe() is None:
            return False
        is_cal = getattr(self.eddy.calibration, "is_calibrated", None)
        return bool(is_cal()) if is_cal is not None else True

    def mcu(self):
        return self.eddy.sensor_helper.get_mcu()

    def attach(self, stream):
        self.eddy.add_client(stream)
        return lambda: setattr(stream, "done", True)

    def seek_offsets(self, gcmd):
        # an uncalibrated sensor refuses in multi_probe_begin, as before
        pprobe = self._pprobe()
        if pprobe is None:
            raise gcmd.error("SCANNER_Z_SEEK: scanner calibration has no probe"
                             " offsets; run the scanner calibration first")
        return pprobe.get_offsets()

    def read_offsets(self, gcmd):
        pprobe = self._pprobe()
        if pprobe is None:
            raise gcmd.error("INDX_SCANNER_READ: scanner calibration has no"
                             " probe offsets; run the scanner calibration first")
        return pprobe.get_offsets()[:2]

    def begin(self, gcmd):
        _multi_probe(self.eddy.probe.multi_probe_begin, gcmd)

    def end(self, gcmd):
        _multi_probe(self.eddy.probe.multi_probe_end, gcmd)

    def seek(self, pos, speed, gcmd):
        wrapper = self.eddy.probe
        # Kalico API compat: older builds omit gcmd [EL-PY-021]
        if "gcmd" in inspect.signature(wrapper.probing_move).parameters:
            return wrapper.probing_move(pos, speed, gcmd)
        return wrapper.probing_move(pos, speed)


class _BeaconBackend(_Backend):
    """A Beacon (beacon_klipper's beacon.py), proximity only. Kalico's probe
    list holds its proximity probe as beacon_proximity; the seek is that
    probe's probing_move, which reads the distance and dives only when above
    trigger_distance + trigger_dive_threshold, with a probing move to the
    kinematics' Z minimum. Nothing here calls a contact path."""
    kind = "beacon"
    too_close_marks = ("prior to movement", "below calibrated model range", BELOW_RANGE)

    def __init__(self, printer, beacon):
        _Backend.__init__(self, printer)
        self.b = beacon
        self.pp = getattr(beacon, "registered_probe_proximity", None)
        self.probe_name = getattr(self.pp, "probe_name", None) or "beacon_proximity"

    def offsets(self):
        # the attributes, not get_offsets(): that gives 0, 0, 0 after a
        # contact probe
        return (float(self.b.x_offset), float(self.b.y_offset),
                float(self.b.trigger_distance))

    def calibrated(self):
        return getattr(self.b, "model", None) is not None

    def no_cal_text(self):
        return "the Beacon has no model loaded"

    def mcu(self):
        return self.b._mcu

    def attach(self, stream):
        def sample(s):
            h = s.get("dist_raw")
            stream({"data": [(s["time"], s.get("freq"), NAN if h is None else float(h))]})
        session = self.b.streaming_session(sample)
        return session.stop

    def _mcu_probe(self, gcmd):
        mp = getattr(self.pp, "mcu_probe", None)
        if mp is None or not hasattr(mp, "probing_move"):
            raise gcmd.error("SCANNER_Z_SEEK: this Beacon module has no proximity"
                             " probe in Kalico's probe list (beacon_proximity); the"
                             " seek is not available with it")
        return mp

    def seek_offsets(self, gcmd):
        self._mcu_probe(gcmd)
        return _Backend.seek_offsets(self, gcmd)

    def begin(self, gcmd):
        _multi_probe(self._mcu_probe(gcmd).multi_probe_begin, gcmd)

    def end(self, gcmd):
        mp = getattr(self.pp, "mcu_probe", None)
        if mp is not None:
            _multi_probe(mp.multi_probe_end, gcmd)

    def seek(self, pos, speed, gcmd):
        self._precheck(gcmd)
        return self._mcu_probe(gcmd).probing_move(pos, speed, gcmd)


class _CartographerBackend(_Backend):
    """The Cartographer plugin (cartographer3d-plugin, [cartographer] with
    scan_mode), scan mode only. The seek is Kalico's probing move with the
    plugin's scan endstop (the cartographer probe's mcu_probe in Kalico's
    probe list), then the distance read after the stop, as the plugin's
    own probe does. Its trigger height is fixed (2.0)."""
    kind = "cartographer"
    probe_name = "cartographer"
    too_close_marks = ("prior to movement", BELOW_RANGE)

    def __init__(self, printer, carto):
        _Backend.__init__(self, printer)
        self.c = carto
        self.sm = carto.scan_mode
        self._session = None

    def _call(self, fn, *args):
        # the plugin raises RuntimeError; Klipper wants its command error
        try:
            return fn(*args)
        except self.printer.command_error:
            raise
        except RuntimeError as e:
            raise self.printer.command_error(str(e))

    def offsets(self):
        o = self.sm.offset
        return (float(o.x), float(o.y), float(o.z))

    def calibrated(self):
        return bool(self.sm.has_model())

    def no_cal_text(self):
        return "the Cartographer has no scan model loaded"

    def mcu(self):
        return self.c.mcu.host_mcu

    def attach(self, stream):
        sm = self.sm

        def sample(s):
            try:
                h = float(sm.calculate_sample_distance(s))
            except Exception:
                h = NAN
            stream({"data": [(s.time, s.frequency, h)]})
        session = self._call(self.c.mcu.start_session)
        self.c.mcu.register_callback(sample)

        def stop():
            self.c.mcu.unregister_callback(sample)
            self._close(session)
        return stop

    def _close(self, session):
        # ends the session (the plugin stops streaming with the last one);
        # never hides the error a seek or a read is raising
        try:
            session.__exit__(None, None, None)
        except Exception:
            logging.exception("scanner_z_seek: closing the Cartographer session")

    def _endstop(self, gcmd):
        probe_list = self.printer.lookup_object("probe_list", None)
        p = probe_list.get_probe("cartographer") if probe_list is not None else None
        endstop = getattr(p, "mcu_probe", None)
        if endstop is None:
            raise gcmd.error("SCANNER_Z_SEEK: the Cartographer has no scan endstop in"
                             " Kalico's probe list; the seek is not available with it")
        return endstop

    def seek_offsets(self, gcmd):
        self._endstop(gcmd)
        return _Backend.seek_offsets(self, gcmd)

    def begin(self, gcmd):
        # the stream on for the whole seek, as a probe session keeps it
        self._session = self._call(self.c.mcu.start_session)

    def end(self, gcmd):
        if self._session is not None:
            session, self._session = self._session, None
            self._close(session)

    def seek(self, pos, speed, gcmd):
        self._precheck(gcmd)
        endstop = self._endstop(gcmd)
        _probing_move(self.printer.lookup_object("homing"), endstop, pos, speed, gcmd)
        toolhead = self.printer.lookup_object("toolhead")
        z_now = toolhead.get_position()[2]
        good = [h for _t, h in self.window(toolhead, 0.02, 0.1, "SCANNER_Z_SEEK")
                if not math.isnan(h)]
        d = median(good)
        if d is None or math.isinf(d):
            raise gcmd.error("SCANNER_Z_SEEK: the scanner stopped outside its"
                             " calibrated range; Z not set")
        return [pos[0], pos[1], z_now + self.offsets()[2] - d]


class _UnsupportedBackend(_Backend):
    supported = False

    def __init__(self, printer, kind, reason):
        _Backend.__init__(self, printer)
        self.kind = kind
        self.reason = reason


class ScannerZSeek:
    def __init__(self, config):
        self.printer = config.get_printer()
        # probe: names a [probe_eddy_current]; scanner: picks the kind when
        # a printer has two [EL-PY-028]
        self.probe_set = config.get("probe", None)
        self.probe_name = self.probe_set if self.probe_set is not None else "scanner"
        self.scanner = str(config.get("scanner", "auto")).strip().lower()
        if self.scanner not in SCANNER_CHOICES:
            raise self.printer.config_error(
                "[scanner_z_seek] scanner: %s is not one of %s"
                % (self.scanner, ", ".join(SCANNER_CHOICES)))
        if self.probe_set is not None and self.scanner not in ("auto", "indx"):
            raise self.printer.config_error(
                "[scanner_z_seek] probe: names a [probe_eddy_current] section;"
                " remove it with scanner: %s" % self.scanner)
        self.backend = None
        self._no_scanner = ""
        self.x = config.getfloat("x", -1.0)
        self.y = config.getfloat("y", -1.0)
        self.speed = config.getfloat("speed", 10.0, above=0.0)
        self.lift = config.getfloat("lift", 5.0, above=1.0)
        self.home_probe = config.get("home_probe", "load_cell_probe")
        self.home_speed = config.getfloat("home_speed", 10.0, above=0.0)
        self.overtravel = config.getfloat("overtravel", 0.5, minval=0.0)
        self.miss_lift = config.getfloat("miss_lift", 5.0, minval=0.0)
        self.touch_tol = config.getfloat("touch_tol", 0.25, above=0.0)
        # options of INDX's earlier scanner mesh: read and not used, so a
        # printer.cfg that still has them loads
        for opt in OLD_MESH_OPTIONS:
            config.get(opt, None)
        gcode = self.printer.lookup_object("gcode")
        gcode.register_command(
            "SCANNER_Z_SEEK", self.cmd_SCANNER_Z_SEEK,
            desc="Set Z from the eddy scanner without touching the bed")
        gcode.register_command(
            "LOAD_CELL_Z_HOME", self.cmd_LOAD_CELL_Z_HOME,
            desc="G28 Z on the load cell, stopping overtravel mm past the"
                 " expected touch")
        gcode.register_command(
            "INDX_SCANNER_READ", self.cmd_INDX_SCANNER_READ,
            desc="Read the bed height under the eddy scanner with the head"
                 " standing still (status scanner_z_seek.last_read)")
        self.last_read = {}
        self._tref_key = None
        self._tref = {}
        # where the Z frame came from (KIND_*), for the touch history: any
        # toolhead set_position (SET_KINEMATIC_POSITION, QGL, G28, a probing
        # move's resync) makes it KIND_OTHER; SCANNER_Z_SEEK and
        # LOAD_CELL_Z_HOME set their own after their last set_position
        self._z_src = KIND_OTHER
        self.printer.register_event_handler("toolhead:set_position", self._z_set_elsewhere)
        self.printer.register_event_handler("klippy:connect", self._connect)

    def _connect(self):
        # Validate the home_probe name early so a typo in home_probe is caught
        # at Klipper start and not at the first LOAD_CELL_Z_HOME invocation.
        probe_list = self.printer.lookup_object("probe_list", None)
        if probe_list is not None and probe_list.get_probe(self.home_probe) is None:
            logging.warning("scanner_z_seek: home_probe %r not found in"
                            " probe_list; LOAD_CELL_Z_HOME will error at runtime",
                            self.home_probe)
        # the scanner backend [EL-PY-028]: none is a config error, an
        # unsupported one only a log line (the module loads, its status says it)
        try:
            self.backend = self._select()
        except _NoScanner as e:
            raise self.printer.config_error(str(e))
        if not self.backend.supported:
            logging.warning("scanner_z_seek: %s", self.backend.reason)
        else:
            logging.info("scanner_z_seek: scanner %s (PROBE=%s)",
                         self.backend.kind, self.backend.probe_name)

    def _select(self):
        """The scanner backend for this printer, or _NoScanner."""
        p = self.printer
        want = self.scanner
        if self.probe_set is not None or want == "indx":
            if p.lookup_object("probe_eddy_current " + self.probe_name, None) is None:
                raise _NoScanner("[scanner_z_seek] probe: %s: printer.cfg has no"
                                 " [probe_eddy_current %s]" % (self.probe_name, self.probe_name))
            return _EddyBackend(p, self.probe_name)
        if want == "auto" and p.lookup_object("probe_eddy_current " + self.probe_name, None) is not None:
            return _EddyBackend(p, self.probe_name)
        beacon = p.lookup_object("beacon", None)
        if want in ("auto", "beacon") and beacon is not None:
            return _BeaconBackend(p, beacon)
        if want in ("auto", "cartographer"):
            carto = p.lookup_object("cartographer", None)
            if carto is not None:
                if hasattr(carto, "scan_mode"):
                    return _CartographerBackend(p, carto)
                return _UnsupportedBackend(p, "cartographer_gen1", LEGACY_REASON)
            if p.lookup_object("scanner", None) is not None:
                return _UnsupportedBackend(p, "cartographer_gen1", GEN1_REASON)
        if want == "beacon":
            raise _NoScanner("[scanner_z_seek] scanner: beacon: printer.cfg has no [beacon]")
        if want == "cartographer":
            raise _NoScanner("[scanner_z_seek] scanner: cartographer: printer.cfg has no"
                             " [cartographer] (the Cartographer plugin)")
        raise _NoScanner("[scanner_z_seek] needs a scanner: printer.cfg has none of"
                         " [probe_eddy_current scanner] (the INDX scanner; probe: names"
                         " another section), [beacon] or [cartographer] (the"
                         " Cartographer plugin)")

    def _backend(self, gcmd, cmd):
        """The selected backend for a command (selected now when klippy:connect
        has not run), or the command's error."""
        if self.backend is None:
            try:
                self.backend = self._select()
            except _NoScanner as e:
                raise gcmd.error("%s: %s" % (cmd, e))
        if not self.backend.supported:
            raise gcmd.error("%s: %s" % (cmd, self.backend.reason))
        return self.backend

    def _z_set_elsewhere(self, *args):
        self._z_src = KIND_OTHER

    def _bed_temp(self, eventtime):
        """The bed temperature a touch belongs to: the measured one (the
        print start homes after the bed reached its target). None without a
        heated bed."""
        hb = self.printer.lookup_object("heater_bed", None)
        if hb is None:
            return None
        try:
            return float(hb.get_status(eventtime)["temperature"])
        except (KeyError, TypeError, ValueError):
            return None

    def _svv(self):
        sv = self.printer.lookup_object("save_variables", None)
        return sv.allVariables if sv is not None else {}

    def touch_ref_now(self, eventtime):
        """touch_ref at the current bed temperature, recomputed only when the
        histories or the bed (to 0.5 C) changed."""
        svv = self._svv()
        clean, raw = svv.get("z_scan_touch_clean"), svv.get("z_touch_hist")
        bed = self._bed_temp(eventtime)
        key = (repr(clean), repr(raw), None if bed is None else round(bed * 2.0))
        if key != self._tref_key:
            self._tref = touch_ref(clean, raw, bed)
            self._tref_key = key
        return self._tref

    def get_status(self, eventtime):
        # home_probe: the load cell probe's name, the reference of the
        # scanner's twist map (INDX_CAL_SCANNER_TWIST checks it)
        st = {"touch_tol": self.touch_tol, "miss_lift": self.miss_lift,
              "probe": self.probe_name, "home_probe": self.home_probe,
              "touch_ref": dict(self.touch_ref_now(eventtime)),
              "last_read": dict(self.last_read)}
        st.update(self._scanner_status())
        # a template's copy reads the keys it reads (indx_vars.Status) [EL-PY-032]
        return _Status(st)

    def _scanner_status(self):
        """kind, probe_name (Kalico's PROBE= name), supported (and reason when
        not), calibrated, x_offset, y_offset, trigger_z [EL-PY-028]."""
        b = self.backend
        if b is None:
            try:
                b = self.backend = self._select()
            except _NoScanner as e:
                b = None
                self._no_scanner = str(e)
            except Exception:
                logging.exception("scanner_z_seek: scanner selection")
                b = None
        if b is None:
            return {"kind": None, "probe_name": None, "supported": False,
                    "reason": self._no_scanner or "no scanner", "calibrated": False,
                    "x_offset": None, "y_offset": None, "trigger_z": None}
        try:
            cal = bool(b.calibrated()) if b.supported else False
            o = b.offsets() if b.supported else None
        except Exception:
            logging.exception("scanner_z_seek: scanner status")
            cal, o = False, None
        return {"kind": b.kind, "probe_name": b.probe_name or None,
                "supported": b.supported, "reason": b.reason, "calibrated": cal,
                "x_offset": None if o is None else o[0],
                "y_offset": None if o is None else o[1],
                "trigger_z": None if o is None else o[2]}

    def _wait_samples(self, stream, mcu, t_end):
        _wait_samples(self.printer, stream, mcu, t_end, "INDX_SCANNER_READ")

    def cmd_INDX_SCANNER_READ(self, gcmd):
        """The bed height under the scanner in the toolhead's Z frame (Z
        minus the scanner's height reading), the median of the readings
        over TIME s (0.3) with the head standing still."""
        p = self.printer
        th = p.lookup_object("toolhead")
        sc = self._backend(gcmd, "INDX_SCANNER_READ")
        dur = gcmd.get_float("TIME", 0.3, minval=0.1, maxval=2.0)
        win = sc.window(th, 0.2, dur, "INDX_SCANNER_READ")
        z = th.get_position()[2]
        hs = [h for _t, h in win if abs(h) < 99.0]
        n_all = len(win)
        if len(hs) < 5:
            self.last_read = {}
            raise gcmd.error("INDX_SCANNER_READ: %d readings in the scanner's"
                             " calibrated range out of %d: is the scanner over the bed,"
                             " within its calibration%s?" % (len(hs), n_all, sc.range_hint))
        bed = z - median(hs)
        pos = th.get_position()
        xo, yo = sc.read_offsets(gcmd)
        self.last_read = {"x": round(pos[0] + xo, 3), "y": round(pos[1] + yo, 3),
                          "z": round(z, 4), "bed": round(bed, 4), "n": len(hs),
                          "spread": round(spread(hs) or 0.0, 4)}
        gcmd.respond_info("INDX_SCANNER_READ: bed at Z%+.4f under the scanner at"
                          " (%.1f, %.1f), %d readings, spread %.4f mm"
                          % (bed, pos[0] + xo, pos[1] + yo, len(hs),
                             self.last_read["spread"]))

    def cmd_LOAD_CELL_Z_HOME(self, gcmd):
        toolhead = self.printer.lookup_object("toolhead")
        now = self.printer.get_reactor().monotonic()
        if "z" not in toolhead.get_status(now)["homed_axes"]:
            raise gcmd.error("LOAD_CELL_Z_HOME needs Z set first"
                             " (SCANNER_Z_SEEK)")
        probe_list = self.printer.lookup_object("probe_list", None)
        _probe = probe_list.get_probe(self.home_probe) if probe_list is not None else None
        if _probe is None:
            raise gcmd.error("LOAD_CELL_Z_HOME: probe %r not found; check"
                             " home_probe in [scanner_z_seek]" % (self.home_probe,))
        endstop = _probe.mcu_probe
        z_trig = endstop.get_position_endstop()  # Z that G28 Z gives the touch
        # where this Z came from (the probing move's resync below resets it)
        kind = self._z_src
        overtravel = gcmd.get_float("OVERTRAVEL", self.overtravel, minval=0.0)
        pos = toolhead.get_position()
        pos[2] = z_trig - overtravel
        try:
            epos = _probing_move(self.printer.lookup_object("homing"),
                                 endstop, pos, self.home_speed, gcmd)
        except self.printer.command_error as e:
            # probing_move triggers toolhead:set_position → _z_set_elsewhere
            # which resets _z_src to KIND_OTHER; restore the pre-home value
            # because the failed move did not change the Z frame
            self._z_src = kind
            if "No trigger" in str(e):
                # never leave the nozzle (if there is one) pressed into the
                # bed: lift at once, then report
                if self.miss_lift > 0:
                    p = toolhead.get_position()
                    toolhead.manual_move([None, None, p[2] + self.miss_lift], 10.0)
                    toolhead.wait_moves()
                raise gcmd.error(
                    "LOAD_CELL_Z_HOME: no touch within %.2f mm past where the"
                    " bed should be; lifted %.0f mm. No tool on the head, or Z"
                    " was set wrong" % (overtravel, self.miss_lift))
            raise
        # probing_move triggers _z_set_elsewhere; restore the pre-home tag so
        # the seat-check history lookup uses the correct frame class
        self._z_src = kind
        # Seat check: the touch has to land where recent homes of the same
        # kind landed, at this bed temperature [EL-SCN-003]. A tool hanging
        # low or something under the nozzle touches early. ACCEPT=1 takes
        # this touch as the new normal (after a Z calibration change).
        # dev: the trigger Z in the old frame minus z_trig; + is an early
        # touch, and the new Z is the old Z minus dev.
        dev = epos[2] - z_trig
        sv = self.printer.lookup_object("save_variables", None)
        bed = self._bed_temp(now)
        items = touch_items(sv.allVariables.get("z_touch_hist") if sv is not None else None)
        accept = gcmd.get_int("ACCEPT", 0)
        if accept:
            items = []
        # the homes of this kind once 5 are on record, never other kinds
        # [EL-SCN-001]
        same = [(d, b) for d, b, k in items if k == kind]
        exp = None
        if len(_drop_outliers([d for d, _ in same])) >= 5:
            for method in ("bin", "fit", "any"):
                exp = touch_expect(same, bed, method)
                if exp is not None:
                    break
        elif kind == KIND_SEEK and not accept:
            # too few tagged first homes yet: touch_ref, never the untagged
            # entries (they mix re-homes with first homes) [EL-SCN-001]
            r = touch_ref(sv.allVariables.get("z_scan_touch_clean") if sv is not None else None,
                          sv.allVariables.get("z_touch_hist") if sv is not None else None, bed)
            if r.get("dev") is not None:
                exp = {"dev": r["dev"], "method": r.get("method", "any")}
        if exp is None:
            # otherwise: this kind and the untagged entries
            hist = [(d, b) for d, b, k in items if k is None or k == kind]
            if len(_drop_outliers([d for d, _ in hist])) >= 5:
                for method in ("bin", "fit", "any"):
                    exp = touch_expect(hist, bed, method)
                    if exp is not None:
                        break
        if exp is not None:
            if abs(dev - exp["dev"]) > self.touch_tol:
                if self.miss_lift > 0:
                    p = toolhead.get_position()
                    toolhead.manual_move([None, None, p[2] + self.miss_lift], 10.0)
                    toolhead.wait_moves()
                where = {"bin": "at this bed temperature",
                         "fit": "fitted over the bed temperatures of recent homes",
                         "any": "at other bed temperatures (none usable within"
                                " %.0f C of this one: the scanner's height moves with"
                                " the bed temperature)" % TOUCH_BIN_C}[exp["method"]]
                raise gcmd.error(
                    "LOAD_CELL_Z_HOME: touched %+.3f mm from the expected height,"
                    " recent homes touched at %+.3f %s, bed %s: the tool is not"
                    " seated right, or something is under the nozzle. Lifted %.0f mm,"
                    " Z not set. If the tool is seated and the nozzle clean (a Z"
                    " calibration changed), LOAD_CELL_Z_HOME ACCEPT=1"
                    % (dev, exp["dev"], where,
                       "unknown" if bed is None else "%.0f C" % bed, self.miss_lift))
        items = (items + [(round(dev, 3), None if bed is None else round(bed, 1), kind)])[-TOUCH_KEEP:]
        if sv is not None:
            val = "[%s]" % ",".join(
                "[%.3f,%s%s]" % (d, "None" if b is None else "%.1f" % b,
                                 "" if k is None else ",%d" % k)
                for d, b, k in items)
            # the touch history only refines a later judgement: held in
            # memory and written once the printer stands still (indx_tc_fast's
            # save_later), not in the homing [EL-PY-032]
            tf = self.printer.lookup_object("indx_tc_fast", None)
            if not (tf is not None and hasattr(tf, "save_later") and tf.save_later("z_touch_hist", val)):
                self.printer.lookup_object("gcode").run_script_from_command(
                    "SAVE_VARIABLE VARIABLE=z_touch_hist VALUE=%s" % val)
        # Same frame as G28 Z: the trigger point becomes z_trig
        pos = toolhead.get_position()
        pos[2] = z_trig + pos[2] - epos[2]
        toolhead.set_position(pos, homing_axes="z")
        self._z_src = KIND_HOME
        gcmd.respond_info("LOAD_CELL_Z_HOME: touched %+.3f mm from the"
                          " expected height (+ early: the bed that much closer"
                          " than Z said; %s); Z homed"
                          % (dev, {KIND_SEEK: "Z was from the scanner",
                                   KIND_HOME: "Z was from a load cell home",
                                   KIND_OTHER: "Z was set otherwise"}[kind]))

    def cmd_SCANNER_Z_SEEK(self, gcmd):
        toolhead = self.printer.lookup_object("toolhead")
        # the scanner's backend; no move before it is calibrated [EL-PY-028]
        sc = self._backend(gcmd, "SCANNER_Z_SEEK")
        xo, yo, zo = sc.seek_offsets(gcmd)
        now = self.printer.get_reactor().monotonic()
        st = toolhead.get_status(now)
        if "x" not in st["homed_axes"] or "y" not in st["homed_axes"]:
            raise gcmd.error("SCANNER_Z_SEEK needs X and Y homed")
        zmin, zmax = st["axis_minimum"][2], st["axis_maximum"][2]
        nx = self.x if self.x >= 0 else (st["axis_minimum"][0]
                                         + st["axis_maximum"][0]) / 2.0
        ny = self.y if self.y >= 0 else (st["axis_minimum"][1]
                                         + st["axis_maximum"][1]) / 2.0
        nx, ny = nx - xo, ny - yo     # nozzle position that puts the scanner there
        speed = gcmd.get_float("SPEED", self.speed, above=0.0)
        # Lane route to the seek point: out to the clearance line in Y first
        # (_INDX_TO_LANE, when the INDX macros are loaded), then X, then Y.
        # A diagonal from a dock or a station crosses the docked tools.
        gcode = self.printer.lookup_object("gcode")
        if self.printer.lookup_object("gcode_macro _INDX_TO_LANE", None):
            gcode.run_script_from_command("_INDX_TO_LANE")
        # travel at the printer's own limit times the speed mode's share
        # (_TOOLCHANGE_VARS speed_mult), as INDX's other travel [EL-TC-081]
        tv = self.printer.lookup_object("gcode_macro _TOOLCHANGE_VARS", None)
        try:
            mult = float(tv.variables.get("speed_mult", 0.7)) if tv is not None else 0.7
        except (TypeError, ValueError):
            mult = 0.7
        travel = toolhead.get_max_velocity()[0] * mult
        toolhead.manual_move([nx, None, None], travel)
        toolhead.manual_move([None, ny, None], travel)
        toolhead.wait_moves()
        # Pretend the nozzle is at the top so the whole travel is allowed.
        # From here on any failure unhomes Z: the fake frame must never stay.
        pos = toolhead.get_position()
        pos[2] = zmax
        toolhead.set_position(pos, homing_axes="z")
        try:
            sc.begin(gcmd)
            try:
                for attempt in (1, 2):
                    try:
                        # toward the Z minimum: at most the Z range, whatever
                        # the scanner (the seek's travel limit) [EL-PY-028]
                        _pmove_pos = [nx, ny, zmin, toolhead.get_position()[3]]
                        trig = sc.seek(_pmove_pos, speed, gcmd)
                        break
                    except self.printer.command_error as e:
                        if sc.too_close(e) and attempt == 1:
                            # Already closer than the trigger height: back off
                            # 10 mm up. The nozzle is near the bed, so call it
                            # zmax - 10 and lift to zmax (never past it)
                            pos = toolhead.get_position()
                            pos[2] = zmax - 10.0
                            toolhead.set_position(pos, homing_axes="z")
                            toolhead.manual_move([None, None, zmax], 5.0)
                            toolhead.wait_moves()
                            continue
                        if "No trigger" in str(e):
                            raise gcmd.error("SCANNER_Z_SEEK: the scanner never saw"
                                             " the bed (is it over the bed?)")
                        raise
                z_now = toolhead.get_position()[2]
                # probing_move reports where the scanner would read z_offset;
                # the real nozzle height at the stop is therefore:
                height = z_now + zo - trig[2]
            finally:
                sc.end(gcmd)
            # The scanner triggers about z_offset above the bed; anything far
            # from that is a wrong reading, so refuse it instead of setting Z
            if not -1.0 <= height <= 30.0:
                raise gcmd.error("SCANNER_Z_SEEK: computed nozzle height %.3f mm is "
                                 "implausible; Z not set" % height)
            pos = toolhead.get_position()
            pos[2] = height
            toolhead.set_position(pos, homing_axes="z")
            toolhead.manual_move([None, None, self.lift], 10.0)
            toolhead.wait_moves()
            # this frame is the scanner's until something sets Z again
            self._z_src = KIND_SEEK
        except Exception:
            toolhead.get_kinematics().clear_homing_state("z")
            raise
        logging.info("scanner_z_seek: nozzle height %.3f after stop", height)
        gcmd.respond_info("SCANNER_Z_SEEK: Z set from the scanner (nozzle was"
                          " %.3f mm above the bed), now at Z %.1f"
                          % (height, self.lift))

def load_config(config):
    return ScannerZSeek(config)
