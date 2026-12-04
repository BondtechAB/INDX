# INDX little extras: the day of the year for the dated prime line tunes,
# and friendly console lines at a print's start and end. Loaded by indx_clog
# (the full install); no section of its own needed. [EL-PY-001]
#
# printer["indx_fun"].occasion, from the printer's local date:
#   national_day  6 June (Sweden's national day)
#   midsummer     the week of Midsummer Eve (the Friday from 19 to 25 June),
#                 Monday to Sunday
#   lucia         13 December
#   christmas     the rest of December
#   kanelbulle    4 October (kanelbullens dag)
#   semla         Shrove Tuesday (47 days before Easter Sunday)
#   ""            any other day
# The prime line plays the first four (_PRIME_TUNES in indx_suite_clog.cfg, the
# setting _PRIME_SETTINGS.dated_tunes); the others are console lines.
#
# The lines (all off with _INDX_FUN.enabled, an INDX setting; never in an
# error or a warning: only plain console lines; the end lines only after a
# print that finished, never after a cancelled or failed one):
#   print start   4 October "Glad kanelbullens dag!", Shrove Tuesday a semla
#   print end     the filament the print used in grams and in kanelbullar
#                 (_INDX_FUN.bun_g, 65 g a bun); after more than fika_h (3)
#                 hours of printing "Dags for fika?"; a purge bucket
#                 milestone reached since the last one (every 1000 pellets:
#                 "en hel pase losgodis", then 2, 3 ... pasar)
# The pellets are counted from the bucket's own count (bucket_pellets, which
# BUCKET_EMPTIED resets), kept in logs/indx_fun.json, written in a
# background thread when a print ends.
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
import datetime
import json
import logging
import os
import threading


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


PELLET_STEP = 1000
# densities (g/cm3) for the gram count when a tool has none recorded
DENSITY = {"PLA": 1.24, "PETG": 1.27, "PET": 1.27, "ABS": 1.04, "ASA": 1.07, "TPU": 1.21, "PA": 1.14,
           "PC": 1.20, "PVA": 1.23, "HIPS": 1.04, "PP": 0.90}
DENSITY_DEFAULT = 1.24


