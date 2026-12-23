# INDX stations: [indx_station <name>] sections
#
# The station slice of the INDX extension API (internal/extension-api.md,
# section 4, Stations): a service the core calls at a defined point of a tool change.
# Only what the prime bucket needs is built: when: after_pickup with the
# purge contract (the station takes the tool change purge above the first
# layer and may take the G28 unfreeze of a frozen reference tool).
#
#   [indx_station prime_bucket]
#   extension: prime_bucket        # the [indx_extension] it belongs to (INDX_STATUS and the
#                                  #   support log list the station under it); missing or unknown:
#                                  #   the station still runs, listed without one, with a line at start
#   when: after_pickup             # the only point built so far
#   command: PRIME_BUCKET          # called with TEMP= RETRACT= PURGE= MAXVOL= FLEX= (REFILL=0 for the unfreeze)
#   purge: True                    # takes the tool change purge above the first layer
#   first_layer: False             # True: also on the first layer (instead of INDX's first-layer re-prime)
#   unfreeze: True                 # may push a frozen reference tool past the release during G28 (needs no Z)
#   clean_param: CLEAN             # optional: the command's parameter that asks for a scrub after the purge
#                                  #   (=1); the G28 unfreeze passes it, so the tool leaves without a blob
#   moves_z: False                 # it never moves Z (the nozzle height is set in hardware)
#   enabled_by: _BUCKET.enabled    # gcode_macro variable that switches it on
#   ready_when: bucket_layout=v2   # saved variable (= value) that marks it calibrated
#   origin: bucket_x, bucket_y     # saved variables the zone is relative to (empty: absolute)
#   zone: 26, -1.6, 68.5, 12       # x_min, y_min, x_max, y_max the nozzle moves in
#   orientation_by: _BUCKET.orientation  # optional: gcode_macro variable with the body, normal
#                                  #   or mirrored (X negated); with the docks at +Y (dock_dir 1)
#                                  #   the zone is also turned 180 degrees about the origin (X and
#                                  #   Y negated); an old value turned is normal; the zone above is
#                                  #   the normal one [EL-BKT-031] [EL-BKT-032]
#   rotation_by: _BUCKET.rotation  # optional, with orientation_by: gcode_macro variable with a turn
#                                  #   of 0, 90 or 270 degrees clockwise seen from above (missing or
#                                  #   0: as before, the dock side's 0 or 180). 90 and 270 are absolute,
#                                  #   not added to the dock side: 90 stands the station at the X min
#                                  #   end of the machine, its entry facing +X, 270 at the X max end,
#                                  #   its entry facing -X, anywhere along Y. Its Y calibration V end
#                                  #   must face the direction Y homes in ([stepper_y]
#                                  #   homing_positive_dir, else position_endstop), so the V's back-out
#                                  #   and the homing after it never run back through the station: the
#                                  #   other body is refused, naming the right one. 180 is refused (the
#                                  #   entry would face the docks). Not set: the variable rotation of
#                                  #   orientation_by's macro, 0 where it has none. The prime bucket
#                                  #   leaves it unset, so its cfg still loads with an indx_station.py
#                                  #   from before it (a plain RESTART keeps the module loaded) [EL-BKT-033]
#   (outline)                      # no option: a variable outline (u_min, v_min, u_max, v_max from
#                                  #   the origin, as the zone) in orientation_by's macro is the
#                                  #   station's whole outline, turned as the zone (outline_xy), for the
#                                  #   station's own checks of a station turned 90 or 270 (the docks, the
#                                  #   print) [EL-BKT-033]. A variable entry_xy there ([x, y, the origin
#                                  #   along the line, the origin across it, frame name, face_clear], set
#                                  #   by the station once its checks passed) is where park cooling cools
#                                  #   at a station turned 90 or 270; none, or one for another origin,
#                                  #   frame or face_clear: park cooling cools in the dock
#   (band_x)                       # status: the X band a station turned 90 or 270 claims at its X end
#                                  #   over the whole Y travel ([x_lo, x_hi], the far side 1e6 out), from
#                                  #   its checked entry start (entry_xy) or else its zone's entry-side
#                                  #   edge; calibrated, on or off. G28's premove and the purge lane keep
#                                  #   out of it [EL-BKT-033]
#   return: clearance              # hands the head back on the print side of the dock clearance line:
#                                  #   on it, or (turned 90 or 270) at the station's entry start
#   load_enter: _BUCKET_LOAD_ENTER # optional: INDX_LOAD primes here (to the purge point, never elsewhere)
#   load_leave: _BUCKET_LOAD_LEAVE #   and leaves through this after the load
#   guard: _BUCKET_LANE_GUARD      # optional: _INDX_TO_LANE calls it before every straight Y move out
#                                  #   toward the clearance line; it raises when the head is inside the
#                                  #   station where that move would hit its frame
#   print_start: _BUCKET_PRINT_START  # optional: PRINT_START calls it (with CHANGES=<the print's tool
#                                  #   changes or -1> and WIPE_TOWER=<1, 0 or -1 not passed>) before
#                                  #   anything heats; it may stop the print
#   cool_enter: _MY_COOL_ENTER     # optional: park cooling at this station (_INDX_PARK_COOL where:
#   cool_leave: _MY_COOL_LEAVE     #   station): cool_enter takes the head from the clearance line
#                                  #   (anywhere along it; the tool locked on the head, heater off)
#                                  #   along the station's own safe path to its cooling point,
#                                  #   cool_leave takes it back to the clearance line. Both never
#                                  #   extrude. Without them INDX cools at the clearance line in front
#                                  #   of the station (the middle of its zone in X)
#
# One station per service (the purge, the unfreeze, the load spot): a second
# one is refused at start, naming both. Guards, print starts and cooling
# stations may be several.
#
# printing_only, every and z_min do nothing: nothing ever acted on them (the
# purge is only called by a print's tool change, every change; Z is not
# checked). They are still read as before (every: only 1, as always), so a
# section that started before still starts, and each one set gets a line at
# start saying it can be removed.
#
# ready and why in the status: the one readiness rule every station call goes
# by (readiness() below), read when a macro reads the status: two lookups
# and a few dictionary reads, no copy of the saved variables.
#
# The core (macros) finds the stations in printer.configfile.settings, checks
# the zone against the docks and the axis limits before every call
# (_INDX_STATION_CHECK) and the return after it (_INDX_STATION_RETURN). This
# module only validates the section.

