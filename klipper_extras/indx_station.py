# INDX stations: [indx_station <name>] sections
#
# The station slice of the INDX extension API (internal/extension-api.md,
# section 4, Stations): a service the core calls at a defined point of a tool change.
# Only what the prime bucket needs is built: when: after_pickup with the
# purge contract (the station takes the tool change purge above the first
# layer and may take the G28 unfreeze of a frozen reference tool).
#
#   [indx_station prime_bucket]
#   extension: prime_bucket        # the [indx_extension] it belongs to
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
#   printing_only: True
#   every: 1                       # only 1 is built (every change)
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
# The core (macros) finds the stations in printer.configfile.settings, checks
# the zone against the docks and the axis limits before every call
# (_INDX_STATION_CHECK) and the return after it (_INDX_STATION_RETURN). This
# module only validates the section.

WHEN = ("after_pickup",)
RETURN = ("clearance",)


class IndxStation:
    def __init__(self, config):
        self.name = config.get_name().split(None, 1)[1].strip()
        self.extension = config.get("extension", "")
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
        self.z_min = config.getfloat("z_min", 0.0)
        self.ret = config.getchoice("return", {r: r for r in RETURN}, "clearance")
        self.printing_only = config.getboolean("printing_only", True)
        self.every = config.getint("every", 1, minval=1, maxval=1)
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

    def get_status(self, eventtime):
        return {"name": self.name, "extension": self.extension, "when": self.when, "command": self.command,
                "purge": self.purge, "first_layer": self.first_layer, "unfreeze": self.unfreeze, "moves_z": self.moves_z,
                "enabled_by": self.enabled_by, "ready_when": self.ready_when, "orientation_by": self.orientation_by, "origin": list(self.origin),
                "zone": list(self.zone), "z_min": self.z_min, "return": self.ret,
                "printing_only": self.printing_only, "every": self.every,
                "load_enter": self.load_enter, "load_leave": self.load_leave,
                "guard": self.guard, "print_start": self.print_start,
                "cool_enter": self.cool_enter, "cool_leave": self.cool_leave,
                "clean_param": self.clean_param}


def load_config_prefix(config):
    return IndxStation(config)
