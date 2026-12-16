# INDX extension registration: [indx_extension <name>] sections
#
# The first slice of the INDX extension API (internal/extension-api.md,
# principle 6 "Visible" and section 9). An extension registers by name and
# version; INDX_STATUS lists it, the support log records it on every Klipper
# start, and the setup guide takes its optional setup step from here.
#
#   [indx_extension prime_bucket]
#   version: 2.0.0
#   api: 1                      # the INDX extension API it was written for
#   url: (optional) where it comes from
#   description: (optional) one line
#   setup_key: bucket           # optional: a setup step (optional, not counted)
#   setup_label: ...            #   the step's title in the guide
#   setup_cmd: ...              #   the command that starts it
#   setup_needs: ...            #   what it needs (shown with the step)
#   setup_moves: ...            #   what moves
#   setup_time: ...             #   how long
#   setup_hand: ...             #   what the user does
#   setup_done: var=value       #   saved variable that marks it done (= value, or just var: defined)
#   setup_todo: ...             #   the status row while it is not done
#   saved: var1, var2           # optional: the saved variables it owns (INDX_STATUS, the support log)
#   on_<event>: MACRO           # called on the INDX event <event> (proposal section 3, indx_api.py)
#   role: extension             # the default, or tool_manager (a project that drives INDX from
#                               #   above, AFC for example; at most one per printer, a second one
#                               #   is refused at start). Only a tool manager may set:
#   owns_tool_commands: False   # True: INDX does not run T<n> or set their active flags, and
#                               #   INDX_PRINT_START needs DOCKS= (indx_api.py)
#   owns_temp_commands: False   # True: INDX does not define M104/M109; the manager defines them
#                               #   and calls INDX_SET_TEMP (indx_api.py registers them otherwise)
#   spoolman_link: on           # off: INDX never sets Spoolman's active spool, the manager does
#   settings_macro: _MY_MACRO   # optional: the gcode_macro whose variables the settings below change
#   settings_tab: My extension  #   its card title in the INDX Suite interface's Settings, Extensions (default: the name, prettified)
#   settings_note: ...          #   optional: one short line the tab shows under its title, for
#                               #   example where the extension comes from and its credits
#   setting_<var>: <label> | <type> | <min> | <max> | <help>
#                               #   one per setting: variable_<var> of settings_macro, changed with
#                               #   INDX_SETTING MACRO=<settings_macro> VAR=<var> and kept in
#                               #   indx_settings like INDX's own. type: number, int (min and max
#                               #   needed), bool, percent (the variable holds 0..1, min and max in %,
#                               #   default 0 and 100) or choice:a,b,c (min and max empty; a value
#                               #   written ~c is an old one, still taken but no longer offered)
#                               #   Fields after the fifth join the help. No # or ; in a label or
#                               #   help (Klipper reads them as a comment). The macro's configured
#                               #   value must fit the type and range; two extensions cannot declare
#                               #   the same setting, and none may declare one of INDX's own
#                               #   settings (both refused at start, indx_api.py)
#
# Events go out two ways from one place in INDX (klipper_extras/indx_api.py),
# in order and synchronously: Klipper printer events "indx:<event>" with a
# dict of the read-only parameters (Python modules subscribe with
# printer.register_event_handler), then the on_<event> gcode macros above, in
# the order the sections load. Registration stays this section, so a Python
# extension registers the same way as a macros-only one.
#
# Nothing here changes INDX state or moves anything. The macros read the
# options from printer.configfile.settings; this module only makes the
# section valid, checks the API version, records the registration and loads
# indx_api (printer.indx_api, the events).

import ast
import logging

API = 1
SETTING_TYPES = ("number", "int", "bool", "percent")


def _pretty(name):
    t = name.replace("_", " ").replace("-", " ").strip()
    return t[:1].upper() + t[1:]


def _literal(raw):
    try:
        return ast.literal_eval(str(raw).strip())
    except (ValueError, SyntaxError):
        return str(raw).strip()


def _choice_value(raw):
    v = _literal(raw)
    return v if isinstance(v, (int, float, str)) and not isinstance(v, bool) else str(raw).strip()


def settings_note(config):
    """The optional settings_note: one line the extension's Settings tab
    shows (credits, where it comes from). None when not set or empty."""
    note = config.get("settings_note", None)
    return note.strip() if note and note.strip() else None