import logging

WHEN = ("after_pickup",)
RETURN = ("clearance",)
# options that were read and never acted on: read as before and ignored,
# with a line at start saying why
GONE = {"printing_only": "the purge is only called by a print's tool change; unfreeze and load_enter say whether G28 and INDX_LOAD use the station",
        "every": "the purge station takes every tool change it is ready for",
        "z_min": "INDX does not check Z around a station; moves_z says whether it moves Z"}


# The station's frame [EL-BKT-033]: the one place that says how the
# station's own offsets (u along its long axis, the prime bucket's groove;
# v across it, toward its entry side) map to the printer's X and Y. The body
# mirrored (u negated), then turned clockwise seen from above (X to the
# right, Y away from the viewer): by the dock side (180 with the docks at +Y)
# at rotation 0, by the rotation itself (90 or 270, absolute) when turned. Every turn by a multiple of 90 degrees
# keeps one axis per offset: u runs along the printer axis l with sign su,
# v along p with sign sv, so a position is
#   printer[l] = origin[l] + su * u,  printer[p] = origin[p] + sv * v
# m is the same as a 2x2 matrix: X = m[0][0] u + m[0][1] v, Y = m[1][0] u + m[1][1] v.
# name is what a calibration saves (bucket_orient): the four of before keep
# their names (normal, mirrored, turned, mirrored_turned).
ANGLE_NAMES = {0: "normal", 90: "rot90", 180: "turned", 270: "rot270"}


def make_frame(mirrored, angle):
    k = -1 if mirrored else 1
    if angle == 0:
        l, su, p, sv = "x", k, "y", 1
    elif angle == 90:
        l, su, p, sv = "y", -k, "x", 1
    elif angle == 180:
        l, su, p, sv = "x", -k, "y", -1
    elif angle == 270:
        l, su, p, sv = "y", k, "x", -1
    else:
        raise ValueError("angle %r" % (angle,))
    name = ANGLE_NAMES[angle]
    if mirrored:
        name = "mirrored" if angle == 0 else "mirrored_" + name
    m = [[su, 0], [0, sv]] if l == "x" else [[0, sv], [su, 0]]
    return {"name": name, "angle": angle, "mirrored": bool(mirrored), "l": l, "p": p,
            "LU": l.upper(), "PU": p.upper(), "su": su, "sv": sv, "m": m}


