# StallGuard on the INDX latch (the extruder motor): SG_HOME_E homes the latch
# against its opening stop and runs the force lock (LC_DELTA, with the load
# cell); SG_LOG_MOVE logs the reading against position for development.
# Full install (beta); to move into Kalico before release.
#
#   [tmc_sg_log]
#   stepper: extruder          # a stepper with a [tmcXXXX <stepper>] section
#
#   SG_LOG_MOVE DIST=<mm> SPEED=<mm/s> [CURRENT=<A>] [INTERVAL=0.01]
#     Extruder-only move of DIST mm at SPEED, at CURRENT (restored after),
#     reading DRV_STATUS every INTERVAL s while it runs. Reports the samples as
#     travel (mm from the start, from the step history) : value, and where
#     each field first leaves a +-DEV (0.15) band around its free-running
#     median. FIELDS= (default sg_result), STEALTH=1 for stealthChop.
#     The result is also in printer["tmc_sg_log"].
#
# LC_MCU= on SG_HOME_E: the load cell probe's own MCU trigger stops (or, in
# SHADOW, only records) the force part of a sensed latch move; see
# indx_lc_mcu.py and the engineering log [EL-LC-007]. Off unless asked for.
#
#   [tmc_sg_log]
#   lc_mcu_live: False   # True allows LC_MCU=1 (after the SHADOW tests)
#   log_samples: False   # True: every SG_HOME_E's readings in klippy.log
#                        # (development, large) [EL-LC-004];
#                        # SG_HOME_E LOG_SAMPLES=1 for one
#   verbose: False       # True: each SG_HOME_E's result in the console too;
#                        # False: one line in klippy.log (warnings still show)
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
import logging
import math
import os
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



