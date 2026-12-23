# INDX support report: REPORT.md, the one page a support bundle opens with.
#
# A support bundle holds the logs. This module reads the lines the bundle
# holds and writes what they say on one page, so whoever is asked for help
# (another user, support) starts from counts and not from megabytes of log.
# Fixed rules only: it counts, groups and sorts. It gives no cause and no
# advice, and it compares a reading only with a limit the same record
# carries. What the rules do not look for is not in it: the logs stay the
# source. [EL-DATA-015]
#
# Used two ways:
#   indx_data.py feeds it each line as it goes into the zip (after the
#   redaction, so the report is made from what the zip holds and every number
#   in it can be checked against the files next to it) and adds REPORT.md.
#   On any computer, for a bundle from before this existed:
#       python3 indx_report.py indx_support_<date>-<time>.zip
#       python3 indx_report.py <unpacked folder> -o REPORT.md
#   Python 3 alone: no Klipper, nothing to install, nothing sent anywhere.
#   And on the printer for the Help tab of the INDX Suite interface [EL-DATA-016]:
#   indx_data.py feeds it the INDX log alone and takes data(), the same
#   counts as plain values, and brief(), a few lines to paste.
#
# What it never does: read a print file, name a file (the logs carry codes),
# repeat a feedback note (the user's own words), or run anything from a
# bundle. Its memory is bounded by the caps below whatever the log holds.
#
# Not a Klipper module of its own: no config section loads it.
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
import calendar
import collections
import io
import json
import os
import re
import sys
import textwrap
import time
import zipfile

REPORT_NAME = "REPORT.md"
REPORT_VERSION = 1
# on every report, right under its first lines: a report gets posted without the bundle around it
DISCLAIMER = ("This report is made automatically from the printer's logs. Its counting rules rest on "
              "assumptions about how the logs are written, so it can be wrong or incomplete. It is not a "
              "diagnosis, and it is not a statement, advice or a support answer from Bondtech.")

# ---- caps: what is kept while reading, and what is shown ----
MAX_RECORDS = 20000         # park records, pickup records and no-stop homings kept, of each (a 4 MB log holds fewer)
MAX_GROUPS = 300            # different messages kept per list
MAX_SEEN = 60000            # event keys remembered to tell a kept copy from its line in the log
MAX_MARKS = 4000            # stop and error lines remembered to find a print's last one
MAX_IDS = 50                # different install ids told apart
MAX_RESULTS = 20            # different print results told apart
NUM_MAX = 1e15              # no reading in a log is larger: a number beyond it is not read as one
LINE_MAX = 1 << 20          # characters of one line read from an existing bundle
SHOW_STOPS = 12
SHOW_ERRORS = 15
SHOW_WARNS = 8
SHOW_PRINTS = 10
SHOW_STEPS = 8
SHOW_SHUTDOWNS = 8
SHOW_TRACEBACKS = 8
SHOW_OVERRIDES = 40
SHOW_TOOLS = 64
AROUND_BEFORE_S = 120       # the lines before a stop that are shown with it
AROUND_AFTER_S = 30
AROUND_ROWS = 30            # lines shown before it at most, and half as many after
PRINT_AFTER_S = 5           # a print's last stop or error line may come this long after its end
TEXT_MAX = 300              # a message is cut here
# data() and brief() [EL-DATA-016]: what the interface gets is of a fixed largest size
DATA_VERSION = 1
DATA_STOPS = 8              # different stop messages, newest first
DATA_ERRORS = 6
DATA_TOOLS = 16
DATA_AROUND = 12            # lines before the last stop, and half as many after
DATA_TEXT = 200
DATA_LABEL = 24             # an event's kind, cut: a damaged line can name one of any length
BRIEF_MAX = 1700            # characters: it fits one chat message
BRIEF_STOPS = 5
BRIEF_ERRORS = 3
BRIEF_TOOLS = 6
BRIEF_TEXT = 160
WRAP = 100
READ_MAX = 64 * 1024 * 1024  # characters read of one file of an existing bundle
SETTINGS_MAX = 16 * 1024 * 1024

# time on the head before a park (head_s of the park record, from the tool's
# lock; stick_s, from its seat check, in older logs), in seconds
STAY_BINS = ((0, 300, "under 5 min"), (300, 900, "5 to 15 min"), (900, 1800, "15 to 30 min"),
             (1800, 2700, "30 to 45 min"), (2700, 3600, "45 to 60 min"), (3600, 7200, "1 to 2 h"),
             (7200, None, "over 2 h"))
LONG_STAY_S = 1800
# a dock's last parks with a late latch stop (saved t<n>_latch_late): when the
# report names them, the counts of _INDX_CONSTANTS latch_late_warn_n,
# latch_late_head_n and latch_late_head_docks [EL-TC-172]
LATE_WARN_N = 5
LATE_HEAD_N = 3
LATE_HEAD_DOCKS = 3
# a homing that found no stop belongs to the park record of the same tool
# written at most this long after it (the record is written after the exit:
# within 10 s in every case of 59 bundles, the next nearest 300 s later)
NOSTOP_JOIN_S = 20
# two lines about the same homing (the event and its console line)
NOSTOP_SAME_S = 5
NOSTOP_TEXT = "INDX: latch homing found no stop"
# the log writes the same message at most once in this long (indx_clog EVENT_QUIET)
QUIET_MIN = 10
# and cuts a message here (indx_clog log_event)
LOG_TEXT_MAX = 300

RX_NUM = re.compile(r"-?\d+(?:\.\d+)?")
RX_FILECODE = re.compile(r"<file[^>]*>")
RX_TOOL = re.compile(r"(?<!slicer )\bT(\d{1,2})\b")     # not the slicer's own number ("slicer T0")
RX_WORD = re.compile(r"[^A-Za-z0-9_ -]")
RX_SPACE = re.compile(r"\s+")
RX_START = re.compile(r"^Start printer at \w{3} (\w{3}) +(\d{1,2}) (\d\d):(\d\d):(\d\d) (\d{4}) \((\d+(?:\.\d+)?) ")
RX_MCU = re.compile(r"^Loaded MCU '([^']{1,40})' \d+ commands \((.*?) / ")
RX_BUILD = re.compile(r"-\d{8}_\d{6}-\S+$")
RX_CONNECT = re.compile(r"Timeout on connect|Unable to open serial port|Unable to open CAN port|"
                        r"Got EOF when reading from device")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
DUMP_START = "===== Config file ====="
SHUTDOWN_LINE = "Transition to shutdown state: "
TRACEBACK_LINE = "Traceback (most recent call last)"
EARLIER_LOG = "----- INDX bundle: the lines up to the next such line are from "
BUNDLE_NOTES = ("----- INDX bundle:", "(INDX bundle:", "[INDX bundle:")     # lines the bundle writes into klippy.log

# the numbers shown with a line in "Around the Last Stop": field, label, unit
# (unit None: a flag, named only when it is set)
DETAIL = {
    "park": (("change_g", "load cell change", "g"), ("limit_g", "limit", "g"), ("head_s", "on the head", "s"),
             ("latch_stop", "latch stop", "mm"), ("late", "late", None),
             ("mark", "as if the first moves turned nothing", None), ("drv_c", "latch driver", "C"),
             ("bed_c", "bed", "C"), ("board_c", "tool board", "C"), ("coil_c", "scanner coil", "C"), ("chamber_c", "chamber", "C")),
    "pickup": (("lock_pos", "latch ended at", "mm"), ("lock_g", "lock", "g"), ("seat_g", "seat", "g")),
    "latch_nostop": (("moved_mm", "searched", "mm"), ("band_min", "StallGuard lowest", ""),
                     ("band_max", "highest", ""), ("thresh", "stop under", "")),
    "hold_stop": (("hold_g", "hold", "g"), ("need_g", "needed", "g")),
    # [EL-HOM-048, EL-DATA-018] the seat read against which zero, what
    # made it stricter, and the temperatures it was taken at
    "home_seat": (("seat_g", "seat read", "g"), ("min_g", "limit", "g"), ("cal_g", "against the calibration", "g"),
                  ("zero_g", "park's empty head", "g"), ("zero_s", "taken", "s ago"),
                  ("forced", "the zeros disagreed: push test", None),
                  ("bed_c", "bed", "C"), ("board_c", "tool board", "C"), ("coil_c", "scanner coil", "C"), ("chamber_c", "chamber", "C")),
    "confirm_empty": (("seat_g", "load cell", "g"), ("age_s", "confirmed", "s before")),
    "park_cool": (("from_c", "from", "C"), ("reached_c", "reached", "C"), ("seconds", "in", "s")),
    "pickup_pos": (("dev_mm", "off its normal by", "mm"), ("lim_mm", "limit", "mm")),
}


