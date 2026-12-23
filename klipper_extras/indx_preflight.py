# INDX preflight and notifications.
#
# PREFLIGHT: before a print heats anything, compare what the file asks for
# (Moonraker's file metadata: filament type, color, temperature and grams
# per tool; the nozzle size per tool from the file's own nozzle_diameter
# line, since Moonraker keeps its first value only) with what is in the tools (tN_material, tN_nozzle,
# tN_color, tN_temp, tN_abrasive) and, with spool ids, what is left on the
# spools (Spoolman through Moonraker). Put INDX_PREFLIGHT first in
# PRINT_START: in mode stop a hard problem stops the print right there,
# before heating, homing or priming, with what to fix. INDX_PREFLIGHT_SKIP
# lets the next print through once. Without INDX_PREFLIGHT in PRINT_START the
# module runs the check itself a few seconds after a print starts, and only
# warns then (PRINT_START is already running).
#   hard (stops in mode stop): a used tool that is empty, a tool without
#     heating asked to extrude, the material or nozzle size differs, a tool
#     number with no dock, not enough filament on the spool
#   warn: abrasive filament in a tool not marked abrasive, a nozzle that will
#     pass its abrasive inspection limit in this print, material not
#     recorded
#   info: color or temperature far off
#
# NOTIFICATIONS: INDX_NOTIFY TITLE= MSG= [LEVEL=info|warn|stop] keeps the
# last 20 for the INDX Suite interface (its bell), sends them to Mobileraker (MR_NOTIFY)
# when it is installed and to Moonraker's notifier (remote method notify:
# Telegram, Discord, ntfy and the rest of Apprise) when that is configured.
# Each one is also an event in the INDX log ([indx_clog]).
#
#   [indx_preflight]
#   #mode: stop                  stop, warn or off (INDX_PREFLIGHT_MODE MODE=
#                                SAVE=1 keeps a choice made in the interface)
#   #moonraker: http://127.0.0.1:7125
#   #filament_margin: 1.10       spool must hold this much more than the file needs
#
#   INDX_PREFLIGHT [FILE=] [TOOL=] [MODE=]
#   INDX_PREFLIGHT_SKIP
#   INDX_PREFLIGHT_MODE MODE=stop|warn|off [SAVE=1]
#   INDX_NOTIFY TITLE= MSG= [LEVEL=] [PAGE=0: phone and log only, not the page's bell]
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
import json
import logging
import os
import re
import threading
import time
import urllib.parse
import urllib.request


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


MODES = ("stop", "warn", "off")
# slicer filament types to INDX presets
ALIASES = {"PET": "PETG", "PETG": "PETG", "PLA": "PLA", "PLA+": "PLA", "ABS": "ABS", "ASA": "ASA",
           "PA": "PA", "PA6": "PA", "PA12": "PA", "PAHT": "PA", "NYLON": "PA", "PC": "PC",
           "TPU": "TPU", "FLEX": "TPU", "TPE": "TPU"}
ABRASIVE = ("CF", "GF", "GLOW", "METAL", "WOOD")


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


def norm_material(t):
    t = (t or "").upper().strip()
    abrasive = any(k in t for k in ABRASIVE)
    base = re.split(r"[-+ /_]", t)[0] if t else ""
    return ALIASES.get(base, base), abrasive


def hex_rgb(c):
    c = (c or "").strip().lstrip("#")
    if len(c) != 6:
        return None
    try:
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


# The file's own list of nozzle sizes, one per slicer tool (PrusaSlicer,
# OrcaSlicer and their forks: "; nozzle_diameter = 0.25,0.4,0.4"). Moonraker's
# metadata keeps the first value only, which made a file sliced for tools
# with different nozzles look sliced for one size [EL-PRI-067]
NOZZLE_LINE = re.compile(r"^; ?nozzle_diameter\s*=\s*(.+?)\s*$", re.M)
NOZZLE_READ = 512 * 1024   # the slicer's settings are at the file's end, or at its start


def parse_nozzles(text):
    """The nozzle sizes of the last nozzle_diameter line in TEXT, or [] when
    there is none or one of its values is not a size"""
    m = None
    for m in NOZZLE_LINE.finditer(text or ""):
        pass
    if m is None:
        return []
    out = []
    for x in re.split(r"[,;]", m.group(1)):
        try:
            v = float(x.strip().strip('"'))
        except ValueError:
            return []
        if not 0.0 < v < 10.0:
            return []
        out.append(v)
    return out