def _import_lc_mcu():
    # next to this module (Kalico plugins/ or Klipper extras/), or in the
    # INDX checkout the link points to
    try:
        from . import indx_lc_mcu
        return indx_lc_mcu
    except Exception:
        pass
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "indx_lc_mcu.py")
    spec = importlib.util.spec_from_file_location("indx_lc_mcu", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


NO_FORCE_NOTE = (" The load cell gives no force value: it is not calibrated or tared yet (the setup's load cell step, or INDX_CAL_LOADCELL), or it has sent nothing since Klipper started. This is not a latch fault.")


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


# LC_DELTA at or over this is a run to the limit: no force stop to arm
NO_FORCE_RULE_G = 10000.0
# LC_MCU=1 backstop: a raw sample this far past LC_DELTA with no MCU stop
# 20 ms later, or no samples for this long, stops the move and raises
BACKSTOP_OVER_G = 150.0
BACKSTOP_SILENT_S = 0.3
# mcu.MCU_trsync.REASON_HOST_REQUEST
REASON_HOST_REQUEST = 2
# The latch position the host keeps must be the one the MCU counts: checked
# before (LC_MCU modes) and after every sensed move, in steps
POS_TOL_STEPS = 2
# LC_MCU=1: the MCU stops the latch within one sample of its trigger (0.01 mm
# at 5 mm/s); a stop further from it than this is not the MCU's stop
LIVE_STOP_PAST_MM = 0.05


# The toolhead's E may move this far to the E the move transforms compute
# from the G-code E (float rounding, a few ulps); further means a transform
# shifts E in a way _transformed_e does not know
E_SNAP_MM = 1e-6


def _transformed_e(gcode_move, lp, seen=None):
    """The E the move transform chain hands the toolhead for a move to the
    G-code position LP, in the chain's own arithmetic; None when the chain
    cannot be read. Of Kalico's transforms only exclude_object shifts E (it
    sends newpos[3] - offset[3]); bed_mesh, bed_tilt, skew_correction,
    z_thermal_adjust, firmware_retraction, tuning_tower, mixing_extruder and
    INDX's retraction guard (settled) pass E on as it is. SEEN, a list, gets
    each transform with the E it receives. [EL-TC-177]"""
    try:
        e = lp[3]
        t = getattr(gcode_move, "move_transform", None)
        for _ in range(32):
            if t is None:
                break
            if seen is not None:
                seen.append((t, e))
            offsets = getattr(t, "_get_extrusion_offsets", None)
            if callable(offsets):
                e = e - offsets(len(lp))[3]
            nxt = getattr(t, "next_transform", None)
            t = nxt if nxt is not None else getattr(t, "normal_transform", None)
        return e if isinstance(e, float) else float(e)
    except Exception:
        return None


def _resync_gcode_e(gcode_move, actual, e0, set_e):
    """After a latch stop, the gcode position follows the extruder only.

    gcode_move.reset_last_position() recomputes X, Y and Z too, through the
    inverse of every move transform (bed mesh, twist compensation). That
    inverse is iterative, so the next plain G1 E can carry a Z change of
    about 0.001 mm, which Kalico refuses with Z not homed ("Must home axis
    first") and which is a needless micro move with Z homed. The latch move
    moved the extruder only, so only the E coordinate is set. A gcode_move
    without last_position falls back to the full reset. [EL-TC-083]

    The gcode E moves by what the extruder moved (actual - e0, e0 the
    extruder's position when the move started), not to the extruder's
    position: gcode E and the extruder's differ by what a move transform
    holds, and exclude_object holds every mm of extrusion it left out of
    an excluded object. Set to the extruder's position, the next G1 E would
    ask for that difference too (a latch move of thousands of mm, refused as
    an extrude-only move too long), and so would the first one after every
    later latch homing. [EL-TC-176]

    The latch move is no filament of the print: base_position E moves with
    last_position E, so the print's E coordinate stays what it was (as a
    G1 E inside SAVE_GCODE_STATE and RESTORE_GCODE_STATE leaves it). Moved
    alone, last_position E shifts the print's E by the latch move, and the
    next absolute E line of an M82 print extrudes that much less.

    SET_E(e) sets the toolhead and the extruder to E. That E is the one the
    transform chain computes from the new gcode E, bit for bit: the next
    move without E (a peel G1 Y) then has an E delta of exactly 0.0. With
    the toolhead at ACTUAL instead, (actual - e0) added to the gcode E and
    the exclude_object offset taken off again round to a value a few ulps
    from ACTUAL, and Kalico checks the extruder on any E delta that is not
    0.0: with a cold nozzle that move is refused (Extrude below minimum
    temp). The two differ by float rounding only (under E_SNAP_MM, about
    1e-14 mm), far below a step, and nothing moves or waits for it. The
    transforms that keep a last position take their E too (_sync_chain_e).
    A chain that shifts E otherwise keeps the toolhead at ACTUAL and the
    transforms as they are. [EL-TC-177]"""
    lp = getattr(gcode_move, "last_position", None)
    if isinstance(lp, list) and len(lp) >= 4:
        bp = getattr(gcode_move, "base_position", None)
        if isinstance(bp, list) and len(bp) >= 4:
            bp[3] += actual - e0
        lp[3] += actual - e0
        seen = []
        e = _transformed_e(gcode_move, lp, seen)
        if e is not None and abs(e - actual) < E_SNAP_MM:
            set_e(e)
            _sync_chain_e(seen)
        else:
            set_e(actual)
    else:
        set_e(actual)
        gcode_move.reset_last_position()


def _sync_chain_e(seen):
    """Every transform in the chain that keeps the position of its last move
    (bed_mesh, exclude_object, z_thermal_adjust, firmware_retraction,
    tuning_tower) takes the E it now receives; X, Y and Z stay. bed_mesh
    starts its next move from that position: a move it splits (over its
    move_check_distance with a mesh Z change of split_delta_z or more) gets
    middle segments whose E lies between the E before the latch homing and
    the new one, a latch move refused with a cold nozzle and one back and
    forth with a hot one. Its own get_position would set it, but also X, Y
    and Z through the iterative inverse of the mesh [EL-TC-083], so only E
    is set. The toolhead (commanded_pos) is set by the resync itself.
    [EL-TC-177]"""
    for t, e in seen:
        try:
            if hasattr(t, "commanded_pos"):
                continue
            tlp = getattr(t, "last_position", None)
            if isinstance(tlp, list) and len(tlp) >= 4:
                tlp[3] = e
        except Exception:
            pass


def _set_extruder_e(toolhead, ext, stepper, e):
    """The extruder's position after a move made past gcode_move, as Kalico's
    homing sets it: the extruder, its stepper, its trapq and the toolhead.
    Call with the step generation flushed."""
    from klippy import chelper
    ext.last_position = e
    stepper.set_position([e, 0.0, 0.0])
    ffi_main, ffi_lib = chelper.get_ffi()
    ffi_lib.trapq_set_position(ext.get_trapq(), toolhead.print_time, e, 0.0, 0.0)
    toolhead.set_extruder(ext, e)


def _max_gap_ms(pts):
    """The longest wait between two of these print times, in ms (None with
    fewer than two)."""
    if not pts or len(pts) < 2:
        return None
    return round(max(b - a for a, b in zip(pts, pts[1:])) * 1000.0, 1)


def _slow_cap(move, dist, speed):
    """The top speed (mm/s) a move from rest to rest can reach once the
    extruder's check_move has limited it, when that is under 0.8 x speed
    (the StallGuard rule's at-speed gate); None when it reaches that.
    [EL-TC-138]"""
    v2 = move.max_cruise_v2
    accel = getattr(move, "accel", None)
    if accel is not None and dist > 0.0:
        # accelerating over half the distance and braking over the other half
        v2 = min(v2, accel * dist)
    top = math.sqrt(max(v2, 0.0))
    return top if top < 0.8 * speed else None


def clamp_onset(samples, start_time, lc_sign, onset_g, consec=3, f0=None):
    """Where the clamp starts: the first of CONSEC load cell samples in a row,
    from START_TIME on, that are more than ONSET_G grams past the force
    before the move (the mean of the last 10 samples before START_TIME, else
    F0), in the LC_SIGN direction (0: either). SAMPLES: (print time, force g,
    ...). Returns (print time, f0) or None. The seat check logs it (ONSET),
    nothing judges it [EL-TC-167]."""
    before = [sm[1] for sm in samples if sm[0] < start_time][-10:]
    if before:
        f0 = sum(before) / len(before)
    if f0 is None:
        return None
    run = []
    for sm in samples:
        if sm[0] < start_time:
            continue
        d = sm[1] - f0
        if (abs(d) if lc_sign == 0 else d * lc_sign) > onset_g:
            run.append(sm[0])
            if len(run) >= consec:
                return run[0], f0
        else:
            run = []
    return None


class TmcSgLog:
    # [tmc_sg_log] log_samples and verbose (read in __init__)
    log_samples = False
    verbose = False

    def __init__(self, config):
        self.printer = config.get_printer()
        self.stepper_name = config.get("stepper", "extruder")
        self.result = {}
        # the last StallGuard stop (sg, mean, at), None before one [EL-DATA-018]
        self.last_stall = None
        # ONSET_G= on SG_HOME_E: where the clamp started (logged by the seat
        # check); onset_seq counts the moves that asked
        self.onset = {"onset_seq": 0, "onset_mm": None, "onset_g": None}
        # Trigger sync on the stepper's MCU, so SG_HOME_E can stop the motor
        # inside the MCU (as an endstop does) instead of letting the queued
        # motion run out. Allocated now: trsyncs must exist at config time.
        from klippy import mcu as mcu_mod
        trigger_mcu = mcu_mod.get_printer_mcu(self.printer, config.get("trigger_mcu", "indxmcu"))
        self.dispatch = mcu_mod.TriggerDispatch(trigger_mcu)
        # The MCU latch stop (LC_MCU=): a second trsync with no stepper for
        # SHADOW, allocated now like the first. Any failure here only leaves
        # the MCU stop unavailable.
        self.lc_mcu = None
        self.lcm = None
        self.lc_mcu_records = []
        # every sensed latch move since the last pickup record: how it stopped
        # and how late the host can have been (the support log) [EL-TC-103]
        self.move_records = []
        self._lc_mcu_init_error = None
        # read even when the setup below fails (an unread option halts Kalico)
        lc_mcu_live = config.getboolean("lc_mcu_live", False)
        self.log_samples = config.getboolean("log_samples", False)
        self.verbose = config.getboolean("verbose", False)
        try:
            self.lcm = _import_lc_mcu()
            self.shadow_dispatch = mcu_mod.TriggerDispatch(trigger_mcu)
            self.lc_mcu = self.lcm.LcMcu(self.printer, trigger_mcu, self.dispatch,
                                         self.shadow_dispatch, lc_mcu_live)
        except Exception as e:
            logging.exception("tmc_sg_log: MCU latch stop setup")
            self._lc_mcu_init_error = "setup failed: %s" % e
        self.printer.register_event_handler("klippy:connect", self._connect)
        # What is left of the pickup position check: an [indx_pickup_pos]
        # section still loads, its old saved histories go once [EL-TC-167]
        try:
            self.printer.load_object(config, "indx_pickup_pos")
        except Exception:
            logging.exception("tmc_sg_log: indx_pickup_pos not loaded")
        gcode = self.printer.lookup_object("gcode")
        # Both move the latch on the extruder: indx_api unsyncs a tool
        # manager's steppers synced to the extruder first (latch_move)
        gcode.register_command("SG_LOG_MOVE", lambda gcmd: self._latch_move(self.cmd_SG_LOG_MOVE, gcmd),
                               desc="Log StallGuard against position over one extruder move")
        gcode.register_command("SG_HOME_E", lambda gcmd: self._latch_move(self.cmd_SG_HOME_E, gcmd),
                               desc="Extruder move that stops as soon as a StallGuard field falls under THRESH")

    def _latch_move(self, cmd, gcmd):
        # The one place the extension API's latch rule runs for these two
        # commands (indx_api.py latch_release / latch_restore): with a tool
        # manager registered, every stepper synced to the extruder is unsynced
        # for the move and synced back after it, and a failed sync back stops
        # through INDX's stop path. Without one (or nothing synced) nothing
        # changes, not even a queue flush.
        api = self.printer.lookup_object("indx_api", None)
        if api is None or getattr(api, "manager", None) is None:
            return cmd(gcmd)
        api.latch_release()
        try:
            cmd(gcmd)
        except Exception:
            # the move's own error goes on; a failed sync back is said, not raised over it
            api.latch_restore(stop=False)
            raise
        api.latch_restore()

    def _connect(self):
        self.tmc = None
        for drv in ("tmc2240", "tmc2209", "tmc5160", "tmc2130", "tmc2660"):
            self.tmc = self.printer.lookup_object("%s %s" % (drv, self.stepper_name), None)
            if self.tmc is not None:
                break
        if self.tmc is None:
            raise self.printer.config_error("tmc_sg_log: no TMC driver for %s" % self.stepper_name)
        # The top speed [extruder]'s limits for moves of the extruder alone
        # (as Klipper took them, derived from nozzle_diameter when not set)
        # allow over the shortest latch search, 8 mm from rest to rest: INIT_STATE
        # warns once when it is under SG_HOME_E's at-speed gate. Read once,
        # nothing during a move. [EL-TC-138]
        self.e_limit = None
        ext = self.printer.lookup_object("extruder", None)
        vel = getattr(ext, "max_e_velocity", None)
        acc = getattr(ext, "max_e_accel", None)
        if vel is not None:
            v2 = float(vel) ** 2
            if acc is not None:
                v2 = min(v2, float(acc) * 8.0)
            self.e_limit = round(math.sqrt(max(v2, 0.0)), 2)
        self.dispatch.add_stepper(self._stepper())
        if self.lc_mcu is not None:
            try:
                self.lc_mcu.check(self._stepper())
            except Exception as e:
                logging.exception("tmc_sg_log: MCU latch stop check")
                self.lc_mcu.shadow_ok = self.lc_mcu.ready = False
                self.lc_mcu.why = "check failed: %s" % e
        why = self._resync_why()
        if why is not None:
            logging.warning("tmc_sg_log: host-triggered stop will fall back"
                            " to dispatch.stop() (%s); SG_HOME_E LC_MCU=1"
                            " requires the full Kalico internals", why)

    def _stepper(self):
        toolhead = self.printer.lookup_object("toolhead")
        ext = toolhead.get_extruder()
        return ext.extruder_stepper.stepper

    def cmd_SG_LOG_MOVE(self, gcmd):
        dist = gcmd.get_float("DIST")
        speed = gcmd.get_float("SPEED", 10.0, above=0.0)
        current = gcmd.get_float("CURRENT", None, above=0.0)
        interval = gcmd.get_float("INTERVAL", 0.01, minval=0.002)
        frac = gcmd.get_float("STALL_FRAC", 0.3, above=0.0, below=1.0)
        # FIELDS: driver fields to log (default sg_result); STEALTH=1 runs the
        # move in stealthChop (StallGuard4 and the PWM regulation only work there)
        names = [f.strip() for f in gcmd.get("FIELDS", "sg_result").split(",") if f.strip()]
        stealth = gcmd.get_int("STEALTH", 0)
        dev = gcmd.get_float("DEV", 0.15, above=0.0)
        toolhead = self.printer.lookup_object("toolhead")
        reactor = self.printer.get_reactor()
        stepper = self._stepper()
        mcu = stepper.get_mcu()
        gcode = self.printer.lookup_object("gcode")
        cfg = self.printer.lookup_object("configfile").get_status(reactor.monotonic())["settings"]
        run_current = None
        for drv in ("tmc2240", "tmc2209", "tmc5160", "tmc2130", "tmc2660"):
            sec = "%s %s" % (drv, self.stepper_name)
            if sec in cfg:
                run_current = float(cfg[sec]["run_current"])
                break
        toolhead.wait_moves()
        if current is not None:
            gcode.run_script_from_command("SET_TMC_CURRENT STEPPER=%s CURRENT=%.3f"
                                          % (self.stepper_name, min(current, run_current or current)))
        mcu_tmc = self.tmc.mcu_tmc
        fields = self.tmc.fields
        regs = {}
        for n in names:
            r = fields.lookup_register(n, None)
            if r is None:
                raise gcmd.error("SG_LOG_MOVE: unknown field %s" % n)
            regs.setdefault(r, []).append(n)
        saved_mode = None
        if stealth:
            saved_mode = (fields.get_field("en_pwm_mode"), fields.get_field("tpwmthrs"))
            gcode.run_script_from_command(
                "SET_TMC_FIELD STEPPER=%s FIELD=en_pwm_mode VALUE=1\n"
                "SET_TMC_FIELD STEPPER=%s FIELD=tpwmthrs VALUE=0\nG4 P300"
                % (self.stepper_name, self.stepper_name))
        start_pos = stepper.get_mcu_position()
        step_dist = stepper.get_step_dist()
        pos = toolhead.get_position()
        pos[3] += dist
        heater = toolhead.get_extruder().get_heater()
        can = heater.can_extrude
        heater.can_extrude = True
        samples = []
        try:
            toolhead.manual_move(pos, speed)
            end_time = toolhead.get_last_move_time()
            while True:
                now = reactor.monotonic()
                pt = mcu.estimated_print_time(now)
                vals = {}
                for r, ns in regs.items():
                    v = mcu_tmc.get_register(r)
                    for n in ns:
                        vals[n] = fields.get_field(n, v, r)
                mpos = stepper.get_past_mcu_position(pt)
                samples.append(((mpos - start_pos) * step_dist, vals.get(names[0], 0), 0, pt, vals))
                if pt > end_time + 0.05:
                    break
                reactor.pause(now + interval)
        finally:
            heater.can_extrude = can
            toolhead.wait_moves()
            if saved_mode is not None:
                gcode.run_script_from_command(
                    "SET_TMC_FIELD STEPPER=%s FIELD=tpwmthrs VALUE=%d\n"
                    "SET_TMC_FIELD STEPPER=%s FIELD=en_pwm_mode VALUE=%d"
                    % (self.stepper_name, saved_mode[1], self.stepper_name, saved_mode[0]))
            if current is not None and run_current is not None:
                gcode.run_script_from_command("SET_TMC_CURRENT STEPPER=%s CURRENT=%.3f"
                                              % (self.stepper_name, run_current))
        sign = 1.0 if dist >= 0 else -1.0
        traveled = sign * (stepper.get_mcu_position() - start_pos) * step_dist
        moving = [s for s in samples if 0.3 < sign * s[0] < abs(dist) - 0.3]
        out = {"samples": len(samples), "travel_mm": round(traveled, 3)}
        lines = []
        for n in names:
            vs = [s[4][n] for s in moving]
            free = sorted(vs[:max(5, len(vs) // 5)])
            base = free[len(free) // 2] if free else None
            first = None
            if base:
                for s in moving:
                    if abs(s[4][n] - base) > dev * base:
                        first = sign * s[0]
                        break
            out[n] = {"free": base, "departs_mm": first}
            step = max(1, len(samples) // 50)
            lines.append("%s: free %s, leaves the +-%d%% band at %s mm\n  %s" % (
                n, base, int(dev * 100), "%.2f" % first if first is not None else "never",
                " ".join("%.2f:%d" % (sign * s[0], s[4][n]) for s in samples[::step])))
        self.result = out
        # with the print time, so other logs (an accelerometer capture) line up
        logging.info("SG_LOG_MOVE samples: %s", [(round(s[0], 4), round(s[3], 4), s[4]) for s in samples])
        gcmd.respond_info("SG_LOG_MOVE: %d samples over %.2f mm%s\n%s" % (
            len(samples), traveled, " (stealthChop)" if stealth else "", "\n".join(lines)))

    # SG_HOME_E DIST=<mm> [SPEED=2] [CURRENT=0.3] [STEALTH=1] [FIELD=sg4_result]
    #           [THRESH=100] [CONSEC=2] [IGNORE=0.12] [INTERVAL=0.005]
    # An extruder-only move sent in drip mode (50 ms chunks, 0.1 s ahead, as a
    # homing move), stopped at CONSEC FIELD readings in a row under THRESH that
    # come after IGNORE mm (start-up) and before the last 0.3 mm (slow-down). The
    # extruder position is then resynced to the steps actually made, so later
    # moves continue from where the motor really is. Overtravel after the
    # detection is at most what was already sent: about 0.1 s of motion.
    # DIST2= [SPEED2=] [LC_DELTA2=] [LC_SIGN2=] [IGNORE2=0.05]: a second part
    # of the same move, entered only when the first part ran to its end
    # without a stop (the force lock to its limit, then the lock-past). Its
    # load cell rule counts from the force where it starts; its results are
    # part2_* in the status, moved_mm is then the first part's travel.
    # STEALTH_READY=1: stealthChop and CURRENT were already switched by
    # INDX_TMC_AT ([indx_tc_fast]) while the head moved: no blocking writes and
    # only what is left of the 300 ms settle; put back the same way after.
    # Without that switch it runs as STEALTH=1.
    # With LC_DELTA or LC_DELTA2 the load cell is required: no force reading
    # within 0.1 s of the move start (or no load cell) stops the move and
    # raises. push_max_g / push_at_mm in the status: the most the force moved
    # AGAINST LC_SIGN (LC_SIGN2 in the second part) before the trigger, in
    # grams from that part's start force, and the travel where it did
    # (push_part: which part). Recorded only, no stop on it. peak_g /
    # peak_at_mm: the most the force moved IN the LC_SIGN direction over the
    # whole move, from the start force (start_force_g, the load cell status
    # at the start), and where.
    # LC_MCU=0|SHADOW|1|AUTO [LC_MCU_R=400] [LC_MCU_CAP=600] [LC_MCU_SD=40]
    # [LC_MCU_TAG=]: the load cell probe's MCU trigger on the LC_DELTA part
    # (indx_lc_mcu.py, [EL-LC-007]). SHADOW arms it on a trsync with
    # no stepper and records where it would have stopped (mcu_* in the
    # status); the host rule stops the move. 1 lets it stop the
    # motor, with a host backstop that stops and raises. AUTO takes the
    # saved variable lc_mcu_mode (off, shadow, live). R: the far-side change
    # it must ignore; CAP: grams past LC_DELTA where the MCU reports a force
    # cap; SD: the most standing noise it arms with. TAG names the record
    # for the support log (pickup record). LC_MCU_NO_LIVE=1: never live on
    # this move (AUTO runs it as SHADOW, LC_MCU=1 refuses): the pickups
    # pass it for a tool with filament recorded, whose far side push has
    # not been measured against R ([EL-LC-007], "Loaded tools").
    def cmd_SG_HOME_E(self, gcmd):
        # the load cell listener ends with the command, whatever happens
        lc_on = [False]
        try:
            self._sg_home_e(gcmd, lc_on)
        finally:
            lc_on[0] = False

    def _sg_home_e(self, gcmd, lc_on):
        from klippy.toolhead import Move
        dist = gcmd.get_float("DIST")
        speed = gcmd.get_float("SPEED", 2.0, above=0.0)
        # SPEED_LIVE: the speed when the MCU stops this move (LC_MCU live and
        # armed). The host rule runs up to 0.13 s late, so a move it stops
        # keeps SPEED, whatever the saved mode asks for [EL-TC-092]
        speed_live = gcmd.get_float("SPEED_LIVE", speed, above=0.0)
        current = gcmd.get_float("CURRENT", 0.3, above=0.0)
        stealth = gcmd.get_int("STEALTH", 1)
        field = gcmd.get("FIELD", "sg4_result")
        thresh = gcmd.get_float("THRESH", 100.0)
        ignore = gcmd.get_float("IGNORE", 0.12, minval=0.0)
        consec = gcmd.get_int("CONSEC", 2, minval=1)
        # LC_DELTA: also stop when the load cell force has moved this many
        # grams from its value at the start of the move (0 = off)
        lc_delta = gcmd.get_float("LC_DELTA", 0.0, minval=0.0)
        # LC_SIGN: which way the force must move: 0 either (default), -1
        # only down (the latch pressing, filament against its plug), +1 only up
        lc_sign = gcmd.get_int("LC_SIGN", 0, minval=-1, maxval=1)
        dist2 = abs(gcmd.get_float("DIST2", 0.0))
        speed2 = gcmd.get_float("SPEED2", speed, above=0.0)
        lc_delta2 = gcmd.get_float("LC_DELTA2", 0.0, minval=0.0)
        lc_sign2 = gcmd.get_int("LC_SIGN2", 0, minval=-1, maxval=1)
        ignore2 = gcmd.get_float("IGNORE2", 0.05, minval=0.0)
        # ONSET_G: also find where the force first moved this many grams in
        # the LC_SIGN direction (CONSEC samples in a row), reported in the
        # status as onset_mm = ONSET_FROM + travel (the latch position from
        # its stop when ONSET_FROM is where the move starts). Recorded only.
        onset_g = gcmd.get_float("ONSET_G", 0.0, minval=0.0)
        onset_from = gcmd.get_float("ONSET_FROM", 0.0)
        onset_consec = gcmd.get_int("ONSET_CONSEC", 3, minval=1)
        lc = self.printer.lookup_object("load_cell_probe", None)
        need_lc = lc_delta > 0 or lc_delta2 > 0
        if need_lc and lc is None:
            # [EL-PY-029] what it means: in the field this stop was a load cell not calibrated yet
            raise gcmd.error("SG_HOME_E: no load cell force: lock refused." + NO_FORCE_NOTE)
        interval = gcmd.get_float("INTERVAL", 0.005, minval=0.002)
        # the MCU latch stop: which mode, and why it is not armed (None: arm)
        mcu_mode, mcu_why = self._lc_mcu_mode(gcmd, lc, lc_delta, dist2)
        mcu_r = gcmd.get_float("LC_MCU_R", 400.0, minval=0.0)
        mcu_cap = gcmd.get_float("LC_MCU_CAP", 600.0, above=0.0)
        mcu_max_sd = gcmd.get_float("LC_MCU_SD", 40.0, above=0.0)
        mcu_tag = gcmd.get("LC_MCU_TAG", "")
        live = mcu_mode == "live" and mcu_why is None
        plan = None
        mcu_base = None
        mcu_trig = shadow_trig = None
        mcu_t_reg = None
        toolhead = self.printer.lookup_object("toolhead")
        reactor = self.printer.get_reactor()
        gcode = self.printer.lookup_object("gcode")
        ext = toolhead.get_extruder()
        stepper = ext.extruder_stepper.stepper
        mcu = stepper.get_mcu()
        mcu_tmc = self.tmc.mcu_tmc
        fields = self.tmc.fields
        reg = fields.lookup_register(field, None)
        if reg is None:
            raise gcmd.error("SG_HOME_E: unknown field %s" % field)
        cfg = self.printer.lookup_object("configfile").get_status(reactor.monotonic())["settings"]
        run_current = None
        for drv in ("tmc2240", "tmc2209", "tmc5160", "tmc2130", "tmc2660"):
            sec = "%s %s" % (drv, self.stepper_name)
            if sec in cfg:
                run_current = float(cfg[sec]["run_current"])
                break
        # With LC_DELTA the stop comes from the load cell status, which the
        # host refreshes only every ~0.1 s, so the motor runs on past the
        # real crossing. The load cell's own samples carry their print time:
        # collected here, they show afterwards where the crossing really was.
        # LOG_FILE=: also write every load cell sample and StallGuard reading
        # with its print time and latch travel (for latch calibration work)
        log_file = gcmd.get("LOG_FILE", None)
        lc_samples = []
        lc_stream = None
        if (lc_delta > 0 or lc_delta2 > 0 or onset_g > 0 or log_file or mcu_mode != "off") and lc is not None:
            lc_stream = getattr(lc, "_load_cell", None) or getattr(lc, "load_cell", None)
            if lc_stream is None and hasattr(lc, "get_load_cell"):
                lc_stream = lc.get_load_cell()

        def lc_client(msg):
            # (print time, force g, raw summed counts)
            for row in msg.get("data") or []:
                # no force yet (the load cell is not calibrated): its averages
                # below would raise on None
                if row[1] is None:
                    continue
                lc_samples.append((row[0], row[1], row[2] if len(row) > 2 else None))
            return lc_on[0]
        if mcu_mode != "off" and mcu_why is None:
            if lc_stream is None:
                mcu_why = "no load cell sample stream"
                live = False
            else:
                # early, so the standing samples before the move are there
                # (a batch only holds samples after the previous one, so
                # only samples after this point are sure to arrive)
                lc_on[0] = True
                lc_stream.add_client(lc_client)
                mcu_t_reg = mcu.estimated_print_time(reactor.monotonic())
        if mcu_mode == "live" and mcu_why is not None and not mcu_why.startswith("no force rule"):
            raise gcmd.error("SG_HOME_E: LC_MCU=1 refused: %s" % mcu_why)
        toolhead.wait_moves()
        # Driver writes scheduled by [indx_tc_fast] are done and verified
        # before any sensed move (a failed one raises here)
        fast = self.printer.lookup_object("indx_tc_fast", None)
        if fast is not None:
            fast.check_writes()
        want = min(current, run_current or current)
        ready_pt = None
        if stealth and fast is not None and gcmd.get_int("STEALTH_READY", 0):
            ready_pt = fast.stealth_ready(want)
        # SET_TMC_CURRENT waits for its verified write at the end of the queue
        # (0.25 s on an idle queue): not when the driver is already there
        set_cur = ready_pt is None and not self._at_current(want, reactor.monotonic())
        if set_cur:
            gcode.run_script_from_command("SET_TMC_CURRENT STEPPER=%s CURRENT=%.3f"
                                          % (self.stepper_name, want))
        saved_mode = None
        if ready_pt is not None:
            # switched while the head moved: wait only what is left of 300 ms
            left = 0.3 - (mcu.estimated_print_time(reactor.monotonic()) - ready_pt)
            if left > 0.0:
                toolhead.dwell(left)
        elif stealth:
            saved_mode = (fields.get_field("en_pwm_mode"), fields.get_field("tpwmthrs"))
            gcode.run_script_from_command(
                "SET_TMC_FIELD STEPPER=%s FIELD=en_pwm_mode VALUE=1\nSET_TMC_FIELD STEPPER=%s FIELD=tpwmthrs VALUE=0\nG4 P300"
                % (self.stepper_name, self.stepper_name))
        # where the queued motion (and any settle dwell) ends: the MCU stop's
        # standing samples come after it
        t_still = toolhead.print_time
        toolhead.wait_moves()
        step_dist = stepper.get_step_dist()
        start_mcu = stepper.get_mcu_position()
        e0 = toolhead.get_position()[3]
        sign = 1.0 if dist >= 0 else -1.0
        newpos = toolhead.get_position()
        newpos[3] += dist
        heater = ext.get_heater()
        can = heater.can_extrude
        heater.can_extrude = True
        completion = reactor.completion()
        state = {"trig": None, "samples": [], "run": 0, "prev": None, "band": [],
                 "f0": None, "why": None, "f02": None, "trig2": None, "why2": None,
                 "start": None, "push": None, "peak": None, "step_dist": step_dist}
        early = lc_on[0]
        lc_on[0] = need_lc or onset_g > 0 or log_file is not None or early
        if lc_stream is not None and not early:
            lc_stream.add_client(lc_client)

        def poll(eventtime):
            # [EL-PY-029] a reactor timer: an exception that leaves it takes
            # Klipper's main loop down ("Unhandled exception during run").
            # Caught: the latch is stopped and the command says why below.
            try:
                return watch(eventtime)
            except Exception as e:
                down = printer_down(self.printer)
                state["poll_error"] = str(e) or e.__class__.__name__
                state["poll_down"] = down
                if down:
                    # an MCU that no longer answers: the shutdown is the
                    # fault, quietly stop watching
                    logging.info("SG_HOME_E: watch ended, the printer is shut down (%s)", state["poll_error"])
                else:
                    logging.exception("SG_HOME_E: the watch failed")
                    try:
                        self._stop_now(state)
                    except Exception:
                        logging.exception("SG_HOME_E: stop after the watch failed")
                state["stopped"] = True
                completion.complete(True)
                return reactor.NEVER

        def watch(eventtime):
            if completion.test():
                return reactor.NEVER
            pt = mcu.estimated_print_time(eventtime)
            v = fields.get_field(field, mcu_tmc.get_register(reg))
            travel = sign * (stepper.get_past_mcu_position(pt) - start_mcu) * step_dist
            ls = lc.get_status(eventtime) if lc is not None else {}
            f = ls.get("force_g")
            # when a new load cell reading reached the host: a host stop
            # can be no earlier than the reading that shows it [EL-TC-103]
            if f is not None and f != state.get("lc_f"):
                state["lc_f"] = f
                state.setdefault("lc_pts", []).append(pt)
            if state["f0"] is None and f is not None:
                state["f0"] = f
            if need_lc and state["f0"] is None and pt > state["start"] + 0.1:
                # a load cell rule with nothing to read: the lock would run
                # its whole travel unwatched (into frozen filament)
                state["why"] = "no load cell force"
                state["no_lc"] = True
                self._stop_now(state)
                state["stopped"] = True
                completion.complete(True)
                return reactor.NEVER
            if mcu_trig is not None and mcu_trig.test():
                # LC_MCU=1: the MCU stopped the motor; end the drip. The
                # trsync is stopped (and the stepper resynced) only after
                # the drip has ended, below
                state["trig"] = travel
                state["why"] = "load cell mcu"
                state["stop_pt"] = pt
                state["stopped"] = True
                completion.complete(True)
                return reactor.NEVER
            if mcu_trig is not None:
                bs = self._lc_mcu_backstop(state, plan, lc_samples, state["start"], pt)
                if bs is not None:
                    # the MCU should have stopped it: a fault, never a fallback
                    state["backstop"] = bs
                    self._stop_now(state)
                    state["stop_pt"] = pt
                    state["stopped"] = True
                    completion.complete(True)
                    return reactor.NEVER
            if shadow_trig is not None and state.get("shadow_seen") is None and shadow_trig.test():
                state["shadow_seen"] = travel
            part2 = dist2 and travel > abs(dist)
            if part2 and state["f02"] is None and f is not None:
                state["f02"] = f
            base = state["f02"] if part2 else state["f0"]
            sgn = lc_sign2 if part2 else lc_sign
            # newest samples count at once through the buffer's extremes
            dev = None
            if f is not None and base is not None:
                hi = ls.get("max_force_g", f) - base
                lo = ls.get("min_force_g", f) - base
                dev = lo if sgn < 0 else (hi if sgn > 0 else max(hi, lo, key=abs))
                f = base + dev
                if sgn:
                    # the most against the trigger direction (a misload)
                    # [EL-LC-005]
                    push = hi if sgn < 0 else -lo
                    if state["push"] is None or push > state["push"][0]:
                        state["push"] = (push, travel, 2 if part2 else 1)
                    # and the most in it, over both parts from the first
                    # part's start force (the clamp while closing)
                    if state["f0"] is not None:
                        pk = ((lo if sgn < 0 else hi) + base - state["f0"]) * sgn
                        if state["peak"] is None or pk > state["peak"][0]:
                            state["peak"] = (pk, travel)
            state["samples"].append((travel, v, round(f, 1) if f is not None else None))
            state.setdefault("pts", []).append(pt)
            if part2:
                if (lc_delta2 > 0 and dev is not None and travel - abs(dist) > ignore2
                        and (abs(dev) if sgn == 0 else dev * sgn) > lc_delta2):
                    state["trig2"] = travel - abs(dist)
                    state["why2"] = "load cell %+.0f g" % dev
                    self._stop_now(state)
                    state["stopped"] = True
                    completion.complete(True)
                    return reactor.NEVER
            elif (lc_delta > 0 and dev is not None and travel > ignore and not live
                    and (abs(dev) if lc_sign == 0 else dev * lc_sign) > lc_delta):
                # (LC_MCU=1: the MCU stops it, the sample backstop above watches)
                state["trig"] = travel
                state["why"] = "load cell %+.0f g" % (f - state["f0"])
                state["stop_pt"] = pt
                self._stop_now(state)
                state["stopped"] = True
                completion.complete(True)
                return reactor.NEVER
            # Judge only readings taken at speed: at standstill and while it
            # speeds up, StallGuard reads low on its own
            prev = state["prev"]
            state["prev"] = (pt, travel)
            at_speed = (prev is not None and pt > prev[0]
                        and (travel - prev[1]) / (pt - prev[0]) >= 0.8 * speed)
            if not at_speed:
                # counted for the no-stop line: a homing with no stop says
                # how many readings it did not judge [EL-TC-143]
                state["n_slow"] = state.get("n_slow", 0) + 1
                return reactor.monotonic() + interval
            if ignore < travel:
                # the free-running band at speed (what a latch calibration
                # sets the threshold under)
                state["band"].append(v)
            else:
                state["n_early"] = state.get("n_early", 0) + 1
            if ignore < travel < abs(dist) + dist2 - 0.3 and v < thresh:
                state["n_low"] = state.get("n_low", 0) + 1
                state["run"] += 1
                if state["run"] >= consec:
                    # stop the motor in the MCU first, then end the drip
                    state["trig"] = travel
                    state["why"] = "%s %d" % (field, v)
                    state["stop_pt"] = pt
                    self._stop_now(state)
                    state["stopped"] = True
                    completion.complete(True)
                    return reactor.NEVER
            else:
                state["run"] = 0
            return reactor.monotonic() + interval

        timer = None
        end_time = 0.0
        start_time = None
        refused = None
        slow = None          # the speed the extruder's limits allow, when too slow [EL-TC-138]
        mcu_out = None
        started = False      # the latch's trsync started
        drip_done = False
        mq = toolhead.motion_queuing
        try:
            if mcu_mode != "off" and mcu_why is None:
                plan, mcu_why, mcu_base = self._lc_mcu_plan(
                    lc_samples, max(t_still, mcu_t_reg), mcu, reactor, lc_sign, lc_delta,
                    mcu_r, mcu_cap, mcu_max_sd)
                if plan is None and live:
                    # nothing sent, nothing moved yet
                    refused = mcu_why
                    state["stopped"] = True
            if plan is not None and refused is None:
                # the latch has stood still since t_still (the c0 window):
                # the position the host starts from must be the MCU's
                d, why = self._pos_diff(stepper)
                state["pos_pre"] = d
                if why is not None or abs(d) > POS_TOL_STEPS:
                    msg = ("latch position not readable from the MCU: %s" % why if why is not None
                           else "latch position: the host is %+d steps from the MCU's" % d)
                    state["pos_pre_why"] = msg
                    if live:
                        refused = msg
                        state["stopped"] = True
            if refused is None:
                if plan is not None and live:
                    # only now is it sure that the MCU stops this move
                    speed = speed_live
                move = Move(toolhead, toolhead.commanded_pos, newpos, speed)
                # Klipper sets can_extrude again from every temperature
                # reading: set it right before the check, not only at the
                # start (a cold nozzle under min_extrude_temp) [EL-PY-020]
                heater.can_extrude = True
                ext.check_move(move, 3)
                # The StallGuard rule judges only readings at 0.8 x SPEED or
                # more (watch): a move the extruder's own limits hold under
                # that (max_extrude_only_velocity and _accel, which Klipper
                # takes from nozzle_diameter when they are not set) never
                # finds a stop. Not moved; the macros say what to set. Only a
                # comparison on the move already built [EL-TC-138]
                if thresh > 0:
                    slow = _slow_cap(move, abs(dist), speed)
            if refused is None and slow is None:
                mq = toolhead.motion_queuing
                toolhead.dwell(mq.get_kin_flush_delay())
                toolhead._process_lookahead()
                toolhead.commanded_pos[:] = move.end_pos
                toolhead.lookahead.add_move(move)
                moves = toolhead.lookahead.flush()
                if dist2:
                    # the second part: its own speed, from rest to rest (an
                    # extruder-only move has no junction speed anyway)
                    pos2 = list(move.end_pos)
                    pos2[3] += sign * dist2
                    move2 = Move(toolhead, move.end_pos, pos2, speed2)
                    heater.can_extrude = True
                    ext.check_move(move2, 3)
                    move2.set_junction(0.0, move2.max_cruise_v2, 0.0)
                    toolhead.commanded_pos[:] = move2.end_pos
                    moves = list(moves) + [move2]
                toolhead._calc_print_time()
                start_time = end_time = toolhead.print_time
                for m in moves:
                    for i, ea in enumerate(toolhead.extra_axes):
                        if m.axes_d[i + 3]:
                            ea.process_move(end_time, m, i + 3)
                    end_time += m.accel_t + m.cruise_t + m.decel_t
                toolhead.lookahead.reset()
                if plan is not None and live:
                    mcu_trig = self.dispatch.start(start_time)
                    started = True
                    try:
                        self.lc_mcu.arm(plan, "main", start_time)
                    except Exception:
                        # stop before the move starts; the drip never runs
                        # (the trsync stop and resync follow in the finally)
                        state["stopped"] = True
                        mq.wipe_trapq(ext.get_trapq())
                        drip_done = True
                        raise
                else:
                    self.dispatch.start(start_time)
                    started = True
                    if plan is not None:
                        try:
                            shadow_trig = self.shadow_dispatch.start(start_time)
                            self.lc_mcu.arm(plan, "shadow", start_time)
                        except Exception as e:
                            # SHADOW never changes the move: record and go on
                            logging.exception("SG_HOME_E: shadow arm")
                            mcu_why = "shadow arm failed: %s" % e
                state["start"] = start_time
                timer = reactor.register_timer(poll, reactor.NOW)
                mq.drip_update_time(start_time, end_time, completion)
                drip_done = True
                if completion.test():
                    # stopped early: drop the motion that was never sent
                    mq.wipe_trapq(ext.get_trapq())
        finally:
            cmd_resync = None
            if started:
                try:
                    if not state.get("stopped"):
                        # nothing triggered yet: wait on the clock for the
                        # queued motion to finish (the toolhead does not know
                        # this move's end), or the trsync stop cuts it short.
                        # The poll keeps watching that last part [EL-LC-001].
                        while (not state.get("stopped")
                               and mcu.estimated_print_time(reactor.monotonic()) < end_time + 0.05):
                            reactor.pause(reactor.monotonic() + 0.02)
                        if not state.get("stopped"):
                            state["stop_pt"] = end_time
                    if not drip_done:
                        # the drip did not end normally: nothing more goes out
                        mq.wipe_trapq(ext.get_trapq())
                    if timer is not None:
                        reactor.unregister_timer(timer)
                        timer = None
                    # Stop the trsync only now, with the drip over and every
                    # step it made queued ahead of the reset: stop() resets
                    # the step queue and resyncs the host position from the
                    # MCU, as Kalico's homing does after drip_move
                    # ([EL-LC-007], "Position after a stop") [EL-LC-002]
                    state["res"] = self.dispatch.stop()
                    cmd_resync = stepper.get_commanded_position()
                except Exception as e:
                    logging.exception("SG_HOME_E: trsync stop")
                    state["stop_error"] = str(e) or e.__class__.__name__
            if self.lc_mcu is not None and (self.lc_mcu.armed is not None or shadow_trig is not None):
                # always: the shadow trsync stopped and the probe's MCU state
                # back to the probe's own
                mcu_out = self._lc_mcu_disarm(shadow_trig is not None)
            if timer is not None:
                reactor.unregister_timer(timer)
            heater.can_extrude = can
            # Resync the extruder to the steps actually generated
            toolhead.flush_step_generation()
            if mcu_mode != "off" and started:
                # nothing may have been generated after the stop's resync,
                # and the host's count must be the MCU's
                if cmd_resync is None:
                    state["pos_post_why"] = "trsync stop failed: %s" % state.get("stop_error")
                else:
                    gen = abs(stepper.get_commanded_position() - cmd_resync) / step_dist
                    d, why = self._pos_diff(stepper)
                    state["pos_post"] = d
                    if gen > POS_TOL_STEPS:
                        state["pos_post_why"] = "%.0f steps generated after the stop's resync" % gen
                    elif why is not None:
                        state["pos_post_why"] = "latch position not readable from the MCU: %s" % why
                    elif abs(d) > POS_TOL_STEPS:
                        state["pos_post_why"] = "latch position: the host is %+d steps from the MCU's after the stop" % d
            actual = e0 + (stepper.get_mcu_position() - start_mcu) * step_dist
            _resync_gcode_e(self.printer.lookup_object("gcode_move"), actual, e0,
                            lambda e: _set_extruder_e(toolhead, ext, stepper, e))
            if ready_pt is not None:
                # run current and spreadCycle back where the queue ends, and
                # the next latch move 40 ms after that
                fast.restore_now()
                toolhead.dwell(0.04)
            if saved_mode is not None:
                gcode.run_script_from_command(
                    "SET_TMC_FIELD STEPPER=%s FIELD=tpwmthrs VALUE=%d\nSET_TMC_FIELD STEPPER=%s FIELD=en_pwm_mode VALUE=%d"
                    % (self.stepper_name, saved_mode[1], self.stepper_name, saved_mode[0]))
            if run_current is not None and set_cur:
                gcode.run_script_from_command("SET_TMC_CURRENT STEPPER=%s CURRENT=%.3f"
                                              % (self.stepper_name, run_current))
            # the sample collection only outlives this for a load cell stop
            if (not (state["why"] or "").startswith("load cell") and not state["why2"]
                    and not log_file and plan is None and not onset_g):
                lc_on[0] = False
        if refused is not None:
            lc_on[0] = False
            self.result = {"triggered": 0, "why": None, "moved_mm": 0.0, "lc_mcu": mcu_mode,
                           "mcu_armed": 0, "mcu_not_armed": refused}
            raise gcmd.error("SG_HOME_E: LC_MCU=1 refused: %s (nothing moved)" % refused)
        if slow is not None:
            # not moved: no stop, and why, for the macros [EL-TC-138]
            lc_on[0] = False
            self.result = {"triggered": 0, "why": None, "trigger_mm": None, "moved_mm": 0.0,
                           "samples": 0, "slow_mm_s": round(slow, 2), "speed_mm_s": speed}
            self._say(gcmd, "SG_HOME_E: not moved: the extruder's limits allow %.2f mm/s, under the %.2f mm/s "
                      "StallGuard needs (0.8 x SPEED=%g; [extruder] max_extrude_only_velocity and "
                      "max_extrude_only_accel)" % (slow, 0.8 * speed, speed))
            return
        moved = sign * (actual - e0)
        push = state["push"]
        peak = state["peak"]
        push_res = {"push_max_g": round(push[0], 1) if push else None,
                    "push_at_mm": round(push[1], 3) if push else None,
                    "push_part": push[2] if push else None,
                    "peak_g": round(peak[0], 1) if peak else None,
                    "peak_at_mm": round(peak[1], 3) if peak else None,
                    "start_force_g": round(state["f0"], 1) if state["f0"] is not None else None}
        if state.get("poll_error"):
            self.result = {"triggered": 0, "why": None, "trigger_mm": None, "moved_mm": round(moved, 3),
                           "samples": len(state["samples"]), "watch_error": state["poll_error"]}
            if state.get("poll_down") or printer_down(self.printer):
                raise gcmd.error("SG_HOME_E: not finished, the printer shut down (see the shutdown message, "
                                 "this is not a latch fault)")
            raise gcmd.error("SG_HOME_E: the latch watch failed (%s): latch stopped at %.3f mm"
                             % (state["poll_error"], moved))
        if state.get("no_lc"):
            self.result = {"triggered": 0, "why": state["why"], "trigger_mm": None,
                           "moved_mm": round(moved, 3), "samples": len(state["samples"])}
            self.result.update(push_res)
            raise gcmd.error("SG_HOME_E: no load cell force: lock refused (stopped at %.3f mm)." % moved + NO_FORCE_NOTE)
        trig = state["trig"]
        crossing = None
        if lc_stream is not None and trig is not None and (state["why"] or "").startswith("load cell"):
            # wait for the samples up to the stop, then find the first one
            # past LC_DELTA from the force before the move started
            stop_pt = mcu.estimated_print_time(reactor.monotonic())
            until = reactor.monotonic() + 0.5
            while (not lc_samples or lc_samples[-1][0] < stop_pt) and reactor.monotonic() < until:
                reactor.pause(reactor.monotonic() + 0.02)
            before = [sm[1] for sm in lc_samples if sm[0] < start_time][-10:]
            if before:
                f0 = sum(before) / len(before)
                for t, f, _c in lc_samples:
                    if t >= start_time and (abs(f - f0) if lc_sign == 0 else (f - f0) * lc_sign) > lc_delta:
                        crossing = sign * (stepper.get_past_mcu_position(t) - start_mcu) * step_dist
                        break
        crossing2 = None
        if lc_stream is not None and state["trig2"] is not None:
            # the same for a stop in the second part, from its start force
            stop_pt = mcu.estimated_print_time(reactor.monotonic())
            until = reactor.monotonic() + 0.5
            while (not lc_samples or lc_samples[-1][0] < stop_pt) and reactor.monotonic() < until:
                reactor.pause(reactor.monotonic() + 0.02)
            for t, f, _c in lc_samples:
                tr = sign * (stepper.get_past_mcu_position(t) - start_mcu) * step_dist - abs(dist)
                d = f - state["f02"]
                if tr > 0.0 and (abs(d) if lc_sign2 == 0 else d * lc_sign2) > lc_delta2:
                    crossing2 = tr
                    break
        if log_file and lc_stream is not None:
            # wait for the load cell samples up to the end of the move
            end_pt = mcu.estimated_print_time(reactor.monotonic())
            until = reactor.monotonic() + 0.5
            while (not lc_samples or lc_samples[-1][0] < end_pt) and reactor.monotonic() < until:
                reactor.pause(reactor.monotonic() + 0.02)
        if onset_g > 0:
            # the clamp onset for the pickup position check: the samples up
            # to the stop first, then the first sustained rise
            onset = None
            if lc_stream is not None:
                end_pt = mcu.estimated_print_time(reactor.monotonic())
                until = reactor.monotonic() + 0.5
                while (not lc_samples or lc_samples[-1][0] < end_pt) and reactor.monotonic() < until:
                    reactor.pause(reactor.monotonic() + 0.02)
                on = clamp_onset(lc_samples, start_time, lc_sign, onset_g, onset_consec, state["f0"])
                if on is not None:
                    onset = onset_from + sign * (stepper.get_past_mcu_position(on[0]) - start_mcu) * step_dist
            self.onset = {"onset_seq": self.onset["onset_seq"] + 1,
                          "onset_mm": round(onset, 3) if onset is not None else None,
                          "onset_g": onset_g}
        # the MCU latch stop: where the MCU (would have) stopped, against the
        # samples and the host's stop
        def trav(t):
            return sign * (stepper.get_past_mcu_position(t) - start_mcu) * step_dist
        mcu_res = None
        if mcu_mode != "off":
            if plan is not None and lc_stream is not None:
                end_pt = mcu.estimated_print_time(reactor.monotonic())
                until = reactor.monotonic() + 0.5
                while (not lc_samples or lc_samples[-1][0] < end_pt) and reactor.monotonic() < until:
                    reactor.pause(reactor.monotonic() + 0.02)
            mcu_res = self._lc_mcu_result(mcu_mode, mcu_why, plan, mcu_base, mcu_out, state,
                                          lc_samples, start_time, trav, moved, live,
                                          mcu.estimated_print_time(reactor.monotonic()))
            if live and mcu_res.get("mcu_triggered") and mcu_res.get("mcu_trigger_mm") is not None:
                # the MCU's own trigger, from its trigger time
                trig = state["trig"] = mcu_res["mcu_trigger_mm"]
                # in host grams from the start, as the host rule reports it
                state["why"] = "load cell mcu %+.0f g" % ((lc_sign or 1) * (mcu_res.get("mcu_trigger_force_g") or 0.0))
        lc_on[0] = False
        if log_file:
            try:
                with open(log_file, "w") as fh:
                    fh.write("kind,print_time,travel_mm,value\n")
                    for pt_, (tr_, v_, f_) in zip(state.get("pts", []), state["samples"]):
                        fh.write("sg,%.6f,%.4f,%d\n" % (pt_, tr_, v_))
                    for t_, f_, c_ in lc_samples:
                        if t_ >= start_time - 0.2:
                            tr_ = sign * (stepper.get_past_mcu_position(t_) - start_mcu) * step_dist
                            fh.write("lc,%.6f,%.4f,%.1f\n" % (t_, tr_, f_))
                            if plan is not None and c_ is not None:
                                # raw counts, to check the MCU math offline
                                fh.write("lcc,%.6f,%.4f,%d\n" % (t_, tr_, c_))
                    if mcu_res is not None and plan is not None:
                        # c0 (counts), the MCU's trigger, the trip the samples
                        # predict (value: change from c0 in g, clamp side
                        # positive) and the host's stop
                        fh.write("mcu_c0,%.6f,0,%.1f\n" % (mcu_base["t_hi"], mcu_base["c0"]))
                        if mcu_res.get("mcu_trigger_pt") is not None:
                            fh.write("mcu_trigger,%.6f,%.4f,%d\n" % (
                                mcu_res["mcu_trigger_pt"], mcu_res["mcu_trigger_mm"], mcu_res.get("mcu_reason") or 0))
                        if mcu_res.get("sample_trigger_pt") is not None:
                            fh.write("mcu_sample_trigger,%.6f,%.4f,%.1f\n" % (
                                mcu_res["sample_trigger_pt"], mcu_res["sample_trigger_mm"], mcu_res["sample_trigger_g"]))
                        if state.get("stop_pt") is not None:
                            fh.write("host_stop,%.6f,%.4f,0\n" % (state["stop_pt"], moved))
            except Exception:
                logging.exception("SG_HOME_E: LOG_FILE")
        self.result = {"triggered": 1 if trig is not None else 0,
                       "why": state["why"],
                       "trigger_mm": round(trig, 3) if trig is not None else None,
                       "moved_mm": round(moved, 3),
                       "overtravel_mm": round(moved - trig, 3) if trig is not None else None,
                       "crossing_mm": round(crossing, 3) if crossing is not None else None,
                       "past_crossing_mm": round(moved - crossing, 3) if crossing is not None else None,
                       "samples": len(state["samples"])}
        self.result.update(push_res)
        # for the support log's pickup record: the longest wait between two
        # polls of this move and between two new load cell readings. A host
        # stop comes that much late at the worst, and the latch travels on
        # at its speed meanwhile [EL-TC-103]
        self.move_records.append({
            "why": state["why"], "speed": speed, "live": 1 if live else 0,
            "trig_mm": round(trig, 3) if trig is not None else None, "moved_mm": round(moved, 3),
            "polls": len(state.get("pts") or []), "poll_ms": _max_gap_ms(state.get("pts")),
            "lc_ms": _max_gap_ms(state.get("lc_pts"))})
        del self.move_records[:-12]
        if mcu_res is not None:
            self.result.update(mcu_res)
            rec = dict((k, v) for k, v in mcu_res.items() if k != "mcu_trigger_pt")
            rec.update({"at": round(time.time(), 1), "tag": mcu_tag, "lc_delta": lc_delta, "lc_sign": lc_sign, "speed": speed,
                        "host_trigger_mm": self.result.get("trigger_mm"),
                        "crossing_mm": self.result.get("crossing_mm"), "why": state["why"]})
            self.lc_mcu_records.append(rec)
            del self.lc_mcu_records[:-20]
        if dist2:
            moved2 = max(moved - abs(dist), 0.0)
            self.result.update({
                "moved_mm": round(min(moved, abs(dist)), 3),
                "part2": 1 if moved2 > 0.001 else 0, "part2_moved_mm": round(moved2, 3),
                "part2_triggered": 1 if state["trig2"] is not None else 0,
                "part2_why": state["why2"],
                "part2_crossing_mm": round(crossing2, 3) if crossing2 is not None else None,
                "part2_past_crossing_mm": round(moved2 - crossing2, 3) if crossing2 is not None else None})
        # readings at speed before the trigger (the last ones are the stop)
        band = state["band"][:-consec] if trig is not None else state["band"]
        if band:
            self.result.update({"band_min": min(band), "band_max": max(band),
                                "band_mean": round(sum(band) / float(len(band)), 1), "band_n": len(band)})
        # what a homing with no stop did not judge: readings under speed, in
        # the start-up window, and single readings under the threshold that
        # made no run of CONSEC; counts only [EL-TC-143]
        self.result.update({"thresh": thresh, "slow_n": state.get("n_slow", 0),
                            "early_n": state.get("n_early", 0), "low_n": state.get("n_low", 0)})
        # the last move that stopped on StallGuard (a latch homing): its
        # reading at the stop, the mean at speed and when, for the support
        # log's park, pickup, seat read and calibration records; in memory,
        # one record, replaced by the next such stop [EL-DATA-018]
        why = str(state.get("why") or "")
        if trig is not None and why.startswith("sg"):
            try:
                self.last_stall = {"sg": int(why.split()[-1]), "at": self.printer.get_reactor().monotonic(),
                                   "mean": self.result.get("band_mean")}
            except (ValueError, IndexError):
                pass
        # every reading of the move: development only [EL-LC-004]
        if self.log_samples or gcmd.get_int("LOG_SAMPLES", 0):
            logging.info("SG_HOME_E samples: %s", [(round(s_[0], 4), s_[1], s_[2]) for s_ in state["samples"]])
        if trig is not None:
            line = ("SG_HOME_E: %s at %.3f mm, stopped at %.3f mm (%.3f mm after), %d readings"
                    % (state["why"], trig, moved, moved - trig, len(state["samples"])))
        elif state["trig2"] is not None:
            line = ("SG_HOME_E: part 2 %s at %.3f mm into it, stopped at %.3f mm"
                    % (state["why2"], state["trig2"], moved))
        else:
            line = ("SG_HOME_E: no %s under %g over %.3f mm (%d readings)"
                    % (field, thresh, moved, len(state["samples"])))
            # the band it ran in, for a homing that found no stop [EL-TC-143]
            line += ("; band %s to %s, mean %s over %d at speed; %d under speed, %d in the first %g mm, %d single under %g"
                     % (min(band) if band else "-", max(band) if band else "-",
                        round(sum(band) / float(len(band)), 1) if band else "-", len(band),
                        state.get("n_slow", 0), state.get("n_early", 0), ignore, state.get("n_low", 0), thresh))
        if mcu_res is not None:
            self._lc_mcu_report(gcmd, mcu_res, moved, live, line)
        else:
            self._say(gcmd, line)

    def _stop_now(self, state):
        """From the poll: stop the latch in the MCU now with the trsync's own
        trigger command (as a host request), without MCU_trsync.stop(): its
        resync must wait until the drip has ended. Without that command:
        stop and resync at once."""
        try:
            for t in self.dispatch._trsyncs:
                t._trsync_trigger_cmd.send([t.get_oid(), REASON_HOST_REQUEST])
            return
        except Exception:
            logging.exception("SG_HOME_E: trsync trigger")
        state["res"] = self.dispatch.stop()

    def _resync_why(self):
        """Why the stop and the position check cannot work as LC_MCU=1
        needs them (Kalico's private names), or None."""
        try:
            st = self._stepper()
        except Exception as e:
            return "no latch stepper: %s" % e
        if getattr(st, "_get_position_cmd", None) is None or not callable(getattr(st, "get_dir_inverted", None)):
            return "no stepper position query (MCU_stepper._get_position_cmd)"
        trs = getattr(self.dispatch, "_trsyncs", None)
        if not trs or any(getattr(t, "_trsync_trigger_cmd", None) is None for t in trs):
            return "no trsync trigger command (MCU_trsync._trsync_trigger_cmd)"
        return None

    @staticmethod
    def _mcu_stepper_pos(stepper):
        """The stepper's position as its MCU counts it (stepper_get_position,
        in the host's sign, as MCU_stepper._query_mcu_position reads it)."""
        params = stepper._get_position_cmd.send([stepper.get_oid()])
        pos = int(params["pos"])
        if stepper.get_dir_inverted()[0]:
            pos = -pos
        return pos

    def _pos_diff(self, stepper):
        """(host - MCU position in steps, None) or (None, why)."""
        try:
            m = self._mcu_stepper_pos(stepper)
        except Exception as e:
            return None, str(e) or e.__class__.__name__
        return stepper.get_mcu_position() - m, None

    # -- the MCU latch stop (indx_lc_mcu.py) --------------------------------
    def _lc_mcu_mode(self, gcmd, lc, lc_delta, dist2):
        """(mode, why not armed or None) for LC_MCU=. An explicit LC_MCU=1
        that cannot arm raises here, before anything moves; AUTO says once
        in the console and records why."""
        arg = gcmd.get("LC_MCU", "0").strip().upper()
        if arg in ("0", "OFF", ""):
            return "off", None
        auto = arg == "AUTO"
        if auto:
            want = "off"
            sv = self.printer.lookup_object("save_variables", None)
            if sv is not None:
                want = str(getattr(sv, "allVariables", {}).get("lc_mcu_mode", "off")).strip().lower()
            if want not in ("shadow", "live"):
                return "off", None
        elif arg == "SHADOW":
            want = "shadow"
        elif arg in ("1", "LIVE"):
            want = "live"
        else:
            raise gcmd.error("SG_HOME_E: LC_MCU must be 0, SHADOW, 1 or AUTO")
        if lc_delta <= 0:
            # no force rule on this move: nothing to arm
            return "off", None
        if lc_delta >= NO_FORCE_RULE_G:
            return want, "no force rule (LC_DELTA %.0f g: a run to the limit)" % lc_delta
        lm = self.lc_mcu
        if want == "live" and gcmd.get_int("LC_MCU_NO_LIVE", 0):
            why = "live not allowed on this move (LC_MCU_NO_LIVE: a tool with filament)"
            if not auto:
                raise gcmd.error("SG_HOME_E: LC_MCU=1 refused: %s" % why)
            if lm is not None:
                lm.note_once(gcmd, "nolive", "INDX > MCU latch stop: %s; running as SHADOW, the host rule stops the latch" % why)
            want = "shadow"

        def blocked(live):
            if lm is None:
                return self._lc_mcu_init_error or "MCU latch stop not available"
            if lc is None:
                return "no load cell"
            if dist2:
                return "two-part move (DIST2)"
            if live:
                rw = self._resync_why()
                if rw is not None:
                    return rw
            return lm.can_arm(live)
        if want == "live":
            why = blocked(True)
            if why is None:
                return "live", None
            if not auto:
                raise gcmd.error("SG_HOME_E: LC_MCU=1 refused: %s" % why)
            if lm is not None:
                lm.note_once(gcmd, "live " + why, "INDX > MCU latch stop: live not possible (%s); running as SHADOW, the host rule stops the latch" % why)
            want = "shadow"
        why = blocked(False)
        if why is not None and auto and lm is not None:
            lm.note_once(gcmd, "shadow " + why, "INDX > MCU latch stop: not armed (%s)" % why)
        return "shadow", why

    def _lc_mcu_plan(self, lc_samples, t_still, mcu, reactor, lc_sign, lc_delta, opposite, cap, max_sd):
        """Wait for the standing samples after t_still (the last motion, or
        the listener's start if later), take c0 and plan the arm.
        (plan, None, base) or (None, why, None); never raises."""
        lcm = self.lcm
        try:
            pt_now = mcu.estimated_print_time(reactor.monotonic())
            t_hi = max(t_still + lcm.SETTLE_S + lcm.BASELINE_S, pt_now)
            until = reactor.monotonic() + 0.6
            while (not lc_samples or lc_samples[-1][0] < t_hi) and reactor.monotonic() < until:
                reactor.pause(reactor.monotonic() + 0.01)
            if not lc_samples or lc_samples[-1][0] < t_hi:
                return None, "no load cell samples up to the move start", None
            c0, sd, n = lcm.baseline(lc_samples, t_hi)
            plan = self.lc_mcu.plan(c0, sd, lc_sign, lc_delta, opposite, cap, max_sd)
            cpg = float(self.lc_mcu.lc.counts_per_gram)
            return plan, None, {"t_hi": t_hi, "c0": c0, "sd_g": sd / cpg, "n": n, "cpg": cpg}
        except lcm.ArmError as e:
            return None, str(e), None
        except Exception as e:
            logging.exception("SG_HOME_E: MCU latch stop plan")
            return None, "plan failed: %s" % e, None

    def _lc_mcu_backstop(self, state, plan, lc_samples, start_time, pt):
        """LC_MCU=1: the host's check on the newest raw samples. A reason to
        stop and raise, or None."""
        cpg = float(self.lc_mcu.lc.counts_per_gram)
        i = state.get("bs_i", 0)
        n = len(lc_samples)
        while i < n:
            t, f, c = lc_samples[i]
            i += 1
            if t < start_time or c is None:
                continue
            if (state.get("bs_over") is None
                    and self.lcm.clamp_change(c, plan, cpg) > plan["delta"] + BACKSTOP_OVER_G):
                state["bs_over"] = t
        state["bs_i"] = i
        over = state.get("bs_over")
        if over is not None and pt > over + 0.02:
            return "force %.0f g past LC_DELTA and no MCU stop" % BACKSTOP_OVER_G
        last = lc_samples[-1][0] if lc_samples else None
        if pt > start_time + BACKSTOP_SILENT_S and (last is None or pt - last > BACKSTOP_SILENT_S):
            return "no load cell samples for %.2f s" % BACKSTOP_SILENT_S
        return None

    def _lc_mcu_disarm(self, shadow_started):
        """In the finally: stop the shadow trsync, read the MCU trigger, clear
        the probe's homing state and restore its range. Never raises."""
        out = {"res_shadow": None, "is_trig": 0, "trig_pt": None, "errors": []}
        if shadow_started:
            try:
                out["res_shadow"] = self.shadow_dispatch.stop()
            except Exception as e:
                logging.exception("SG_HOME_E: shadow trsync stop")
                out["errors"].append("shadow stop: %s" % e)
        if self.lc_mcu.armed is not None:
            try:
                out["is_trig"], out["trig_pt"], errs = self.lc_mcu.disarm()
                out["errors"].extend(errs)
            except Exception as e:
                logging.exception("SG_HOME_E: MCU latch stop disarm")
                out["errors"].append("disarm: %s" % e)
                self.lc_mcu.armed = None
        return out

    def _lc_mcu_result(self, mode, why, plan, base, out, state, samples, start_time, trav,
                       moved, live, now_pt):
        lcm = self.lcm
        armed = plan is not None and why is None
        r = {"lc_mcu": mode, "mcu_armed": 1 if armed else 0, "mcu_not_armed": why,
             "mcu_reason": None, "mcu_triggered": 0, "mcu_trigger_mm": None,
             "mcu_trigger_force_g": None, "mcu_side": None, "sample_trigger_mm": None,
             "sample_trigger_side": None, "mcu_minus_sample_mm": None, "stop_mm": round(moved, 3),
             "backstop": state.get("backstop"),
             # host minus MCU latch position (steps) before the move and
             # after the stop's resync, and what was wrong with it
             "pos_pre_steps": state.get("pos_pre"), "pos_post_steps": state.get("pos_post"),
             "pos_why": state.get("pos_post_why") or state.get("pos_pre_why")}
        if mode == "shadow":
            r.update({"shadow_trigger_mm": None, "shadow_reason": None})
        if not armed:
            return r
        out = out or {"errors": ["not disarmed"], "is_trig": 0, "trig_pt": None, "res_shadow": None}
        cpg = base["cpg"]
        res = state.get("res") if live else out.get("res_shadow")
        stop_pt = state.get("stop_pt") or now_pt
        r.update({"mcu_reason": res, "mcu_reason_text": lcm.REASON_TEXT.get(res, str(res)),
                  "mcu_d_g": round(plan["delta"], 1), "mcu_g": plan["trigger_grams"],
                  "mcu_far_trip_g": round(plan["far_trip_g"], 1), "mcu_r_g": plan["opposite"],
                  "mcu_c0_sd_g": round(base["sd_g"], 2), "mcu_c0_n": base["n"],
                  "mcu_errors": "; ".join(out["errors"]) or None, "mcu_trigger_pt": None})
        trig_pt = out.get("trig_pt")
        if out.get("is_trig") and trig_pt is not None and trig_pt >= start_time - 0.001:
            r["mcu_trigger_pt"] = trig_pt
            r["mcu_trigger_mm"] = round(trav(trig_pt), 4)
            near = [sm for sm in samples if sm[2] is not None]
            if near:
                sm = min(near, key=lambda x: abs(x[0] - trig_pt))
                g = lcm.clamp_change(sm[2], plan, cpg)
                r["mcu_trigger_force_g"] = round(g, 1)
                r["mcu_side"] = "clamp" if g > 0 else "far"
        r["mcu_triggered"] = 1 if (res == lcm.REASON_ENDSTOP_HIT and r["mcu_trigger_mm"] is not None) else 0
        st = lcm.sample_trigger(samples, plan, cpg, start_time)
        if st is not None:
            r.update({"sample_trigger_pt": st[0], "sample_trigger_mm": round(trav(st[0]), 4),
                      "sample_trigger_side": st[1], "sample_trigger_g": round(st[2], 1)})
            if r["mcu_trigger_mm"] is not None:
                r["mcu_minus_sample_mm"] = round(r["mcu_trigger_mm"] - r["sample_trigger_mm"], 4)
        moving = [sm for sm in samples if start_time <= sm[0] <= stop_pt and sm[2] is not None]
        if moving and plan["d"]:
            r["far_max_g"] = round(max(-lcm.clamp_change(sm[2], plan, cpg) for sm in moving), 1)
        noise = lcm.step_noise_g(samples, cpg, start_time, stop_pt)
        r["move_noise_g"] = round(noise, 2) if noise is not None else None
        if mode == "shadow":
            r.update({"shadow_trigger_mm": r["mcu_trigger_mm"], "shadow_reason": r["mcu_reason_text"],
                      "shadow_seen_mm": round(state["shadow_seen"], 4) if state.get("shadow_seen") is not None else None})
        # LC_MCU=1: what makes this move a fault (raised by _lc_mcu_report)
        fault = None
        sd = state.get("step_dist") or 0.0
        if r["mcu_triggered"]:
            r["stop_minus_trigger_mm"] = round(moved - r["mcu_trigger_mm"], 4)
        if live:
            if state.get("pos_post_why"):
                # the host's latch position is not what the MCU did: every
                # later latch move (back-off, lock past, release, the
                # retraction guard) would count from a wrong place
                fault = "latch position not trusted after the MCU stop (%s)" % state["pos_post_why"]
            elif state.get("backstop"):
                fault = "MCU load cell stop missed (%s)" % state["backstop"]
            elif res is not None and res >= lcm.REASON_COMMS_TIMEOUT:
                fault = "load cell MCU stop: %s" % r["mcu_reason_text"]
            elif r["mcu_triggered"] and r["mcu_side"] == "far":
                fault = "the MCU stopped on the far side (%+.0f g)" % r["mcu_trigger_force_g"]
            elif (not r["mcu_triggered"] and st is not None and st[1] == "clamp"
                  and st[0] < stop_pt - 0.005):
                fault = "MCU load cell stop missed (the force passed LC_DELTA at %.3f mm)" % r["sample_trigger_mm"]
            elif out["errors"]:
                fault = "load cell probe not restored: %s" % r["mcu_errors"]
            elif r["mcu_triggered"] and not (-POS_TOL_STEPS * sd <= r["stop_minus_trigger_mm"] <= LIVE_STOP_PAST_MM):
                # a stop before the MCU trigger or well after it is not the
                # MCU's stop [EL-LC-002]
                fault = "the latch stopped %+.3f mm from the MCU trigger: position not trusted" % r["stop_minus_trigger_mm"]
        r["mcu_fault"] = fault
        return r

    def _say(self, gcmd, line):
        # the result of a latch move: one line, in the console only with
        # verbose (the macros say what the user needs: locked, frozen, seated)
        if self.verbose:
            gcmd.respond_info(line)
        else:
            logging.info(line)

    def _lc_mcu_report(self, gcmd, r, moved, live, line=None):
        # the move's result and the MCU stop's in one line
        head = (line + "; ") if line else "SG_HOME_E: "
        if not r.get("mcu_armed"):
            if r.get("mcu_not_armed"):
                self._say(gcmd, "%sMCU stop %s not armed: %s" % (head, r["lc_mcu"], r["mcu_not_armed"]))
            elif line:
                self._say(gcmd, line)
            return
        if r.get("mcu_trigger_mm") is not None:
            what = "MCU %s at %.3f mm (%+.0f g, %s side)" % (
                "stopped it" if live else "would stop", r["mcu_trigger_mm"],
                r.get("mcu_trigger_force_g") or 0.0, r.get("mcu_side"))
        else:
            what = "no MCU trigger (%s)" % r.get("mcu_reason_text")
        smp = ("samples trip at %.3f mm (%s)" % (r["sample_trigger_mm"], r["sample_trigger_side"])
               if r.get("sample_trigger_mm") is not None else "samples do not trip")
        self._say(gcmd, "%sMCU stop %s: %s, %s, stopped at %.3f mm; D %.0f g, G %d g, standing sd %.1f g, move noise %s g%s"
                  % (head, r["lc_mcu"], what, smp, moved, r["mcu_d_g"], r["mcu_g"], r["mcu_c0_sd_g"],
                     "%.1f" % r["move_noise_g"] if r.get("move_noise_g") is not None else "?",
                     ("; " + r["mcu_errors"]) if r.get("mcu_errors") else ""))
        if not live and r.get("pos_why"):
            gcmd.respond_info("SG_HOME_E: MCU stop shadow: %s (the live stop would refuse or fault here)" % r["pos_why"])
        if not live and r.get("mcu_side") == "far":
            gcmd.respond_info("SG_HOME_E: MCU stop shadow: FAR SIDE trigger (%+.0f g): the live stop would have stopped this move short" % r["mcu_trigger_force_g"])
        if r.get("mcu_fault"):
            raise gcmd.error("SG_HOME_E: %s; stopped at %.3f mm" % (r["mcu_fault"], moved))

    def _at_current(self, want, eventtime):
        # the driver already runs at this current (closer than one step)
        try:
            return abs(float(self.tmc.get_status(eventtime)["run_current"]) - want) < 0.05
        except Exception:
            return False

    def get_status(self, eventtime):
        st = dict(self.result)
        st.update(self.onset)
        if getattr(self, "e_limit", None) is not None:
            st["e_limit_mm_s"] = self.e_limit
        if self.lc_mcu is not None:
            st.update(self.lc_mcu.status())
        else:
            st.update({"lc_mcu_ready": 0, "lc_mcu_shadow_ok": 0, "lc_mcu_live_allowed": 0,
                       "lc_mcu_busy": 0, "lc_mcu_why": self._lc_mcu_init_error or "not available",
                       "lc_mcu_version": ""})
        # a template's copy reads the keys it reads (indx_vars.Status) [EL-PY-032]
        return _Status(st)

    def pop_move_records(self):
        """The sensed latch moves since the last call, oldest first (the
        support log's pickup record takes them)."""
        recs, self.move_records = self.move_records, []
        return recs

    def pop_lc_mcu_records(self):
        """The MCU latch stop records since the last call (the support log's
        pickup record takes them)."""
        recs, self.lc_mcu_records = self.lc_mcu_records, []
        return recs


def load_config(config):
    return TmcSgLog(config)