FRAMES = dict((f["name"], f) for f in [make_frame(mi, a) for mi in (False, True) for a in (0, 90, 180, 270)])


def zone_xy(zone, f):
    """The zone (u_min, v_min, u_max, v_max) in printer offsets from the
    origin: x_min, y_min, x_max, y_max"""
    m = f["m"]
    xs = [m[0][0] * u + m[0][1] * v for u in (zone[0], zone[2]) for v in (zone[1], zone[3])]
    ys = [m[1][0] * u + m[1][1] * v for u in (zone[0], zone[2]) for v in (zone[1], zone[3])]
    return [min(xs), min(ys), max(xs), max(ys)]


BAND_FAR = 1.0e6


def entry_ok(ent, frame, origin, sv, face_clear=None):
    """True when ent (the orientation macro's entry_xy: [x, y, the origin along the line, the origin across it,
    the frame name, the face_clear it was set for]) was set for this frame, the saved origin and face_clear
    [EL-BKT-033]"""
    try:
        if not frame or len(ent) < 6 or not origin or len(origin) != 2:
            return False
        kl = origin[1 if frame["l"] == "y" else 0]
        kp = origin[0 if frame["p"] == "x" else 1]
        if abs(float(ent[2]) - float(sv[kl])) > 0.0005 or abs(float(ent[3]) - float(sv[kp])) > 0.0005 or str(ent[4]) != frame["name"]:
            return False
        if face_clear is not None and abs(float(ent[5]) - float(face_clear)) > 0.0005:
            return False
        float(ent[0])
        return True
    except (TypeError, ValueError, KeyError, IndexError):
        return False


def band_x(frame, zone, origin, sv, ent=None, face_clear=None):
    """The X band a station turned 90 or 270 claims at its X end, over the whole Y travel: [x_lo, x_hi] in the
    saved origin's coordinates, the far side BAND_FAR out [EL-BKT-033]. Its edge on the print side: the entry
    start the station checked (entry_xy, entry_ok), else the zone's edge on the entry side. None at 0 or 180,
    or with the origin not saved"""
    if not frame or frame.get("p") != "x" or not origin or len(origin) != 2:
        return None
    try:
        ox = float(sv[origin[0]])
    except (TypeError, ValueError, KeyError):
        return None
    if ent is not None and entry_ok(ent, frame, origin, sv, face_clear):
        edge = float(ent[0])
    else:
        z = zone_xy(zone, frame)
        edge = ox + (z[2] if frame["sv"] > 0 else z[0])
    return [-BAND_FAR, round(edge, 4)] if frame["sv"] > 0 else [round(edge, 4), BAND_FAR]


def home_dir(section):
    """+1 or -1: the direction a [stepper_<axis>] homes in, as Klipper works it
    out (homing_positive_dir, else position_endstop in the top or bottom
    quarter of the axis); 0 when it is not known. section: a dict of the
    section's options (configfile settings) or None"""
    if not section:
        return 0
    try:
        hp = section.get("homing_positive_dir")
        if hp is not None and str(hp).strip() != "":
            return 1 if str(hp).strip().lower() in ("1", "true", "yes", "on") else -1
        ep = float(section.get("position_endstop"))
        lo = float(section.get("position_min", 0.0))
        hi = float(section.get("position_max"))
    except (TypeError, ValueError, AttributeError):
        return 0
    if hi <= lo:
        return 0
    if ep <= lo + (hi - lo) / 4.0:
        return -1
    if ep >= hi - (hi - lo) / 4.0:
        return 1
    return 0


