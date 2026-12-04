# CoreXY sensorless homing on the first stall of either driver
#
# On CoreXY both motors move for an X or a Y home, but Klipper watches only
# the homed axis's own driver: Y homing ends on stepper_y's StallGuard, X on
# stepper_x's. When the other motor takes the load at the stop first, it can
# slip whole cycles before the watched driver registers a stall, and the
# home lands a cycle off. [EL-PY-011]
#
# This module makes every X and Y homing move watch both drivers' DIAG pins
# against one trigger sync: whichever stalls first stops both motors. Each
# pin reports its own trigger reason, so the trigger time (which sets the
# homed position) comes from the pin that fired. The pins are armed only
# once the gantry is up to homing speed (speed / acceleration after the move
# starts, plus margin), so the acceleration ripple cannot read as a stall.
#
# [xy_dual_stall]
# #enable: True            # XY_DUAL_STALL ENABLE=0|1 at runtime
# #arm_delay: True         # arm the pins only once at homing speed
# #arm_margin: 0.25        # extra fraction of the acceleration time
# #arm_extra: 0.005        # and extra seconds
#
#   XY_DUAL_STALL [ENABLE=0|1] [ARM=0|1]   show or change; lists which driver
#       ended the last homes
#   COREXY_MOTOR_HOME [EXIT=30] [VERIFY=1] [SPEED=40] [BACKOFF=6] [HOLD=<A>] [CURRENT=<A>]
#       home X/Y from wherever the head is (put there by hand, motors off)
#       with one-motor contacts only: straight out in +Y, motor A alone to a
#       stop, motor B alone into the Y stop and the X stop: a rough frame
#       (where these contacts happen depends on the start, and a stop does
#       not read the same along its length). VERIFY=1 (default) then makes
#       the reference: COREXY_MOTOR_TOUCH APPLY=1, B-only touches of both
#       stops at the same place every time, phase snapped, which set the
#       frame and the start reading. More than TOL (0.5 mm) between the two
#       means a false stall. Reports where the head started (a dock, say)
#       and leaves X/Y homed; VERIFY=0 leaves the rough frame.
#       The 30 mm exit is blind: for starts at the front (docks, camera) only. Needs Z clear of
#       everything for the diagonal moves (the caller lifts Z first)
#   COREXY_MOTOR_PHASE [CALIBRATE=1] [CLEAR=1]   the trigger phases seen in
#       the one-motor contacts (A at the X or Y stop, B at the Y and X stop);
#       CALIBRATE=1 saves each type's reference (save_variables
#       xy_touch_phase_<type>) and from then on every contact is snapped to it
#   COREXY_MOTOR_TOUCH [APPLY=1] [BACKOFF=15] [OVER=4] [SPEED=40] [SIDE=40]
#       [HOLD=<A>] [CURRENT=<A>] [ALIGN=0] [ALIGN_MOD=64] [TRAVEL=100] [LEAVE=3]
#       [CONFIRM=1.0] [AGREE=0.06] [PRE=0.5]   after X/Y homing: touch the Y stop and the
#       X stop with motor B alone (A does not move and holds at HOLD, default
#       run current + 20 %; B at CURRENT, default its home current) and report
#       where the stops read; APPLY=1 corrects the X/Y position by that
#
# Needs both DIAG pins on the same MCU (the usual case: one mainboard).
# Copyright (C) 2026 Bondtech AB. GPLv3.
import collections
import logging

from klippy import chelper
from klippy.mcu import MCU_trsync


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



def _homing_move(printer, endstops, toolhead):
    from klippy.extras.homing import HomingMove
    try:
        return HomingMove(printer, endstops, toolhead)
    except TypeError:
        # Kalico's command rework (wip): gcmd is required, the move ignores it
        # [EL-PY-021]
        return HomingMove(printer, endstops, toolhead, None)

REASON_SECOND = 0          # never used by Klipper as a trigger reason
HOMING_START_DELAY = 0.001