def parse_settings(config, name):
    """The settings an extension declares (settings_macro, settings_tab,
    setting_<var>), checked against its macro's configured variables. Returns
    (macro, tab, [setting dicts]); macro None without settings."""
    opts = list(config.get_prefix_options("setting_"))   # in the order written (the interface keeps it)
    macro = config.get("settings_macro", None)
    tab = config.get("settings_tab", None)
    note = config.get("settings_note", None)
    where = "[indx_extension %s]" % name
    if not opts:
        if macro is not None or tab is not None or note is not None:
            raise config.error("%s: settings_macro, settings_tab and settings_note need at least one setting_<variable> option" % where)
        return None, None, []
    if not macro or not macro.strip():
        raise config.error("%s: setting_ options need settings_macro: the gcode_macro whose variables they change" % where)
    macro = macro.strip()
    sec = None
    for sname in ("gcode_macro " + macro, "gcode_macro " + macro.lower(), "gcode_macro " + macro.upper()):
        if config.has_section(sname):
            sec = config.getsection(sname)
            break
    if sec is None:
        raise config.error("%s: settings_macro %s: there is no [gcode_macro %s] section" % (where, macro, macro))
    out = []
    for opt in opts:
        var = opt[len("setting_"):].strip().lower()
        what = "%s %s" % (where, opt)
        if not var:
            raise config.error("%s: setting_ needs a variable name (setting_<variable>)" % where)
        raw = sec.get("variable_" + var, None)
        if raw is None:
            raise config.error("%s: [gcode_macro %s] has no variable_%s" % (what, macro, var))
        parts = [p.strip() for p in config.get(opt).split("|")]
        if len(parts) < 2 or not parts[0]:
            raise config.error("%s: write it as <label> | <type> | <min> | <max> | <help>" % what)
        label, typ = parts[0], parts[1].lower()
        lo = parts[2] if len(parts) > 2 else ""
        hi = parts[3] if len(parts) > 3 else ""
        help_ = " | ".join(parts[4:]).strip()
        choices = None
        legacy = []
        if typ.startswith("choice:"):
            # a value written ~value is an old one: still taken (a configured or
            # kept value, INDX_SETTING) but no longer offered [EL-BKT-032]
            vals = [c.strip() for c in typ[7:].split(",") if c.strip()]
            choices = [_choice_value(c) for c in vals if not c.startswith("~")]
            legacy = [_choice_value(c[1:]) for c in vals if c.startswith("~") and c[1:].strip()]
            if not choices:
                raise config.error("%s: choice: needs its values (choice:a,b,c)" % what)
            typ = "choice"
        elif typ not in SETTING_TYPES:
            raise config.error("%s: type %s: one of number, int, bool, percent, choice:a,b,c" % (what, parts[1]))
        mn = mx = None
        if typ in ("number", "int", "percent"):
            if typ == "percent":
                lo, hi = lo or "0", hi or "100"
            try:
                mn, mx = float(lo), float(hi)
            except ValueError:
                raise config.error("%s: %s needs a numeric min and max (got %r and %r)" % (what, typ, lo, hi))
            if mn > mx:
                raise config.error("%s: min %s is above max %s" % (what, lo, hi))
            if typ == "int":
                mn, mx = int(mn), int(mx)
        elif lo or hi:
            raise config.error("%s: a %s setting takes no min or max (leave them empty)" % (what, typ))
        default = _literal(raw)
        bad = None
        if typ == "bool":
            if not isinstance(default, bool) and default not in (0, 1):
                bad = "is not True or False"
        elif typ == "choice":
            if default not in choices and default not in legacy:
                bad = "is not one of %s" % ", ".join(str(c) for c in choices)
        else:
            if isinstance(default, bool) or not isinstance(default, (int, float)):
                bad = "is not a number"
            elif typ == "int" and not isinstance(default, int):
                bad = "is not a whole number"
            else:
                x = default * 100.0 if typ == "percent" else default
                if x < mn - 1e-9 or x > mx + 1e-9:
                    bad = "is outside %s .. %s" % (lo, hi)
        if bad:
            raise config.error("%s: the configured variable_%s (%s) %s" % (what, var, str(raw).strip(), bad))
        out.append({"macro": macro, "var": var, "label": label, "type": typ, "min": mn, "max": mx,
                    "choices": choices, "help": help_, "default": default})
        if legacy:
            out[-1]["legacy"] = legacy
    return macro, (tab.strip() if tab and tab.strip() else _pretty(name)), out