def file_nozzles(path):
    """The nozzle sizes PATH is sliced for, one per slicer tool, read from its
    end and, when that has none, from its start. [] when the file does not
    say or cannot be read."""
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            f.seek(max(0, size - NOZZLE_READ))
            out = parse_nozzles(f.read(NOZZLE_READ).decode("utf-8", "replace"))
            if not out and size > NOZZLE_READ:
                f.seek(0)
                out = parse_nozzles(f.read(NOZZLE_READ).decode("utf-8", "replace"))
        return out
    except (OSError, ValueError):
        return []


def nozzle_of(meta, i):
    """The nozzle size the file is sliced for at the slicer's tool I, or None
    when the file does not say. One size in the file's own list holds for
    every tool (one nozzle, several filaments). Without that list there is
    only Moonraker's value, which is the slicer's first tool's and says
    nothing of the others: a check must not stop a print on a size the file
    never gave [EL-PRI-067]"""
    own = (meta or {}).get("indx_nozzles") or []
    if len(own) == 1:
        return own[0]
    if own:
        return own[i] if 0 <= i < len(own) else None
    return (meta or {}).get("nozzle_diameter") if i == 0 else None


class IndxPreflight:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.mode = config.getchoice("mode", {m: m for m in MODES}, "stop")
        self.base = config.get("moonraker", "http://127.0.0.1:7125").rstrip("/")
        self.margin = config.getfloat("filament_margin", 1.10, minval=1.0)
        self.last = {}
        self.skip = False
        self.notices = []
        self.checked_at = 0.0
        self.print_started = None
        self.cache = None              # (filename, monotonic, fetch result): the remap plan's read of the file
        self.printer.register_event_handler("klippy:ready", self._ready)
        gcode = self.printer.lookup_object("gcode")
        gcode.register_command("INDX_PREFLIGHT", self.cmd_PREFLIGHT, desc="Check the file against the tools before the print heats (put it first in PRINT_START)")
        gcode.register_command("INDX_PREFLIGHT_SKIP", self.cmd_SKIP, desc="Let the next print through the preflight once")
        gcode.register_command("INDX_PREFLIGHT_MODE", self.cmd_MODE, desc="Preflight: MODE=stop|warn|off, SAVE=1 keeps it")
        gcode.register_command("INDX_NOTIFY", self.cmd_NOTIFY, desc="A notification for the INDX Suite interface, Mobileraker and Moonraker's notifier: TITLE= MSG= LEVEL=")

    def _ready(self):
        sv = self.printer.lookup_object("save_variables", None)
        if sv is not None:
            m = sv.allVariables.get("indx_preflight_mode")
            if m in MODES:
                self.mode = m
        self.reactor.register_timer(reactor_safe(self.printer, "indx_preflight: watch", self._watch, 1.0),
                                    self.reactor.monotonic() + 2.0)

    # ---- the print start, when PRINT_START does not call the preflight ----
    def _watch(self, eventtime):
        ps = self.printer.lookup_object("print_stats", None)
        st = ps.get_status(eventtime).get("state") if ps else None
        if st == "printing":
            if self.print_started is None:
                # a new print: the automatic check is due again
                self.print_started = eventtime
                self.last.pop("auto_done", None)
            elif (eventtime - self.print_started > 4.0 and self.checked_at < self.print_started - 1.0
                  and self.mode != "off" and not self.last.get("auto_done")):
                self.last["auto_done"] = True
                gcode = self.printer.lookup_object("gcode")
                self.reactor.register_callback(lambda e: self._auto(gcode))
        elif st not in ("paused",):
            self.print_started = None
        return eventtime + 1.0

    def _auto(self, gcode):
        try:
            gcode.run_script("INDX_PREFLIGHT MODE=warn AUTO=1")
        except Exception:
            logging.exception("indx_preflight: automatic check")

    # ---- Moonraker, off the reactor ----
    def _http(self, path, body=None):
        url = self.base + path
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"} if data else {})
        with urllib.request.urlopen(req, timeout=4) as r:
            return json.load(r).get("result")

    def _file_path(self, filename):
        # the file on disk, inside the folder Klipper prints from
        vsd = self.printer.lookup_object("virtual_sdcard", None)
        root = getattr(vsd, "sdcard_dirname", None)
        if not root or not filename:
            return None
        root = os.path.abspath(os.path.expanduser(root))
        path = os.path.abspath(os.path.join(root, filename.lstrip("/\\")))
        return path if path.startswith(root + os.sep) else None

    def _fetch(self, filename, spools, path=None):
        out = {"meta": None, "spools": {}, "error": ""}
        try:
            out["meta"] = self._http("/server/files/metadata?filename=" + urllib.parse.quote(filename))
        except Exception as e:
            out["error"] = "no file metadata from Moonraker (%s)" % e
        if isinstance(out["meta"], dict) and path:
            # the nozzle size per slicer tool, which Moonraker does not keep
            # [EL-PRI-067]
            out["meta"]["indx_nozzles"] = file_nozzles(path)
        for t, sid in spools.items():
            try:
                r = self._http("/server/spoolman/proxy", {"request_method": "GET", "path": "/v1/spool/%d" % sid})
                spool = r.get("response", r) if isinstance(r, dict) else None
                if isinstance(spool, dict) and spool.get("remaining_weight") is not None:
                    out["spools"][t] = float(spool["remaining_weight"])
            except Exception:
                pass
        return out

    def _fetch_blocking(self, filename, spools):
        completion = self.reactor.completion()
        path = self._file_path(filename)

        def run():
            res = self._fetch(filename, spools, path)
            self.reactor.async_complete(completion, res)
        threading.Thread(target=run, daemon=True).start()
        return completion.wait(self.reactor.monotonic() + 10.0) or {"meta": None, "spools": {}, "error": "Moonraker did not answer in time"}

    # ---- the check ----
    def _check(self, meta, spools_left, first_tool):
        sv = self.printer.lookup_object("save_variables").allVariables
        tp = self.printer.lookup_object("gcode_macro TOOL_POSITIONS").get_status(0.0)
        tools_m = self.printer.lookup_object("gcode_macro _INDX_TOOLS", None)
        lim = float((tools_m.get_status(0.0) if tools_m else {}).get("abrasive_limit", 1000))
        n = int(tp.get("tool_count", 0))
        noheat = list(tp.get("no_heat_tools") or [])

        def lst(v):
            if isinstance(v, str):
                try:
                    v = json.loads(v)
                except ValueError:
                    v = [x.strip() for x in v.split(";")]
            if v is None:
                return []
            # one value (a number, or a string json read as one) is a list of one
            return list(v) if isinstance(v, (list, tuple)) else [v]
        types = lst(meta.get("filament_type"))
        weights = [float(x or 0) for x in lst(meta.get("filament_weights"))]
        temps = lst(meta.get("filament_temps"))
        cols = lst(meta.get("filament_colors"))
        ecols = lst(meta.get("extruder_colors"))
        if not cols or all((c or "").upper() in ("#000000", "") for c in cols):
            cols = ecols
        refs = [int(x) for x in lst(meta.get("referenced_tools")) if str(x).isdigit()]
        # which tools print: grams > 0, else the referenced tools, else one entry = the first tool
        if len(types) <= 1:
            pairs = [(first_tool, 0)]
        else:
            pairs = [(t, t) for t, g in enumerate(weights) if g > 0] or [(t, t) for t in refs] or [(t, t) for t in range(len(types))]
        # (slicer tool, its entry in the file's lists) per tool that prints
        # them: a remapped print checks the tool each slicer tool is mapped to,
        # two slicer tools on one tool together [EL-PRI-047]
        rm = self.printer.lookup_object("indx_remap", None)
        used = {}
        for k, i in pairs:
            used.setdefault(rm.slicer_to_dock(k) if rm is not None else k, []).append((k, i))
        db = sv.get("indx_tools_db") or {}
        issues = []

        def add(level, t, text):
            issues.append({"level": level, "tool": t, "text": text})
        for t, ks in sorted(used.items()):
            k = ks[0][1]
            need = sum(weights[i] for _, i in ks if i < len(weights))
            name = sv.get("t%d_name" % t, "")
            who = "T%d%s" % (t, (" " + name) if name else "")
            slicer = [x for x, _ in ks]
            if slicer != [t]:
                who += " (slicer %s)" % ", ".join("T%d" % x for x in slicer)
            if t >= n:
                add("hard", t, "the file uses T%d but there are only %d docks" % (t, n))
                continue
            if t in noheat:
                add("hard", t, "%s is a tool without heating, but the file extrudes with it" % who)
                continue
            want, want_ab = norm_material(types[k] if k < len(types) else "")
            have = sv.get("t%d_material" % t)
            if have is None:
                add("warn", t, "%s: what is loaded is not recorded (the file wants %s)" % (who, want or "filament"))
            elif have == "":
                add("hard", t, "%s is empty, the file wants %s%s" % (who, want or "filament", (" (%.0f g)" % need) if need else ""))
            else:
                hv, _ = norm_material(have)
                if want and hv and hv != want:
                    add("hard", t, "%s has %s, the file wants %s" % (who, have, want))
            ab_rec = bool(sv.get("t%d_abrasive" % t, 0))
            if want_ab and not ab_rec:
                add("warn", t, "%s: the file's filament is abrasive (%s), but the tool is not marked abrasive" % (who, types[k]))
            if want_ab or ab_rec:
                rec = db.get(name, {}) if isinstance(db, dict) else {}
                ab = float(rec.get("ab", 0) or 0)
                if ab < lim <= ab + need:
                    add("warn", t, "%s will pass %.0f g of abrasive filament in this print: inspect the nozzle afterwards" % (who, lim))
            nz = sv.get("t%d_nozzle" % t)
            # the size the file is sliced for at this slicer tool [EL-PRI-067]
            nozzle = nozzle_of(meta, k)
            if nozzle and nz and abs(float(nozzle) - float(nz)) > 0.01:
                add("hard", t, "%s has a %.2f mm nozzle, the file is sliced for %.2f mm" % (who, float(nz), float(nozzle)))
            if t in spools_left and need and spools_left[t] < need * self.margin:
                add("hard", t, "%s: its spool has %.0f g left, the file needs %.0f g" % (who, spools_left[t], need))
            ft = temps[k] if k < len(temps) else None
            rt = sv.get("t%d_temp" % t)
            if ft and rt and abs(float(ft) - float(rt)) > 20:
                add("info", t, "%s is recorded at %s C, the file prints it at %s C" % (who, rt, ft))
            a, b = hex_rgb(sv.get("t%d_color" % t, "")), hex_rgb(cols[k] if k < len(cols) else "")
            if a and b and sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5 > 150:
                add("info", t, "%s: the color loaded looks different from the file's" % who)
        return used, issues

    # ---- commands ----
    def cmd_PREFLIGHT(self, gcmd):
        mode = gcmd.get("MODE", self.mode).lower()
        auto = gcmd.get_int("AUTO", 0)
        if mode not in MODES:
            raise gcmd.error("INDX_PREFLIGHT: MODE=stop, warn or off")
        self.checked_at = self.reactor.monotonic()
        if mode == "off":
            return
        if self.skip:
            self.skip = False
            gcmd.respond_info("INDX preflight: skipped once (INDX_PREFLIGHT_SKIP)")
            return
        ps = self.printer.lookup_object("print_stats", None)
        filename = gcmd.get("FILE", None) or (ps.get_status(self.reactor.monotonic()).get("filename") if ps is not None else "") or ""
        if not filename:
            gcmd.respond_info("INDX preflight: no file to check")
            return
        sv_obj = self.printer.lookup_object("save_variables", None)
        sv = sv_obj.allVariables if sv_obj is not None else {}
        tp_obj = self.printer.lookup_object("gcode_macro TOOL_POSITIONS", None)
        n = int((tp_obj.get_status(0.0).get("tool_count", 0) if tp_obj is not None else 0))
        spools = {t: int(sv.get("t%d_spool" % t)) for t in range(n) if sv.get("t%d_spool" % t)}
        c = self.cache
        if c is not None and c[0] == filename and self.reactor.monotonic() - c[1] < 1800.0 and c[2].get("meta") is not None:
            # the remap plan read the file at this print start
            res = c[2]
        else:
            res = self._fetch_blocking(filename, spools)
        if res.get("meta") is None:
            gcmd.respond_info("INDX preflight: %s; not checked" % res.get("error"))
            return
        first = gcmd.get_int("TOOL", int(sv.get("active_tool", 0)) if int(sv.get("active_tool", -1)) >= 0 else 0)
        try:
            used, issues = self._check(res["meta"], res.get("spools", {}), first)
        except Exception:
            # odd slicer metadata must not shut Klipper down at print start
            logging.exception("indx_preflight: check")
            gcmd.respond_info("INDX preflight: %s has metadata it cannot read; not checked" % filename)
            return
        hard = [i for i in issues if i["level"] == "hard"]
        self.last = {"file": filename, "at": round(time.time(), 1), "tools": sorted(used), "issues": issues,
                     "stopped": bool(hard) and mode == "stop" and not auto, "auto_done": True}
        if not issues:
            gcmd.respond_info("INDX preflight: %s fits the tools (%s)" % (filename, ", ".join("T%d" % t for t in sorted(used))))
            return
        lines = ["INDX preflight, %s:" % filename] + ["  %s %s" % ({"hard": "!", "warn": "~", "info": "i"}[i["level"]], i["text"]) for i in issues]
        gcmd.respond_info("\n".join(lines))
        if hard or any(i["level"] == "warn" for i in issues):
            self._notify("stop" if hard else "warn", "Preflight: %s" % filename, "; ".join(i["text"] for i in (hard or issues)))
        if hard and mode == "stop" and not auto:
            # The print ends here (in the file, or cancelled when the print
            # start runs from a dialog), so the way on is a new start, never
            # a RESUME: the file is past its print start line [EL-PRI-064]
            raise gcmd.error("INDX preflight stopped the print before heating: %s. The print does not go on: fix it in the INDX Suite interface and start the print again. "
                             "Or run INDX_PREFLIGHT_SKIP and start the print again to let it through once." % "; ".join(i["text"] for i in hard))

    def cmd_SKIP(self, gcmd):
        self.skip = True
        gcmd.respond_info("INDX preflight: the next print is let through once")

    def cmd_MODE(self, gcmd):
        mode = gcmd.get("MODE").lower()
        if mode not in MODES:
            raise gcmd.error("INDX_PREFLIGHT_MODE: MODE=stop, warn or off")
        self.mode = mode
        if gcmd.get_int("SAVE", 0):
            self.printer.lookup_object("gcode").run_script_from_command("SAVE_VARIABLE VARIABLE=indx_preflight_mode VALUE='\"%s\"'" % mode)
        gcmd.respond_info("INDX preflight: %s" % mode)

    # ---- notifications ----
    def _notify(self, level, title, msg, page=True):
        # page=False: the INDX Suite interface shows the cause on its own (a clog
        # finding, which belongs to its print): not kept for its bell [EL-CLOG-024]
        if page:
            self.notices = (self.notices + [{"at": round(time.time(), 1), "level": level, "title": title[:120], "msg": msg[:400]}])[-20:]
        log = self.printer.lookup_object("indx_clog", None)
        if log is not None and hasattr(log, "log_event"):
            log.log_event("notify", title + ": " + msg, level=level)
        gcode = self.printer.lookup_object("gcode")
        clean = (title + ": " + msg).replace('"', "'")[:300]

        def send(e):
            if "MR_NOTIFY" in gcode.ready_gcode_handlers:
                try:
                    gcode.run_script('MR_NOTIFY TITLE="INDX" MESSAGE="%s"' % clean.replace("#", "").replace(";", ","))
                except Exception:
                    logging.exception("indx_preflight: MR_NOTIFY")
            try:
                self.printer.lookup_object("webhooks").call_remote_method("notify", name="indx", message=clean)
            except Exception:
                pass   # no [notifier] in Moonraker
        self.reactor.register_callback(send)

    def cmd_NOTIFY(self, gcmd):
        level = gcmd.get("LEVEL", "info").lower()
        self._notify(level if level in ("info", "warn", "stop") else "info", gcmd.get("TITLE", "INDX"), gcmd.get("MSG", ""),
                     page=gcmd.get_int("PAGE", 1) != 0)

    def get_status(self, eventtime):
        # a template's copy reads the keys it reads (indx_vars.Status) [EL-PY-032]
        return _Status({"mode": self.mode, "skip": self.skip, "last": {k: v for k, v in self.last.items() if k != "auto_done"},
                        "notices": list(self.notices)})


def load_config(config):
    return IndxPreflight(config)
