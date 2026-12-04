# Tool XY (and relative Z) offset calibration for INDX tool changers using a
# fixed, upward-facing inductive proximity sensor.
#
# The nozzle is moved across the sensor at a fixed height. Each axis is found
# from both sides of the sensor field and the midpoint taken (method sweep,
# the default: steady passes timed by the MCU; probe: an endstop-style
# probing move from each side), which cancels trigger distance, hysteresis
# and sensor drift.
# Offsets are each tool's center minus the reference tool's (ref_tool in
# save_variables, T0 unless changed), in toolhead coordinates, the same
# convention as the INDX camera routine (tN_offset_x/y in save_variables).
# The reference tool's own offsets are 0 by definition and never written.
#
# Nothing is ever written automatically: INDX_ALIGN_APPLY saves the last
# result, and only when asked.
#
# Drift: the reference tool is measured again after every ref_every tool
# measurements and at the end, and each tool's offset is taken against the
# reference interpolated in time to that tool's own measurement (ref_at).
# [EL-PY-007]
#
# Steps: every reference measurement is compared with the one before it
# (_ref_step). A difference beyond ref_step_max plus the drift allowance
# (drift_rate per minute between the two) is not drift: the reference is
# measured again on a fresh pickup. Back where it was: that pickup was the
# outlier, it is dropped and the tools stand. Still at the new place: the
# sensor moved, and the tools measured since the last good reference are
# measured again. A second move in the same run, or a third reading that
# agrees with neither, stops the run with nothing saved. [EL-PY-015]
#
# Settle pass: a calibration starts with one discarded pass of the
# reference tool (one sample per side), so the reference is not taken on
# the first pass after a long travel. [EL-PY-008]
#
# Sweep (method: sweep, the default): the nozzle crosses the field at a
# steady speed and the MCU times the entry and the exit without stopping (an
# endstop on the sensor pin with no stepper on its trsync). The entry is
# armed before the pass, the exit right after the entry is seen. Positions
# come from the toolhead's motion queue (trapq): the commanded position at
# that instant, not the step grid. Passes alternate direction, so a pair's
# mean cancels the sensor lag and the hysteresis. One quick pass (at most
# twice fine_speed) finds the field; sweep_pairs pairs per axis then cross
# it at sweep_speed, the first pair to sweep_margin past the field, the rest
# to sweep_tail past each side's exit. A pass armed for the exit after the
# head has left is refused, never read as an edge. [EL-PY-009]
#
# Z: measure_z False (the default) skips the Z touch over the sensor; the
# tool Z offsets come from CAL_Z on the bed, z is 0 in every result and
# INDX_ALIGN_APPLY refuses Z=1. [EL-PY-010]
#
# Commands:
#   INDX_ALIGN_QUERY                  sensor state, for polarity checks
#   INDX_ALIGN_SET_SENSOR [X= Y=] [FACE_Z=] [FROM_TOOLHEAD=XY|Z]
#   INDX_ALIGN_PROBE_Z                trigger height of the mounted tool
#   INDX_ALIGN_MEASURE [DRY_RUN=1]    full measurement of the mounted tool
#   INDX_ALIGN_CALIBRATE [TOOLS=0,1,2,3] [PICKUPS=] [REF_EVERY=]
#   INDX_ALIGN_REPEATABILITY [RUNS=] [STATIC=1]
#   INDX_ALIGN_APPLY [Z=1]            write the last offsets (asks for CONFIRM=1)
import inspect
import logging
import statistics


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


class AlignError(Exception):
    pass