class IndxExtension:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.name = config.get_name().split(None, 1)[1].strip()
        self.version = config.get("version")
        self.api = config.getint("api", API, minval=1)
        if self.api > API:
            raise config.error("[indx_extension %s] was written for INDX extension API %d; this INDX has API %d. Update INDX." % (self.name, self.api, API))
        self.url = config.get("url", "")
        self.description = config.get("description", "")
        self.role = config.get("role", "extension").strip().lower()
        # Tool manager settings (API stage 3): only a tool manager takes jobs
        # over from INDX, a plain extension never does (principle 1)
        tm = self.role == "tool_manager"
        self.owns_tool_commands = config.getboolean("owns_tool_commands", False)
        self.owns_temp_commands = config.getboolean("owns_temp_commands", False)
        self.spoolman_link = config.getchoice("spoolman_link", {"on": "on", "off": "off"}, "on")
        if not tm and (self.owns_tool_commands or self.owns_temp_commands or self.spoolman_link != "on"):
            raise config.error("[indx_extension %s]: owns_tool_commands, owns_temp_commands and spoolman_link are for role: tool_manager only" % self.name)
        self.setup = {}
        for k in ("key", "label", "cmd", "needs", "moves", "time", "hand", "done", "todo"):
            v = config.get("setup_" + k, None)
            if v is not None:
                self.setup[k] = v
        if self.setup and not all(k in self.setup for k in ("key", "label", "cmd")):
            raise config.error("[indx_extension %s]: a setup step needs setup_key, setup_label and setup_cmd" % self.name)
        self.saved = [s.strip() for s in config.get("saved", "").split(",") if s.strip()]
        # its [indx_station] sections, filled by indx_station.py at klippy:connect
        self.stations = []
        # on_<event>: the event hooks (proposal section 3), called by indx_api
        self.hooks = {}
        for opt in config.get_prefix_options("on_"):
            self.hooks[opt[3:]] = config.get(opt)
        # settings_macro, settings_tab, setting_<var>: a card on the INDX
        # page's Settings, changed through INDX_SETTING (indx_api.py)
        self.settings_macro, self.settings_tab, self.settings = parse_settings(config, self.name)
        self.settings_note = settings_note(config)
        self.old_api = self.api < API
        # The events and printer.indx_api (indx_api.py, linked with the other
        # INDX modules). Missing (an update not yet repaired): the extension
        # still loads, its hooks do not run, said at start.
        self.api_obj = None
        try:
            self.api_obj = self.printer.load_object(config, "indx_api")
        except Exception:
            logging.exception("INDX extension %s: indx_api not loaded", self.name)
        self.printer.register_event_handler("klippy:ready", self._ready)

    def _ready(self):
        text = "%s %s (API %d%s)" % (self.name, self.version, self.api, ", older than INDX's %d" % API if self.old_api else "")
        if self.stations:
            text += ", station%s %s" % ("s" if len(self.stations) > 1 else "", ", ".join(self.stations))
        logging.info("INDX extension: %s", text)
        clog = self.printer.lookup_object("indx_clog", None)
        if clog is not None and hasattr(clog, "log_event"):
            try:
                clog.log_event("extension", text, force=True, ext=self.name, ext_version=self.version, ext_api=self.api,
                               ext_stations=list(self.stations))
            except Exception:
                logging.exception("INDX extension: support log entry")
        if self.role not in ("extension", "tool_manager"):
            self.printer.lookup_object("gcode").respond_info(
                "INDX extension %s asks for the role %s: this INDX has no such role yet, it runs as a plain extension" % (self.name, self.role))
        if self.hooks and self.api_obj is None:
            self.printer.lookup_object("gcode").respond_info(
                "INDX extension %s registers event hooks (%s), but INDX's indx_api module is not loaded, so they do not run: repair the INDX install (INDX Suite interface, Updates)" % (self.name, ", ".join(sorted(self.hooks))))
        if self.old_api:
            self.printer.lookup_object("gcode").respond_info(
                "INDX extension %s was written for API %d, INDX has API %d: check it is still current" % (self.name, self.api, API))

    def get_status(self, eventtime):
        return {"name": self.name, "version": self.version, "api": self.api, "url": self.url, "role": self.role,
                "description": self.description, "setup": dict(self.setup), "saved": list(self.saved),
                "hooks": dict(self.hooks), "owns_tool_commands": self.owns_tool_commands,
                "owns_temp_commands": self.owns_temp_commands, "spoolman_link": self.spoolman_link,
                "settings_tab": self.settings_tab, "settings_note": self.settings_note,
                "settings": [dict(x) for x in self.settings], "stations": list(self.stations)}


def load_config_prefix(config):
    return IndxExtension(config)