def resolve_frame(body, rotation, dock_dir, oriented=True, y_home=0):
    """(frame, error): the frame for the body setting (normal, mirrored; an
    old turned is normal), the rotation setting (0, 90, 270; None: 0) and the
    dock side. Rotation 0 turns by the dock side (180 with the docks at +Y);
    90 and 270 are absolute (90: the station at the X min end, its entry
    facing +X; 270: at the X max end, facing -X) [EL-BKT-033]. y_home: +1 or
    -1, the direction Y homes in (home_dir of [stepper_y]), 0 not known. Not
    oriented (no orientation_by): the zone as written, no turn. error is None,
    or one short reason the station must not run; the frame is then the one
    it would have without the wrong setting."""
    if not oriented:
        return FRAMES["normal"], None
    err = None
    b = str(body if body is not None else "normal").strip().strip("'\"").lower()
    if b not in ("normal", "mirrored", "turned"):
        err = "its orientation %s is not normal or mirrored" % b
        b = "normal"
    try:
        dd = float(dock_dir)
    except (TypeError, ValueError):
        dd = 0.0
    try:
        rot = int(round(float(str(rotation).strip().strip("'\"")))) if rotation not in (None, "") else 0
    except (TypeError, ValueError):
        rot = None
    if rot not in (0, 90, 270):
        if err is None:
            err = ("its rotation 180 would turn its entry toward the docks: 0, 90 or 270" if rot == 180
                   else "its rotation %s is not 0, 90 or 270" % (rotation,))
        rot = 0
    if rot == 0:
        f = FRAMES[make_frame(b == "mirrored", 180 if dd > 0 else 0)["name"]]
        return f, err
    f = FRAMES[make_frame(b == "mirrored", rot)["name"]]
    if err is None:
        try:
            yh = int(y_home)
        except (TypeError, ValueError):
            yh = 0
        end = "X min" if rot == 90 else "X max"
        if yh not in (1, -1):
            err = ("its rotation %d needs the direction Y homes in, and [stepper_y] does not say it (homing_positive_dir, or a position_endstop at one end of the axis)"
                   % rot)
        elif f["su"] != yh:
            # the Y calibration V end (+u) faces away from where Y homes: the V's back-out and the
            # Y homing after it would run back through the station
            err = ("its rotation %d (at the %s end) with the %s body turns its Y calibration V end away from where Y homes (%sY): the V's back-out and the homing after it would run back through the station. Use the %s body"
                   % (rot, end, "mirrored" if f["mirrored"] else "normal", "+" if yh > 0 else "-", "normal" if f["mirrored"] else "mirrored"))
    return f, err