class DualStallEndstop:
    """One rail's endstop that also triggers on the other driver's stall."""

    def __init__(self, owner, primary, secondary, name, other_name, single=False):
        self.single = single
        self.owner = owner
        self.primary = primary
        self.secondary = secondary
        self.name = name
        self.other_name = other_name

    # Identity: the TMC drivers enable their DIAG output for a homing move
    # only when their own endstop is in it (`mcu_endstop in endstops`); both
    # are, through this object.
    def __eq__(self, other):
        if self.single:
            return other is self or other is self.primary
        return other is self or other is self.primary or other is self.secondary

    def __hash__(self):
        return id(self)

    def get_mcu(self):
        return self.primary.get_mcu()

    def add_stepper(self, stepper):
        self.primary.add_stepper(stepper)

    def get_steppers(self):
        return self.primary.get_steppers()

    def query_endstop(self, print_time):
        return self.primary.query_endstop(print_time)

    def _arm_time(self, print_time, rest_time):
        o = self.owner
        o.last_arm = None
        if not o.arm_delay:
            return print_time
        steppers = self.primary.get_steppers()
        if not steppers or rest_time <= 0.0:
            return print_time
        speed = steppers[0].get_step_dist() / rest_time
        accel = o.toolhead.get_status(0.0)["max_accel"]
        t_acc = speed / accel if accel > 0 else 0.0
        delay = HOMING_START_DELAY + t_acc * (1.0 + o.arm_margin) + o.arm_extra
        o.last_arm = (round(speed, 1), round(accel, 0), round(delay, 4))
        return print_time + delay

    def home_start(self, print_time, sample_time, sample_count, rest_time, triggered=True):
        o = self.owner
        p, s = self.primary, self.secondary
        if not o.enable and not self.single:
            self._both = False
            return p.home_start(print_time, sample_time, sample_count, rest_time, triggered)
        self._both = True
        p._check_connected()
        mcu = p._mcu
        clock = mcu.print_time_to_clock(print_time)
        arm_clock = mcu.print_time_to_clock(self._arm_time(print_time, rest_time))
        rest_ticks = mcu.print_time_to_clock(print_time + rest_time) - clock
        p._rest_ticks = s._rest_ticks = rest_ticks
        completion = p._dispatch.start(print_time)
        tr_oid = p._dispatch.get_oid()
        sample_ticks = mcu.seconds_to_clock(sample_time)
        p._home_cmd.send([p._oid, arm_clock, sample_ticks, sample_count, rest_ticks,
                          triggered ^ p._invert, tr_oid, MCU_trsync.REASON_ENDSTOP_HIT], reqclock=arm_clock)
        if not self.single:
            s._home_cmd.send([s._oid, arm_clock, sample_ticks, sample_count, rest_ticks,
                              triggered ^ s._invert, tr_oid, REASON_SECOND], reqclock=arm_clock)
        return completion

    def home_wait(self, home_end_time):
        p, s = self.primary, self.secondary
        if not getattr(self, "_both", False):
            t = p.home_wait(home_end_time)
            self.owner.note(self.name, self.name if t > 0.0 else None)
            return t
        p._dispatch.wait_end(home_end_time)
        p._home_cmd.send([p._oid, 0, 0, 0, 0, 0, 0, 0])
        if not self.single:
            s._home_cmd.send([s._oid, 0, 0, 0, 0, 0, 0, 0])
        # TriggerDispatch.stop(), keeping the raw trigger reason
        ffi_main, ffi_lib = chelper.get_ffi()
        ffi_lib.trdispatch_stop(p._dispatch._trdispatch)
        res = [t.stop() for t in p._dispatch._trsyncs]
        if any(r >= MCU_trsync.REASON_COMMS_TIMEOUT for r in res):
            raise p._mcu.get_printer().command_error("Communication timeout during homing")
        reason = res[0]
        if reason == MCU_trsync.REASON_ENDSTOP_HIT:
            hit, who = p, self.name
        elif reason == REASON_SECOND:
            hit, who = s, self.other_name
        else:
            self.owner.note(self.name, None)
            return 0.0
        self.owner.note(self.name, who)
        if hit._mcu.is_fileoutput():
            return home_end_time
        params = hit._query_cmd.send([hit._oid])
        next_clock = hit._mcu.clock32_to_clock64(params["next_clock"])
        return hit._mcu.clock_to_print_time(next_clock - hit._rest_ticks)


class TouchDisagree(Exception):
    """COREXY_MOTOR_TOUCH: three touches of a stop that do not agree."""