class IndxToolAlign:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.name = config.get_name()
        self.gcode = self.printer.lookup_object("gcode")
        # Sensor position (machine coordinates). Set with INDX_ALIGN_SET_SENSOR.
        self.sensor_x = config.getfloat("sensor_x", None)
        self.sensor_y = config.getfloat("sensor_y", None)
        self.face_z = config.getfloat("face_z", None)
        # Heights, relative to the sensor face (nozzle tip to face)
        self.clearance = config.getfloat("clearance", 1.0, above=0.0)
        self.min_clearance = config.getfloat("min_clearance", 0.3, above=0.0)
        self.safe_height = config.getfloat("safe_height", 10.0, above=2.0)
        self.z_start_height = config.getfloat("z_start_height", 4.0, above=0.0)
        self.dry_run_height = config.getfloat("dry_run_height", 10.0, above=0.0)
        # Lowest Y the head may reach here (the dock line; further forward
        # is frame). Every move and probing target is checked against it.
        self.min_y = config.getfloat("min_y", None)
        # XY approach
        self.approach = config.getfloat("approach_distance", 6.0, above=0.0)
        self.max_travel = config.getfloat("max_travel", 9.0, above=0.0)
        self.backoff = config.getfloat("backoff", 1.0, above=0.0)
        self.max_backoffs = config.getint("max_backoffs", 3, minval=1)
        # Speeds (mm/s)
        self.coarse_speed = config.getfloat("coarse_speed", 5.0, above=0.0)
        self.fine_speed = config.getfloat("fine_speed", 1.5, above=0.0)
        self.travel_speed = config.getfloat("travel_speed", 100.0, above=0.0)
        self.z_speed = config.getfloat("z_speed", 10.0, above=0.0)
        # Sampling
        self.samples = config.getint("samples", 3, minval=1)
        # sweep (the default): steady passes with the edges timed by the MCU
        # (see Sweep above); probe: stop at every trigger
        self.method = config.getchoice("method", {"probe": "probe",
                                                   "sweep": "sweep"}, "sweep")
        self.sweep_pairs = self.cfg_sweep_pairs = config.getint(
            "sweep_pairs", 3, minval=1)
        # Speed of the measuring passes (mm/s) [EL-PY-009]
        self.sweep_speed = self.cfg_sweep_speed = config.getfloat(
            "sweep_speed", 3.0, above=0.0, maxval=10.0)
        # mm: the first pair's passes reach sweep_margin past the field found
        # by the find pass (it holds the hysteresis and the find pass's lag);
        # every later pass ends sweep_tail past that side's exit, the run-up
        # for the next pass after the reversal [EL-PY-009]
        self.sweep_margin = config.getfloat("sweep_margin", 0.5, above=0.1)
        self.sweep_tail = self.cfg_sweep_tail = config.getfloat(
            "sweep_tail", 0.6, above=0.05)
        # MCU check interval while a pass is armed (s): the edge time is
        # resolved to this
        self.sweep_rest = config.getfloat("sweep_rest_time", 0.0001,
                                          minval=0.00005, maxval=0.002)
        self.measure_z = config.getboolean("measure_z", False)
        # METHOD= of the calibration or repeatability command running
        self.run_method = None
        self.sample_warn = config.getfloat("sample_spread_warn", 0.02, above=0.0)
        # Pickups per tool, averaged; two also show a bad seat as a spread
        # [EL-PY-016]
        self.pickups = config.getint("pickups", 2, minval=1)
        # Reference again after this many tool measurements (0: once per
        # round), see Drift above [EL-PY-007]
        self.ref_every = config.getint("ref_every", 4, minval=0)
        # One discarded pass of the reference tool before its first
        # measurement (see Settle pass above)
        self.settle_pass = config.getboolean("settle_pass", True)
        # Largest step of the reference between two of its measurements, X,
        # Y, Z (mm), on top of drift_rate (mm per minute) between them (see
        # Steps above) [EL-PY-015]
        self.ref_step_max = config.getfloatlist("ref_step_max",
                                                (0.023, 0.046, 0.014), count=3)
        self.drift_rate = config.getfloat("drift_rate", 0.001, minval=0.0)
        # The steps found by the last calibration ([{kind, step}], kind
        # outlier or moved), for the setup guide
        self.ref_steps = []
        self.runs = config.getint("repeatability_runs", 5, minval=2)
        # Heater interlock: tools are measured cold
        self.max_tool_temp = config.getfloat("max_tool_temp", 40.0)
        # Tool handling
        gm = self.printer.load_object(config, "gcode_macro")
        self.change_template = gm.load_template(
            config, "change_tool_gcode",
            "_INDX_CHANGE_TOOL TOOL={params.TOOL} SKIP_Z_CORRECTION=1\n"
            "_CAL_LATCH_ENGAGE\n")
        self.park_template = gm.load_template(config, "park_tool_gcode",
                                              "PARK_TOOL\n")
        self.tools_default = config.getintlist("tools", None)
        # The sensor sits in the dock strip. Tool change macros assume they
        # start in the print area, so leave the dock strip first (straight
        # out in Y, at the current X) before every change.
        self.change_y = config.getfloat("tool_change_y", 5.0)
        # One endstop per axis on the sensor pin, each holding only the
        # steppers that move for that axis. Homing rejects a move in which
        # any of its endstop's steppers stays still ("triggered prior to
        # movement"), so a single endstop with every stepper cannot work.
        ppins = self.printer.lookup_object("pins")
        pin = config.get("pin")
        ppins.allow_multi_use_pin(pin.replace("^", "").replace("~", "")
                                  .replace("!", ""))
        self.endstops = [AxisEndstop(self.printer, ppins, pin, a)
                         for a in "xyz"]
        # The same pin as a button input (Klipper's buttons: the MCU polls
        # it and reports changes): a hand step at the printer can be
        # confirmed by holding something metal over the sensor
        # (register_trigger_handler; indx_clog's confirm watch uses it)
        self.trigger_handlers = []
        try:
            buttons = self.printer.load_object(config, "buttons")
            buttons.register_buttons([pin], self._sensor_change)
        except Exception:
            logging.exception("indx_tool_align: the sensor as a button input")
        self.mcu_endstop = self.endstops[2].mcu_endstop
        # The sweep's endstop: the same pin, no stepper on its trsync, so a
        # trigger stops nothing and only gives its time
        self.shadow = ppins.setup_pin("endstop", pin)
        self.last = None
        # the last INDX_ALIGN_PROBE_Z ({tool, z, spread}, z in machine
        # coordinates): CAL_Z records it per tool, the print's cold Z check
        # compares with it (_INDX_SENSOR_ZCHECK, macros/indx_suite_addons.cfg)
        self.last_z = None
        self.last_offsets = None
        self.last_ref = None
        # The reference tool's first and last measurement of the last
        # INDX_ALIGN_CALIBRATE ([x, y, z]): the setup guide compares them (a
        # sensor mount that moved during the run)
        self.ref_first = None
        self.ref_last = None
        for cmd, desc in (
                ("INDX_ALIGN_QUERY", "Report the tool alignment sensor state"),
                ("INDX_ALIGN_SET_SENSOR", "Set the alignment sensor position"),
                ("INDX_ALIGN_PROBE_Z", "Find the trigger height of the tool"),
                ("INDX_ALIGN_MEASURE", "Measure the mounted tool's center"),
                ("INDX_ALIGN_CALIBRATE", "Measure all tool offsets against the reference tool"),
                ("INDX_ALIGN_REPEATABILITY", "Repeat the routine, report spread"),
                ("INDX_ALIGN_APPLY", "Save the last measured tool offsets")):
            self.gcode.register_command(
                cmd, getattr(self, "cmd_" + cmd), desc=desc)

    def register_trigger_handler(self, cb):
        """cb(eventtime, triggered) on every change of the sensor"""
        self.trigger_handlers.append(cb)

    def _sensor_change(self, eventtime, state):
        for cb in self.trigger_handlers:
            try:
                cb(eventtime, bool(state))
            except Exception:
                logging.exception("indx_tool_align: sensor handler")

    def query_endstop(self, print_time):
        return self.mcu_endstop.query_endstop(print_time)

    def get_status(self, eventtime):
        # a template's copy reads the keys it reads (indx_vars.Status) [EL-PY-032]
        return _Status({"last": self.last, "last_offsets": self.last_offsets,
                        "ref_first": self.ref_first, "ref_last": self.ref_last,
                        "ref_steps": self.ref_steps, "last_z": self.last_z,
                        "max_tool_temp": self.max_tool_temp,
                        "sensor": [self.sensor_x, self.sensor_y, self.face_z]})

    # ---- helpers ----------------------------------------------------------
    def _toolhead(self):
        return self.printer.lookup_object("toolhead")

    def _triggered(self):
        th = self._toolhead()
        th.wait_moves()
        return bool(self.query_endstop(th.get_last_move_time()))

    def _check_y(self, y):
        if self.min_y is not None and y is not None and y < self.min_y - 1e-6:
            raise AlignError("Move to Y %.3f is beyond min_y %.3f (frame);"
                             " aborting" % (y, self.min_y))

    def _move(self, x=None, y=None, z=None, speed=None):
        self._check_y(y)
        self._toolhead().manual_move([x, y, z], speed or self.travel_speed)

    def _require_setup(self):
        if None in (self.sensor_x, self.sensor_y, self.face_z):
            raise AlignError("Sensor position not set: run INDX_ALIGN_SET_SENSOR"
                             " (X/Y and FACE_Z) and SAVE_CONFIG first")
        th = self._toolhead()
        homed = th.get_status(self.printer.get_reactor().monotonic())["homed_axes"]
        if not all(a in homed for a in "xyz"):
            raise AlignError("Home X, Y and Z first")
        if self.min_clearance >= self.clearance:
            raise AlignError("clearance must be above min_clearance")

    def _check_heaters(self, turn_off=False):
        pheaters = self.printer.lookup_object("heaters")
        eventtime = self.printer.get_reactor().monotonic()
        for name in pheaters.get_all_heaters():
            if not name.startswith("extruder"):
                continue
            heater = pheaters.lookup_heater(name)
            if turn_off:
                pheaters.set_temperature(heater, 0.0)
            st = heater.get_status(eventtime)
            if st["target"] > 0.0:
                raise AlignError("%s heater is on (target %.0fC); the induction"
                                 " heater must be off" % (name, st["target"]))
            if st["temperature"] > self.max_tool_temp:
                raise AlignError("%s is %.1fC, above max_tool_temp %.0fC; let"
                                 " the tool cool first" % (
                                     name, st["temperature"], self.max_tool_temp))

    def _probe(self, axis, target, speed, what):
        """One probing move along axis towards target. Returns trigger pos."""
        th = self._toolhead()
        if self._triggered():
            raise AlignError("Sensor already triggered before %s approach;"
                             " aborting" % (what,))
        pos = th.get_position()
        pos[axis] = target
        self._check_y(pos[1])
        phoming = self.printer.lookup_object("homing")
        try:
            epos = _probing_move(phoming, self.endstops[axis], pos, speed, None)
        except self.printer.command_error as e:
            if "No trigger" in str(e) or "full movement" in str(e):
                raise AlignError("No trigger during %s approach within max"
                                 " travel; check sensor position, clearance"
                                 " and polarity" % (what,))
            raise
        return epos[axis]

    def _clear_trigger(self, axis, sense, what):
        """Back off against the approach direction until untriggered."""
        for _ in range(self.max_backoffs):
            pos = self._toolhead().get_position()
            pos[axis] -= sense * self.backoff
            self._move(*pos[:3], speed=self.fine_speed * 4)
            if not self._triggered():
                return
        raise AlignError("Sensor still triggered after backing off %.1f mm"
                         " during %s" % (self.backoff * self.max_backoffs, what))

    def _probe_side(self, axis, sense, center, cal_z, samples, what):
        """Approach from outside towards +sense along axis, coarse then fine
        samples. Returns (median trigger coordinate, sample spread)."""
        start = [self.sensor_x, self.sensor_y]
        start[axis] = center - sense * self.approach
        # Between sides only hop above the trigger height; the full safe
        # height is used before and after a measurement
        travel_z = self.face_z + self.z_start_height
        if self._toolhead().get_position()[2] < travel_z:
            self._move(z=travel_z, speed=self.z_speed)
        self._move(x=start[0], y=start[1])
        self._move(z=cal_z, speed=self.z_speed)
        limit = start[axis] + sense * self.max_travel
        self._probe(axis, limit, self.coarse_speed, what + " coarse")
        vals = []
        for _ in range(samples):
            self._clear_trigger(axis, sense, what)
            vals.append(self._probe(axis, limit, self.fine_speed, what))
        self._clear_trigger(axis, sense, what)
        self._move(z=travel_z, speed=self.z_speed)
        return statistics.median(vals), max(vals) - min(vals)

    def _probe_z(self, cx, cy, samples, what="Z", coarse_speed=None):
        floor = self.face_z + self.min_clearance
        top = self.face_z + self.z_start_height
        if self._toolhead().get_position()[2] < top:
            self._move(z=top, speed=self.z_speed)
        self._move(x=cx, y=cy)
        self._move(z=top, speed=self.z_speed)
        coarse = self._probe(2, floor, coarse_speed or self.coarse_speed,
                             what + " coarse")
        if not samples:
            self._clear_trigger(2, -1, what)
            self._move(z=self.face_z + self.safe_height, speed=self.z_speed)
            return coarse, 0.0
        vals = []
        for _ in range(samples):
            self._clear_trigger(2, -1, what)
            vals.append(self._probe(2, floor, self.fine_speed, what))
        self._clear_trigger(2, -1, what)
        self._move(z=self.face_z + self.safe_height, speed=self.z_speed)
        return statistics.median(vals), max(vals) - min(vals)

    def _trapq_pos(self, print_time):
        """The toolhead's commanded position at print_time, from its motion
        queue (the history is kept for 30 s). Called after wait_moves."""
        import chelper
        ffi_main, ffi_lib = chelper.get_ffi()
        data = ffi_main.new("struct pull_move[1]")
        th = self._toolhead()
        for _ in range(2):
            count = ffi_lib.trapq_extract_old(th.get_trapq(), data, 1, 0.0,
                                              print_time)
            if count:
                break
            # the last move not moved to the history yet
            th.dwell(0.05)
            th.wait_moves()
        else:
            raise AlignError("no motion history at the edge time")
        m = data[0]
        t = max(0.0, min(m.move_t, print_time - m.print_time))
        d = (m.start_v + 0.5 * m.accel * t) * t
        return (m.start_x + m.x_r * d, m.start_y + m.y_r * d,
                m.start_z + m.z_r * d)

    def _pass(self, axis, b, speed, what, chained=False):
        """One steady pass along axis from where the head is (or will be,
        chained: right after the pass queued before, which the head is
        still finishing) to b. Returns the (entry, exit) print times; the
        caller waits for the moves and reads the positions (_trapq_pos)."""
        th = self._toolhead()
        mcu = self.shadow.get_mcu()
        reactor = self.printer.get_reactor()
        if not chained and self._triggered():
            raise AlignError("Sensor triggered before the %s pass" % what)
        pos = th.get_position()
        pos[axis] = b
        self._check_y(pos[1])
        start = th.get_last_move_time()
        # the entry is armed when this pass starts; at least 0.1 s ahead (an
        # MCU timer scheduled in the past shuts it down)
        soon = mcu.estimated_print_time(reactor.monotonic()) + 0.1
        if start < soon:
            th.dwell(soon - start)
            start = th.get_last_move_time()
        self.shadow.home_start(start, 0.000015, 4, self.sweep_rest,
                               triggered=True)
        th.manual_move(pos[:3], speed)
        end = th.get_last_move_time()
        self._pass_end = end
        t_in = self.shadow.home_wait(end)
        if not t_in:
            th.wait_moves()
            raise AlignError("No trigger during the %s pass; check the"
                             " sensor position, clearance and polarity" % what)
        arm = mcu.estimated_print_time(reactor.monotonic()) + 0.1
        if arm >= end:
            th.wait_moves()
            raise AlignError("%s pass: the exit could not be armed before the"
                             " pass ended (sweep_margin too small)" % what)
        self.shadow.home_start(arm, 0.000015, 4, self.sweep_rest,
                               triggered=False)
        t_out = self.shadow.home_wait(end)
        if not t_out:
            th.wait_moves()
            raise AlignError("The sensor stayed triggered to the end of the"
                             " %s pass; raise sweep_margin" % what)
        if t_out < arm + 3 * self.sweep_rest:
            # open at the first check: the head had already left the field
            th.wait_moves()
            raise AlignError("%s pass: the exit was armed too late to time"
                             " it; slow the pass (sweep_speed) or raise"
                             " sweep_margin" % what)
        return t_in, t_out

    def _sweep_axis(self, axis, center, across, cal_z, pairs):
        """Find the field center along axis with steady passes back and
        forth at cal_z, the other axis at across. Returns (center, field
        width, spread of the pair centers). The measuring passes follow
        each other without the head stopping to wait (each next one is
        queued and armed as soon as the exit of the one before is seen)."""
        name = "XY"[axis]
        th = self._toolhead()
        start = [None, None]
        start[1 - axis] = across
        start[axis] = center - self.approach
        travel_z = self.face_z + self.z_start_height
        if th.get_position()[2] < travel_z:
            self._move(z=travel_z, speed=self.z_speed)
        self._move(x=start[0], y=start[1])
        self._move(z=cal_z, speed=self.z_speed)
        # the quick pass: where the field is, at most twice fine_speed (the
        # exit is armed 0.1 s after the entry is seen) [EL-PY-009]
        t = self._pass(axis, center + self.approach,
                       min(self.coarse_speed, 2 * self.fine_speed),
                       name + " find")
        th.wait_moves()
        e_in, e_out = [self._trapq_pos(x)[axis] for x in t]
        lo = min(e_in, e_out) - self.sweep_margin
        hi = max(e_in, e_out) + self.sweep_margin
        # straight back along the line just swept to hi, then the pairs,
        # each a pass towards lo and one back towards hi
        p = th.get_position()
        p[axis] = hi
        self._move(*p[:3])
        times = []
        for i in range(pairs):
            for end, sign in ((lo, -1), (hi, 1)):
                t = self._pass(axis, end, self.sweep_speed, "%s%s %d/%d" % (
                    name, "-+"[sign > 0], i + 1, pairs),
                    chained=bool(times))
                times.append(t)
                # where this side's exit was, near enough to place the next
                # end (the measurement reads the motion queue): the head
                # reaches end at the move's end time at sweep_speed
                ex = end - sign * self.sweep_speed * (self._pass_end - t[1])
                tail = ex + sign * self.sweep_tail
                if sign < 0:
                    lo = max(lo, tail)
                else:
                    hi = min(hi, tail)
        th.wait_moves()
        e = [[self._trapq_pos(x)[axis] for x in t] for t in times]
        mids, widths = [], []
        for i in range(pairs):
            (b_in, b_out), (a_in, a_out) = e[2 * i], e[2 * i + 1]
            mids.append((a_in + a_out + b_in + b_out) / 4.0)
            widths.append(((a_out - a_in) + (b_in - b_out)) / 2.0)
        self._move(z=travel_z, speed=self.z_speed)
        return (statistics.median(mids), statistics.median(widths),
                max(mids) - min(mids))

    def _measure(self, gcmd, label, samples=None, dry_run=False,
                 method=None):
        """Measure the mounted tool. Returns dict with x, y, z center.
        samples: slow samples per side (probe) or pass pairs per axis
        (sweep); method: probe or sweep (default: the run's, else config)"""
        method = method or self.run_method or self.method
        samples = samples or (self.sweep_pairs if method == "sweep"
                              else self.samples)
        self._check_heaters()
        t0 = self.printer.get_reactor().monotonic()
        travel_z = self.face_z + self.safe_height
        if dry_run:
            self._enter_sensor()
            z = self.face_z + self.dry_run_height
            for axis, sense in ((0, 1), (0, -1), (1, 1), (1, -1)):
                p = [self.sensor_x, self.sensor_y]
                p[axis] -= sense * self.approach
                self._move(z=travel_z, speed=self.z_speed)
                self._move(x=p[0], y=p[1])
                self._move(z=z, speed=self.z_speed)
                p[axis] += sense * self.max_travel
                self._move(x=p[0], y=p[1], speed=self.coarse_speed * 4)
            self._move(z=travel_z, speed=self.z_speed)
            self._move(x=self.sensor_x, y=self.sensor_y)
            gcmd.respond_info("%s: dry run path done at %.1f mm above the face"
                              % (label, self.dry_run_height))
            return None
        cal_z = self.face_z + self.clearance
        # Arrive at full safe height, then everything else hops low
        self._enter_sensor()
        if method == "sweep":
            cx, wx, sx = self._sweep_axis(0, self.sensor_x, self.sensor_y,
                                          cal_z, samples)
            cy, wy, sy = self._sweep_axis(1, self.sensor_y, cx, cal_z, samples)
            spread = max(sx, sy)
            self._move(z=self.face_z + self.safe_height, speed=self.z_speed)
        else:
            xa, sxa = self._probe_side(0, 1, self.sensor_x, cal_z, samples, "X-")
            xb, sxb = self._probe_side(0, -1, self.sensor_x, cal_z, samples, "X+")
            cx = (xa + xb) / 2.0
            # Y across the found X center
            saved_x = self.sensor_x
            self.sensor_x = cx
            try:
                ya, sya = self._probe_side(1, 1, self.sensor_y, cal_z, samples, "Y-")
                yb, syb = self._probe_side(1, -1, self.sensor_y, cal_z, samples, "Y+")
            finally:
                self.sensor_x = saved_x
            cy = (ya + yb) / 2.0
            wx, wy = xb - xa, yb - ya
            spread = max(sxa, sxb, sya, syb)
        if self.measure_z:
            cz, sz = self._probe_z(cx, cy, samples)
            spread = max(spread, sz)
        else:
            cz = 0.0
            self._move(z=self.face_z + self.safe_height, speed=self.z_speed)
        t1 = self.printer.get_reactor().monotonic()
        # at: the middle of the measurement, for the drift interpolation
        res = {"x": cx, "y": cy, "z": cz, "width_x": wx,
               "width_y": wy, "spread": spread, "method": method,
               "time": t1 - t0, "at": (t0 + t1) / 2.0}
        msg = ("%s: center X %.4f Y %.4f%s (field %.2f x %.2f mm, %s spread"
               " %.4f, %.0f s)" % (
                   label, cx, cy, (", trigger Z %.4f" % cz)
                   if self.measure_z else "", wx, wy,
                   "pair" if method == "sweep" else "sample", spread,
                   res["time"]))
        if spread > self.sample_warn:
            msg += "  WARNING: samples spread above %.3f" % self.sample_warn
        gcmd.respond_info(msg)
        return res

    def _active_tool(self):
        sv = self.printer.lookup_object("save_variables", None)
        if sv is None:
            return -1
        return int(sv.get_status(None)["variables"].get("active_tool", -1))

    def _ref_tool(self):
        sv = self.printer.lookup_object("save_variables", None)
        if sv is None:
            return 0
        return int(sv.get_status(None)["variables"].get("ref_tool", 0))

    def _enter_sensor(self):
        """Go to the sensor at safe height without crossing the docks:
        out to the print area (Y clearance first, unconditionally), across
        in X, then straight into the strip."""
        th = self._toolhead()
        pos = th.get_position()
        self._move(z=max(pos[2], self.face_z + self.safe_height),
                   speed=self.z_speed)
        # Clear the dock strip before any X travel: travel past the docks
        # goes to the clearance line in Y first, then X, then straight in Y.
        if pos[1] < self.change_y:
            self._move(y=self.change_y)
        if abs(pos[0] - self.sensor_x) > 10.0:
            self._move(x=self.sensor_x)
        self._move(x=self.sensor_x, y=self.sensor_y)

    def _leave_dock_strip(self):
        th = self._toolhead()
        pos = th.get_position()
        if self.face_z is not None and pos[2] < self.face_z + self.safe_height:
            self._move(z=self.face_z + self.safe_height, speed=self.z_speed)
        if pos[1] < self.change_y:
            self._move(y=self.change_y)
        th.wait_moves()

    def _pick(self, tool, force_repick):
        self._leave_dock_strip()
        if self._active_tool() == tool and force_repick:
            self.gcode.run_script_from_command(self.park_template.render())
        if self._active_tool() != tool or force_repick:
            ctx = self.change_template.create_template_context()
            ctx["params"] = {"TOOL": tool}
            self.gcode.run_script_from_command(self.change_template.render(ctx))
        if self._active_tool() != tool:
            raise AlignError("Tool change to T%d failed" % tool)
        # Tool changes may re-apply heater targets; enforce cold again
        self._check_heaters()

    def _tools(self, gcmd):
        raw = gcmd.get("TOOLS", None)
        if raw:
            tools = [int(t) for t in raw.split(",")]
        elif self.tools_default:
            tools = list(self.tools_default)
        else:
            tp = self.printer.lookup_object("gcode_macro TOOL_POSITIONS", None)
            n = int(tp.variables.get("tool_count", 1)) if tp else 1
            tools = list(range(n))
        ref = self._ref_tool()
        return [ref] + [t for t in tools if t != ref]

    def _run_calibration(self, gcmd, tools, pickups, ref_every, settle):
        """The reference tool (tools[0]) first, after a discarded settle
        pass when settle is set; then pickups rounds of the other tools (every
        other round in reverse order), the reference again after every
        ref_every tool measurements (0: after each round) and always at the
        end. Each tool is picked up fresh every time. Every reference is
        checked against the one before it (see Steps above)."""
        refs = []
        rt = tools[0]
        others = tools[1:]
        tool_runs = {t: [] for t in others}
        since_ref = []
        steps = self.ref_steps = []
        def measure(t, label):
            self._pick(t, force_repick=True)
            r = self._measure(gcmd, label)
            tool_runs[t].append(r)
            since_ref.append((t, r))
        def measure_ref():
            self._pick(rt, True)
            new = self._measure(gcmd, "T%d reference" % rt)
            prev = refs[-1]
            bad = self._ref_step(prev, new)
            if not bad:
                refs.append(new)
                del since_ref[:]
                return
            gcmd.respond_info("T%d (the reference) stepped %s since its last"
                              " measurement: measuring it again on a fresh"
                              " pickup" % (rt, bad))
            self._pick(rt, True)
            again = self._measure(gcmd, "T%d reference again" % rt)
            if not self._ref_step(prev, again):
                # the one pickup was the outlier
                steps.append({"kind": "outlier", "step": bad})
                gcmd.respond_info("T%d is back where it was: that reference"
                                  " pickup is dropped, the tools stand" % rt)
                refs.append(again)
                del since_ref[:]
                return
            moved = any(s["kind"] == "moved" for s in steps)
            if moved or self._ref_step(new, again):
                raise AlignError(
                    "the sensor or its mount is moving: T%d (the reference)"
                    " stepped %s%s. Nothing saved. Check the sensor mount,"
                    " then run it again" % (
                        rt, bad, " for the second time in this run" if moved
                        else " and read differently again"))
            # the sensor moved and stayed: the tools measured since the last
            # good reference are measured again against the new place
            steps.append({"kind": "moved", "step": bad})
            redo = list(since_ref)
            del since_ref[:]
            gcmd.respond_info(
                "The sensor moved %s and stayed there: measuring %s again"
                % (bad, ", ".join("T%d" % t for t, r in redo) or "nothing"))
            refs.append(new)
            refs.append(again)
            for t, r in redo:
                tool_runs[t].remove(r)
            for t, r in redo:
                measure(t, "T%d (again, after the sensor moved)" % t)
            if redo:
                measure_ref()
        self._pick(rt, False)
        if settle:
            self._measure(gcmd, "T%d settle pass (discarded)" % rt, samples=1)
        refs.append(self._measure(gcmd, "T%d reference" % rt))
        since = 0
        for rnd in range(pickups):
            order = others if rnd % 2 == 0 else list(reversed(others))
            for i, t in enumerate(order):
                measure(t, "T%d (pickup %d/%d)" % (t, rnd + 1, pickups))
                since += 1
                end = rnd == pickups - 1 and i == len(order) - 1
                if (end or (ref_every and since >= ref_every)
                        or (not ref_every and i == len(order) - 1)):
                    measure_ref()
                    since = 0
        return refs, tool_runs

    def _ref_step(self, a, b):
        """'' when reference b is within ref_step_max plus the drift
        allowance of reference a, else the step as text"""
        allow = self.drift_rate * abs(b["at"] - a["at"]) / 60.0
        bad = ["%s %+.4f" % (k.upper(), b[k] - a[k])
               for k, lim in zip(("x", "y", "z")[:3 if self.measure_z else 2],
                                 self.ref_step_max)
               if abs(b[k] - a[k]) > lim + allow]
        return " ".join(bad) + (" mm" if bad else "")

    def _offsets(self, refs, tool_runs):
        return drift_offsets(refs, tool_runs)

    @staticmethod
    def _stats(vals):
        mean = sum(vals) / len(vals)
        return mean, (max(vals) - min(vals)) if len(vals) > 1 else 0.0

    def _report(self, gcmd, t0_runs, offs, title):
        lines = [title]
        t0x = [r["x"] for r in t0_runs]
        t0y = [r["y"] for r in t0_runs]
        t0z = [r["z"] for r in t0_runs]
        lines.append("T%d (reference) drift over %d measurements: X %.4f  Y %.4f%s mm"
                     % (self._ref_tool(), len(t0_runs), max(t0x) - min(t0x),
                        max(t0y) - min(t0y), ("  Z %.4f" % (max(t0z) - min(t0z)))
                        if self.measure_z else ""))
        result = {0: (0.0, 0.0, 0.0)}
        worst = 0.0
        for t in sorted(offs):
            o = offs[t]
            mx, sx = self._stats([v[0] for v in o])
            my, sy = self._stats([v[1] for v in o])
            mz, sz = self._stats([v[2] for v in o])
            worst = max(worst, sx, sy)
            result[t] = (mx, my, mz)
            if self.measure_z:
                lines.append("T%d offset X %+.4f  Y %+.4f  Z %+.4f   spread X %.4f"
                             "  Y %.4f  Z %.4f  (%d pickups)" % (
                                 t, mx, my, mz, sx, sy, sz, len(o)))
            else:
                lines.append("T%d offset X %+.4f  Y %+.4f   spread X %.4f"
                             "  Y %.4f  (%d pickups)" % (
                                 t, mx, my, sx, sy, len(o)))
        # 0.05 mm: over 5.2 sigma of the difference of two pickups [EL-PY-016]
        if worst > 0.05:
            lines.append("WARNING: XY spread %.3f mm is well above the expected"
                         " 0.02-0.03 mm" % worst)
        gcmd.respond_info("\n".join(lines))
        return result

    def _wrap(self, gcmd, fn):
        try:
            return fn()
        except (AlignError, self.printer.command_error) as e:
            try:
                th = self._toolhead()
                if self.face_z is not None:
                    pos = th.get_position()
                    if pos[2] < self.face_z + self.safe_height:
                        self._move(z=self.face_z + self.safe_height,
                                   speed=self.z_speed)
            except Exception:
                logging.exception("indx_tool_align: lift after abort failed")
            raise gcmd.error("INDX_ALIGN aborted: %s" % (e,))
        finally:
            self.run_method = None

    # ---- commands ---------------------------------------------------------
    def cmd_INDX_ALIGN_QUERY(self, gcmd):
        gcmd.respond_info("Tool alignment sensor: %s" % (
            "TRIGGERED" if self._triggered() else "open"))

    def cmd_INDX_ALIGN_SET_SENSOR(self, gcmd):
        pos = self._toolhead().get_position()
        frm = gcmd.get("FROM_TOOLHEAD", "").upper()
        x = gcmd.get_float("X", pos[0] if "XY" in frm else self.sensor_x)
        y = gcmd.get_float("Y", pos[1] if "XY" in frm else self.sensor_y)
        z = gcmd.get_float("FACE_Z", pos[2] if "Z" in frm.replace("XY", "")
                           else self.face_z)
        configfile = self.printer.lookup_object("configfile")
        for k, v in (("sensor_x", x), ("sensor_y", y), ("face_z", z)):
            if v is not None:
                setattr(self, k, v)
                configfile.set(self.name, k, "%.3f" % v)
        gcmd.respond_info("Alignment sensor at X %s Y %s, face Z %s. Run"
                          " SAVE_CONFIG to keep it." % (x, y, z))

    def cmd_INDX_ALIGN_PROBE_Z(self, gcmd):
        def run():
            self.last_z = None
            self._require_setup()
            self._check_heaters(turn_off=True)
            self._enter_sensor()
            z, s = self._probe_z(
                self.sensor_x, self.sensor_y,
                gcmd.get_int("SAMPLES", self.samples, minval=0),
                coarse_speed=gcmd.get_float("SPEED", None, above=0.0))
            self.last_z = {"tool": self._active_tool(), "z": round(z, 4),
                           "spread": round(s, 4)}
            gcmd.respond_info(
                "Trigger at Z %.4f = %.3f mm above the face (spread %.4f)."
                " Set clearance a few tenths below this so XY passes trigger"
                % (z, z - self.face_z, s))
        self._wrap(gcmd, run)

    def _method(self, gcmd):
        # SWEEP_TAIL=, SWEEP_PAIRS=, SWEEP_SPEED= for this command only
        # (tuning)
        self.sweep_tail = gcmd.get_float("SWEEP_TAIL", self.cfg_sweep_tail,
                                         above=0.05)
        self.sweep_pairs = gcmd.get_int("SWEEP_PAIRS", self.cfg_sweep_pairs,
                                        minval=1)
        self.sweep_speed = gcmd.get_float("SWEEP_SPEED", self.cfg_sweep_speed,
                                          above=0.0, maxval=10.0)
        m = gcmd.get("METHOD", self.method).lower()
        if m not in ("probe", "sweep"):
            raise gcmd.error("METHOD=probe or METHOD=sweep")
        return m

    def cmd_INDX_ALIGN_MEASURE(self, gcmd):
        def run():
            self._require_setup()
            self._check_heaters(turn_off=True)
            self.last = self._measure(
                gcmd, "T%d" % self._active_tool(),
                gcmd.get_int("SAMPLES", self.samples, minval=1),
                dry_run=bool(gcmd.get_int("DRY_RUN", 0)),
                method=self._method(gcmd))
        self._wrap(gcmd, run)

    def cmd_INDX_ALIGN_CALIBRATE(self, gcmd):
        def run():
            self._require_setup()
            self._check_heaters(turn_off=True)
            self.run_method = self._method(gcmd)
            tools = self._tools(gcmd)
            pickups = gcmd.get_int("PICKUPS", self.pickups, minval=1)
            ref_every = gcmd.get_int("REF_EVERY", gcmd.get_int(
                "T0_EVERY", self.ref_every, minval=0), minval=0)
            settle = gcmd.get_int("SETTLE", int(self.settle_pass))
            self.ref_first = self.ref_last = None
            self.ref_steps = []
            t0_runs, runs = self._run_calibration(gcmd, tools, pickups,
                                                  ref_every, settle)
            res = self._report(gcmd, t0_runs, self._offsets(t0_runs, runs),
                               "INDX_ALIGN results (tool center minus the"
                               " reference T%d, toolhead mm):" % tools[0])
            self.last_ref = tools[0]
            self.ref_first, self.ref_last = [
                [round(r[k], 4) for k in ("x", "y", "z")]
                for r in (t0_runs[0], t0_runs[-1])]
            self.last_offsets = {str(k): list(v) for k, v in res.items()}
            gcmd.respond_info("Nothing saved. INDX_ALIGN_APPLY CONFIRM=1 writes"
                              " X/Y (add Z=1 for Z) to tN_offset_*.")
        self._wrap(gcmd, run)

    def cmd_INDX_ALIGN_REPEATABILITY(self, gcmd):
        def run():
            self._require_setup()
            self._check_heaters(turn_off=True)
            self.run_method = self._method(gcmd)
            runs = gcmd.get_int("RUNS", self.runs, minval=2)
            if gcmd.get_int("STATIC", 0):
                # Mounted tool only, no tool changes: sensor + method noise
                res = [self._measure(gcmd, "run %d/%d" % (i + 1, runs))
                       for i in range(runs)]
                lines = ["Static repeatability, T%d, %d runs (%s):" % (
                    self._active_tool(), runs, res[0]["method"])]
                for k in ("x", "y", "z")[:3 if self.measure_z else 2]:
                    v = [r[k] for r in res]
                    lines.append("  %s spread %.4f mm, std %.4f" % (
                        k.upper(), max(v) - min(v), statistics.pstdev(v)))
                lines.append("  mean time per measurement %.0f s" % (
                    sum(r["time"] for r in res) / runs))
                gcmd.respond_info("\n".join(lines))
                return
            tools = self._tools(gcmd)
            t0_all, offs_all = [], {}
            for i in range(runs):
                gcmd.respond_info("Repeatability run %d/%d" % (i + 1, runs))
                t0_runs, tr = self._run_calibration(
                    gcmd, tools, 1, self.ref_every,
                    self.settle_pass and i == 0)
                t0_all += t0_runs
                for t, o in self._offsets(t0_runs, tr).items():
                    offs_all.setdefault(t, []).extend(o)
            self._report(gcmd, t0_all, offs_all,
                         "Repeatability over %d full runs (spread = max-min):"
                         % runs)
        self._wrap(gcmd, run)

    def cmd_INDX_ALIGN_APPLY(self, gcmd):
        if not self.last_offsets:
            raise gcmd.error("No INDX_ALIGN_CALIBRATE result to apply")
        if self.last_ref != self._ref_tool():
            raise gcmd.error("The reference tool changed since the measurement"
                             " (T%s then, T%d now): run INDX_ALIGN_CALIBRATE again"
                             % (self.last_ref, self._ref_tool()))
        apply_z = gcmd.get_int("Z", 0)
        if apply_z and not self.measure_z:
            raise gcmd.error("Z=1: this sensor does not measure Z (measure_z:"
                             " False); the Z offsets come from CAL_Z")
        lines = []
        for t, (x, y, z) in sorted(self.last_offsets.items(),
                                    key=lambda kv: int(kv[0])):
            if t == str(self.last_ref):
                continue
            lines.append("T%s X %+.3f Y %+.3f%s" % (
                t, x, y, (" Z %+.3f" % z) if apply_z else ""))
        if not gcmd.get_int("CONFIRM", 0):
            gcmd.respond_info("Would write:\n" + "\n".join(lines) +
                              "\nRepeat with CONFIRM=1 to save.")
            return
        for t, (x, y, z) in sorted(self.last_offsets.items(),
                                    key=lambda kv: int(kv[0])):
            if t == str(self.last_ref):
                continue
            for k, v in (("x", x), ("y", y)) + ((("z", z),) if apply_z else ()):
                self.gcode.run_script_from_command(
                    "SAVE_VARIABLE VARIABLE=t%s_offset_%s VALUE=%.3f" % (t, k, v))
        gcmd.respond_info("Saved:\n" + "\n".join(lines) +
                          "\nApplied on the next tool change.")


