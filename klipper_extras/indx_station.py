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
#   return: clearance              # hands the head back at the dock clearance line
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

    def _connect(self):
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

    def get_status(self, eventtime):
        ready, why = self.readiness()
        return {"name": self.name, "ready": ready, "why": why, "extension": self.extension, "when": self.when, "command": self.command,
                "purge": self.purge, "first_layer": self.first_layer, "unfreeze": self.unfreeze, "moves_z": self.moves_z,
                "enabled_by": self.enabled_by, "ready_when": self.ready_when, "orientation_by": self.orientation_by, "origin": list(self.origin),
                "zone": list(self.zone), "return": self.ret, "services": self.services(),
                "load_enter": self.load_enter, "load_leave": self.load_leave,
                "guard": self.guard, "print_start": self.print_start,
                "cool_enter": self.cool_enter, "cool_leave": self.cool_leave,
                "clean_param": self.clean_param}


def load_config_prefix(config):
    return IndxStation(config)