class XYDualStall:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.enable = config.getboolean("enable", True)
        self.arm_delay = config.getboolean("arm_delay", True)
        self.arm_margin = config.getfloat("arm_margin", 0.25, minval=0.0)
        self.arm_extra = config.getfloat("arm_extra", 0.005, minval=0.0)
        self.toolhead = None
        self.last_arm = None
        self.history = collections.deque(maxlen=20)
        self.printer.register_event_handler("klippy:connect", self._connect)
        gcode = self.printer.lookup_object("gcode")
        gcode.register_command(
            "XY_DUAL_STALL", self.cmd_XY_DUAL_STALL,
            desc="CoreXY homing on the first stall of either driver: ENABLE=0|1 ARM=0|1")
        gcode.register_command(
            "COREXY_MOTOR_HOME", self.cmd_COREXY_MOTOR_HOME,
            desc="Home X/Y from an unknown position with one-motor contacts only (no lost steps): reports where the head started")
        gcode.register_command(
            "COREXY_MOTOR_TOUCH", self.cmd_COREXY_MOTOR_TOUCH,
            desc="Touch the X and Y stops with motor B alone while motor A holds: reports (APPLY=1 corrects) the X/Y position")
        self.touch_last = None
        self.touch_snaps = []
        self.phase_log = {}
        self.phase_ref = {}
        self.printer.register_event_handler("klippy:ready", self._load_phase_ref)
        gcode.register_command(
            "COREXY_MOTOR_PHASE", self.cmd_COREXY_MOTOR_PHASE,
            desc="Show the trigger phases of the one-motor contacts; CALIBRATE=1 saves them as snap references, CLEAR=1 forgets the log")
        self.home_last = None

    def _connect(self):
        self.toolhead = self.printer.lookup_object("toolhead")
        kin = self.toolhead.get_kinematics()
        rails = getattr(kin, "rails", [])
        if len(rails) < 2:
            raise self.printer.config_error("xy_dual_stall: needs CoreXY kinematics")
        rx, ry = rails[0], rails[1]
        ex, nx = rx.endstops[0]
        ey, ny = ry.endstops[0]
        if ex.get_mcu() is not ey.get_mcu():
            raise self.printer.config_error("xy_dual_stall: the X and Y DIAG pins must be on the same MCU")
        self.rails = (rx, ry)
        self.raw = (ex, ey)
        # DualStallEndstop uses private Kalico attributes on MCU_endstop and
        # MCU_trsync.  Verify them here at connect time so a Kalico build that
        # renamed or removed them produces a clear error on startup rather than
        # an AttributeError in the middle of a homing move.
        _ENDSTOP_ATTRS = ("_check_connected", "_home_cmd", "_oid", "_rest_ticks",
                          "_invert", "_mcu", "_dispatch", "_query_cmd")
        _DISPATCH_ATTRS = ("_trdispatch", "_trsyncs", "start", "wait_end", "get_oid")
        missing = [a for a in _ENDSTOP_ATTRS if not hasattr(ex, a)]
        missing += [a for a in _DISPATCH_ATTRS if not hasattr(getattr(ex, "_dispatch", None), a)]
        if missing:
            raise self.printer.config_error(
                "xy_dual_stall: Kalico private attributes not found on MCU_endstop"
                " or its dispatch object: %s.  This build may be incompatible." % ", ".join(missing))
        rx.endstops[0] = (DualStallEndstop(self, ex, ey, nx, ny), nx)
        ry.endstops[0] = (DualStallEndstop(self, ey, ex, ny, nx), ny)
        logging.info("xy_dual_stall: X and Y homing stop on the first stall of %s or %s", nx, ny)

    # ---- homing from an unknown position with one-motor contacts only ----
    # Every contact with a stop is made by one motor alone, at its low home
    # current, ending on its own driver's stall; the other motor does not
    # move and holds with extra current. No two-motor contact, so no lost
    # steps: every position since the start follows from the step counts.
    #   1. straight out in +Y (EXIT, free travel)
    #   2. motor A alone towards the corner (+X +Y) until it stalls on
    #      whichever stop it meets
    #   3. motor B alone into the Y stop, 4. motor B alone into the X stop
    # With A still during 3 and 4, those two contacts give both motors'
    # offsets: Y stop: (A - B_y) / 2 = Y endstop, X stop: (A + B_x) / 2 = X
    # endstop. The start (where the head was put by hand) and the position
    # now follow from the counts.
    def _counts(self):
        sa = self.rails[0].get_steppers()[0]
        sb = self.rails[1].get_steppers()[0]
        return sa.get_mcu_position(), sb.get_mcu_position(), sa.get_step_dist(), sb.get_step_dist()

    # ---- stepper phase snapping of the one-motor contacts ----
    # StallGuard is evaluated once per full step, so a contact's trigger count
    # can land a full step (16 counts at 16 microsteps, 32 at 32) late: the
    # motor runs on into the stop's give by that much and springs back, it
    # does not slip. Where the moving motor meets a stop depends on where
    # the holding one stands (X stop: A + B = 2 X, Y stop: A - B = 2 Y), so
    # each contact is judged by the combined phase of both motors (phase A +
    # phase B at the X stop, phase A - phase B at the Y stop, mod the
    # driver's phase count), which the stop fixes. The moving motor's
    # trigger is snapped to the nearest count that gives the calibrated
    # combined phase (the early contact, per contact type). Only the stop
    # reading moves; the motor's later counts stand.
    PHASE_KEYS = ("a_x", "a_y", "b_y", "b_x")

    def _phase(self, motor, count):
        name = self.rails[0 if motor == "a" else 1].get_steppers()[0].get_name()
        for drv in ("tmc5160", "tmc2209", "tmc2240", "tmc2130", "tmc2660"):
            t = self.printer.lookup_object("%s %s" % (drv, name), None)
            if t is not None and hasattr(t, "get_phase_offset"):
                off, phases = t.get_phase_offset()
                if off is None:
                    return None, phases
                return (count + off) % phases, phases
        return None, None

    def _snap(self, key, motor, count, other):
        """count: the moving motor's trigger count, other: the holding one's.
        Returns (snapped count, overrun in counts, or None when not snapped)."""
        pm, phases = self._phase(motor, count)
        po, _ = self._phase("b" if motor == "a" else "a", other)
        if pm is None or po is None:
            return count, None
        pa, pb = (pm, po) if motor == "a" else (po, pm)
        # the combined phase rises with the mover's count except for B at the
        # Y stop (A - B)
        sign = -1 if (key == "b_y") else 1
        ph = (pa + pb) % phases if key.endswith("x") else (pa - pb) % phases
        self.phase_log.setdefault(key, collections.deque(maxlen=50)).append(ph)
        ref = self.phase_ref.get(key)
        if ref is None:
            return count, None
        delta = (ph - int(ref)) % phases
        if delta >= phases // 2:
            delta -= phases
        if abs(delta) > phases // 2 - phases // 8:
            raise self.printer.command_error(
                "COREXY_MOTOR: %s contact at phase %d, %+d from its calibrated %d: "
                "recalibrate with COREXY_MOTOR_PHASE CALIBRATE=1" % (key, ph, delta, int(ref)))
        return count - sign * delta, sign * delta

    def _align(self, motor, gcode, ref=0, mod=None):
        # StallGuard fires on the moving motor's own full-step grid, so where
        # the stop falls on that grid (and which step fires) depends on where
        # the holding motor stands. Before a contact the holding motor is
        # moved alone to a fixed phase (at most half a cycle, 0.2 mm of belt):
        # the stop then always falls at the same point of the mover's grid.
        # mod: the phase only matters modulo this (16 = a full step: moving
        # the holder a full step moves the stop a full step of the mover, so
        # the same grid point), and the holder takes the nearest such phase.
        sa, sb, sda, sdb = self._counts()
        ph, phases = self._phase(motor, sa if motor == "a" else sb)
        if ph is None:
            return 0
        m = mod or phases
        d = (ref - ph) % m
        if d >= m // 2:
            d -= m
        if d:
            h = d * (sda if motor == "a" else sdb) / 2.0
            dx, dy = (h, h) if motor == "a" else (h, -h)
            gcode.run_script_from_command("G91\nG1 X%.6f Y%.6f F600\nG90\nM400" % (dx, dy))
        return d

    def _load_phase_ref(self):
        sv = self.printer.lookup_object("save_variables", None)
        allv = sv.allVariables if sv is not None else {}
        self.phase_ref = {k: int(allv["xy_touch_phase_" + k]) for k in self.PHASE_KEYS
                          if isinstance(allv.get("xy_touch_phase_" + k), (int, float))}

    def cmd_COREXY_MOTOR_PHASE(self, gcmd):
        if gcmd.get_int("CLEAR", 0):
            self.phase_log = {}
        lines = ["COREXY_MOTOR_PHASE: calibrated %s" % (self.phase_ref or "none")]
        new = dict(self.phase_ref)
        for k in self.PHASE_KEYS:
            obs = list(self.phase_log.get(k, []))
            if not obs:
                continue
            hist = collections.Counter(obs)
            lines.append("  %s: %d contacts, phases %s" % (
                k, len(obs), ", ".join("%d x%d" % (q, n) for q, n in sorted(hist.items()))))
            if len(obs) >= 5:
                # The reference is the early contact, the stall right at the
                # stop; a contact can also fire one full step later, so the
                # phases fall in two groups. The early group starts the arc
                # after the largest empty gap on the phase circle (the phase
                # count from the driver, as _snap uses it); its median is the
                # reference, and a late contact snaps back by a full step.
                # [EL-PY-012]
                P = self._phase(k[0], 0)[1] or 64
                fs = P // 4
                u = sorted(set(obs))
                g, i = max((((u[(j + 1) % len(u)] - u[j]) % P) or P, j) for j in range(len(u)))
                lo = u[(i + 1) % len(u)]
                early = sorted((q - lo) % P for q in obs if (q - lo) % P < fs // 2)
                new[k] = (lo + early[len(early) // 2]) % P
        if gcmd.get_int("CALIBRATE", 0):
            if new == self.phase_ref:
                raise gcmd.error("COREXY_MOTOR_PHASE: needs at least 5 contacts of a type "
                                 "(run COREXY_MOTOR_TOUCH or COREXY_MOTOR_HOME a few times)")
            val = ", ".join("%s %d" % (k, v) for k, v in sorted(new.items()))
            self.printer.lookup_object("gcode").run_script_from_command("\n".join(
                "SAVE_VARIABLE VARIABLE=xy_touch_phase_%s VALUE=%d" % (k, v) for k, v in sorted(new.items())))
            self.phase_ref = new
            lines.append("  saved %s" % val)
        gcmd.respond_info("\n".join(lines))

    def _hmove(self, motor, sx, sy, d, speed):
        # one motor moves (A: sx = sy, B: sx = -sy) d mm along X and Y into a
        # stop; returns the trigger counts of both motors, or None when it
        # ran the whole way without a stall
        th = self.toolhead
        x, y, z, e = th.get_position()[:4]
        th.set_position([x - sx * d, y - sy * d, z, e])
        raw = self.raw[0] if motor == "a" else self.raw[1]
        other = self.raw[1] if motor == "a" else self.raw[0]
        es = DualStallEndstop(self, raw, other, "motor_" + motor, "other", single=True)
        hm = _homing_move(self.printer, [(es, "motor_" + motor)], th)
        try:
            hm.homing_move([x, y, z, e], speed, probe_pos=True)
        except self.printer.command_error as err:
            if "No trigger" not in str(err):
                raise
            return None
        finally:
            cx, cy, cz, ce = th.get_position()[:4]
            th.set_position([cx + sx * d, cy + sy * d, cz, ce])
        names = (self.rails[0].get_steppers()[0].get_name(), self.rails[1].get_steppers()[0].get_name())
        trig = {sp.stepper_name: sp.trig_pos for sp in hm.stepper_positions}
        start = {sp.stepper_name: sp.start_pos for sp in hm.stepper_positions}
        mover = names[0] if motor == "a" else names[1]
        if trig[mover] == start[mover]:
            raise self.printer.command_error("COREXY_MOTOR_HOME: motor %s stalled before it moved" % motor.upper())
        return trig[names[0]], trig[names[1]]

    def _recentre(self):
        # the counts are the measurement, so the working frame can be put
        # anywhere: keep it mid-range so the short moves stay inside limits
        (xmin, xmax), (ymin, ymax) = self.rails[0].get_range(), self.rails[1].get_range()
        p = self.toolhead.get_position()
        self.toolhead.set_position([(xmin + xmax) / 2.0, (ymin + ymax) / 2.0, p[2], p[3]], homing_axes="xy")

    def _contact(self, motor, sx, sy, d, speed, gcode, back=6.0, over=3.0):
        # seek, then confirm: a long run can false-stall on the way
        # [EL-PY-013], so after each stall the motor backs off and touches again
        # from close by. Only the confirming touch counts; when it runs past
        # the point without a stall, the first stall was false and the seek
        # goes on from there.
        th = self.toolhead
        left = d
        for _ in range(6):
            p0 = th.get_position()
            if self._hmove(motor, sx, sy, left, speed) is None:
                raise self.printer.command_error(
                    "COREXY_MOTOR_HOME: motor %s found no stop within %.0f mm" % (motor.upper(), d))
            p1 = th.get_position()
            left -= abs(p1[0] - p0[0])
            self._recentre()
            gcode.run_script_from_command(
                "G91\nG1 X%.4f Y%.4f F3000\nG90\nM400\nG4 P100" % (-sx * back, -sy * back))
            res = self._hmove(motor, sx, sy, back + over, speed)
            self._recentre()
            if res is not None:
                return res
            left -= over
            if left <= 0:
                break
        raise self.printer.command_error(
            "COREXY_MOTOR_HOME: motor %s kept stalling without a stop to confirm it" % motor.upper())

    def _hook(self, name):
        # The printer's own driver switch around StallGuard contacts (homing
        # values vs printing values, e.g. an autotuned chopper for printing:
        # on a TMC2209 StallGuard runs in stealthChop, so its PWM settings
        # decide the stall signal). The same hooks G28 runs in homing.cfg.
        if self.printer.lookup_object("gcode_macro %s" % name, None) is not None:
            self.printer.lookup_object("gcode").run_script_from_command(name)

    def cmd_COREXY_MOTOR_HOME(self, gcmd):
        th = self.toolhead
        rx, ry = self.rails
        xend, yend = rx.position_endstop, ry.position_endstop
        (xmin, xmax), (ymin, ymax) = rx.get_range(), ry.get_range()
        if xend < xmax - 1 or yend < ymax - 1:
            raise gcmd.error("COREXY_MOTOR_HOME: needs the X and Y endstops at their maximum")
        exit_y = gcmd.get_float("EXIT", 30.0, minval=0.0, maxval=100.0)   # out of the docks past the clearance line; front starts only
        verify = gcmd.get_int("VERIFY", 1)
        # head speed on the diagonal (mm/s); the moving motor runs sqrt(2)
        # times faster (about 57 mm/s at 40) [EL-PY-018]
        speed = gcmd.get_float("SPEED", 40.0, above=1.0, maxval=200.0)
        back = gcmd.get_float("BACKOFF", 6.0, above=1.0, maxval=30.0)
        ra, ha, hoa = self._tmc_currents("stepper_x")
        rb, hb, hob = self._tmc_currents("stepper_y")
        hold_a = gcmd.get_float("HOLD", ra * 1.2, above=0.0)
        hold_b = gcmd.get_float("HOLD", rb * 1.2, above=0.0)
        cur_a = gcmd.get_float("CURRENT", hoa, above=0.0)
        cur_b = gcmd.get_float("CURRENT", hob, above=0.0)
        gcode = self.printer.lookup_object("gcode")
        span = (xmax - xmin) + (ymax - ymin) + 20.0
        def cur(a, b, a_hold=None, b_hold=None):
            # hold current = run current unless given (the motor that holds)
            gcode.run_script_from_command(
                "SET_TMC_CURRENT STEPPER=stepper_x CURRENT=%.3f HOLDCURRENT=%.3f\n"
                "SET_TMC_CURRENT STEPPER=stepper_y CURRENT=%.3f HOLDCURRENT=%.3f\nG4 P100" % (
                    a, a if a_hold is None else a_hold, b, b if b_hold is None else b_hold))
        # an arbitrary frame in the middle, X/Y marked homed so moves are allowed
        x, y, z, e = th.get_position()[:4]
        xc, yc = (xmin + xmax) / 2.0, (ymin + ymax) / 2.0
        def center():
            # any frame works (the counts are the measurement): keep it inside
            # the limits so the next short moves are allowed
            p = th.get_position()
            th.set_position([xc, yc, p[2], p[3]], homing_axes="xy")
        # X/Y stay homed only once the frame is set at the end; any failure
        # before that (a raise, a slip, a failed restore) leaves them unhomed
        framed = restored = False
        center()
        try:
            gcode.run_script_from_command(
                "SET_STEPPER_ENABLE STEPPER=stepper_x ENABLE=1\nSET_STEPPER_ENABLE STEPPER=stepper_y ENABLE=1\nG4 P200")
            a0, b0, sda, sdb = self._counts()
            # the printer's homing driver values for the contacts (StallGuard
            # tuned values), its printing values back after
            self._hook("_INDX_XY_HOME_BEGIN")
            # 1. straight out of the dock
            if exit_y > 0:
                gcode.run_script_from_command("G91\nG1 Y%.3f F3000\nG90\nM400" % exit_y)
            # 2. motor A alone to whichever stop
            cur(cur_a, hold_b)
            self._align("b", gcode)
            a1, b1 = self._contact("a", +1, +1, span / 2.0, speed, gcode)
            center()
            gcode.run_script_from_command("G91\nG1 X%.3f Y%.3f F3000\nG90\nM400" % (-back, -back))
            # 3. motor B alone into the Y stop, 4. into the X stop
            cur(hold_a, cur_b)
            self._align("a", gcode)
            ay, by = self._contact("b", -1, +1, span / 2.0, speed, gcode)
            center()
            gcode.run_script_from_command("G91\nG1 X%.3f Y%.3f F3000\nG90\nM400" % (back, -back))
            ax, bx = self._contact("b", +1, -1, span / 2.0, speed, gcode)
            center()
            gcode.run_script_from_command("G91\nG1 X%.3f Y%.3f F3000\nG90\nM400" % (-back, back))
            # the printer's printing values and the configured hold currents
            # (as COREXY_MOTOR_TOUCH restores them)
            cur(ra, rb, ha, hb)
            self._hook("_INDX_XY_HOME_END")
            restored = True
            gcmd.respond_info(
                "COREXY_MOTOR_HOME counts: start A%d B%d | A contact A%d B%d (A ran %.2f mm) | Y contact A%d B%d | X contact A%d B%d (B ran %.2f mm Y->X) | step %.5f %.5f" % (
                    a0, b0, a1, b1, (a1 - a0) * sda, ay, by, ax, bx, (bx - by) * sdb, sda, sdb))
            if abs(ax - ay) > 2:
                raise gcmd.error("COREXY_MOTOR_HOME: motor A moved by %d steps while it should hold, X/Y left unhomed" % (ax - ay))
            an, bn, _, _ = self._counts()
            # A rough frame from the contacts above, as read (no phase snap):
            # they depend on where the head started, and a stop does not read
            # the same along its length. The frame that counts comes from the
            # reference touch below, always at the same place. [EL-PY-012]
            def frame():
                # offsets: physical motor position = count * step + c; the two B
                # contacts (A holding) fix both motors, A's own contact only
                # brought the head near the stops
                ca = (2.0 * (xend + yend) - ay * sda - ax * sda - bx * sdb + by * sdb) / 2.0
                cb = ay * sda + ca - by * sdb - 2.0 * yend
                def pos(ca_n, cb_n):
                    A = ca_n * sda + ca
                    B = cb_n * sdb + cb
                    return (A + B) / 2.0, (A - B) / 2.0
                return pos
            pos = frame()
            sx0, sy0 = pos(a0, b0)
            ax1, ay1 = pos(a1, b1)
            xn, yn = pos(an, bn)
            th.set_position([xn, yn, th.get_position()[2], th.get_position()[3]], homing_axes="xy")
            where = "X stop" if abs(ax1 - xend) < abs(ay1 - yend) else "Y stop"
            # independent check: motor A's own contact must lie on a stop
            miss = min(abs(ax1 - xend), abs(ay1 - yend))
            if miss > 0.5 or ax1 > xend + 0.5 or ay1 > yend + 0.5:
                raise gcmd.error(
                    "COREXY_MOTOR_HOME: inconsistent contacts (motor A's stop read at X%.3f Y%.3f, %.2f mm off a stop): "
                    "a false stall, X/Y left unhomed" % (ax1, ay1, miss))
            self.home_last = {"start": [round(sx0, 4), round(sy0, 4)], "a_contact": where,
                              "a_contact_pos": [round(ax1, 3), round(ay1, 3)], "rough": True}
            gcmd.respond_info(
                "COREXY_MOTOR_HOME: rough start X%.4f Y%.4f (before the %.0f mm exit); motor A met the %s at X%.3f Y%.3f; "
                "now X%.3f Y%.3f" % (sx0, sy0, exit_y, where, ax1, ay1, xn, yn))
            if verify:
                # The reference: B-only touches of both stops at the same place
                # every time (COREXY_MOTOR_TOUCH's fixed approach, phase snapped),
                # which correct the frame and the start reading. Off by more than
                # TOL from the rough frame means a false stall above.
                gcode.run_script_from_command("COREXY_MOTOR_TOUCH APPLY=1")
                t = self.touch_last or {}
                dx, dy = t.get("dx"), t.get("dy")
                self.home_last["verify"] = [dx, dy]
                tol = gcmd.get_float("TOL", 0.5, above=0.0)
                if dx is None or abs(dx) > tol or abs(dy) > tol:
                    raise gcmd.error("COREXY_MOTOR_HOME: the reference touch is %+.3f/%+.3f mm off the contacts (more than %.2f): a false stall, X/Y left unhomed" % (
                        dx or 0, dy or 0, tol))
                sx0, sy0 = sx0 - dx, sy0 - dy
                self.home_last.update({"start": [round(sx0, 4), round(sy0, 4)], "rough": False,
                                       "a_contact_pos": [round(ax1 - dx, 3), round(ay1 - dy, 3)]})
                gcmd.respond_info(
                    "COREXY_MOTOR_HOME: started at X%.4f Y%.4f (before the %.0f mm exit), from the reference touch "
                    "(%+.3f/%+.3f mm on the contacts); X/Y homed" % (sx0, sy0, exit_y, -dx, -dy))
            framed = True
        finally:
            if not framed:
                # no trustworthy frame: X/Y unhomed first, then the currents
                # and the hook, each on its own so one failing skips nothing
                try:
                    th.set_position(th.get_position(), homing_axes="")
                    th.get_kinematics().clear_homing_state("xy")
                except Exception:
                    logging.exception("COREXY_MOTOR_HOME: clearing X/Y homing failed")
                if not restored:
                    try:
                        cur(ra, rb, ha, hb)
                    except Exception:
                        logging.exception("COREXY_MOTOR_HOME: restoring the currents failed")
                    try:
                        self._hook("_INDX_XY_HOME_END")
                    except Exception:
                        logging.exception("COREXY_MOTOR_HOME: _INDX_XY_HOME_END failed")

    # ---- one-motor touches ----
    # On CoreXY (A = X + Y, B = X - Y) motor B alone moves the head
    # diagonally: B backwards runs it into the Y stop (and away from the X
    # stop), B forwards into the X stop (and away from the Y stop). Motor A
    # does not move at all and holds with extra current, so it cannot slip;
    # only B's driver sees the stall, at its sensitive home current.
    def _tmc_currents(self, name):
        cfg = self.printer.lookup_object("configfile").get_status(0.0).get("settings", {})
        for k, v in cfg.items():
            if k.startswith("tmc") and k.split(" ")[-1] == name:
                run = float(v.get("run_current"))
                return run, float(v.get("hold_current", run) or run), float(v.get("home_current", run) or run)
        raise self.printer.command_error("COREXY_MOTOR_TOUCH: no TMC driver for %s" % name)

    def _touch(self, sx, sy, d, speed):
        # the head moves d along X and d along Y (B moves 2 d); the target is
        # past the stop, so the frame is shifted back by d for the move
        th = self.toolhead
        x, y, z, e = th.get_position()[:4]
        th.set_position([x - sx * d, y - sy * d, z, e])
        es = DualStallEndstop(self, self.raw[1], self.raw[0], "motor_b", "motor_a", single=True)
        hm = _homing_move(self.printer, [(es, "motor_b")], th)
        try:
            trig = hm.homing_move([x, y, z, e], speed, probe_pos=True)
        finally:
            cx, cy, cz, ce = th.get_position()[:4]
            th.set_position([cx + sx * d, cy + sy * d, cz, ce])
        # motor A is not meant to move: only B must have moved before the stall
        bname = self.rails[1].get_steppers()[0].get_name()
        if any(sp.stepper_name == bname and sp.start_pos == sp.trig_pos for sp in hm.stepper_positions):
            raise self.printer.command_error("COREXY_MOTOR_TOUCH: motor B stalled before it moved")
        # phase snap: the stall fired delta counts after the stop, so the stop
        # is where B read delta counts earlier (B = X - Y). Only the reading
        # moves: the late stall is detection, not a slip, and B is where its
        # counts say [EL-PY-012]
        aname = self.rails[0].get_steppers()[0].get_name()
        tp = {sp.stepper_name: sp.trig_pos for sp in hm.stepper_positions}
        _, delta = self._snap("b_y" if sy > 0 else "b_x", "b", tp[bname], tp[aname])
        cor = (delta or 0) * self.rails[1].get_steppers()[0].get_step_dist() / 2.0
        self.touch_snaps.append(delta)
        return trig[0] + sx * d - cor, trig[1] + sy * d + cor

    def cmd_COREXY_MOTOR_TOUCH(self, gcmd):
        th = self.toolhead
        homed = th.get_status(self.printer.get_reactor().monotonic()).get("homed_axes", "")
        if "x" not in homed or "y" not in homed:
            raise gcmd.error("COREXY_MOTOR_TOUCH: home X and Y first")
        rx, ry = self.rails
        xend, yend = rx.position_endstop, ry.position_endstop
        if xend < rx.get_range()[1] - 1 or yend < ry.get_range()[1] - 1:
            raise gcmd.error("COREXY_MOTOR_TOUCH: needs the X and Y endstops at their maximum")
        # 15 mm: a sensorless home can miss by several mm, and the approach
        # must still end short of the stop [EL-PY-013]
        back = gcmd.get_float("BACKOFF", 15.0, above=1.0, maxval=30.0)      # head mm from each stop
        over = gcmd.get_float("OVER", 4.0, above=0.5, maxval=10.0)         # head mm past it
        speed = gcmd.get_float("SPEED", 40.0, above=1.0, maxval=200.0)     # head mm/s on the diagonal
        side = gcmd.get_float("SIDE", 40.0, above=10.0)                    # distance from the other stop
        ra, ha, hoa = self._tmc_currents("stepper_x")
        rb, hb, hob = self._tmc_currents("stepper_y")
        hold = gcmd.get_float("HOLD", ra * 1.2, above=0.0)
        cur = gcmd.get_float("CURRENT", hob, above=0.0)
        apply_ = gcmd.get_int("APPLY", 0)
        # MAX=<mm>: with APPLY=1, a frame off by more than this is not applied;
        # X/Y are left unhomed and the command fails (one of the two readings
        # is wrong and neither can be trusted) [EL-PY-019]
        max_off = gcmd.get_float("MAX", 0.0, minval=0.0)
        # SOFT=1: the two failures above (touches that do not agree, a frame
        # off by more than MAX) leave X/Y unhomed as always, but report and
        # return instead of failing the command: touch.failed tells the
        # caller, which can home once more (G28's first home after a restart
        # or a cold night can false-stall) [EL-HOM-030]
        soft = gcmd.get_int("SOFT", 0, minval=0, maxval=1)
        self.touch_last = None
        # the holder's phase: 0 (MSCNT 0, one coil at zero current) or 8 (45
        # degrees, both coils at 71 %: the most holding torque, as Prusa
        # does), within a whole 64-count cycle (ALIGN_MOD=16: the nearest full
        # step instead, less repeatable) [EL-PY-012]
        align = gcmd.get_int("ALIGN", 0, minval=-1, maxval=63)
        align_mod = gcmd.get_int("ALIGN_MOD", 64, minval=16, maxval=64)
        fast = gcmd.get_float("TRAVEL", 100.0, above=10.0, maxval=500.0)   # mm/s to the first touch
        leave = gcmd.get_float("LEAVE", 3.0, minval=0.0, maxval=50.0)      # mm back from the X stop after
        gcode = self.printer.lookup_object("gcode")
        reactor = self.printer.get_reactor()
        tm = [("start", reactor.monotonic())]
        z = th.get_position()[2]
        d = back + over
        self.touch_snaps = []
        ad = 0
        # A reading further than CONFIRM from the endstop position is a big
        # sensorless miss or a false early stall; one touch cannot tell them
        # apart. That stop is touched again from BACKOFF (Prusa does the
        # same): two readings within AGREE (a step is 0.05) are taken, and
        # three that do not agree stop with X/Y unhomed.
        confirm = gcmd.get_float("CONFIRM", 1.0, above=0.0)
        agree = gcmd.get_float("AGREE", 0.06, above=0.0)

        def stop(sx, sy, axis, end):
            r = [self._touch(sx, sy, d, speed)[axis] - end]
            if abs(r[0]) <= confirm:
                return r
            for _ in range(2):
                gcode.run_script_from_command(
                    "G91\nG1 X%.6f Y%.6f F3000\nG90\nM400\nG4 P100" % (-sx * back, -sy * back))
                r.append(self._touch(sx, sy, d, speed)[axis] - end)
                if abs(r[-1] - r[-2]) <= agree:
                    return r
            raise TouchDisagree(
                "COREXY_MOTOR_TOUCH: the %s stop read %s mm from its endstop position and the "
                "touches do not agree: a false stall, X/Y left unhomed" % (
                    "XY"[axis], ", ".join("%+.3f" % v for v in r)))
        # the approach runs at the normal currents (B at its low home current
        # is only for the touches); only the current change gets a settle
        # dwell, the plain moves end with M400. Motor A's alignment is built
        # into the approach: its target is moved along A alone (X and Y by
        # the same amount) so that A arrives at the alignment phase.
        tx, ty0 = xend - side, yend - back
        if align >= 0:
            sa = self.rails[0].get_steppers()[0]
            count = sa.get_mcu_position(sa.calc_position_from_coord([tx, ty0, z]))
            ph, phases = self._phase("a", count)
            if ph is not None:
                ad = (align - ph) % align_mod
                if ad >= align_mod // 2:
                    ad -= align_mod
                h = ad * sa.get_step_dist() / 2.0
                tx, ty0 = tx + h, ty0 + h
        # A held motor settles differently by the side it came from, so A
        # always ends with a short forward move of its own (X and Y +PRE)
        # [EL-PY-012]
        pre = gcmd.get_float("PRE", 0.5, minval=0.0, maxval=5.0)
        gcode.run_script_from_command("G90\nG1 X%.6f Y%.6f F%d\nG1 X%.6f Y%.6f F600" % (
            tx - pre, ty0 - pre, fast * 60, tx, ty0))
        tm.append(("approach", reactor.monotonic()))
        try:
            self._hook("_INDX_XY_HOME_BEGIN")
            gcode.run_script_from_command(
                "SET_TMC_CURRENT STEPPER=stepper_x CURRENT=%.3f HOLDCURRENT=%.3f\n"
                "SET_TMC_CURRENT STEPPER=stepper_y CURRENT=%.3f HOLDCURRENT=%.3f\n"
                "M400\nG4 P100" % (hold, hold, cur, cur))
            tm.append(("currents_in", reactor.monotonic()))
            if align >= 0:
                # check: A must be at the phase now (0 moves when it is)
                left = self._align("a", gcode, align, align_mod)
                if left:
                    logging.info("COREXY_MOTOR_TOUCH: A needed %+d more counts after the approach", left)
            tm.append(("align", reactor.monotonic()))
            ry_ = stop(-1, +1, 1, yend)
            tm.append(("touch_y", reactor.monotonic()))
            # to the second touch with motor B only, so A keeps its phase
            p0 = th.get_position()
            m = ((xend - back) - p0[0] - ((yend - side) - p0[1])) / 2.0
            # the dwell lets B (at its low home current) settle after the long
            # move [EL-PY-012]
            gcode.run_script_from_command("G91\nG1 X%.6f Y%.6f F6000\nG90\nM400\nG4 P100" % (m, -m))
            tm.append(("to_x", reactor.monotonic()))
            rx_ = stop(+1, -1, 0, xend)
            tm.append(("touch_x", reactor.monotonic()))
        except Exception as e:
            # no trustworthy frame: X/Y are left unhomed
            th.set_position(th.get_position(), homing_axes="")
            th.get_kinematics().clear_homing_state("xy")
            if not (soft and isinstance(e, TouchDisagree)):
                if isinstance(e, TouchDisagree):
                    raise gcmd.error(str(e))
                raise
            failed = str(e)
        else:
            failed = None
        finally:
            gcode.run_script_from_command(
                "SET_TMC_CURRENT STEPPER=stepper_x CURRENT=%.3f HOLDCURRENT=%.3f\n"
                "SET_TMC_CURRENT STEPPER=stepper_y CURRENT=%.3f HOLDCURRENT=%.3f" % (ra, ha, rb, hb))
            self._hook("_INDX_XY_HOME_END")
        if failed:
            self.touch_last = {"failed": "disagree", "dx": None, "dy": None, "why": failed}
            gcmd.respond_info(failed)
            return
        # where the stops read in the current frame: the frame is off by this
        dy, dx = ry_[-1], rx_[-1]
        tm.append(("currents", reactor.monotonic()))
        times = " ".join("%s %.2f" % (tm[i][0], tm[i][1] - tm[i - 1][1]) for i in range(1, len(tm)))
        total = tm[-1][1] - tm[0][1]
        self.touch_last = {"dx": round(dx, 4), "dy": round(dy, 4), "applied": bool(apply_),
                           "align": align, "aligned": ad, "time": round(total, 2), "times": times,
                           "readings": [[round(v, 4) for v in ry_], [round(v, 4) for v in rx_]]}
        msg = "COREXY_MOTOR_TOUCH: Y stop at Y%+.4f, X stop at X%+.4f from the endstop positions (motor A held %.2f A at phase %d, moved %+d; B %.2f A, %.0f mm/s; phase snap %s; %.2f s: %s)" % (
            dy, dx, hold, align, ad, cur, speed, "/".join("%+d" % v if v is not None else "-" for v in self.touch_snaps),
            total, times)
        if len(ry_) > 1 or len(rx_) > 1:
            msg += "; touched again (far reading): Y %s, X %s" % tuple(
                "/".join("%+.3f" % v for v in r) for r in (ry_, rx_))
        if apply_ and max_off > 0.0 and max(abs(dx), abs(dy)) > max_off:
            th.set_position(th.get_position(), homing_axes="")
            th.get_kinematics().clear_homing_state("xy")
            gcmd.respond_info(msg)
            why = ("INDX: the sensorless X/Y home and the reference touch disagree by X%+.2f Y%+.2f mm (more than %.1f): "
                   "one of them is wrong, so nothing is corrected and X and Y are not homed. Nothing went near a dock. "
                   "Look for anything at the X and Y stops (a pellet, a string, a cable), then G28 again; if it repeats, "
                   "the sensorless homing needs re-tuning." % (dx, dy, max_off))
            if soft:
                self.touch_last = dict(self.touch_last, failed="max", dx=None, dy=None, why=why)
                return
            raise gcmd.error(why)
        if apply_:
            x, y, zz, e = th.get_position()[:4]
            th.set_position([x - dx, y - dy, zz, e])
            msg += "; corrected"
        if leave > 0.0:
            # off the X stop at the normal currents; not waited for
            gcode.run_script_from_command("G91\nG1 X%.3f F6000\nG90" % -leave)
        gcmd.respond_info(msg)

    def note(self, axis_endstop, who):
        self.history.append((axis_endstop, who, self.last_arm))

    def get_status(self, eventtime):
        # a template's copy reads the keys it reads (indx_vars.Status) [EL-PY-032]
        return _Status({"enable": self.enable, "arm_delay": self.arm_delay,
                        "last": [list(h) for h in self.history], "touch": self.touch_last, "home": self.home_last})

    def cmd_XY_DUAL_STALL(self, gcmd):
        en = gcmd.get_int("ENABLE", None, minval=0, maxval=1)
        if en is not None:
            self.enable = bool(en)
        arm = gcmd.get_int("ARM", None, minval=0, maxval=1)
        if arm is not None:
            self.arm_delay = bool(arm)
        lines = ["xy_dual_stall: %s, arming %s" % ("on" if self.enable else "off",
                 "after acceleration" if self.arm_delay else "at once")]
        for axis, who, arm_t in list(self.history)[-10:]:
            lines.append("  %s home ended by %s%s" % (axis, who or "no trigger",
                         (" (armed %.4f s in: %.0f mm/s at %.0f mm/s2)" % (arm_t[2], arm_t[0], arm_t[1])) if arm_t else ""))
        gcmd.respond_info("\n".join(lines))


def load_config(config):
    return XYDualStall(config)