def ref_at(refs, at):
    """The reference ([x, y, z]) at time at, linear between the two
    reference measurements around it (the nearest one outside them)."""
    refs = sorted(refs, key=lambda r: r["at"])
    if at <= refs[0]["at"] or len(refs) == 1:
        r = refs[0]
        return [r["x"], r["y"], r["z"]]
    for a, b in zip(refs, refs[1:]):
        if at <= b["at"]:
            span = b["at"] - a["at"]
            f = (at - a["at"]) / span if span > 0 else 0.5
            return [a[k] + (b[k] - a[k]) * f for k in ("x", "y", "z")]
    r = refs[-1]
    return [r["x"], r["y"], r["z"]]


def drift_offsets(refs, tool_runs):
    """Each tool measurement minus the reference interpolated to its own
    moment: {tool: [(dx, dy, dz), ...]}"""
    out = {}
    for t, runs in tool_runs.items():
        offs = []
        for r in runs:
            rx, ry, rz = ref_at(refs, r["at"])
            offs.append((r["x"] - rx, r["y"] - ry, r["z"] - rz))
        out[t] = offs
    return out


class AxisEndstop:
    """Endstop on the sensor pin driven by the steppers of one axis."""
    def __init__(self, printer, ppins, pin, axis):
        self.printer = printer
        self.axis = axis
        self.mcu_endstop = ppins.setup_pin("endstop", pin)
        printer.register_event_handler("klippy:mcu_identify", self._identify)
        self.get_mcu = self.mcu_endstop.get_mcu
        self.add_stepper = self.mcu_endstop.add_stepper
        self.get_steppers = self.mcu_endstop.get_steppers
        self.home_start = self.mcu_endstop.home_start
        self.home_wait = self.mcu_endstop.home_wait
        self.query_endstop = self.mcu_endstop.query_endstop

    def _identify(self):
        kin = self.printer.lookup_object("toolhead").get_kinematics()
        for stepper in kin.get_steppers():
            if stepper.is_active_axis(self.axis):
                self.add_stepper(stepper)

    def get_position_endstop(self):
        return 0.0


def load_config(config):
    return IndxToolAlign(config)