class IndxStation:
    def __init__(self, config):
        self.name = config.get_name().split(None, 1)[1].strip()
        # said once at klippy:ready, never a stop: a section that started
        # before an update starts after it
        self.notes = []
        # read with the checks they always had, so what was refused before
        # still is, and what started still starts
        config.getboolean("printing_only", True)
        config.getint("every", 1, minval=1, maxval=1)
        config.getfloat("z_min", 0.0)
        for opt, why in sorted(GONE.items()):
            if config.get(opt, None) is not None:
                self.notes.append("[indx_station %s]: %s does nothing (%s): the line can be removed" % (self.name, opt, why))
        self.extension = config.get("extension", "").strip()
        if not self.extension:
            self.notes.append("[indx_station %s] names no extension: it runs, listed without one. Add extension: <name> of the [indx_extension] it belongs to, so INDX_STATUS and the support log list it there" % self.name)
        elif not config.has_section("indx_extension " + self.extension):
            self.notes.append("[indx_station %s]: extension: %s, but there is no [indx_extension %s]: it runs, listed without one. Correct the name, or add that [indx_extension] section" % (self.name, self.extension, self.extension))
            self.extension = ""
        self.when = config.getchoice("when", {w: w for w in WHEN})
        self.command = config.get("command")
        self.purge = config.getboolean("purge", False)
        self.first_layer = config.getboolean("first_layer", False)
        self.unfreeze = config.getboolean("unfreeze", False)
        self.moves_z = config.getboolean("moves_z", True)
        if self.unfreeze and self.moves_z:
            raise config.error("[indx_station %s]: unfreeze needs moves_z: False (Z is not known when G28 unfreezes a tool)" % self.name)
        self.enabled_by = config.get("enabled_by", "")
        if self.enabled_by and "." not in self.enabled_by:
            raise config.error("[indx_station %s]: enabled_by is <gcode_macro name>.<variable>" % self.name)
        self.ready_when = config.get("ready_when", "")
        self.orientation_by = config.get("orientation_by", "")
        if self.orientation_by and "." not in self.orientation_by:
            raise config.error("[indx_station %s]: orientation_by is <gcode_macro name>.<variable>" % self.name)
        self.rotation_by = config.get("rotation_by", "")
        if self.rotation_by and ("." not in self.rotation_by or not self.orientation_by):
            raise config.error("[indx_station %s]: rotation_by is <gcode_macro name>.<variable>, with orientation_by" % self.name)
        if not self.rotation_by and self.orientation_by:
            # the rotation next to the body, in the same macro (0 where it has none)
            self.rotation_by = self.orientation_by.split(".", 1)[0] + ".rotation"
        self.origin = [s.strip() for s in config.get("origin", "").split(",") if s.strip()]
        if self.origin and len(self.origin) != 2:
            raise config.error("[indx_station %s]: origin is two saved variables (x, y)" % self.name)
        self.zone = config.getfloatlist("zone", count=4)
        if self.zone[0] >= self.zone[2] or self.zone[1] >= self.zone[3]:
            raise config.error("[indx_station %s]: zone is x_min, y_min, x_max, y_max" % self.name)
        self.ret = config.getchoice("return", {r: r for r in RETURN}, "clearance")
        self.load_enter = config.get("load_enter", "")
        self.load_leave = config.get("load_leave", "")
        self.guard = config.get("guard", "")
        self.print_start = config.get("print_start", "")
        if bool(self.load_enter) != bool(self.load_leave):
            raise config.error("[indx_station %s]: load_enter and load_leave go together" % self.name)
        self.cool_enter = config.get("cool_enter", "")
        self.cool_leave = config.get("cool_leave", "")
        if bool(self.cool_enter) != bool(self.cool_leave):
            raise config.error("[indx_station %s]: cool_enter and cool_leave go together" % self.name)
        self.clean_param = config.get("clean_param", "").strip().upper()
        if self.clean_param and not self.clean_param.replace("_", "").isalnum():
            raise config.error("[indx_station %s]: clean_param is one parameter name, for example CLEAN" % self.name)
        self.printer = config.get_printer()
        # the directions X and Y home in, from [stepper_x] / [stepper_y] as loaded (read at klippy:connect;
        # 0 until then, or not known): a station turned 90 or 270 needs Y's [EL-BKT-033]
        self.home = {"x": 0, "y": 0}
        self.printer.register_event_handler("klippy:connect", self._connect)
        if self.notes:
            self.printer.register_event_handler("klippy:ready", self._ready)

    def _ready(self):
        gcode = self.printer.lookup_object("gcode", None)
        for n in self.notes:
            logging.info("INDX station: %s", n)
            if gcode is not None:
                gcode.respond_info("INDX ! " + n)

    def services(self):
        """What INDX calls this station for, in INDX_STATUS's words"""
        out = []
        if self.when == "after_pickup" and self.purge:
            out.append("purge" + (" (first layer too)" if self.first_layer else ""))
        if self.unfreeze and not self.moves_z:
            out.append("unfreeze")
        if self.load_enter:
            out.append("load")
        if self.cool_enter:
            out.append("cooling")
        if self.guard:
            out.append("guard")
        if self.print_start:
            out.append("print start")
        return out

    def single(self):
        """The services only one station may offer: INDX calls the first one
        only, so a second would be skipped without a word"""
        out = []
        if self.when == "after_pickup" and self.purge:
            out.append("the tool change purge (purge: True)")
        if self.unfreeze and not self.moves_z:
            out.append("the G28 unfreeze (unfreeze: True)")
        if self.load_enter:
            out.append("the load spot (load_enter)")
        return out

    def _read_home(self):
        try:
            cf = self.printer.lookup_object("configfile", None)
            st = cf.get_status(None).get("settings", {}) if cf is not None else {}
        except Exception:
            st = {}
        self.home = {"x": home_dir(st.get("stepper_x")), "y": home_dir(st.get("stepper_y"))}

    def _connect(self):
        self._read_home()
        # one station per service: a second one is refused, naming both
        for name, other in self.printer.lookup_objects("indx_station"):
            if other is self or not hasattr(other, "single"):
                continue
            both = [s for s in self.single() if s in other.single()]
            if both:
                a, b = sorted([self.name, other.name])
                raise self.printer.config_error(
                    "[indx_station %s] and [indx_station %s] both offer %s. INDX uses one station for it: remove the option from one of them, or remove one station."
                    % (a, b, " and ".join(both)))
        # listed under its extension (INDX_STATUS, the support log)
        ext = self.printer.lookup_object("indx_extension " + self.extension, None) if self.extension else None
        if ext is not None and hasattr(ext, "stations") and self.name not in ext.stations:
            ext.stations.append(self.name)

    def readiness(self):
        """(ready, why): the one rule every station call goes by. Ready when
        enabled_by is on (its macro defined, the variable true), ready_when
        holds (the saved variable defined, = value when one is given) and the
        origin is saved. why is None when ready, else one short reason."""
        if self.enabled_by:
            m, var = self.enabled_by.split(".", 1)
            mac = self.printer.lookup_object("gcode_macro " + m, None)
            if mac is None:
                return False, "%s is not defined (enabled_by)" % m
            if not getattr(mac, "variables", {}).get(var, False):
                return False, "switched off (%s)" % self.enabled_by
        sv = getattr(self.printer.lookup_object("save_variables", None), "allVariables", None) or {}
        if self.ready_when:
            rw = self.ready_when.split("=", 1)
            if rw[0] not in sv or (len(rw) == 2 and str(sv[rw[0]]) != rw[1]):
                return False, "not calibrated (%s not saved)" % self.ready_when
        if self.origin and not all(o in sv for o in self.origin):
            return False, "its origin (%s) is not saved" % ", ".join(self.origin)
        return True, None

    def _macro_var(self, ref, default=None):
        if not ref:
            return default
        m, var = ref.split(".", 1)
        mac = self.printer.lookup_object("gcode_macro " + m, None)
        return getattr(mac, "variables", {}).get(var, default) if mac is not None else default

    def frame(self):
        """(frame, error) from the settings as they are now: the body
        (orientation_by), the rotation (rotation_by) and the dock side
        (TOOL_POSITIONS dock_dir), and for a turn of 90 or 270 the direction Y
        homes in [EL-BKT-033]"""
        return resolve_frame(self._macro_var(self.orientation_by, "normal"), self._macro_var(self.rotation_by, 0),
                             self._macro_var("TOOL_POSITIONS.dock_dir", 0), bool(self.orientation_by), self.home["y"])

    def outline(self):
        """The station's whole outline in zone terms (u_min, v_min, u_max,
        v_max from the origin), where the orientation's macro has a variable
        outline (four numbers): the core's check that a station turned 90 or
        270 degrees against the docks and the print. None without one
        [EL-BKT-033]"""
        if not self.orientation_by:
            return None
        ol = self._macro_var(self.orientation_by.split(".", 1)[0] + ".outline", None)
        try:
            ol = [float(x) for x in ol]
        except (TypeError, ValueError):
            return None
        return ol if len(ol) == 4 else None

    def band(self, f):
        """band_x for this station: calibrated (ready_when holds, the origin saved), switched on or not: the
        station stands there either way [EL-BKT-033]"""
        if not f or f.get("p") != "x":
            return None
        sv = getattr(self.printer.lookup_object("save_variables", None), "allVariables", None) or {}
        if self.ready_when:
            rw = self.ready_when.split("=", 1)
            if rw[0] not in sv or (len(rw) == 2 and str(sv[rw[0]]) != rw[1]):
                return None
        m = self.orientation_by.split(".", 1)[0] if self.orientation_by else ""
        return band_x(f, self.zone, self.origin, sv, self._macro_var(m + ".entry_xy", None) if m else None,
                      self._macro_var(m + ".face_clear", None) if m else None)

    def band_margin(self):
        """mm the print and the purge lane keep from band_x: the orientation macro's claim_margin, 0 without one"""
        m = self.orientation_by.split(".", 1)[0] if self.orientation_by else ""
        try:
            return float(self._macro_var(m + ".claim_margin", 0.0)) if m else 0.0
        except (TypeError, ValueError):
            return 0.0

    def get_status(self, eventtime):
        ready, why = self.readiness()
        f, ferr = self.frame()
        ol = self.outline()
        return {"name": self.name, "ready": ready, "why": why, "extension": self.extension, "when": self.when, "command": self.command,
                "purge": self.purge, "first_layer": self.first_layer, "unfreeze": self.unfreeze, "moves_z": self.moves_z,
                "enabled_by": self.enabled_by, "ready_when": self.ready_when, "orientation_by": self.orientation_by, "origin": list(self.origin),
                "rotation_by": self.rotation_by, "frame": f, "frame_error": ferr, "frames": FRAMES, "home": dict(self.home),
                "zone": list(self.zone), "zone_xy": zone_xy(self.zone, f),
                "outline_xy": zone_xy(ol, f) if ol else None, "band_x": self.band(f) if not ferr else None, "band_margin": self.band_margin(), "return": self.ret, "services": self.services(),
                "load_enter": self.load_enter, "load_leave": self.load_leave,
                "guard": self.guard, "print_start": self.print_start,
                "cool_enter": self.cool_enter, "cool_leave": self.cool_leave,
                "clean_param": self.clean_param}


def load_config_prefix(config):
    return IndxStation(config)