def _num(v):
    """A number, or None (a bool is not one here)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    if v != v or abs(v) > NUM_MAX:
        return None
    return v


def _num_text(v):
    """A number written as text (the settings snapshot keeps config values
    as written), or None."""
    try:
        return _num(float(str(v).strip()))
    except (TypeError, ValueError):
        return None


def _int(v, default=None):
    n = _num(v)
    return int(n) if n is not None else default


def _flag(v):
    return v in (1, True, "1", "True")


def _text(v, most=TEXT_MAX):
    """A message on one line, cut at most; a code fence cannot end inside it."""
    s = RX_SPACE.sub(" ", str(v if v is not None else "")).strip().replace("```", "'''")
    return s if len(s) <= most else s[:most - 3].rstrip() + "..."


def group_key(text):
    """The same message with other numbers is the same message: numbers and
    file codes are taken out before messages are counted together."""
    return RX_NUM.sub("#", RX_FILECODE.sub("<file>", str(text or "")))[:200]


def _median(vals):
    v = sorted(vals)
    n = len(v)
    if not n:
        return None
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2.0


def _f(v, nd=2):
    return "" if v is None else ("%." + str(nd) + "f") % v


def _g(v):
    """A number as the log has it, without a needless .0"""
    n = _num(v)
    if n is None:
        return ""
    return str(int(n)) if float(n).is_integer() else ("%.3f" % n).rstrip("0").rstrip(".")


def _dur(s):
    s = _int(s)
    if s is None or s < 0:
        return ""
    return "%d:%02d:%02d" % (s // 3600, s % 3600 // 60, s % 60)


def _is_dump_end(s):
    t = s.strip()
    return len(t) >= 23 and t.count("=") == len(t)


def utc_text(off):
    """Seconds east of UTC as UTC+01:00."""
    off = int(off)
    return "UTC%s%02d:%02d" % ("-" if off < 0 else "+", abs(off) // 3600, abs(off) % 3600 // 60)


def table(head, rows, right=()):
    """Aligned columns as plain text (it reads the same raw and rendered).
    right: the column numbers set flush right."""
    rows = [[str(c) for c in r] for r in rows]
    width = [max([len(h)] + [len(r[i]) for r in rows]) for i, h in enumerate(head)]

    def line(cells):
        out = []
        for i, c in enumerate(cells):
            out.append(c.rjust(width[i]) if i in right else c.ljust(width[i]))
        return "  ".join(out).rstrip()
    return [line(head), line(["-" * w for w in width])] + [line(r) for r in rows]


class _Groups(object):
    """Messages counted together by group_key: how often, first and last
    time, the newest wording, the tools the messages name and the tools that
    were on the head. At most MAX_GROUPS different ones are kept apart: the
    lines of any further message are counted (lines, dropped), not kept."""

    def __init__(self):
        self.g = {}
        self.lines = 0                  # every line added
        self.dropped = 0                # the lines of messages beyond MAX_GROUPS

    def add(self, text, at, tool, label=""):
        self.lines += 1
        key = (label, group_key(text))
        e = self.g.get(key)
        if e is None:
            if len(self.g) >= MAX_GROUPS:
                self.dropped += 1
                return
            e = self.g[key] = {"n": 0, "first": at, "last": at, "tools": set(), "named": set(), "text": text, "label": label}
        e["n"] += 1
        if at is not None:
            if e["first"] is None or at < e["first"]:
                e["first"] = at
            if e["last"] is None or at >= e["last"]:
                e["last"] = at
                e["text"] = text
        if tool is not None and tool >= 0 and len(e["tools"]) < SHOW_TOOLS:
            e["tools"].add(tool)
        if len(e["named"]) < SHOW_TOOLS:
            for m in RX_TOOL.finditer(text):
                e["named"].add(int(m.group(1)))

    def newest(self):
        return sorted(self.g.values(), key=lambda e: (-(e["last"] or 0), -e["n"], e["text"]))


class Report(object):
    """Feed it the bundle's lines, then render(). Never raises on a line of
    an unexpected shape: what it cannot read it counts."""

    def __init__(self):
        self.info = {}
        self.settings = None
        self.offset = None              # the printer's clock, seconds east of UTC, when the bundle says it
        # the INDX log
        self.lines = 0
        self.bad = 0
        self.kept_lines = 0
        self.kept_new = 0               # kept lines the log no longer has that a list here counts
        self.kept_first = None
        self.kept_blind = False         # more log lines than MAX_SEEN: kept copies cannot be told apart
        self.untimed = 0                # park and pickup records without a time
        self.cut_bytes = 0
        self.first_at = None
        self.last_at = None
        self.ids = set()
        self.ids_more = False
        self.vers = []                  # [version, first seen at], in order
        self.klipper_ver = ""
        self.starts = 0
        self.tc_total = None
        self.seen = set()
        self.stops = _Groups()
        self.warns = _Groups()
        self.errors = _Groups()
        self.shutdowns = []             # (at, state, text)
        self.shutdown_n = 0
        self.parks = []                 # (at, tool, ok (None: not checked), change_g, limit_g, time on the head, latch_stop, late)
        self.park_odd = 0              # parks that passed with the odd mark [EL-TC-178]
        self.park_stops = 0            # parks the hanging tool check or its probe stopped
        self.pickups = []               # (at, tool, ok, short)
        self.records_cut = 0
        self.nostop = []                # [at, tool, sure]: sure 1 when the log says it was a park's homing
        self.stalls = 0
        self.stall_max = None
        self.marks = collections.deque(maxlen=MAX_MARKS)      # (at, 1 a stop notification / 0 an error line, text)
        self.prints = collections.deque(maxlen=SHOW_PRINTS)   # the newest: (start, end, result, tool changes)
        # the clog watch's drops held back, summed over the print lines
        # [EL-CLOG-031]: tool -> [below the resting force, in the settling,
        # the highest held-back peak g]; at most SHOW_TOOLS tools
        self.held = {}
        # PRIME_CLEAN's flow checks (prime_flow lines) [EL-DATA-013]: tool ->
        # [checks, failed, tries, the lowest passing peak g, the highest
        # idle noise g]; the heater model's filament values per tool from the
        # newest print line that has them: tool -> (end, heat capacity,
        # density, saved, varied). At most SHOW_TOOLS tools each
        self.flow = {}
        self.fil = {}
        self.print_n = 0
        self.print_results = collections.Counter()
        self.rollup_prints = 0
        self.step_errors = collections.deque(maxlen=SHOW_STEPS)   # (start, step, first error, how many)
        self.steps = 0
        self.setup = None               # (at, the setup record)
        self.tools_n = None
        self.mem_min = None
        self.mem_total = None
        self.ring = collections.deque(maxlen=AROUND_ROWS)
        self.around_stop = None
        self.around_error = None
        # klippy.log
        self.k_lines = 0
        self.k_dump = False
        self.k_tb = False
        self.k_starts = 0
        self.k_earlier = 0              # earlier log files the bundle put in front of the current one
        self.k_offset = None
        self.k_shut = _Groups()
        self.k_tracebacks = _Groups()
        # BlockingIOError [Errno 11] tracebacks, counted apart (_traceback)
        self.k_eagain = 0
        self.k_connect = collections.Counter()
        self.k_mcus = collections.OrderedDict()
        self.k_host = {}

    # ---- what the bundle says about itself ----
    def set_info(self, when="", klipper="", indx="", install_id=""):
        self.info = {"when": _text(when, 40), "klipper": _text(klipper, 80), "indx": _text(indx, 80),
                     "id": _text(install_id, 40)}

    def set_settings(self, settings):
        if isinstance(settings, dict):
            self.settings = settings

    # ---- the INDX log ----
    def log_line(self, line, kept=False):
        """One line of indx_log.jsonl, or with kept=True of indx_log_kept.jsonl
        (feed the log first: a kept copy of a line the log still has is not
        counted twice)."""
        # a power cut can leave a stretch of NUL bytes before a line
        line = line.replace("\x00", "").strip()
        if not line:
            return
        if kept:
            self.kept_lines += 1
        else:
            self.lines += 1
        try:
            r = json.loads(line)
        except Exception:               # no JSON, or nested deeper than Python reads (RecursionError)
            self.bad += 1
            return
        if not isinstance(r, dict):
            self.bad += 1
            return
        try:
            self._row(r, kept)
        except Exception:
            # a field of a shape no version writes: the line is counted, not read
            self.bad += 1

    def _row(self, r, kept):
        t = r.get("type", "print")
        if t == "event":
            self._event(r, kept)
            return
        if kept:
            return                      # settings copies: nothing the report reads
        if t == "cut":
            self.cut_bytes += _int(r.get("bytes"), 0)
            self.ring.clear()           # lines are missing here: no "just before" across it
        elif t == "print":
            self._print(r)
        elif t == "step":
            self._step(r)
        elif t == "summary":
            host = r.get("host") if isinstance(r.get("host"), dict) else {}
            a, tot = _num(host.get("avail_mb_min")), _num(host.get("total_mb"))
            if a is not None and (self.mem_min is None or a < self.mem_min):
                self.mem_min, self.mem_total = a, tot
        elif t == "rollup":
            self.rollup_prints += _int(r.get("prints"), 0)

    def _span(self, at):
        if at is None:
            return
        if self.first_at is None or at < self.first_at:
            self.first_at = at
        if self.last_at is None or at > self.last_at:
            self.last_at = at

    def _event(self, r, kept):
        kind = str(r.get("kind") or "")
        level = str(r.get("level") or "")
        at = _num(r.get("at"))
        tool = _int(r.get("tool"), -1)
        raw = r.get("text")
        # a message of the log's full length was cut by the log: marked with dots
        text = _text(raw, LOG_TEXT_MAX - 1) if isinstance(raw, str) and len(raw) >= LOG_TEXT_MAX else _text(raw)
        # everything read from the line before anything is counted: a field of
        # an unexpected shape then leaves the line whole in "not read"
        detail = self._detail(kind, r)
        counted = kind == "shutdown" or (kind == "notify" and level in ("stop", "warn", "warning")) or (
            kind != "notify" and level == "error" and kind not in ("park", "pickup"))
        key = hash((kind, at, tool, text))
        if kept:
            if self.kept_blind or key in self.seen:
                return                  # the log still has this line (or copies cannot be told apart)
            if counted:
                self.kept_new += 1
                if at is not None and (self.kept_first is None or at < self.kept_first):
                    self.kept_first = at
        else:
            if len(self.seen) < MAX_SEEN:
                self.seen.add(key)
            else:
                self.kept_blind = True
            self._span(at)
            iid = r.get("id")
            if iid and isinstance(iid, str):
                if iid[:40] in self.ids or len(self.ids) < MAX_IDS:
                    self.ids.add(iid[:40])
                else:
                    self.ids_more = True
            ver = _text(r.get("ver"), 60)
            if ver and (not self.vers or self.vers[-1][0] != ver) and len(self.vers) < 50:
                self.vers.append([ver, at])
            tc = _num(r.get("tool_changes_total"))
            if tc is not None and (self.tc_total is None or tc > self.tc_total):
                self.tc_total = int(tc)
        # what both files count: the stops, the errors, the shutdowns
        if kind == "notify":
            if level == "stop":
                self.stops.add(text, at, tool)
            elif level in ("warn", "warning"):
                self.warns.add(text, at, tool)
        elif kind == "shutdown":
            self.shutdown_n += 1
            self.shutdowns.append((at, str(r.get("state") or ""), text))
            if len(self.shutdowns) > 4 * SHOW_SHUTDOWNS:
                self.shutdowns = sorted(self.shutdowns, key=lambda s: s[0] or 0)[-SHOW_SHUTDOWNS:]
        elif level == "error" and kind not in ("park", "pickup", "park_stop"):
            self.errors.add(text, at, tool, "" if kind == "error" else kind)
        if kept:
            return
        # the log only: what is counted per park, pickup and print
        if kind == "start":
            self.starts += 1
            if r.get("klipper"):
                self.klipper_ver = _text(r.get("klipper"), 80)
        elif kind in ("park", "pickup") and at is None:
            self.untimed += 1           # no version writes one: it cannot be placed, so it is not counted
        elif kind == "prime_flow":
            self._prime_flow(tool, r)
        elif kind == "park":
            self.park_odd += 1 if r.get("odd") else 0
            if len(self.parks) < MAX_RECORDS:
                stay = _num(r.get("head_s"))
                self.parks.append((at, tool, (1 if _flag(r["ok"]) else 0) if "ok" in r else None, _num(r.get("change_g")),
                                   _num(r.get("limit_g")), _num(r.get("stick_s")) if stay is None else stay,
                                   _num(r.get("latch_stop")), 1 if _flag(r.get("late")) else 0))
            else:
                self.records_cut += 1
        elif kind == "park_stop":
            self.park_stops += 1
        elif kind == "pickup":
            if len(self.pickups) < MAX_RECORDS:
                self.pickups.append((at, tool, 1 if _flag(r.get("ok")) else 0, 1 if _flag(r.get("short")) else 0))
            else:
                self.records_cut += 1
        elif kind == "latch_nostop":
            if not _flag(r.get("again")):
                self._nostop(at, tool, 1)
        elif kind == "stall":
            self.stalls += 1
            late = _num(r.get("late_s"))
            if late is not None and (self.stall_max is None or late > self.stall_max):
                self.stall_max = late
        if kind == "error" and text.startswith(NOSTOP_TEXT):
            self._nostop(at, tool, 0)
        # a print's last stop or error line is looked up among these
        if at is not None and counted and kind != "shutdown" and level != "warn" and level != "warning":
            self.marks.append((at, 1 if kind == "notify" else 0, _text(text, 200)))
        # the lines around the last stop
        row = (at, kind, level, tool, text, detail)
        for slot in ("around_stop", "around_error"):
            a = getattr(self, slot)
            if a is not None and at is not None and a["at"] <= at <= a["at"] + AROUND_AFTER_S \
                    and len(a["after"]) < AROUND_ROWS // 2:
                a["after"].append(row)
        slot = "around_stop" if kind == "notify" and level == "stop" else (
            "around_error" if level == "error" and kind not in ("park", "pickup") else None)
        if slot is not None and at is not None:
            a = getattr(self, slot)
            if a is None or at >= a["at"]:
                setattr(self, slot, {"at": at, "row": row, "before": list(self.ring), "after": []})
        self.ring.append(row)

    def _nostop(self, at, tool, sure):
        if at is None:
            return
        for e in reversed(self.nostop[-8:]):
            if e[1] == tool and abs(e[0] - at) <= NOSTOP_SAME_S:
                e[2] = max(e[2], sure)  # the same homing, said twice
                return
        if len(self.nostop) < MAX_RECORDS:
            self.nostop.append([at, tool, sure])
        else:
            self.records_cut += 1

    @staticmethod
    def _detail(kind, r):
        out = []
        for field, label, unit in DETAIL.get(kind, ()):
            v = _num(r.get(field))
            if field == "head_s" and v is None:
                v = _num(r.get("stick_s"))      # older logs
            if unit is None:
                if v:
                    out.append(label)
            elif v is not None:
                out.append(("%s %s %s" % (label, _g(v), unit)).strip())
        return ", ".join(out)

    def _prime_flow(self, tool, r):
        if tool < 0 or (tool not in self.flow and len(self.flow) >= SHOW_TOOLS):
            return
        pk = r.get("peaks_g")
        peaks = [v for v in (_num(x) for x in (pk if isinstance(pk, list) else ())[:12]) if v is not None]
        f = self.flow.setdefault(tool, [0, 0, 0, None, None])
        f[0] += 1
        f[2] += len(peaks)
        if _flag(r.get("ok")):
            if peaks and (f[3] is None or peaks[-1] < f[3]):
                f[3] = peaks[-1]
        else:
            f[1] += 1
        idle = _num(r.get("idle_g"))
        if idle is not None and (f[4] is None or idle > f[4]):
            f[4] = idle

    def _print(self, r):
        start, end = _num(r.get("start")), _num(r.get("end"))
        self._span(start)
        self._span(end)
        res = RX_WORD.sub("", _text(r.get("result") or "", 20)).strip() or "?"
        if res not in self.print_results and len(self.print_results) >= MAX_RESULTS:
            res = "other"
        self.print_results[res] += 1
        self.print_n += 1
        self.prints.append((start, end, res, _int(r.get("tool_changes"))))
        tools = r.get("tools")
        for k, t in (tools.items() if isinstance(tools, dict) else ()):
            hb = t.get("held_back") if isinstance(t, dict) else None
            tn = int(k) if isinstance(k, str) and k.isdigit() and len(k) <= 3 else None
            if tn is not None and isinstance(t, dict):
                self._print_fil(tn, end or start, t)
            if not isinstance(hb, list) or len(hb) < 3 or tn is None or tn < 0:
                continue
            if tn not in self.held and len(self.held) >= SHOW_TOOLS:
                continue
            h = self.held.setdefault(tn, [0, 0, 0.0])
            h[0] += max(_int(hb[0], 0), 0)
            h[1] += max(_int(hb[1], 0), 0)
            pk = _num(hb[2])
            if pk is not None and pk > h[2]:
                h[2] = pk
        self._setup(end or start, r.get("setup"))
        tc = _num(r.get("tool_changes_total"))
        if tc is not None and (self.tc_total is None or tc > self.tc_total):
            self.tc_total = int(tc)

    def _print_fil(self, tn, at, t):
        hc, d = _num(t.get("fil_hc")), _num(t.get("fil_density"))
        if hc is None or d is None or (tn not in self.fil and len(self.fil) >= SHOW_TOOLS):
            return
        old = self.fil.get(tn)
        if old is None or (at or 0) >= (old[0] or 0):
            self.fil[tn] = (at, hc, d, 1 if _flag(t.get("fil_saved")) else 0, 1 if _flag(t.get("fil_varied")) else 0)

    def _step(self, r):
        self.steps += 1
        start = _num(r.get("start"))
        self._span(start)
        errs = r.get("errors")
        if isinstance(errs, list) and errs:
            self.step_errors.append((start, _text(r.get("step"), 60), _text(errs[0], 200), len(errs)))
        secs = _num(r.get("seconds")) or 0
        self._setup((start + secs) if start is not None else None, r.get("setup"))
        n = _int(r.get("tools"))
        if n is not None:
            self.tools_n = n

    def _setup(self, at, s):
        if isinstance(s, dict) and isinstance(s.get("steps"), dict):
            if self.setup is None or (at or 0) >= (self.setup[0] or 0):
                self.setup = (at, s)

    # ---- klippy.log ----
    def klippy_line(self, s):
        """One line of the bundle's klippy.log. Most lines are Stats lines and
        the config dump: they are let go at their first characters."""
        self.k_lines += 1
        if self.k_dump:
            if s[:1] == "=" and _is_dump_end(s):
                self.k_dump = False
            return
        c = s[:1]
        if self.k_tb:
            # the first line that is not indented ends a traceback: it names the error
            if c in (" ", "\t") or not s.strip():
                return
            self.k_tb = False
            if s.startswith(BUNDLE_NOTES):
                # the bundle cut the log here: the traceback's last line is not in it
                self.k_tracebacks.add("(its last line is not in the bundle)", self.k_lines, None, "cut off")
            elif not s.startswith(TRACEBACK_LINE):
                self._traceback(s)
                return
        if c == "S":
            if s.startswith("Stats "):
                return
            if s.startswith("Start printer at "):
                self.k_starts += 1
                self._clock(s)
                return
        elif c == "=":
            if s.startswith(DUMP_START):
                self.k_dump = True
            return
        elif c == "-":
            if s.startswith(EARLIER_LOG):
                self.k_earlier += 1
            return
        elif c == "T":
            if s.startswith(TRACEBACK_LINE):
                self.k_tb = True
                return
            if s.startswith(SHUTDOWN_LINE):
                self.k_shut.add(_text(s[len(SHUTDOWN_LINE):], 200), self.k_lines, None)
                return
        elif c == "L":
            m = RX_MCU.match(s)
            if m:
                self.k_mcus.pop(m.group(1), None)
                if len(self.k_mcus) < 16:
                    # the build's date and the name of the computer it was built on are not shown
                    self.k_mcus[m.group(1)] = _text(RX_BUILD.sub("", m.group(2)), 80)
                return
        elif c in "GCP":
            for lead, name in (("Git version: ", "git"), ("CPU: ", "cpu"), ("Python: ", "python")):
                if s.startswith(lead):
                    v = s[len(lead):].strip().strip("'")
                    self.k_host[name] = _text(v.split(" ")[0] if name == "python" else v, 80)
                    return
        m = RX_CONNECT.search(s)
        if m:
            self.k_connect[m.group(0)] += 1

    def _traceback(self, s):
        # "gcode.CommandError: text" -> CommandError; the newest text is kept
        # (the redaction reads Kalico's module path klippy.gcode as a file name:
        # the code it leaves in front of the error's name is not shown)
        s = s.strip()
        if s.startswith("BlockingIOError: [Errno 11]"):
            # Klipper's write of a response to its serial pseudo terminal
            # (gcode.py _respond_raw) when nothing reads it: logged with a
            # traceback, the print goes on. Counted apart, not as a traceback.
            self.k_eagain += 1
            return
        head = RX_FILECODE.sub("", s)
        name = head.split(":", 1)[0].strip().split(".")[-1][:60] or "?"
        if not re.match(r"^[A-Za-z_]\w*$", name):
            name = "other"
        elif RX_FILECODE.match(s):
            s = head.lstrip(".")
        self.k_tracebacks.add(_text(s, 200), self.k_lines, None, name)

    def _clock(self, s):
        m = RX_START.match(s)
        if not m or m.group(1) not in MONTHS:
            return
        try:
            local = calendar.timegm((int(m.group(6)), MONTHS.index(m.group(1)) + 1, int(m.group(2)), int(m.group(3)),
                                     int(m.group(4)), int(m.group(5)), 0, 0, 0))
            off = local - float(m.group(7))
        except (ValueError, OverflowError):
            return
        q = int(round(off / 900.0)) * 900
        if abs(off - q) <= 120 and abs(q) <= 14 * 3600:
            self.k_offset = q

    # ---- time ----
    def _offset(self):
        """The printer's clock: what the bundle says (README.txt, written on the
        printer), else what a start line of klippy.log shows (a bundle from
        before the README said it), else UTC."""
        if _num(self.offset) is not None and abs(self.offset) <= 14 * 3600:
            return int(self.offset), True
        if self.k_offset is not None:
            return self.k_offset, True
        return 0, False

    def _when(self, at, secs=False):
        if at is None:
            return ""
        off = self._offset()[0]
        try:
            st = time.gmtime(float(at) + off)
        except (ValueError, OverflowError, OSError):
            return ""
        return "%04d-%02d-%02d %02d:%02d" % st[:5] + (":%02d" % st[5] if secs else "")

    def _clock_name(self):
        off, known = self._offset()
        if not known:
            return "UTC (the printer's own time zone is not in the logs)"
        return "the printer's clock (%s)" % utc_text(off)

    # ---- what is worked out from the records ----
    def _view(self):
        """The park and pickup records the tables count, each park with its
        no-stop flag. The log keeps a failed park or pickup (an error line)
        longer than the ordinary ones of the same days, so counting every
        record would count old failures with nothing to hold them against:
        the tables start at the oldest ordinary record (ok 1) the log still
        has, and what is older is counted apart.
        A no-stop homing goes to the park record of the same tool written
        within NOSTOP_JOIN_S after it."""
        flag = [0] * len(self.parks)
        by_tool = collections.defaultdict(list)
        for i, p in enumerate(self.parks):
            by_tool[p[1]].append((p[0], i))
        for lst in by_tool.values():
            lst.sort()
        nxt = collections.defaultdict(int)      # per tool: the first park record not yet passed
        loose = []
        for at, tool, sure in sorted(self.nostop, key=lambda e: e[0]):
            lst = by_tool.get(tool, ())
            j = nxt[tool]
            while j < len(lst) and (lst[j][0] < at or flag[lst[j][1]]):
                j += 1
            nxt[tool] = j
            if j < len(lst) and lst[j][0] <= at + NOSTOP_JOIN_S:
                flag[lst[j][1]] = 1
            else:
                loose.append((at, tool, sure))
        ok_at = [p[0] for p in self.parks if p[2] != 0 and p[0] is not None] + \
                [p[0] for p in self.pickups if p[2] and p[0] is not None]
        w0 = min(ok_at) if ok_at else None

        def inside(at):
            return w0 is not None and at is not None and at >= w0
        both = list(zip(self.parks, flag))
        return {"w0": w0,
                "parks": [(p, f) for p, f in both if inside(p[0])],
                "old_parks": [(p, f) for p, f in both if not inside(p[0])],
                "pickups": [p for p in self.pickups if inside(p[0])],
                "old_pickups": [p for p in self.pickups if not inside(p[0])],
                "loose": [e for e in loose if inside(e[0])],
                "old_loose": [e for e in loose if not inside(e[0])]}

    def _late_docks(self):
        """[EL-TC-172] The docks whose last parks found the latch stop late,
        from the saved variables (t<n>_latch_late: k what the record belongs
        to, h one character per park, 1 late): (tool, late, parks). A record
        of another latch calibration or dock position is left out; the tool
        name in k is not compared, the bundle does not name tools."""
        saved, rows = self._saved(), []
        for t in range(_int(saved.get("tool_count"), SHOW_TOOLS) or 0):
            rec = saved.get("t%d_latch_late" % t)
            if not isinstance(rec, dict) or not isinstance(rec.get("h"), str):
                continue
            k = str(rec.get("k")).rsplit("|", 3)[1:]
            if k == [str(saved.get(x)) for x in ("latch_sg_stop", "t%d_dock_x" % t, "t%d_dock_y" % t)]:
                rows.append((t, rec["h"].count("1"), len(rec["h"])))
        return rows

    def _saved(self):
        s = self.settings.get("saved") if isinstance(self.settings, dict) else None
        return s if isinstance(s, dict) else {}

    # ---- the interface ----
    def render(self):
        out = []
        try:
            v = self._view()
        except Exception as e:          # no tables then, and the report says so; the rest of it stands
            v = {"w0": None, "parks": [], "old_parks": [], "pickups": [], "old_pickups": [], "loose": [], "old_loose": [],
                 "failed": type(e).__name__}
        saved = self._saved()
        for part in (
            lambda o: self._head(o),
            lambda o: self._glance(o, saved, v),
            lambda o: self._stands_out(o, v),
            lambda o: self._messages(o, "Stops", self.stops, SHOW_STOPS,
                                     "The notifications INDX sent when it stopped and needed someone at the "
                                     "printer. Each is a safety check: find what it names, do not turn the "
                                     "check off.", "No stop notification in this log."),
            lambda o: self._around(o),
            lambda o: self._messages(o, "Error Lines", self.errors, SHOW_ERRORS,
                                     "Every error line of the console (Klipper's and INDX's), and the error "
                                     "events INDX logs itself (their kind in brackets). A stop above is "
                                     "usually here too, in its console wording.", "No error line in this log."),
            lambda o: self._messages(o, "Warnings", self.warns, SHOW_WARNS,
                                     "The notifications INDX sent as a warning.", None),
            lambda o: self._parks(o, v),
            lambda o: self._tools(o, v, saved),
            lambda o: self._held(o),
            lambda o: self._flow_fil(o),
            lambda o: self._prints(o),
            lambda o: self._setup_part(o),
            lambda o: self._overrides(o, saved),
            lambda o: self._klipper(o),
            lambda o: self._how(o),
        ):
            # a section that fails on something no test met costs that section, not the report
            mine = []
            try:
                part(mine)
            except Exception as e:
                mine = [ln for ln in mine[:1] if ln.startswith("#")]
                mine += ["" if mine else None, "(This part of the report could not be made: %s.)" % type(e).__name__, ""]
                mine = [ln for ln in mine if ln is not None]
            out.extend(mine)
        return "\n".join(out).rstrip("\n") + "\n"

    # ---- the same counts as data ----
    def data(self):
        """What the Help tab of the INDX Suite interface draws [EL-DATA-016]: the counts of
        the INDX log's part of the report as plain values, of a fixed largest
        size (the DATA_ caps). Times are seconds since 1970, as the log has
        them. The numbers are the ones render() writes: both read the same
        lists. A part that fails is None and named in "failed"."""
        off, known = self._offset()
        out = {"v": DATA_VERSION, "from": self.first_at, "to": self.last_at, "lines": self.lines,
               "utc": off if known else None, "indx": self.info.get("indx") or (self.vers[-1][0] if self.vers else ""),
               "failed": []}
        try:
            v = self._view()
        except Exception:
            v = None
        for name, fn in (("stops", lambda: self._data_messages(self.stops, DATA_STOPS)),
                         ("errors", lambda: self._data_messages(self.errors, DATA_ERRORS)),
                         ("around", self._data_around),
                         ("parks", lambda: self._data_parks(v)),
                         ("tools", lambda: self._data_tools(v)),
                         ("prints", lambda: {"n": self.print_n, "results": dict(self.print_results)})):
            try:
                out[name] = fn()
            except Exception:
                out[name] = None
                out["failed"].append(name)
        return out

    @staticmethod
    def _data_messages(groups, show):
        rows = groups.newest()
        return {"rows": [{"n": e["n"], "first": e["first"], "last": e["last"], "text": _text(e["text"], DATA_TEXT),
                          "label": _text(e["label"], DATA_LABEL), "named": bool(e["named"]),
                          "tools": sorted(e["named"] or e["tools"])[:DATA_TOOLS]} for e in rows[:show]],
                "more": max(0, len(rows) - show), "more_lines": sum(e["n"] for e in rows[show:]),
                "dropped": groups.dropped}

    def _data_around(self):
        """The lines around the last stop notification, or with no stop in
        the log around the newest error line."""
        for slot, what in (("around_stop", "stop"), ("around_error", "error")):
            a = getattr(self, slot)
            if a is None or a["at"] is None:
                continue
            before = [r for r in a["before"] if r[0] is not None and a["at"] - AROUND_BEFORE_S <= r[0] <= a["at"]]
            rows = [(r, "") for r in before[-DATA_AROUND:]] + [(a["row"], ">")] + [(r, "") for r in a["after"][:DATA_AROUND // 2]]
            return {"what": what, "at": a["at"],
                    "rows": [[at, kind[:12], tool, _text(text + ((" (" + detail + ")") if detail else ""), DATA_TEXT), mark]
                             for (at, kind, level, tool, text, detail), mark in rows]}
        return None

    @staticmethod
    def _park_nums(sel):
        """_park_row's numbers: parks, no stop, not released, stop found,
        the latch stop's median, smallest and largest (mm)."""
        ls = [p[6] for p, f in sel if p[6] is not None]
        r2 = (lambda x: None if x is None else round(x, 2))
        return [len(sel), sum(f for p, f in sel), sum(1 for p, f in sel if p[2] == 0), len(ls),
                r2(_median(ls)), r2(min(ls)) if ls else None, r2(max(ls)) if ls else None]

    def _data_parks(self, v):
        if v is None or v["w0"] is None:
            return None
        parks, rows = v["parks"], []
        for lo, hi, name in STAY_BINS + ((None, None, "not recorded"),):
            sel = [(p, f) for p, f in parks
                   if (p[5] is None if lo is None else (p[5] is not None and p[5] >= lo and (hi is None or p[5] < hi)))]
            if not sel and lo is None:
                continue
            rows.append([name] + self._park_nums(sel))
        rows.append(["all"] + self._park_nums(parks))
        return {"from": v["w0"], "rows": rows, "older": len(v["old_parks"]), "pickups": len(v["pickups"])}

    def _data_tools(self, v):
        if v is None or v["w0"] is None:
            return []
        parks, pickups = v["parks"], v["pickups"]
        tools = sorted(set(p[1] for p, f in parks) | set(p[1] for p in pickups))
        rows = []
        for t in [t for t in tools if t is not None and t >= 0][:DATA_TOOLS]:
            pu = [p for p in pickups if p[1] == t]
            rows.append([t] + self._park_nums([(p, f) for p, f in parks if p[1] == t])
                        + [len(pu), sum(1 for p in pu if not p[2]), sum(1 for p in pu if p[3])])
        return rows

    def brief(self, most=BRIEF_MAX):
        """The report in a few lines, to paste where help is asked for: the
        newest stops and error lines with their counts, and the tools whose
        park or pickup records count a failure. The same lists and the same
        wording as render(); at most `most` characters."""
        lines = ["INDX support report, short: counted from the printer's INDX log by fixed rules. No cause, no advice."]
        head = []
        indx = self.info.get("indx") or (self.vers[-1][0] if self.vers else "")
        if indx:
            head.append("INDX Suite %s" % indx)
        if self.first_at is not None:
            head.append("log from %s to %s" % (self._when(self.first_at), self._when(self.last_at)))
        head.append("%d print%s" % (self.print_n, "" if self.print_n == 1 else "s"))
        lines.append(", ".join(head) + ". Times are %s." % self._clock_name())
        for title, groups, show, none in (("Stops", self.stops, BRIEF_STOPS, "No stop notification in the log."),
                                          ("Error lines", self.errors, BRIEF_ERRORS, "")):
            rows = groups.newest()
            if not rows:
                if none:
                    lines.append(none)
                continue
            lines.append("%s, newest first:" % title)
            for e in rows[:show]:
                tools = ("names " + " ".join("T%d" % t for t in sorted(e["named"]))) if e["named"] else (
                    ("on the head " + " ".join("T%d" % t for t in sorted(e["tools"]))) if e["tools"] else "")
                when = self._when(e["last"]) if e["n"] == 1 else "%s (first %s)" % (self._when(e["last"]), self._when(e["first"]))
                lines.append(("%dx  %s  %s" % (e["n"], when, tools)).rstrip())
                lines.append("    " + (("[%s] " % _text(e["label"], DATA_LABEL)) if e["label"] else "") + _text(e["text"], BRIEF_TEXT))
            if len(rows) > show:
                lines.append("and %d more different message%s" % (len(rows) - show, "" if len(rows) - show == 1 else "s"))
        try:
            v = self._view()
        except Exception:
            v = None
        if v is not None and v["w0"] is not None:
            odd = []
            for row in self._data_tools(v):
                t, n, nostop, notrel, _found, _med, _lo, _hi, pu, notseat, _short = row
                if nostop or notrel or notseat:
                    odd.append("T%d: %d park%s (%d with no latch stop found, %d not released), %d pickup%s (%d not seated)" % (
                        t, n, "" if n == 1 else "s", nostop, notrel, pu, "" if pu == 1 else "s", notseat))
            if odd:
                lines.append("Tools whose records count a failure, since %s:" % self._when(v["w0"]))
                lines.extend(odd[:BRIEF_TOOLS])
                if len(odd) > BRIEF_TOOLS:
                    lines.append("and %d more tool%s" % (len(odd) - BRIEF_TOOLS, "" if len(odd) - BRIEF_TOOLS == 1 else "s"))
        text = "\n".join(lines)
        if len(text) > most:
            kept = text[:most - 4].rsplit("\n", 1)[0].split("\n")
            if len(kept) > 1 and re.match(r"\d+x  ", kept[-1]):
                kept.pop()                # a count is not left without its message
            text = "\n".join(kept) + "\n..."
        return text + "\n"

    @staticmethod
    def _block(out, lines):
        out.append("```")
        out.extend(lines)
        out.append("```")
        out.append("")

    @staticmethod
    def _para(out, text):
        out.extend(textwrap.wrap(text, WRAP))
        out.append("")

    def _head(self, out):
        out.append("# INDX Support Report")
        out.append("")
        made = (" The bundle was made %s." % self.info["when"]) if self.info.get("when") else ""
        self._para(out, "What the logs in this support bundle say, counted and sorted by fixed rules.%s "
                        "It gives no cause and no advice, and it can miss what its rules do not look for: "
                        "the files next to it are the source, and every number here can be checked "
                        "against them." % made)
        self._para(out, DISCLAIMER)
        self._para(out, "A stop is a safety check doing its work. Find what it names. Do not turn the check off.")
        self._para(out, "Times are %s." % self._clock_name())

    def _glance(self, out, saved, v):
        out.append("## At a Glance")
        out.append("")
        rows = []
        indx = self.info.get("indx") or (self.vers[-1][0] if self.vers else "")
        if indx:
            rows.append(("INDX Suite", indx))
        klipper = self.info.get("klipper") or self.klipper_ver or (
            self.settings.get("klipper", "") if isinstance(self.settings, dict) else "")
        if klipper:
            rows.append(("Klipper", _text(klipper, 80)))
        iid = self.info.get("id") or (sorted(self.ids)[0] if len(self.ids) == 1 else "")
        if iid:
            rows.append(("Install id", iid))
        if len(self.ids) > 1:
            # INDX makes a new id when its saved variables start over
            rows.append(("" if iid else "Install id",
                         "the log's lines carry %d%s install ids (a new one is made when the saved variables start over)"
                         % (len(self.ids), " or more" if self.ids_more else "")))
        n_tools = _int(saved.get("tool_count"), self.tools_n)
        if n_tools is not None:
            rows.append(("Tools", str(n_tools)))
        if isinstance(saved.get("tc_mode"), str):
            rows.append(("Tool change mode", _text(saved["tc_mode"], 20)))
        tc = _int(saved.get("toolchange_count"), self.tc_total)
        if tc is not None:
            rows.append(("Tool changes so far", str(tc)))
        if self.setup is not None:
            s = self.setup[1]
            rows.append(("Setup", "%s of %s steps done" % (_g(s.get("done")) or "?", _g(s.get("total")) or "?")))
        if self.first_at is not None:
            rows.append(("The INDX log covers", "%s to %s" % (self._when(self.first_at), self._when(self.last_at))))
        rows.append(("", "%d line%s, %d Klipper start%s, %d print%s" % (
            self.lines, "" if self.lines == 1 else "s", self.starts, "" if self.starts == 1 else "s",
            self.print_n, "" if self.print_n == 1 else "s")))
        if v["w0"] is not None:
            rows.append(("Park and pickup records", "%d park%s and %d pickup%s, from %s" % (
                len(v["parks"]), "" if len(v["parks"]) == 1 else "s", len(v["pickups"]),
                "" if len(v["pickups"]) == 1 else "s", self._when(v["w0"]))))
        if v["old_parks"] or v["old_pickups"]:
            rows.append(("" if v["w0"] is not None else "Park and pickup records",
                         "%d failed park%s and %d failed pickup%s %s" % (
                             len(v["old_parks"]), "" if len(v["old_parks"]) == 1 else "s", len(v["old_pickups"]),
                             "" if len(v["old_pickups"]) == 1 else "s",
                             "from before that" if v["w0"] is not None else "(no ordinary record in the log)")))
        if self.kept_new:
            rows.append(("Kept copies add", "%d older stop, warning, error and shutdown line%s, back to %s" % (
                self.kept_new, "" if self.kept_new == 1 else "s", self._when(self.kept_first))))
        if self.kept_blind and self.kept_lines:
            rows.append(("Kept copies not counted", "the log has more lines than this report can tell copies from (%d)" % MAX_SEEN))
        if self.untimed:
            rows.append(("Records without a time", "%d park or pickup record%s, not counted" % (
                self.untimed, "" if self.untimed == 1 else "s")))
        if self.cut_bytes:
            rows.append(("Left out of the log", "%d kB (the bundle takes the log's newest part)" % (self.cut_bytes // 1024 + 1)))
        if self.rollup_prints:
            rows.append(("Older prints", "%d more, kept as sums per month" % self.rollup_prints))
        if self.bad:
            rows.append(("Lines not read", "%d (not a log line INDX writes)" % self.bad))
        if self.records_cut:
            rows.append(("Records not counted", "%d (more than the %d of a kind this report reads)" % (self.records_cut, MAX_RECORDS)))
        if len(self.vers) > 1:
            for i, (ver, at) in enumerate(self.vers[-6:]):
                rows.append(("INDX versions in the log" if i == 0 else "", "%s from %s" % (ver, self._when(at))))
        if self.mem_min is not None:
            rows.append(("Least free memory in a print", "%s MB%s" % (
                _g(self.mem_min), (" of %s MB" % _g(self.mem_total)) if self.mem_total else "")))
        if self.stalls:
            rows.append(("Klipper stalls logged", "%d%s" % (
                self.stalls, (", the longest %s s" % _g(self.stall_max)) if self.stall_max is not None else "")))
        w = max(len(k) for k, v in rows) if rows else 0
        self._block(out, ["%s  %s" % (k.ljust(w), v) for k, v in rows] or ["(nothing to show)"])

    def _stands_out(self, out, v):
        out.append("## What Stands Out")
        out.append("")
        items = []
        if self.prints:
            start, end, res, tcs = self.prints[-1]
            what, last = self._print_last(start, end)
            if res != "complete" and last:
                items.append("The last print in the log (%s) ended %s. The last %s in it: %s" % (
                    self._when(start), res, what, last))
            elif res != "complete":
                items.append("The last print in the log (%s) ended %s." % (self._when(start), res))
        top = [e for e in self.stops.newest() if e["n"] >= 2]
        if top:
            e = max(top, key=lambda e: (e["n"], e["last"] or 0))
            items.append("One stop came %d times, from %s to %s: %s" % (
                e["n"], self._when(e["first"]), self._when(e["last"]), _text(e["text"], 160)))
        parks, loose = v["parks"], v["loose"]
        n_flag = sum(f for p, f in parks)
        if n_flag or loose:
            stay = [(p[5], f) for p, f in parks if p[5] is not None]
            lo_n = sum(1 for st, f in stay if st >= LONG_STAY_S)
            lo_f = sum(1 for st, f in stay if st >= LONG_STAY_S and f)
            sh_n = sum(1 for st, f in stay if st < LONG_STAY_S)
            sh_f = sum(1 for st, f in stay if st < LONG_STAY_S and f)
            txt = []
            if n_flag:
                txt.append("%d of the %d park%s counted had a latch homing that found no stop: %d of the %d "
                           "park%s after %d minutes or more on the head, %d of the %d after a shorter stay." % (
                               n_flag, len(parks), "" if len(parks) == 1 else "s", lo_f, lo_n,
                               "" if lo_n == 1 else "s", LONG_STAY_S // 60, sh_f, sh_n))
                if n_flag - lo_f - sh_f:
                    txt.append("%d more had no time on the head recorded." % (n_flag - lo_f - sh_f))
            if loose:
                txt.append("%d %slatch homing%s found no stop with no park record after %s (see Parks by "
                           "Time on the Head)." % (len(loose), "more " if n_flag else "",
                                                   "" if len(loose) == 1 else "s", "it" if len(loose) == 1 else "them"))
            items.append(" ".join(txt))
        bad_park = sum(1 for p, f in parks if p[2] == 0)
        if bad_park:
            items.append("%d of the %d park%s counted ended with the tool not confirmed released." % (
                bad_park, len(parks), "" if len(parks) == 1 else "s"))
        if self.park_odd:
            items.append("Parks that passed but look as if the tool stayed on the head or the load cell shifted (odd in the log): %d." % self.park_odd)
        if self.park_stops:
            items.append("%d park%s stopped by the check after it (the tool may have hung on the head, or the latch "
                         "clamped one again)." % (self.park_stops, " was" if self.park_stops == 1 else "s were"))
        late = self._late_docks()
        some = [r for r in late if r[1] >= LATE_HEAD_N]
        many = [r for r in late if r[1] >= LATE_WARN_N]
        if many:
            items.append("The latch stop came late in many of the last parks: %s. The stop is one point in the head, the "
                         "same for every dock: %s." % (
                             ", ".join("T%d %d of %d" % r for r in (some if len(some) >= LATE_HEAD_DOCKS else many)[:SHOW_TOOLS]),
                             "late at %d docks points at the head" % len(some) if len(some) >= LATE_HEAD_DOCKS
                             else "late at one dock points at that dock's magnet or its tool"))
        bad_pick = sum(1 for p in v["pickups"] if not p[2])
        if bad_pick:
            items.append("%d of the %d pickup%s counted did not seat the tool." % (
                bad_pick, len(v["pickups"]), "" if len(v["pickups"]) == 1 else "s"))
        if self.shutdown_n:
            last = max(self.shutdowns, key=lambda s: s[0] or 0)
            items.append("Klipper shut down %d time%s in this log. The newest (%s): %s" % (
                self.shutdown_n, "" if self.shutdown_n == 1 else "s", self._when(last[0]), _text(last[2], 160)))
        if self.setup is not None:
            steps = self.setup[1].get("steps") or {}
            open_ = sorted(k for k, v in steps.items() if v in ("redo", "stop"))
            if open_:
                items.append("Setup steps marked to do again or stopped: %s." % ", ".join(_text(k, 20) for k in open_[:12]))
        if len(self.vers) > 1:
            items.append("The INDX version changed %d time%s inside this log: lines from before a change may "
                         "describe something it changed." % (len(self.vers) - 1, "" if len(self.vers) == 2 else "s"))
        if self.stalls:
            items.append("Klipper's main loop stalled %d time%s%s." % (
                self.stalls, "" if self.stalls == 1 else "s",
                (", the longest %s s" % _g(self.stall_max)) if self.stall_max is not None else ""))
        if not items:
            self._para(out, "Nothing by this report's rules. That is not a clean bill of health: the rules "
                            "only count what is listed under How This Report Is Made.")
            return
        lines = []
        for i, it in enumerate(items):
            lines.extend(textwrap.wrap("%d. %s" % (i + 1, it), WRAP, subsequent_indent="   "))
        self._block(out, lines)

    def _print_last(self, start, end):
        """The last stop notification the log has between a print's start and
        PRINT_AFTER_S after its end, or else the last error line there."""
        if start is None or end is None:
            return "", ""
        for want, what in ((1, "stop"), (0, "error line")):
            for at, stop, text in reversed(self.marks):
                if stop == want and start <= at <= end + PRINT_AFTER_S:
                    return what, text
        return "", ""

    def _messages(self, out, title, groups, show, intro, none):
        rows = groups.newest()
        if not rows and none is None:
            return
        out.append("## " + title)
        out.append("")
        if not rows:
            self._para(out, none)
            return
        self._para(out, intro + " Newest first, each with how often it came, when (the newest, and the "
                                "first), and the tools its lines name; where they name none, the tool that "
                                "was on the head. The log writes the same message at most once in %d "
                                "minutes, so a count is the least it can be." % QUIET_MIN)
        lines = []
        for e in rows[:show]:
            tools = ("names " + " ".join("T%d" % t for t in sorted(e["named"]))) if e["named"] else (
                ("on the head " + " ".join("T%d" % t for t in sorted(e["tools"]))) if e["tools"] else "")
            when = self._when(e["last"]) if e["n"] == 1 else "%s (first %s)" % (self._when(e["last"]), self._when(e["first"]))
            lines.append(("%dx  %s  %s" % (e["n"], when, tools)).rstrip())
            label = ("[%s] " % e["label"]) if e["label"] else ""
            lines.extend(textwrap.wrap(label + e["text"], WRAP - 4, initial_indent="    ", subsequent_indent="    "))
        more = len(rows) - show
        if more > 0:
            n = sum(e["n"] for e in rows[show:])
            lines.append("and %d more different message%s, %d line%s in all" % (
                more, "" if more == 1 else "s", n, "" if n == 1 else "s"))
        if groups.dropped:
            lines.append("and %d more line%s of yet other messages (the report keeps %d different ones apart)" % (
                groups.dropped, "" if groups.dropped == 1 else "s", MAX_GROUPS))
        self._block(out, lines)

    def _around(self, out):
        shown = None
        for slot, title, what in (("around_stop", "Around the Last Stop", "the last stop notification"),
                                  ("around_error", "Around the Newest Error Line", "the newest error line")):
            a = getattr(self, slot)
            if a is None or a["at"] is None:
                continue
            if shown is not None and a["at"] <= shown + AROUND_AFTER_S:
                continue                # not newer than the stop shown above
            shown = a["at"]
            out.append("## " + title)
            out.append("")
            self._para(out, "The log's lines from %d s before %s to %d s after it, as they were written "
                            "(indx_log.jsonl; at most %d lines before and %d after). The line itself is marked "
                            "with >. The tool is the one on the head when the line was written." % (
                                AROUND_BEFORE_S, what, AROUND_AFTER_S, AROUND_ROWS, AROUND_ROWS // 2))
            rows = [r for r in a["before"] if r[0] is not None and a["at"] - AROUND_BEFORE_S <= r[0] <= a["at"]]
            rows = [(r, "") for r in rows] + [(a["row"], ">")] + [(r, "") for r in a["after"]]
            lines = []
            for r, mark in rows:
                at, kind, level, tool, text, detail = r
                lead = "%1s %s  %-12s %-4s" % (mark, self._when(at, True)[11:], kind[:12], ("T%d" % tool) if tool >= 0 else "")
                body = text + ((" (" + detail + ")") if detail else "")
                wrapped = textwrap.wrap(body, WRAP - len(lead) - 1) or [""]
                lines.append(lead + " " + wrapped[0])
                lines.extend(" " * (len(lead) + 1) + w for w in wrapped[1:])
            self._block(out, ["%s" % self._when(a["at"])[:10]] + lines)

    def _parks(self, out, v):
        parks, loose = v["parks"], v["loose"]
        if not (self.parks or self.nostop):
            return
        out.append("## Parks by Time on the Head")
        out.append("")
        if v.get("failed"):
            self._para(out, "(The park and pickup records could not be counted: %s. No table of them is in "
                            "this report, and no count of them under At a Glance or What Stands Out.)" % v["failed"])
            return
        old_flag = sum(f for p, f in v["old_parks"])
        if v["w0"] is None:
            self._para(out, "The log has no ordinary park or pickup record to count from: %d failed park "
                            "record%s (%d with a latch homing that found no stop) and %d more latch "
                            "homing%s that found no stop." % (
                                len(v["old_parks"]), "" if len(v["old_parks"]) == 1 else "s", old_flag,
                                len(v["old_loose"]), "" if len(v["old_loose"]) == 1 else "s"))
            return
        self._para(out, "One row per park record from %s on, by how long the tool had been on the head "
                        "(from its lock; from its seat check in older logs). That is the oldest ordinary park or pickup record the log still has: it "
                        "keeps failures longer than the ordinary records of their days, so older ones are "
                        "counted apart below. No stop: the park's latch homing in the dock found no stop. "
                        "Not released: the park check could not confirm the tool left the head (ok 0). Late: "
                        "the stop was late for the one band every dock shares, or not found on the first try (not "
                        "in older logs). Stop "
                        "found: the parks whose record has a latch stop, then how far into its search the "
                        "homing found it (the median, and the smallest and largest)." % self._when(v["w0"]))
        # [EL-TC-150] the current every latch move runs at, once: the
        # configured _INDX_CONSTANTS run_current, or the INDX Suite interface's value
        macros = self.settings.get("indx_macros") if isinstance(self.settings, dict) else None
        cfg = (macros.get("_indx_constants") or {}).get("run_current") if isinstance(macros, dict) else None
        ov = self._saved().get("indx_settings")
        pg = ov.get("_INDX_CONSTANTS.run_current") if isinstance(ov, dict) else None
        cur = _num(pg) if _num(pg) is not None else _num(cfg if not isinstance(cfg, str) else _num_text(cfg))
        if cur is not None:
            self._para(out, "The latch moves, the unlock among them, run at %s A (run_current in _INDX_CONSTANTS%s)." % (
                _g(cur), ", saved from the INDX Suite interface" if _num(pg) is not None else ""))
        rows = []
        for lo, hi, name in STAY_BINS + ((None, None, "not recorded"),):
            sel = [(p, f) for p, f in parks
                   if (p[5] is None if lo is None else (p[5] is not None and p[5] >= lo and (hi is None or p[5] < hi)))]
            if not sel and lo is None:
                continue
            rows.append(self._park_row(name, sel))
        rows.append(self._park_row("all", parks))
        self._block(out, table(("Time on the head", "Parks", "No stop", "Not released", "Stop found", "Median mm", "Range mm", "Late"),
                               rows, right=(1, 2, 3, 4, 5, 7)))
        if any(not sure for at, tool, sure in self.nostop):
            self._para(out, "For some of these homings the log has only the console line, not a "
                            "latch_nostop event (INDX versions from before that event write no other mark). "
                            "The log writes that line at most once in %d minutes: a second park with no stop "
                            "inside that time is then not marked, so No stop is the least it can be." % QUIET_MIN)
        if v["old_parks"] or v["old_loose"]:
            self._para(out, "Older than %s and not in the table: %d failed park record%s (%d with a latch "
                            "homing that found no stop) and %d more latch homing%s that found no stop." % (
                                self._when(v["w0"]), len(v["old_parks"]), "" if len(v["old_parks"]) == 1 else "s",
                                old_flag, len(v["old_loose"]), "" if len(v["old_loose"]) == 1 else "s"))
        if loose:
            self._para(out, "%d latch homing%s found no stop with no park record of the same tool in the %d s "
                            "after: no park record was written, or the homing was not a park's. Not in the "
                            "table%s:" % (
                                len(loose), "" if len(loose) == 1 else "s", NOSTOP_JOIN_S,
                                ", the newest 12" if len(loose) > 12 else ""))
            lines = []
            for at, tool, sure in loose[-12:]:
                since = None
                for p in reversed(v["pickups"]):
                    if p[1] == tool and p[0] is not None and p[0] <= at:
                        since = at - p[0]
                        break
                lines.append("%s  %-4s %s" % (self._when(at), ("T%d" % tool) if tool >= 0 else "", (
                    "%d s after this tool's last pickup record" % since) if since is not None else "no pickup record of this tool before it"))
            self._block(out, lines)

    @staticmethod
    def _park_row(name, sel):
        ls = [p[6] for p, f in sel if p[6] is not None]
        return (name, len(sel), sum(f for p, f in sel), sum(1 for p, f in sel if p[2] == 0), len(ls),
                _f(_median(ls)), ("%s to %s" % (_f(min(ls)), _f(max(ls)))) if ls else "",
                sum(p[7] for p, f in sel))

    def _tools(self, out, v, saved):
        parks, pickups = v["parks"], v["pickups"]
        tools = sorted(set(p[1] for p, f in parks) | set(p[1] for p in pickups))
        tools = [t for t in tools if t is not None and t >= 0][:SHOW_TOOLS]
        if not tools:
            return
        out.append("## Tools")
        out.append("")
        self._para(out, "Per tool, from the same park and pickup records as the table above. Material and "
                        "nozzle are what is saved for the dock now. Median and range: the latch stop of its "
                        "parks, in mm. Not seated: the pickup's seat check failed. Lock short: the lock "
                        "stopped before its target (the log's short).")
        rows = []
        for t in tools:
            pk = [(p, f) for p, f in parks if p[1] == t]
            pu = [p for p in pickups if p[1] == t]
            row = self._park_row("T%d" % t, pk)
            noz = saved.get("t%d_nozzle" % t)
            rows.append((row[0], _text(saved.get("t%d_material" % t) or "", 14),
                         _text(_g(noz) if _num(noz) is not None else (noz or ""), 12),
                         row[1], row[2], row[3], row[5], row[6], row[7],
                         len(pu), sum(1 for p in pu if not p[2]), sum(1 for p in pu if p[3])))
        self._block(out, table(("Tool", "Material", "Nozzle", "Parks", "No stop", "Not released", "Median mm", "Range mm",
                                "Late", "Pickups", "Not seated", "Lock short"), rows, right=(3, 4, 5, 6, 8, 9, 10, 11)))

    def _held(self, out):
        rows = [("T%d" % t, h[0], h[1], _g(round(h[2])) if h[1] else "")
                for t, h in sorted(self.held.items()) if h[0] or h[1]]
        if not rows:
            return
        out.append("## Clog Watch: Drops Held Back")
        out.append("")
        self._para(out, "Force drops the clog watch saw but did not count as a sign of skipping, summed over the "
                        "print lines in the log. Below rest: the peak was at or below the resting force (the "
                        "nozzle on the print, a retraction). Settling: in the first 6 s of extrusion after a "
                        "pickup in a print (in logs written before that: the first 3 s after a pickup whose lock "
                        "stopped short of the release), where the melt that cooled in the dock builds pressure "
                        "again. Highest peak: the largest of the settling ones, in g; "
                        "one near the skip level is worth a look at that tool's extruder.")
        self._block(out, table(("Tool", "Below rest", "Settling", "Highest peak g"), rows, right=(1, 2, 3)))

    def _flow_fil(self, out):
        tools = sorted(set(self.flow) | set(self.fil))
        if not tools:
            return
        out.append("## Flow Check and Heater Model per Tool")
        out.append("")
        self._para(out, "Flow checks: PRIME_CLEAN's checks that the tool extrudes, with how many failed and their "
                        "tries in all. Lowest pass: the smallest peak in g that passed. Idle noise: the largest "
                        "reading with the extruder still before a check, in g. Heat capacity (J/g/K) and density "
                        "(g/cm3): what the heater's model ran with for the tool in the newest print that has them. "
                        "Saved: the tool has measured values of its own; no means it ran with what the model had. "
                        "Varied: the values changed between its visits in that print.")
        rows = []
        for t in tools:
            f = self.flow.get(t) or [0, 0, 0, None, None]
            m = self.fil.get(t)
            rows.append(("T%d" % t, f[0] or "", f[1] if f[0] else "", f[2] if f[0] else "",
                         _g(f[3]) if f[3] is not None else "", _g(f[4]) if f[4] is not None else "",
                         ("%.3f" % m[1]) if m else "", ("%.3f" % m[2]) if m else "",
                         ("yes" if m[3] else "no") if m else "", ("yes" if m[4] else "") if m else ""))
        self._block(out, table(("Tool", "Flow checks", "Failed", "Tries", "Lowest pass g", "Idle noise g",
                                "Heat capacity", "Density", "Saved", "Varied"), rows, right=(1, 2, 3, 4, 5, 6, 7)))

    def _prints(self, out):
        if not self.prints:
            return
        out.append("## Prints")
        out.append("")
        res = ", ".join("%d %s" % (n, k) for k, n in sorted(self.print_results.items(), key=lambda kv: (-kv[1], kv[0])))
        self._para(out, "%d print%s in the log: %s. The newest %d, newest first. Under a print: the last stop "
                        "notification the log has between its start and %d s after its end, or else the "
                        "last error line there. A print that completed can have one too.%s" % (
                            self.print_n, "" if self.print_n == 1 else "s", res, len(self.prints), PRINT_AFTER_S,
                            (" The report looks among the log's newest %d stop and error lines." % MAX_MARKS)
                            if len(self.marks) >= MAX_MARKS else ""))
        lines = []
        for start, end, r, tcs in list(self.prints)[::-1]:
            length = _dur(end - start) if start is not None and end is not None else ""
            changes = ("%d tool change%s" % (tcs, "" if tcs == 1 else "s")) if tcs is not None else ""
            lines.append(("%s  %-9s %-10s %s" % (self._when(start), length, r, changes)).rstrip())
            what, last = self._print_last(start, end)
            if last:
                lines.extend(textwrap.wrap("%s: %s" % (what, last), WRAP - 4, initial_indent="    ", subsequent_indent="    "))
        self._block(out, lines)

    def _setup_part(self, out):
        if self.setup is None and not self.step_errors:
            return
        out.append("## Setup")
        out.append("")
        if self.setup is not None:
            s = self.setup[1]
            steps = s.get("steps") or {}
            by = collections.defaultdict(list)
            for k, v in steps.items():
                by[_text(v, 12)].append(_text(k, 20))
            self._para(out, "The newest setup state in the log (%s): %s of the %s setup steps done. "
                            "The checks behind the steps, by their state:" % (
                                self._when(self.setup[0]), _g(s.get("done")) or "?", _g(s.get("total")) or "?"))
            order = ["stop", "redo", "todo", "info", "ok"]
            lines = []
            for st in order + sorted(set(by) - set(order)):
                if by.get(st):
                    lines.extend(textwrap.wrap("%-5s %s" % (st, ", ".join(sorted(by[st]))), WRAP, subsequent_indent=" " * 6))
            self._block(out, lines or ["(no steps recorded)"])
        if self.step_errors:
            self._para(out, "The newest setup steps that ended with an error (%d setup step%s in the log):" % (
                self.steps, "" if self.steps == 1 else "s"))
            lines = []
            for start, step, err, n in list(self.step_errors)[::-1]:
                lines.append("%s  %s%s" % (self._when(start), step, (" (%d errors)" % n) if n > 1 else ""))
                lines.extend(textwrap.wrap(err, WRAP - 4, initial_indent="    ", subsequent_indent="    "))
            self._block(out, lines)

    def _overrides(self, out, saved):
        ov = saved.get("indx_settings")
        if not isinstance(ov, dict) or not ov:
            return
        macros = self.settings.get("indx_macros") if isinstance(self.settings, dict) else None
        macros = macros if isinstance(macros, dict) else {}
        out.append("## Settings Changed on the INDX Suite Interface")
        out.append("")
        self._para(out, "The settings saved from the INDX Suite interface (indx_settings in settings.json), each with "
                        "the value the config files give the same setting. Changes made by editing the "
                        "config files themselves are not listed: the bundle has no copy of the files as shipped.")
        rows = []
        for k in sorted(ov, key=str)[:SHOW_OVERRIDES]:
            macro, _, var = str(k).partition(".")
            sec = macros.get(macro.lower())
            cfg = sec.get(var) if isinstance(sec, dict) and var in sec else None
            rows.append((_text(k, 60), _text(self._value(ov[k]), 40),
                         _text(self._value(cfg), 40) if cfg is not None else "(not in the snapshot)"))
        lines = table(("Setting", "Saved from the INDX Suite interface", "In the config files"), rows)
        if len(ov) > SHOW_OVERRIDES:
            lines.append("and %d more" % (len(ov) - SHOW_OVERRIDES))
        self._block(out, lines)

    @staticmethod
    def _value(v):
        """A setting's value as the config writes it: True, 10.0, a word without its quotes."""
        if isinstance(v, str):
            v = v.strip()
            return v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'" else v
        if isinstance(v, (bool, int, float)) or v is None:
            return str(v)
        return json.dumps(v, default=str)

    def _klipper(self, out):
        if not self.k_lines and not self.shutdown_n:
            return
        out.append("## Klipper")
        out.append("")
        if self.shutdown_n:
            shown = sorted(self.shutdowns, key=lambda s: -(s[0] or 0))[:SHOW_SHUTDOWNS]
            self._para(out, "Shutdowns in the INDX log (%s), newest first, with the print state at that moment:" % (
                "%d" % self.shutdown_n if len(shown) >= self.shutdown_n else "the newest %d of %d" % (len(shown), self.shutdown_n)))
            lines = []
            for at, state, text in shown:
                lines.append(("%s  %s" % (self._when(at), state)).rstrip())
                lines.extend(textwrap.wrap(text, WRAP - 4, initial_indent="    ", subsequent_indent="    "))
            self._block(out, lines)
        if not self.k_lines:
            self._para(out, "No klippy.log in this bundle.")
            return
        rows = [("Lines read", str(self.k_lines)), ("Klipper starts", str(self.k_starts)),
                ("Shutdowns", str(self.k_shut.lines)), ("Tracebacks", str(self.k_tracebacks.lines))]
        if self.k_eagain:
            rows.append(("Busy terminal writes (BlockingIOError, Errno 11), not counted as tracebacks", str(self.k_eagain)))
        for k in sorted(self.k_connect):
            rows.append(('Lines with "%s"' % k, str(self.k_connect[k])))
        if self.k_host.get("git"):
            rows.append(("Klipper on the host", self.k_host["git"]))
        for name, ver in self.k_mcus.items():
            rows.append(("Firmware on MCU %s" % _text(name, 30), ver))
        if self.k_host.get("python"):
            rows.append(("Python", self.k_host["python"]))
        if self.k_host.get("cpu"):
            rows.append(("CPU", self.k_host["cpu"]))
        w = max(len(k) for k, v in rows)
        self._para(out, "From klippy.log as it is in this bundle (%s, thinned as README.txt says):" % (
            "the current log file" if not self.k_earlier else "the current log file with %d earlier one%s in front of it" % (
                self.k_earlier, "" if self.k_earlier == 1 else "s")))
        self._block(out, ["%s  %s" % (k.ljust(w), v) for k, v in rows])
        if self.k_shut.g:
            self._para(out, "Shutdown reasons in klippy.log:")
            self._block(out, self._counted(self.k_shut, SHOW_SHUTDOWNS))
        if self.k_tracebacks.g:
            self._para(out, "Tracebacks in klippy.log by the error they end with, each with its newest "
                            "wording (a chained traceback counts once for each of its parts). A CommandError "
                            "is how Klipper logs an error message a macro raised itself, an INDX stop among "
                            "them: when the INDX log still has that message, it is in the lists above.")
            self._block(out, self._counted(self.k_tracebacks, SHOW_TRACEBACKS, True))

    @staticmethod
    def _counted(groups, show, labelled=False):
        by = collections.OrderedDict()
        for e in sorted(groups.g.values(), key=lambda e: (-(e["last"] or 0), e["text"])):
            k = e["label"] if labelled else e["text"]
            b = by.setdefault(k, {"n": 0, "text": e["text"]})
            b["n"] += e["n"]
        rows = sorted(by.items(), key=lambda kv: (-kv[1]["n"], kv[0]))
        lines = []
        for k, b in rows[:show]:
            if labelled:
                lines.append("%dx  %s" % (b["n"], k))
                lines.extend(textwrap.wrap(b["text"], WRAP - 4, initial_indent="    ", subsequent_indent="    "))
            else:
                lines.extend(textwrap.wrap("%dx  %s" % (b["n"], k), WRAP, subsequent_indent="    "))
        if len(rows) > show:
            lines.append("and %d more" % (len(rows) - show))
        if groups.dropped:
            lines.append("and %d more line%s of yet other wordings (the report keeps %d different ones apart)" % (
                groups.dropped, "" if groups.dropped == 1 else "s", MAX_GROUPS))
        return lines

    def _how(self, out):
        out.append("## How This Report Is Made")
        out.append("")
        self._para(out, "By INDX on the printer when the bundle is made (report version %d), or later from "
                        "the bundle with indx_report.py on any computer. Nothing outside the bundle is in "
                        "it: the same bundle always gives the same report." % REPORT_VERSION)
        for it in (
            "Counts of parks, pickups and prints come from indx_log.jsonl alone. The log keeps itself "
            "small: it holds the newest lines, not the printer's whole life.",
            "Parks and pickups are counted from the oldest ordinary (ok) park or pickup record on. The "
            "log keeps a failed one longer than the ordinary ones of the same days, so an older failure "
            "has nothing to be held against and is counted apart.",
            "Stops, error lines, warnings and shutdowns also count the lines of indx_log_kept.jsonl "
            "that the log no longer has, so they can reach further back than the parks do.",
            "Messages are counted together when they differ only in their numbers.",
            "A park counts as no stop when the log has a latch_nostop event, or the console line "
            '"%s", at most %d s before the park record of the same tool. The console line alone can '
            "also come from a homing that was not a park's: without a park record it is listed apart." % (NOSTOP_TEXT, NOSTOP_JOIN_S),
            "What Stands Out lists, when there is one: the last print's end when it did not complete, a "
            "stop that came more than once, parks with no latch stop on either side of %d minutes on "
            "the head (a fixed line to count by, not a finding), parks not confirmed released, parks that passed with the odd mark, "
            "parks the check after them stopped, docks with many late latch stops in their last parks, pickups not seated, Klipper shutdowns, setup steps to do again, a change of INDX version inside the "
            "log, and Klipper stalls. Nothing else is looked for." % (LONG_STAY_S // 60),
            "It is made from the bundle's files after their redaction, which takes out file names, tool "
            "names and addresses (README.txt has the list), and it reads no feedback note.",
        ):
            out.extend(textwrap.wrap("- " + it, WRAP, subsequent_indent="  "))
        out.append("")
        self._para(out, "When you ask for help, post this report or the whole zip, and say what you saw at "
                        "the printer: the logs do not know what the tool or the print looked like.")


# ---- a bundle that already exists ----
RX_README = (("when", re.compile(r"^INDX support bundle, made (\d{4}-\d\d-\d\d \d\d:\d\d)")),
             ("klipper", re.compile(r"^Klipper: (.*)$")), ("indx", re.compile(r"^INDX: (.*)$")),
             ("install_id", re.compile(r"^Install id[^:]*: (.*)$")))
RX_README_CLOCK = re.compile(r"^Clock[^:]*: UTC([+-])(\d\d):(\d\d)\s*$")


class _Source(object):
    """The files of a bundle, from the zip or from its unpacked folder: read
    by name only, a line at a time, nothing unpacked and nothing run."""

    def __init__(self, path):
        self.path = path
        self.zf = None
        if os.path.isdir(path):
            return
        if not zipfile.is_zipfile(path):
            raise ValueError("%s is not a support bundle (a zip) or its unpacked folder" % path)
        self.zf = zipfile.ZipFile(path)
        self.names = {}
        for n in self.zf.namelist():
            self.names.setdefault(n.replace("\\", "/").rsplit("/", 1)[-1], n)

    def lines(self, name, most=READ_MAX):
        """The file's lines, at most `most` characters of them (a bundle's own
        files are far under it; a file that is not a bundle's stops there)."""
        if self.zf is None:
            p = os.path.join(self.path, name)
            if not os.path.isfile(p):
                return
            fh = io.open(p, encoding="utf-8", errors="replace")
        else:
            member = self.names.get(name)
            if member is None:
                return
            fh = io.TextIOWrapper(self.zf.open(member), encoding="utf-8", errors="replace")
        with fh:
            n = 0
            while True:
                ln = fh.readline(LINE_MAX)      # a longer line comes in pieces: it is no line of a bundle
                n += len(ln)
                if not ln or n > most:
                    return
                yield ln

    def close(self):
        if self.zf is not None:
            self.zf.close()


def report_of(path):
    """The report of an existing bundle (the zip, or its unpacked folder)."""
    src = _Source(path)
    try:
        rep = Report()
        info = {}
        for ln in src.lines("README.txt"):
            for key, rx in RX_README:
                m = rx.match(ln.strip())
                if m and key not in info:
                    info[key] = m.group(1).strip()
            m = RX_README_CLOCK.match(ln.strip())
            if m and rep.offset is None:
                rep.offset = (1 if m.group(1) == "+" else -1) * (int(m.group(2)) * 3600 + int(m.group(3)) * 60)
        rep.set_info(**info)
        for ln in src.lines("indx_log.jsonl"):
            rep.log_line(ln)
        for ln in src.lines("indx_log_kept.jsonl"):
            rep.log_line(ln, kept=True)
        for ln in src.lines("klippy.log"):
            rep.klippy_line(ln)
        try:
            rep.set_settings(json.loads("".join(src.lines("settings.json", SETTINGS_MAX)) or "null"))
        except Exception:               # no JSON, or nested deeper than Python reads
            pass
        return rep.render()
    finally:
        src.close()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    out = None
    if "-o" in argv:
        i = argv.index("-o")
        if i + 1 >= len(argv):
            sys.stderr.write("indx_report.py: -o needs a file name\n")
            return 2
        out = argv[i + 1]
        del argv[i:i + 2]
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        sys.stderr.write("The report of an INDX support bundle, from the bundle alone.\n"
                         "  python3 indx_report.py <indx_support_...zip or its unpacked folder> [-o REPORT.md]\n")
        return 2
    try:
        text = report_of(argv[0])
    except Exception as e:              # a file that is no bundle, a zip Python cannot read
        sys.stderr.write("indx_report.py: %s\n" % (e if isinstance(e, (OSError, ValueError)) and str(e)
                                                  else "this is not a bundle the report can read (%s)" % type(e).__name__))
        return 1
    if out:
        with io.open(out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    else:
        sys.stdout.buffer.write(text.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