def easter(year):
    """Easter Sunday (Gregorian), the anonymous algorithm."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return datetime.date(year, month, day + 1)


def midsummer_eve(year):
    """The Friday from 19 to 25 June."""
    d = datetime.date(year, 6, 19)
    return d + datetime.timedelta(days=(4 - d.weekday()) % 7)


def occasion(day):
    """The occasion of a date (see the top of the file), "" for none."""
    if day.month == 12:
        return "lucia" if day.day == 13 else "christmas"
    if day.month == 6 and day.day == 6:
        return "national_day"
    eve = midsummer_eve(day.year)
    monday = eve - datetime.timedelta(days=4)
    if monday <= day <= monday + datetime.timedelta(days=6):
        return "midsummer"
    if day.month == 10 and day.day == 4:
        return "kanelbulle"
    if day == easter(day.year) - datetime.timedelta(days=47):
        return "semla"
    return ""


def fika_units(grams, bun_g=65.0):
    """The filament in kanelbullar, in words."""
    n = grams / float(bun_g or 65.0)
    if n < 0.25:
        return "a crumb of a kanelbulle"
    if n < 0.75:
        return "about half a kanelbulle"
    if n < 1.5:
        return "about 1 kanelbulle"
    return "about %d kanelbullar" % int(round(n))


def bags(n):
    return "en hel påse lösgodis" if n == 1 else "%d påsar lösgodis" % n


def grams_of(mm, density, diameter=1.75):
    return mm * 3.14159265 * diameter * diameter / 4.0 * density / 1000.0


class IndxFun:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.path = os.path.join(os.path.expanduser("~"), "printer_data", "logs", "indx_fun.json")
        self.day = None
        self.occ = ""
        self.prev_state = None
        self.tools = set()
        self.state = self._load()        # {"pellets": lifetime count, "seen": bucket count, "said": milestones said}
        self.printer.register_event_handler("klippy:ready", self._ready)

    def _load(self):
        try:
            with open(self.path) as fh:
                d = json.load(fh)
                if isinstance(d, dict):
                    return {"pellets": int(d.get("pellets", 0)), "seen": d.get("seen"), "said": int(d.get("said", 0))}
        except Exception:
            pass
        return {"pellets": 0, "seen": None, "said": 0}

    def _save(self):
        path, text = self.path, json.dumps(self.state)

        def job():
            try:
                with open(path + ".tmp", "w") as fh:
                    fh.write(text)
                os.replace(path + ".tmp", path)
            except Exception:
                logging.exception("indx_fun: could not save %s", path)
        threading.Thread(target=job, name="indx-fun", daemon=True).start()

    def _ready(self):
        self.reactor.register_timer(self._tick, self.reactor.monotonic() + 3.0)

    def _vars(self, macro):
        m = self.printer.lookup_object("gcode_macro " + macro, None)
        try:
            return m.variables if m is not None else {}
        except Exception:
            return {}

    def _sv(self):
        sv = self.printer.lookup_object("save_variables", None)
        try:
            return sv.allVariables if sv is not None else {}
        except Exception:
            return {}

    def enabled(self):
        return self._vars("_INDX_FUN").get("enabled", True) not in (False, 0, "0", "False", "false")

    def today(self, now=None):
        d = now or datetime.date.today()
        if d != self.day:
            self.day = d
            self.occ = occasion(d)
        return self.occ

    def _say(self, msg):
        self.printer.lookup_object("gcode").respond_info("INDX > " + msg)

    def _tick(self, eventtime):
        try:
            self.poll(eventtime)
        except Exception:
            logging.exception("indx_fun")
        return eventtime + 2.0

    def count_pellets(self):
        """The bucket's count went up: the lifetime count follows (an emptied
        bucket starts again from 0)."""
        n = self._sv().get("bucket_pellets")
        try:
            n = int(n)
        except (TypeError, ValueError):
            return
        seen = self.state.get("seen")
        if seen is None:
            # first look: the bucket's count so far counts
            self.state["pellets"] = max(self.state["pellets"], n)
            self.state["said"] = self.state["pellets"] // PELLET_STEP
        elif n > seen:
            self.state["pellets"] += n - seen
        elif n < seen:
            self.state["pellets"] += n        # emptied, then n more
        self.state["seen"] = n

    def poll(self, eventtime, now=None):
        self.today(now)
        ps = self.printer.lookup_object("print_stats", None)
        st = ps.get_status(eventtime) if ps is not None else {}
        state = st.get("state")
        was = self.prev_state in ("printing", "paused")
        self.count_pellets()
        if state in ("printing", "paused"):
            act = self._sv().get("active_tool")
            if isinstance(act, int) and act >= 0:
                self.tools.add(act)
        if state == "printing" and not was:
            self.tools = set()
            self.print_start()
        elif was and state not in ("printing", "paused"):
            if state == "complete":
                self.print_end(st)
            self._save()
        self.prev_state = state

    def lines_start(self):
        occ = self.occ
        if occ == "kanelbulle":
            return ["Glad kanelbullens dag! A good day for a print and a kanelbulle."]
        if occ == "semla":
            return ["Det är fettisdag: a semla goes well with this print."]
        return []

    def print_start(self):
        if self.enabled():
            for m in self.lines_start():
                self._say(m)

    def _density(self):
        sv = self._sv()
        ds = []
        for t in sorted(self.tools) or [sv.get("active_tool", 0)]:
            d = sv.get("t%s_fil_density" % t)
            try:
                d = float(d)
            except (TypeError, ValueError):
                d = 0.0
            if d <= 0:
                mat = str(sv.get("t%s_material" % t, "") or "").upper().split("-")[0].split(" ")[0]
                d = DENSITY.get(mat, DENSITY_DEFAULT)
            ds.append(d)
        return sum(ds) / len(ds) if ds else DENSITY_DEFAULT

    def lines_end(self, st):
        f = self._vars("_INDX_FUN")
        out = []
        mm = float(st.get("filament_used", 0.0) or 0.0)
        if mm > 1.0:
            g = grams_of(mm, self._density())
            out.append("This print used about %.0f g of filament: %s." % (g, fika_units(g, f.get("bun_g", 65))))
        try:
            fika_s = float(f.get("fika_h", 3.0)) * 3600.0
        except (TypeError, ValueError):
            fika_s = 3 * 3600.0
        if float(st.get("print_duration", 0.0) or 0.0) > fika_s:
            out.append("Dags för fika?")
        reached = self.state["pellets"] // PELLET_STEP
        if reached > self.state.get("said", 0):
            self.state["said"] = reached
            out.append("%d pellets in the prime bucket so far: %s!" % (reached * PELLET_STEP, bags(reached)))
        return out

    def print_end(self, st):
        lines = self.lines_end(st)
        if self.enabled():
            for m in lines:
                self._say(m)

    def get_status(self, eventtime):
        # a template's copy reads the keys it reads (indx_vars.Status) [EL-PY-032]
        return _Status({"occasion": self.today(), "pellets": self.state.get("pellets", 0), "enabled": self.enabled()})


def load_config(config):
    return IndxFun(config)
