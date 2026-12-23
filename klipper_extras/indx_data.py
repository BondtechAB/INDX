# INDX print summary and support bundle (beta data).
#
# Nothing leaves the printer by itself. The data gathered here goes into
# INDX's own log on the printer, and out only in a bundle the user makes and
# sends. [EL-DATA-001]
#
# Loaded by indx_clog (the full install); no section of its own is needed.
# [indx_data] in printer.cfg takes the options below.
#
# PRINT SUMMARY: one compact JSON line per print in the INDX log
# (~/printer_data/logs/indx_log.jsonl, through indx_clog's writer thread),
# "type": "summary", with what indx_clog's "print" line does not hold. Both
# lines and the print's feedback share "ref" (print_ref in the feedback).
#   ref, start, end, result, secs (print_stats print_duration), filament_mm
#   keys + changes: one row per tool change, in the order of CHANGE_KEYS:
#     from, to          the tools
#     bucket_s          the prime bucket visit after the change (its marks,
#                       first to last; None without a visit)
#     drag_g, flow_g, purges   the bucket's eject drag and purge flow
#                       reading, the purges it took
#     frozen, short_mm  the lock met frozen filament (_INDX_LOCK_PAST), and
#                       how far short of its target the latch stayed
#     cool_from_c, cool_c, cool_s  the park cooling of the parked tool
#                       (_INDX_PARK_COOL.last): from, reached, seconds
#     refill_mm         the refill pushed back after a station visit (or
#                       INDX's own retraction), compensation included
#                       (_TC_INFILL last_refill)
#     spot              the infill spot return: 1 when the incoming tool's
#                       infill line was used, 0 when not (why in spot_why
#                       counts)
#   changes_cut: rows beyond max_changes (200) are counted, not kept
#   spot_why: why the infill spot was not used, counted
#   homes: the Z home touches the print added to z_touch_hist ([mm, bed C,
#     kind]), the last HOMES_MAX (6)
#   scanner: the scanner mesh of the print (the last INDX_SCANNER_MESH, from
#     _INDX_SCAN_MESH last: profile, bed temperature, reused, range) when one ran
#   host: the Klipper process (resident and peak MB, swap MB) and the host's
#     available memory (lowest seen, sampled every 30 s) and its total
#   stall: this print's host stalls from indx_clog's stall watch (n, max_s,
#     s; holds: its main loop holds from 0.05 s, binned, the longest with
#     when and what ran), else the session's from printer["indx_clog"].stalls;
#     left out when there are none
#   pellets: prime bucket pellets made in the print
#   refill_loss_mm3, park_cool_mode: the settings these ran with (the refill
#     loss in force at the end, a live INDX_REFILL_TUNE value included)
# Read from macro variables and status once a second while printing (every
# 5 s otherwise): no gcode, no move, no wait. [EL-DATA-002]
#
#   INDX_PRINT_SUMMARY   the last summary, in short, in the console
#
# SUPPORT BUNDLE: INDX_SUPPORT_BUNDLE writes one zip archive in
# ~/printer_data/logs/ (indx_support_<date>-<time>.zip; the INDX Suite interface offers
# it for download through Moonraker's logs root). It holds:
#   README.txt          what is in it and what was taken out
#   REPORT.md           one page of what the files below say, counted and
#                       sorted by fixed rules (indx_report.py): the stops and
#                       errors, the lines around the last stop, parks by time
#                       on the head, per tool, the prints, setup, the settings
#                       changed in the INDX Suite interface, Klipper's shutdowns and
#                       tracebacks. Made from the lines as they go into the
#                       zip, after the redaction [EL-DATA-015]
#   indx_log.jsonl      the INDX log (already without names, run through the
#                       redaction again)
#   indx_log_kept.jsonl copies of the errors, stops, print starts and
#                       settings lines a long print's rotation would have
#                       dropped (when there are any), redacted the same
#   indx_trends.json   the wear trends, tool names replaced by T<n>
#   settings.json       indx_clog's settings snapshot: the printer.cfg sections
#                       INDX reads (hardware, load cell, scanner, INDX
#                       sections), the INDX macro variables and page
#                       overrides, the saved INDX variables and calibration
#   klippy.log          the whole current log from its start, thinned: one
#                       Stats line in ten (and all of them in the 60 s before
#                       an error), the toolhead limit lines left out, each
#                       run counted on a line; tracebacks and error blocks
#                       whole; the newest config dump in full, earlier ones
#                       as one line each; at most 24 MB (see below); the end
#                       of the previous log file first when this one has
#                       fewer than klippy_kb (2048) kB of lines
#   moonraker.log       the last moonraker_kb (1024) kB
# Redaction, line by line: IP addresses (v4, v6), MAC addresses, URLs, host
# names (this host's own, and names under common network domains), tokens
# and API keys (key=value, "key": "value", Bearer, 32 hex digit keys,
# UUIDs), passwords, Wi-Fi names and keys (ssid, psk), e-mail addresses,
# serial device ids and CAN uuids, user names (/home/<user> becomes ~, the
# login name is replaced). Streamed a line at a time into the zip (never a
# whole log in memory), in a background thread, refused while a print runs
# and stopped (the partial zip removed) when a print starts or the printer
# begins to move while it is made (no heavy IO during prints), at most keep
# (3) bundles kept.
# Nothing is uploaded: the user decides where the file goes.
#
#   INDX_SUPPORT_BUNDLE [KLIPPY_KB=] [MOONRAKER_KB=]
#   (KLIPPY_KB: how many kB of earlier logs are added when the current one is
#   short)
#
#   [indx_data]
#   #max_changes: 200
#   #klippy_kb: 2048
#   #moonraker_kb: 1024
#   #keep: 3
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
import collections
import getpass
import gzip
import hashlib
import json
import logging
import os
import re
import socket
import tempfile
import threading
import time
import zipfile
import zlib

SUMMARY_VERSION = 1
CHANGE_KEYS = ("from", "to", "bucket_s", "drag_g", "flow_g", "purges", "frozen", "short_mm",
               "cool_from_c", "cool_c", "cool_s", "refill_mm", "spot")
MEM_EVERY = 30.0           # s between host memory samples during a print
HOMES_MAX = 6              # Z home touches kept per print
LOG_MAX_KB = 4096          # the INDX log's tail in a bundle (it keeps itself near 2 MB)
BUNDLE_WATCH_S = 0.5       # s between the reactor's checks for a print start while a bundle is made
# [EL-DATA-016] the report's counts for the Help tab of the INDX Suite interface
REPORT_FILE = "indx_report.json"
REPORT_FRESH_S = 30        # the interface's own call (QUIET=1) makes no new one sooner
REPORT_PAUSE_LINES = 50    # log lines between two throttle points of its thread
REPORT_STOPPED = "stopped because the printer got busy. It is counted again when the printer is idle."
BUNDLE_STOPPED = "stopped because a print started or the printer began to move. Make it again after the print."

# ---- redaction ----
_KEYS = (r"[\w.-]*(?:token|api[_-]?key|apikey|secret|passw\w*|passphrase|psk|ssid|bssid|wifi|wlan_?key|"
         r"auth\w*|cookie|session_?id|private_?key|access_?key|client_?id)[\w.-]*")
RX_KV = re.compile(r"""(?i)(["']?\b""" + _KEYS + r"""\b["']?\s*[:=]\s*)("[^"]*"|'[^']*'|[^\s,;}&\]]+)""")
# a line RX_KV can match has one of these words (each alternative of _KEYS
# holds one): the cheap search first, the full one only then (the bundle's
# klippy.log runs every kept line through the redaction)
RX_KV_WORD = re.compile(r"(?i)token|api[_-]?key|apikey|secret|passw|passphrase|psk|ssid|wifi|wlan_?key|auth|cookie|"
                        r"session_?id|private_?key|access_?key|client_?id")
RX_BEARER = re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}")
RX_URL = re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s\"'<>]+", re.I)
RX_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(\.[\w-]+)+\b")
RX_IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
RX_MAC = re.compile(r"\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b", re.I)
RX_IPV6 = re.compile(r"(?<![\w:])(?:(?:[0-9a-f]{1,4}:){3,7}[0-9a-f]{1,4}|[0-9a-f]{0,4}::(?:[0-9a-f]{1,4}:?){0,6})(?:%\w+)?(?![\w:])", re.I)
RX_UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
RX_HEX32 = re.compile(r"(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])", re.I)
RX_SERIAL = re.compile(r"(/dev/serial/by-(?:id|path)/)\S+")
RX_CANUUID = re.compile(r"(?i)(canbus_uuid\W{1,4})[0-9a-f]{6,}")
RX_HOST = re.compile(r"\b[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\.(?:local|lan|home|internal|localdomain|home\.arpa|"
                     r"com|net|org|io|se|de|uk|eu|us|cn|dev|app|cloud)\b", re.I)
RX_HOME = re.compile(r"/home/[^/\s\"']+")
# print and model file names (quoted, so a name with spaces goes whole; or a
# path without spaces) -> a code, salted with the install id like the
# feedback's file_hash, so lines about the same file still match
_FEXT = r"\.(?:gcode|bgcode|gco|3mf|stl|step|stp|obj)\b"
# [EL-DATA-007] inside a JSON line the quotes are \" (a backslash before each):
# the opening mark takes its backslash, so the closing mark matches and the
# whole name goes, not just the part after its last space
# [EL-DATA-011] an apostrophe inside a name no longer ends the part that goes
# (the words before it stayed in the output). The forms, in the order tried:
#   "..." or \"...\"   anything but the double quote, apostrophes included;
#   '...'             word-internal apostrophes (Anna's), and a possessive
#                     plural's (Annas' lid) when more of the name follows
#                     before the closing quote; the opening quote is not an
#                     apostrophe (no word character before it);
#   <prefix> <name>   after file, filename, printing, print, opened,
#                     selected, uploaded, loading or loaded (a space, a colon
#                     or an equals sign after it): the name with spaces, up
#                     to 8 words, none of , ; = : < > [ ] or a quote;
#   name.ext          one word, apostrophes between letters included.
# What cannot be told from ordinary text is left: an unquoted name with
# spaces and no prefix goes only from its last space (the words before it
# stay, as before), and a single quoted name with an apostrophe that is
# neither word-internal nor after an s (Rock 'n' roll.gcode) goes from its
# last space the same way. indx_clog.GCODE_FILE follows the same forms.
_FPRE = r"\b(?P<pre>(?:file|filename|printing|print|opened|selected|uploaded|loading|loaded)(?:: ?|=| ))"
# [EL-DATA-014] Moonraker's job and file lines name the print in clear, with
# spaces and dashes and no quotes ("Job Started: <name>", "Requesting Job
# Start, filename = <name>", "Processing Uploaded File: <name>"): after one of
# these marks the whole name up to its extension goes (no word limit), under the
# same code as the quoted forms. A Klipper "FILENAME=<name>" and
# "File opened:<name> Size:" are covered by _FPRE above.
_JPRE = (r"\b(?P<pre2>(?:Job [A-Za-z]+|Requesting Job [A-Za-z]+, filename|filename|"
         r"(?:Processing )?(?:Uploaded )?File|Processing|Uploaded|Upload(?: Complete)?|History)\s*[:=]\s*)")
RX_FILE = re.compile(r"""(?P<q1>\\?")(?P<n1>[^"\n]*?""" + _FEXT + r""")(?P=q1)"""
                     r"""|(?<!\w)(?P<q2>\\?')(?P<n2>(?:[^'\n]|(?<=\w)'(?=\w)|(?<=[sS])'(?=\s))*?""" + _FEXT + r""")(?P=q2)"""
                     r"""|""" + _JPRE + r"""(?!["'])(?P<n5>[^\n"<>]*?""" + _FEXT + r""")"""
                     r"""|""" + _FPRE + r"""(?!["'])(?P<n3>(?:[^\s"=:;,<>\[\]]+\s+){0,7}[^\s"=:;,<>\[\]]+""" + _FEXT + r""")"""
                     r"""|(?P<n4>[^\s"'=:,;()\[\]<>]+(?:(?<=\w)'[^\s"'=:,;()\[\]<>]+)*""" + _FEXT + r")", re.I)
# every form above needs the extension: a line without one skips the match
RX_HASFILE = re.compile(_FEXT, re.I)
# names that are fine to leave in (the files and services a log names)
KEEP_NAMES = ("printer.cfg", "moonraker.conf", "klippy.log", "moonraker.log")

# [EL-DATA-006] TOOL NAMES AND INDX'S OWN WORDS. People name a tool "PLA", "0.4"
# or "print" as well as "Anna's Blue". In a line of JSON the name goes from every
# string that can hold one, but not from INDX's own keys, numbers and fixed
# values: there the word is INDX's, it tells nothing of the tool's name, and
# replacing it broke the line ("nozzle":T3) or its meaning ("type":"T3"). What
# is INDX's own is told by the place in the line and by the words in it (the
# tables below), and anything else is searched for names: a new or unknown field
# is hidden, not shown. A value of a fixed field counts as fixed only when every
# word in it is one that field can have.
_NUM = r"\d+(?:[eE]\d*)?|[eE]|[Tt]rue|[Ff]alse|[Nn]one|null"
_MAT = (r"(?i:pla|petg?|pctg|abs|asa|pa\d{0,4}|ppa|pc|tpu|tpe|pp|pva|pvb|bvoh|hips|pom|pps|pei|peek|pekk|"
        r"cf|gf|hf|hs|plus|pro|silk|matte|custom)\d{0,3}")
_LOW = r"[A-Z]|[a-z0-9]+"           # INDX's words for a kind, a state, a result
_FIXED = {
    "low": re.compile(_LOW), "num": re.compile(_NUM), "mat": re.compile(_MAT + "|" + _NUM), "hex": re.compile(r"[0-9a-f]+"),
    "ver": re.compile(r"v?\d+|b\d+|g?[0-9a-f]{6,40}|alpha|beta|rc|suite|dirty|dev|unknown"),
    # the setup steps' titles (STEP= of _INDX_PROGRESS and the guide's running=)
    "step": re.compile(r"T?\d+|(?i:accuracy|and|bucket|cal|calibration|camera|cell|change|check|checks|clean|cold|"
                       r"curve|cycling|dock|endstop|expansion|fan|find|first|force|heater|home|hot|load|loaded|lock|"
                       r"machine|offset|part|per|prime|print|probe|pull|refinement|shaping|soak|start|tap|term|test|"
                       r"the|tip|tool|tools|trigger|unload|[cxyz])"),
    "spot": re.compile(r"no|infill|for|this|tool|before|its|the|next|change|layer|within|look|ahead"),
    # why a sensed latch move stopped (tmc_sg_log), what ran in a host hold
    "why": re.compile(r"\d+|tool|change|printing|no|load|cell|force|mcu|g|sg\d*|result"),
}
_FIELD = {"material": "mat", "fil_plan": "mat", "nozzle": "num", "step": "step", "ver": "ver", "klipper": "ver", "indx": "ver",
          "sensed": "why", "top": "why", "id": "hex", "hash": "hex", "file_hash": "hex"}
for _k in ("type kind level state print_state result outcome area sign choice route rule verdict how src mat_src fil_src mode "
           "tc_mode park_cool_mode cooling kinematics load_cell sensor_type where end due trouble homed v ref print_ref setup "
           "res tried keys change_keys visit_keys drop_keys visits visits_head reused").split():
    _FIELD[_k] = "low"
# fields with words of a person or of a message: a name goes also when the whole value is a number
RX_FREE = re.compile(r"(?:^|_)(?:text|note|notes|why|stop|label|names?|errors?|msg|message|title|ext|reason|desc\w*)$")
RX_MATKEY = re.compile(r"(?:^|_)material$")
# a key as INDX and Klipper write it, or a page override's (<MACRO>.<variable>)
RX_OWNKEY = re.compile(r"_?[a-z][a-z0-9_]{0,47}|T\d+|_?[A-Z][A-Z0-9_]{0,40}\.[a-z0-9_]{1,40}")
# saved variables INDX writes; those of other macros are searched for names
RX_SAVED = re.compile(r"(?:t\d+|indx|cam|scanner|lc|tc|v2z|xy|calxy|heater_models|heat_cycles|race|lock|latch)_[a-z0-9_]+|"
                      r"active_tool|seat_suspect|tool_unverified|toolhead_state|toolchange_count|ref_tool|tool_count|"
                      r"global_z_offset|zero_z_shift|z_home_tool|heater_models|tools_usage|archive")
# what the keys of an object in a log line are, by the key it stands under: own
# (INDX's own words, all the way down), tools (tool numbers), steps, spot, or
# the settings snapshot and its parts. Under any other key: free (a name goes)
_UNDER = {"change_stats": "own", "host": "own", "holds": "own", "stall": "own", "scanner": "own", "setup": "own", "steps": "steps",
          "visit_stats": "own", "modes": "own", "results": "own", "log_cut": "own", "remap": "own", "findings": "own",
          "changes": "own", "changes_head": "own", "lc_mcu": "own", "tools": "tools", "spot_why": "spot",
          "data": "settings", "settings": "settings"}
_SETTINGS = {"printer_cfg": "sections", "indx_macros": "macros", "saved": "saved", "load_cell": "own", "indx_files": "files"}
_INSIDE = {"tools": "own", "steps": "steps", "sections": "own", "macros": "vars", "vars": "var", "var": "own",
           "files": "files", "presets": "own"}
# objects whose keys are words of the user: the filament presets' names, and the
# tool library and archive (which the snapshot leaves out, indx_clog SKIP_VARS)
RX_PRESETS = re.compile(r"(?:^|[._])filament_presets$")
NAMED = ("indx_tools_db", "indx_archive")
# names that are one of INDX's or Klipper's own words, or a number: they go as
# whole words only ("print" not from print_stats, "0.4" not from 10.45). Any
# other name goes wherever its letters are, also inside a longer word
_WORDS = frozenset((
    "abrasive active at bed blob bucket camera cancelled change changes cht clean clear clog cold complete config count "
    "counts dock docks done drops end error event extruder fan feedback filament force gcode grip head heat heater home "
    "homing host hot idle info infill is kept kind latch late layer level limit load lock low macro material max mcu mesh min "
    "mode name nan none normal notify nozzle null ok park pause paused pickup pos prime print printer printing probe "
    "purge race ready reason result retract saved seat seats sensor settings setup shutdown skip slot soak speed stall "
    "standby start state stats step steps stop summary temp temperature text tip tool toolhead tools total tries trigger true "
    "false type unload value variable ver version visits warn warning wear when").split())
RX_NUMNAME = re.compile(r"\d+(?:[.,]\d+)*")
RX_TNAME = re.compile(r"T\d+")


def _name_rx(form, name):
    """The pattern for one written form of a tool's name, and its level (3 for
    a common word or a number, 2 for a name that tells something)."""
    rx = re.escape(form)
    if RX_NUMNAME.fullmatch(name):
        return r"(?<!\d)(?<!\d[.,])" + rx + r"(?![.,]?\d)", 3
    if name.lower() in _WORDS or re.fullmatch(_MAT, name):
        return r"(?<!\w)" + rx + r"(?!\w)", 3
    return rx, 2


class Redactor:
    """Takes the network, account and personal values out of a line: line()
    for text, json_line() for a line of JSON, tree() for parsed JSON."""

    def __init__(self, host=None, user=None, extra_names=None, salt=""):
        self.salt = salt or ""
        self.memo = {}
        # (what to look for first, the pattern, its replacement, level): level 0
        # goes everywhere (a secret), 1 the host and login names, 2 tool names, 3
        # tool names that are a common word or a number (_name_rx)
        self.subs = []
        for name, what in ((host, "<host>"), (user, "<user>")):
            name = (name or "").strip()
            if len(name) >= 4 and name.lower() not in ("root", "localhost", "home"):
                for form in self._forms(name):
                    self.subs.append(("", re.compile(r"(?<![\w-])" + re.escape(form) + r"(?![\w-])", re.I), what, 1))
        if user:
            for form in self._forms(user):
                self.subs.append(("@", re.compile(r"\b" + re.escape(form) + r"@"), "<user>@", 1))
        for name, what in (extra_names or {}).items():
            if isinstance(name, str) and len(name) > 2:
                own = re.match(r"^(?:T\d+$|<lib:)", str(what)) is not None
                if own and RX_TNAME.fullmatch(name):
                    continue            # a tool named "T10": INDX's own word for a dock, in every message
                # a tool's name becomes its T<n>; INDX writes "T1 <name>", which
                # would read "T1 T1": the number before the name goes with it
                lead = (r"(?:\b" + re.escape(what) + " )?") if re.match(r"^T\d+$", str(what)) else ""
                for form in self._forms(name):
                    rx, lvl = _name_rx(form, name) if own else (re.escape(form), 0)
                    self.subs.append((form, re.compile(lead + rx), what, lvl))

    @staticmethod
    def _forms(name):
        """[EL-DATA-006] The name as written plain and as json.dumps writes it
        (a \\uXXXX escape for non-ASCII, \\" for a quote). A JSON line on disk
        (the INDX log) has the escaped form, so the redaction looks for both."""
        out = [name]
        for ascii_only in (True, False):
            f = json.dumps(name, ensure_ascii=ascii_only)[1:-1]
            if f not in out:
                out.append(f)
        return out

    def line(self, s, level=3, value=False):
        """s as it may leave the printer. level: which of the names go (see
        subs). value: s is one whole JSON string, without its quotes."""
        s = RX_HOME.sub("~", s)
        if RX_HASFILE.search(s):
            if value:
                # as it stands in the file, between quotes and on one line: a
                # name that is the whole string goes whole, spaces included
                s = RX_FILE.sub(self._file, '"' + s.replace("\n", "\x01") + '"')[1:-1].replace("\x01", "\n")
            else:
                s = RX_FILE.sub(self._file, s)
        if "://" in s:
            s = RX_URL.sub("<url>", s)
        if "@" in s:
            s = RX_EMAIL.sub("<email>", s)
        s = RX_BEARER.sub(lambda m: m.group(1) + " <redacted>", s)
        # [EL-DATA-006] a JSON key ("key": value) keeps its value a string, so the file still parses
        if RX_KV_WORD.search(s):
            s = RX_KV.sub(lambda m: m.group(1) + ('"<redacted>"' if m.group(1).lstrip().startswith('"') else "<redacted>"), s)
        s = RX_SERIAL.sub(lambda m: m.group(1) + "<serial>", s)
        s = RX_CANUUID.sub(lambda m: m.group(1) + "<uuid>", s)
        s = RX_UUID.sub("<uuid>", s)
        s = RX_MAC.sub("<mac>", s)
        s = RX_IPV4.sub("<ip>", s)
        s = RX_IPV6.sub(lambda m: m.group(0) if m.group(0) in ("::", "") else "<ip>", s)
        s = RX_HEX32.sub("<key>", s)
        s = RX_HOST.sub(lambda m: m.group(0) if m.group(0).lower() in KEEP_NAMES else "<host>", s)
        for first, rx, what, lvl in self.subs:
            if lvl <= level and first in s:
                s = rx.sub(what, s)
        return s

    def json_line(self, s):
        """[EL-DATA-006] A line of INDX's own JSON files: it stays valid JSON,
        with INDX's own keys, numbers and fixed values as they were. A line
        with nothing to hide goes as it is; one that is not a JSON object is
        treated as text."""
        out = self.line(s)
        # (with a backslash in it, line() may not see what a string says: \u00E5, or JSON inside a text)
        if not s.startswith("{") or (out == s and "\\" not in s):
            return out
        try:
            was = json.loads(s)
            now = self.tree(was, "log")
            if out == s and now == was:
                return s
            new = json.dumps(now, separators=(", ", ": ") if RX_SPACED.match(s) else (",", ":"))
        except (ValueError, RecursionError):
            return out
        return new + ("\n" if s.endswith("\n") else "")

    def version(self, v):
        """A version line of README.txt and the report: a tool named "beta" leaves it whole."""
        return self._value(str(v or ""), "log", "ver")

    def tree(self, v, under="own", key=""):
        """Parsed JSON, redacted. under: what v's keys are (see _UNDER; "log": v
        is a whole log line), key: the key it stands under (a list's items: the
        list's)."""
        if isinstance(v, str):
            k = (under, key, v)
            out = self.memo.get(k)
            if out is None:
                out = self._value(v, under, key)
                if len(v) <= 120:
                    if len(self.memo) >= MEMO_MAX:
                        self.memo.clear()
                    self.memo[k] = out
            return out
        if isinstance(v, list):
            return [self.tree(x, under, key) for x in v]
        if isinstance(v, dict):
            out = {}
            for k, x in v.items():
                new, sub, secret = self._key(k, under)
                while new in out:
                    new += "_"          # two names that became one word: neither is lost
                out[new] = _blank(x) if secret else self.tree(x, sub, k)
            return out
        return v

    def _key(self, k, under):
        """A key as it may leave the printer, what the keys of an object under
        it are, and whether its value is a secret."""
        at = (under, k)
        got = self.memo.get(at)
        if got is None:
            if under == "spot":
                own = _fixed(k, "spot")
            elif under == "saved":
                own = RX_SAVED.fullmatch(k) is not None
            else:
                own = under not in ("free", "files", "tools", "presets") and RX_OWNKEY.fullmatch(k) is not None
            # a table's bins and tool numbers, a table by material
            own = own or _fixed(k, "mat")
            if RX_PRESETS.search(k):
                sub = "presets"
            elif k in NAMED:
                sub = "free"
            elif under == "settings":
                sub = _SETTINGS.get(k, "free")
            elif under == "log":
                sub = _UNDER.get(k, "free")
            elif under in ("own", "saved"):
                sub = "steps" if k == "steps" else "own" if own else "free"
            else:
                sub = _INSIDE.get(under, "free")
            got = (self.line(k, 0 if own else 3, True), sub, RX_SECRET.search(k) is not None)
            if len(self.memo) >= MEMO_MAX:
                self.memo.clear()
            self.memo[at] = got
        return got

    def _value(self, v, under, key):
        if RX_CANKEY.search(key):
            v = RX_CANVAL.sub("<uuid>", v)
        what = {"files": "hex", "steps": "low"}.get(under) or _FIELD.get(key) or (
            "mat" if RX_MATKEY.search(key) else "num")
        if RX_FREE.search(key):
            level = 3
        elif _fixed(v, what) or _fixed(v, "num"):
            level = 1
        else:
            # a macro's variable as indx's config files have it: a table of
            # materials, temperatures and words ('{"PLA": {"temp": 210}}')
            level = 2 if under in ("var", "presets") else 3
        return self.line(v, level, True)

    def _file(self, m):
        q = m.group("q1") or m.group("q2") or ""
        name = m.group("n1") or m.group("n2") or m.group("n5") or m.group("n3") or m.group("n4")
        name = name.split("gcodes/")[-1]
        code = "<file:%s>" % hashlib.sha1(("%s:%s" % (self.salt, name)).encode("utf-8")).hexdigest()[:12]
        # the word that told it was a name (file, printing, ...) stays
        return (m.group("pre") or m.group("pre2") or "") + q + code + q


MEMO_MAX = 8192                     # strings and keys the redaction remembers (the same few come in every line)
RX_SPACED = re.compile(r'\{"[^"]*": ')
RX_SECRET = re.compile(r"(?i)\b" + _KEYS + r"\b[\"']?$")
RX_CANKEY = re.compile(r"(?i)canbus_uuid$")
RX_CANVAL = re.compile(r"(?i)^[0-9a-f]{6,}")
RX_SPLIT = re.compile(r"[^A-Za-z0-9]+")
RX_ONE = re.compile(r"[\w.,:/|+\"'-]*\Z", re.A)     # one word, or codes ("8/8", "1:pass,2:pass"): no spaces
RX_ASCII = re.compile(r"[\x00-\x7f]*\Z")


def _fixed(v, what):
    """Whether every word of v is one that kind of field has (_FIXED)."""
    if not (RX_ONE if what == "low" else RX_ASCII).match(v):
        return False
    words = [w for w in RX_SPLIT.split(v) if w]
    rx = _FIXED[what]
    return bool(words) and all(rx.fullmatch(w) for w in words)


def _blank(v):
    """A secret's value, whatever it is: no part of it stays."""
    if isinstance(v, dict):
        return {"<redacted>": len(v)}
    if isinstance(v, list):
        return ["<redacted>"] if v else []
    return "<redacted>"


# [EL-DATA-009] the INDX log's files, oldest first, as indx_clog keeps them
# (_log_files): a long print's head part, its newest rotated part, the live log
LOG_PARTS = ("indx_log.0.jsonl", "indx_log.1.jsonl", "indx_log.jsonl")


def indx_log_files(logs):
    return [os.path.join(logs, n) for n in LOG_PARTS if os.path.exists(os.path.join(logs, n))]


# [EL-DATA-010] the kept copies of the lines a long print's rotation would
# drop (errors, stops, print starts), oldest first; a bundle file of its own
KEPT_PARTS = ("indx_log_kept.0.jsonl", "indx_log_kept.jsonl")
KEPT_BUDGET = 512 * 1024


def indx_kept_files(logs):
    return [os.path.join(logs, n) for n in KEPT_PARTS if os.path.exists(os.path.join(logs, n))]


def indx_log_lines(paths, budget):
    """[EL-DATA-009] The INDX log's files (oldest first) as one, a line at a
    time, within budget bytes: all of them when they fit; else the head
    part's last quarter of the budget (the start of the print that was
    rotated) and the newest lines in the rest. Where lines were left out a
    line of its own says how many bytes: {"type":"cut","bytes":<n>}."""
    sizes = []
    for p in paths:
        try:
            sizes.append((p, os.path.getsize(p)))
        except OSError:
            pass
    plan = [[p, sz, sz] for p, sz in sizes]          # path, size, bytes taken (from its end)
    if sum(sz for p, sz in sizes) > budget:
        rest = budget
        if len(plan) > 1 and os.path.basename(plan[0][0]) == LOG_PARTS[0]:
            plan[0][2] = min(plan[0][1], budget // 4)
            rest -= plan[0][2]
            newer = plan[1:]
        else:
            newer = plan
        for e in reversed(newer):
            e[2] = min(e[1], max(0, rest))
            rest -= e[2]
    skipped = 0
    for p, sz, take in plan:
        skipped += sz - take
        if take <= 0:
            continue
        first = True
        try:
            for ln in tail_lines(p, take if take < sz else sz + 1):
                if first and skipped:
                    yield '{"type":"cut","bytes":%d}\n' % skipped
                    skipped = 0
                first = False
                yield ln
        except OSError:
            # gone while it was read (the compaction joined the parts): its
            # lines are in the live log now
            continue


def tail_lines(path, max_bytes):
    """The lines of the last max_bytes of a file, from a line start, one at a
    time (never the whole file in memory)."""
    try:
        size = os.path.getsize(path)
    except OSError:
        return
    with open(path, "rb") as fh:
        if size > max_bytes:
            fh.seek(size - max_bytes)
            fh.readline()           # a partial line
        for raw in fh:
            yield raw.decode("utf-8", "replace")


# ---- klippy.log: config dumps and the rotated logs ----
# Klipper writes the whole config into klippy.log at every start, between
# "===== Config file =====" and a line of "=======================" (about
# 14,800 lines, 1 MB, on a printer with INDX). The newest config dump is kept
# in full, an earlier one becomes one line. A budget (klippy_kb) counts the
# lines that are not config dumps: when the current log has fewer (a fresh
# log, or after quick restarts), the rest comes from the rotated logs before
# it, walked back newest first (gzip-packed ones too) until the budget is
# used. Of a rotated log only a window of a few times the budget at the end is
# read. Always a line at a time, never a whole file into memory.
DUMP_START = b"===== Config file ====="
DUMP_END = b"======================="
READ_FACTOR = 4                     # the window read: this times the budget
READ_MIN = 8 * 1024 * 1024
LINE_MAX = 64 * 1024                # a longer line is read in pieces
MAX_ROTATED = 12                    # rotated logs walked back at most
GZ_SCAN_MAX = 96 * 1024 * 1024      # a packed log that unpacks to more is not read


def _is_dump_end(raw):
    t = raw.strip()
    return len(t) >= len(DUMP_END) and t.count(b"=") == len(t)


_REPORT = None


def _report_module():
    """indx_report.py, next to this module (as indx_clog loads indx_vars),
    loaded once."""
    global _REPORT
    if _REPORT is None:
        try:
            from . import indx_report
        except Exception:
            import sys
            indx_report = sys.modules.get("indx_report")
            if indx_report is None:
                import importlib.util
                path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "indx_report.py")
                spec = importlib.util.spec_from_file_location("indx_report", path)
                indx_report = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(indx_report)
        _REPORT = indx_report
    return _REPORT


def _utc(off):
    """The printer's clock as UTC+01:00 (seconds east of UTC), for the README."""
    if not isinstance(off, (int, float)):
        return "not known"
    off = int(off)
    return "UTC%s%02d:%02d" % ("-" if off < 0 else "+", abs(off) // 3600, abs(off) % 3600 // 60)


class BundleStopped(Exception):
    """The bundle being made stopped: a print started or the printer began to
    move, or the printer is going (a restart). make_bundle removes its part file."""


def _pause(stop):
    """A throttle point of the bundle's thread: the GIL goes to Klipper's
    thread for a moment, and the bundle stops when stop() says so."""
    time.sleep(0.001)
    if stop is not None and stop():
        raise BundleStopped()


def log_plan(path, budget, window=None, fh=None, count=None, stop=None):
    """Which parts of the end of a log to take for a budget of bytes. "parts"
    is a list, oldest first, of ("t", from, to) text (the first may start
    inside a line) and ("d", from, to, lines, hash, cut) config dumps (not
    counted in the budget; cut: not whole). "read" is the bytes read, "left"
    the budget not used, "whole" is True when the plan reaches the start of
    the file. fh: an open handle of the file to read (else path is opened).
    count: a _Count fed every line outside a config dump in the same read
    (only meaningful when the whole window is taken: the current log)."""
    window = window or max(READ_MIN, budget * READ_FACTOR)
    plan = {"parts": [], "read": 0, "left": budget, "whole": True}
    own = fh is None
    try:
        if own:
            fh = open(path, "rb")
        size = os.fstat(fh.fileno()).st_size
    except OSError:
        return plan
    regions = []                    # in file order
    try:
        fh.seek(0)
        pos = 0
        if size > window:
            pos = size - window
            fh.seek(pos)
            pos += len(fh.readline(LINE_MAX))           # a partial line
            plan["whole"] = False
        first = pos
        seen_start = False
        text_from = pos
        dump = None                 # [from, lines, sha1]
        pre = [0, hashlib.sha1()]   # lines from the window start to the first dump
        nlines = 0
        while pos < size:
            raw = fh.readline(min(LINE_MAX, size - pos))
            if not raw:
                break
            nlines += 1
            if nlines % YIELD_EVERY == 0:
                _pause(stop)
            at = pos
            pos += len(raw)
            if dump is not None:
                dump[1] += 1
                dump[2].update(raw)
                if _is_dump_end(raw):
                    regions.append(("d", dump[0], pos, dump[1], dump[2].hexdigest(), False))
                    dump, text_from = None, pos
            elif raw.strip() == DUMP_START:
                seen_start = True
                if at > text_from:
                    regions.append(("t", text_from, at))
                dump = [at, 1, hashlib.sha1(raw)]
                if count is not None:
                    count.flush()
            else:
                if not seen_start and not plan["whole"]:
                    pre[0] += 1
                    pre[1].update(raw)
                    if _is_dump_end(raw):
                        # the window starts inside a config dump
                        regions.append(("d", first, pos, pre[0], pre[1].hexdigest(), True))
                        seen_start, text_from = True, pos
                        continue
                if count is not None:
                    count.feed(raw.decode("utf-8", "replace"))
        plan["read"] = pos - first
    finally:
        if own:
            fh.close()
    if count is not None:
        count.flush()
    if dump is not None:            # the dump is still being written
        regions.append(("d", dump[0], pos, dump[1], dump[2].hexdigest(), True))
    elif pos > text_from:
        regions.append(("t", text_from, pos))
    # from the end: text parts until the budget is full
    left, take = budget, []
    for r in reversed(regions):
        if left <= 0:
            plan["whole"] = False
            break
        if r[0] == "d":
            take.append(r)
        elif r[2] - r[1] <= left:
            left -= r[2] - r[1]
            take.append(r)
        else:
            take.append(("t", r[2] - left, r[2]))
            left, plan["whole"] = 0, False
    plan["parts"] = take[::-1]
    plan["left"] = max(0, left)
    return plan


SHORT_NOTE = ("(INDX bundle: %s became shorter while the bundle read it (rotated by copying it and emptying it); "
              "the lines from here to the end of its part are missing)\n")


def _plan_lines(fh, parts, name="the log"):
    """(kind, line or the dump part) in file order, a line at a time, from an
    open handle (the file the plan was made on, also when it was renamed since
    by a rotation). A file that became shorter gives a note line ("n")."""
    for p in parts:
        if p[0] == "d":
            yield "d", p
            continue
        pos = p[1]
        if pos > 0:
            fh.seek(pos - 1)
            fh.readline(LINE_MAX)       # on to a line start
            pos = fh.tell()
        else:
            fh.seek(0)
        while pos < p[2]:
            raw = fh.readline(min(LINE_MAX, p[2] - pos))
            if not raw:
                yield "n", SHORT_NOTE % name
                return
            pos += len(raw)
            yield "t", raw.decode("utf-8", "replace")


def _dump_lines(fh, part, name="the log"):
    fh.seek(part[1])
    pos = part[1]
    while pos < part[2]:
        raw = fh.readline(min(LINE_MAX, part[2] - pos))
        if not raw:
            yield SHORT_NOTE % name
            return
        pos += len(raw)
        yield raw.decode("utf-8", "replace")


def rotated_logs(path):
    """The rotated copies of a log next to it, newest first: klippy.log.2026-11-15
    (the timed rotation of Klipper and Kalico), klippy.log.1 (a logrotate setup)
    and their gzip-packed forms (.gz). Other packings (bz2, xz, zip) and
    half-written copies are left out. [EL-DATA-007]"""
    d, base = os.path.split(path)
    found = []
    try:
        names = os.listdir(d or ".")
    except OSError:
        return []
    for n in names:
        if not n.startswith(base + ".") or re.search(r"\.(bz2|xz|zip|part|tmp)$", n):
            continue
        p = os.path.join(d, n)
        try:
            if not os.path.isfile(p):
                continue
            found.append((os.path.getmtime(p), n, p))
        except OSError:
            continue
    found.sort(reverse=True)
    return [p for _, _, p in found]


def _unpack_tail(path, keep):
    """The last keep bytes of a gzip file, unpacked into a temporary file from
    a line start: (temporary path, True when that is the whole file). A packed
    file cannot be read from its end, so it is unpacked in order, in pieces,
    keeping only the end (memory about keep); one that unpacks to more than
    GZ_SCAN_MAX is not read (None). A damaged file gives what could be read."""
    chunks = collections.deque()
    total = held = 0
    try:
        with gzip.open(path, "rb") as fh:
            while True:
                piece = fh.read(256 * 1024)
                if not piece:
                    break
                total += len(piece)
                if total > GZ_SCAN_MAX:
                    return None
                chunks.append(piece)
                held += len(piece)
                while held - len(chunks[0]) >= keep:
                    held -= len(chunks.popleft())
    except (OSError, EOFError, zlib.error):
        pass
    if not chunks:
        return None
    data = b"".join(chunks)
    whole = total <= len(data)
    if not whole:
        data = data[-keep:]
        cut = data.find(b"\n")
        data = data[cut + 1:] if cut >= 0 else b""
    fd, tmp = tempfile.mkstemp(prefix="indx_klippy_", suffix=".log")
    with os.fdopen(fd, "wb") as out:
        out.write(data)
    return tmp, whole


# ---- klippy.log: the whole current log, thinned [EL-DATA-012] ----
# Klipper writes a Stats line of about 1 kB every second and a slicer's
# acceleration changes each write a "toolhead: max_velocity:" line, so the
# bulk of a long log is these two. The bundle takes the whole current log from
# its start and thins them (before the redaction, so the cost is only on what
# is kept):
#   Stats lines    one in STATS_KEEP is kept; every Stats line in the 60 s
#                  (by the Stats time base) before an event line is kept too:
#                  Traceback, Internal error, Transition to shutdown, Timer too
#                  close, Lost communication, MCU '...' with shutdown, Move out
#                  of range, Must home, and INDX's own errors, stops and stalls
#   toolhead limit lines   left out
#   every other line stays, so a traceback or error block (Kalico repeats a
#   shutdown's several times) is never thinned or cut
# The place of each run of left-out lines says how many and, for Stats, the
# first and last Stats time. The last 60 s of a log (or of the lines before a
# config dump) are kept whole. A config dump is as before (the newest whole in
# full, each earlier one a line).
# The size cap KLIPPY_CAP holds the thinned text (counted before the
# redaction, which changes a line by a few bytes at most): over it, one Stats
# line in STATS_KEEP_CAP is kept (the protected windows stay); still over,
# the oldest lines are left out and the tracebacks and error blocks of the
# left-out part (the newest ones, at most TB_RESERVE) are put at the end under
# a heading line. The config dump kept is never left out: it stays in its
# place (under a heading line when the lines around it go) and counts in the
# cap, so the rest is cut the more.
# When the current log's own text is shorter than the budget (klippy_kb, as
# before), the rotated logs before it are walked back for the rest, with the
# same thinning.
# Runs in the bundle's own thread (indx-bundle), never the reactor's. Memory:
# the line being read (64 kB at most), the thinner's window (about 60 s of
# lines, at most PEND_LINES lines and PEND_BYTES), the traceback reserve
# (TB_RESERVE) and the plan (a tuple per dump or text stretch); never the log.
STATS_KEEP = 10
STATS_KEEP_CAP = 60
STATS_WINDOW = 60.0                 # s of Stats time kept before an event
KLIPPY_CAP = 24 * 1024 * 1024
TB_RESERVE = 2 * 1024 * 1024
PEND_LINES = 4000
PEND_BYTES = 8 * 1024 * 1024
YIELD_EVERY = 20000                 # lines between short sleeps (the GIL goes to Klipper's thread)
TOOLHEAD_LINE = "toolhead: max_velocity:"
RX_EVENT = re.compile(r"Traceback|Internal error|Transition to shutdown|Timer too close|Lost communication"
                      r"|Move out of range|Must home|MCU '[^']*'.*shutdown|shutdown.*MCU '"
                      r"|INDX !|INDX_STOP|host stall|(?i:\bINDX\b.{0,200}?\b(?:stopped|failed|error)\b)")


def _stats_time(line):
    """(seconds, text of it) of a "Stats <seconds>:" line, else None."""
    i = line.find(":", 6, 32)
    if i < 0:
        return None
    raw = line[6:i]
    try:
        return float(raw), raw
    except ValueError:
        return None


class _Thin:
    """One log, line by line: feed() returns (and keeps filling) self.out with
    the lines to write. Pending holds the lines since the oldest Stats line
    that may still be dropped, so the order is kept and an event can protect
    the Stats lines before it."""

    def __init__(self, keep_n):
        self.keep_n = max(1, keep_n)
        self.pend = collections.deque()     # [kind, stats time, its text, line]; kind 0 keep, 1 Stats, 2 toolhead
        self.pbytes = 0
        self.n = 0
        self.last = None
        self.out = []
        self.rs = self.rt = 0
        self.rs_first = self.rs_last = ""
        self.dropped_stats = self.dropped_toolhead = 0

    def _mark(self):
        if self.rs:
            self.out.append("(INDX bundle: %d Stats line%s left out, Stats time %s to %s)\n" % (
                self.rs, "" if self.rs == 1 else "s", self.rs_first, self.rs_last))
            self.rs = 0
        if self.rt:
            self.out.append("(INDX bundle: %d toolhead limit line%s left out)\n" % (self.rt, "" if self.rt == 1 else "s"))
            self.rt = 0

    def _drain(self):
        pend = self.pend
        while pend:
            kind, t, raw, line = pend[0]
            if kind == 1 and t >= self.last - STATS_WINDOW:
                break
            pend.popleft()
            self.pbytes -= len(line)
            if kind == 0:
                self._mark()
                self.out.append(line)
            elif kind == 2:
                self.rt += 1
                self.dropped_toolhead += 1
            else:
                if not self.rs:
                    self.rs_first = raw
                self.rs += 1
                self.rs_last = raw
                self.dropped_stats += 1

    def _protect(self):
        for it in self.pend:
            if it[0] == 1:
                it[0] = 0

    def _bound(self):
        while self.pend and (len(self.pend) > PEND_LINES or self.pbytes > PEND_BYTES):
            if self.pend[0][0] == 1:
                self.pend[0][0] = 0     # a window that will not close (no Stats time moving): keep, never grow
            self._drain()

    def feed(self, line):
        if line.startswith("Stats "):
            st = _stats_time(line)
            if st is not None:
                t, raw = st
                if self.last is not None and t < self.last - 1.0:
                    self.flush()                # the time base went back: a new session
                self.last = t
                self.n += 1
                self.pend.append([0 if (self.n - 1) % self.keep_n == 0 else 1, t, raw, line])
                self.pbytes += len(line)
                self._drain()
                self._bound()
                return self.out
        elif line.startswith(TOOLHEAD_LINE):
            if self.pend:
                self.pend.append([2, 0.0, "", line])
                self.pbytes += len(line)
            else:
                self.rt += 1
                self.dropped_toolhead += 1
            return self.out
        if RX_EVENT.search(line):
            self._protect()
        if self.pend:
            self.pend.append([0, 0.0, "", line])
            self.pbytes += len(line)
            self._drain()
            self._bound()
        else:
            self._mark()
            self.out.append(line)
        return self.out

    def flush(self):
        """The end of the lines (a config dump, the end of a file): the Stats
        lines still pending are the last of their part and stay."""
        self._protect()
        self._drain()
        self._mark()
        self.last = None
        return self.out


def _file_head(files, fp):
    """The line that names a file when the bundle's klippy.log joins several."""
    if len(files) < 2:
        return ""
    if fp != files[-1][0]:
        return "----- INDX bundle: the lines up to the next such line are from %s, an earlier log -----\n" % os.path.basename(fp)
    return "----- INDX bundle: the lines below are from %s -----\n" % os.path.basename(fp)


def _dump_note(v, kept_hash):
    """The line in the place of a config dump that is not the one kept."""
    if v[5]:
        return "[INDX bundle: part of a config dump (%d lines) was left out (it is cut at the start of the part read, or not finished)]\n" % v[3]
    same = "identical to the one kept" if v[4] == kept_hash else "not identical to the one kept"
    return "[INDX bundle: a config dump of %d lines was left out (%s)]\n" % (v[3], same)


def _nbytes(lines):
    return sum(len(x.encode("utf-8", "replace")) for x in lines)


class _Count:
    """The thinned text's bytes of a stream of lines at a thinning level (one
    Stats line in keep_n). Config dumps are not fed (flush() in their place);
    klippy_lines adds them from the plan."""

    def __init__(self, keep_n):
        self.th = _Thin(keep_n)
        self.n = 0

    def feed(self, line):
        out = self.th.feed(line)
        if out:
            self.n += _nbytes(out)
            del out[:]

    def flush(self):
        out = self.th.flush()
        self.n += _nbytes(out)
        del out[:]


def _thin_stream(files, keep, kept_hash, keep_n, counts, stop=None):
    """The thinned lines of the planned files, oldest first, as (kind, line):
    kind "k" for a line of the config dump kept, "l" for every other."""
    seen = 0
    for fp, plan, fh in files:
        head = _file_head(files, fp)
        if head:
            yield "l", head
        th = _Thin(keep_n)
        out = th.out
        name = os.path.basename(fp)
        for kind, v in _plan_lines(fh, plan["parts"], name):
            if kind == "t":
                seen += 1
                if seen % YIELD_EVERY == 0:
                    _pause(stop)
                th.feed(v)
                if out:
                    for ln in out:
                        yield "l", ln
                    del out[:]
                continue
            th.flush()
            if out:
                for ln in out:
                    yield "l", ln
                del out[:]
            if kind == "n":
                yield "l", v
            elif v is keep:
                for ln in _dump_lines(fh, v, name):
                    yield "k", ln
            else:
                yield "l", _dump_note(v, kept_hash)
        th.flush()
        for ln in out:
            yield "l", ln
        del out[:]
        counts["stats"] += th.dropped_stats
        counts["toolhead"] += th.dropped_toolhead


class _Blocks:
    """The tracebacks and error blocks in a stretch of lines (the part left
    out by the size cap): an event line and the lines after it that are
    indented or within 12 lines of the last such line, to a Stats line. The
    newest ones that fit in reserve bytes are kept."""

    def __init__(self, reserve):
        self.reserve = reserve
        self.blocks = collections.deque()
        self.size = 0
        self.cur = None
        self.grace = 0

    def feed(self, line):
        if line.startswith("Stats ") or line.startswith(TOOLHEAD_LINE):
            self.cur = None
            return
        if RX_EVENT.search(line):
            if self.cur is None:
                self.cur = []
                self.blocks.append(self.cur)
            self.grace = 12
        elif self.cur is not None:
            if line[:1] in (" ", "\t"):
                self.grace = 12
            else:
                self.grace -= 1
                if self.grace <= 0:
                    self.cur = None
                    return
        else:
            return
        self.cur.append(line)
        self.size += len(line)
        while self.size > self.reserve and self.blocks:
            gone = self.blocks.popleft()
            self.size -= sum(len(x) for x in gone)
            if gone is self.cur:
                self.cur = None

    def lines(self):
        for b in self.blocks:
            yield from b


def klippy_lines(path, budget, window=None, stats=None, cap=KLIPPY_CAP, tb_reserve=TB_RESERVE, stop=None):
    """The klippy.log lines for the bundle, oldest first: the whole current
    log, thinned (see above), the newest config dump in full, each earlier one
    as one line. When the current log's lines that are not config dumps are
    fewer than budget bytes, the rotated logs before it are walked back,
    newest first, each adding its real lines (thinned the same) until the
    budget is used (the oldest lines drop first); every file is named on a line
    where it starts. A stretch over cap bytes of thinned text is cut as
    described above. Streamed a line at a time. [EL-DATA-007]
    Reads: the current log twice, through one open handle (a rotation that
    renames it in between does not change what is read; a log emptied in
    between is said on a line): the plan pass also counts the thinned text,
    the second pass writes. Over the cap, one more read counts it at the
    second level. A rotated log added for a short current one is read three
    times (plan, count, write), within its window.
    stop: called at the throttle points; when it returns True the bundle stops
    (BundleStopped)."""
    temps, handles = [], []
    try:
        cnt = _Count(STATS_KEEP)
        try:
            cfh = open(path, "rb")
            handles.append(cfh)
            cur = log_plan(path, 1 << 60, os.fstat(cfh.fileno()).st_size + 1, fh=cfh, count=cnt, stop=stop)
        except OSError:
            cfh, cur = None, {"parts": [], "read": 0, "left": 1 << 60, "whole": True}
        files = [(path, cur, cfh)]          # (the log, its plan, the handle read)
        left = max(0, budget - sum(p[2] - p[1] for p in cur["parts"] if p[0] == "t"))
        if left > 0:
            for rp in rotated_logs(path)[:MAX_ROTATED]:
                real, whole = rp, None
                if rp.endswith(".gz"):
                    got = _unpack_tail(rp, window or max(READ_MIN, left * READ_FACTOR))
                    if got is None:
                        continue
                    real, whole = got[0], got[1]
                    temps.append(real)
                try:
                    rfh = open(real, "rb")
                except OSError:
                    continue
                handles.append(rfh)
                plan = log_plan(real, left, window, fh=rfh, stop=stop)
                if whole is False:
                    plan["whole"] = False
                if not plan["parts"]:
                    continue
                files.insert(0, (rp, plan, rfh))
                left = plan["left"]
                if left <= 0 or not plan["whole"]:
                    break
        # the newest whole dump stays; the others are notes
        keep = None
        for _, plan, _ in files:
            for p in plan["parts"]:
                if p[0] == "d" and not p[5]:
                    keep = p
        kept_hash = keep[4] if keep else None
        if stats is not None:
            stats["read"] = sum(pl["read"] for _, pl, _ in files)
            stats["files"] = [fp for fp, _, _ in files]
        # the thinned size: file heads and dumps from the plans, the text
        # thinned at a level (the current log's at STATS_KEEP was counted in
        # its plan pass; anything else is one read of the parts)
        fixed = 0
        for fp, plan, fh in files:
            fixed += _nbytes([_file_head(files, fp)])
            for p in plan["parts"]:
                if p[0] == "d":
                    fixed += p[2] - p[1] if p is keep else _nbytes([_dump_note(p, kept_hash)])

        def text(keep_n):
            tot, seen = 0, 0
            for fp, plan, fh in files:
                if fh is cfh and keep_n == STATS_KEEP:
                    tot += cnt.n
                    continue
                rc = _Count(keep_n)
                for kind, v in _plan_lines(fh, plan["parts"], os.path.basename(fp)):
                    if kind == "t":
                        seen += 1
                        if seen % YIELD_EVERY == 0:
                            _pause(stop)
                        rc.feed(v)
                    elif kind == "d":
                        rc.flush()
                rc.flush()
                tot += rc.n
            return tot

        level = STATS_KEEP
        n = fixed + text(level)
        if n > cap:
            level = STATS_KEEP_CAP
            n = fixed + text(level)
        # over the cap the oldest lines go, never the config dump kept (it
        # stays in its place and counts in n, so the rest is cut the more)
        skip = max(0, n - (cap - tb_reserve)) if n > cap else 0
        if stats is not None:
            stats.update(level=level, thinned_bytes=n, skipped_bytes=skip)
        counts = {"stats": 0, "toolhead": 0}
        acc = skipped = 0
        blocks = _Blocks(tb_reserve) if skip else None
        noted = dump_noted = False
        for kind, ln in _thin_stream(files, keep, kept_hash, level, counts, stop):
            if kind == "k":
                if acc < skip and not dump_noted:
                    dump_noted = True
                    yield "----- INDX bundle: the newest config dump, kept; the lines around it are left out below -----\n"
                yield ln
                continue
            if acc < skip:
                acc += len(ln.encode("utf-8", "replace"))
                skipped += 1
                blocks.feed(ln)
                continue
            if skipped and not noted:
                noted = True
                yield "----- INDX bundle: the oldest %d lines (%d kB) of the thinned log were left out to keep the bundle under %d MB -----\n" % (
                    skipped, acc // 1024, cap // (1024 * 1024))
            yield ln
        if skipped and not noted:       # the config dump kept took the whole cap
            yield "----- INDX bundle: the oldest %d lines (%d kB) of the thinned log were left out to keep the bundle under %d MB -----\n" % (
                skipped, acc // 1024, cap // (1024 * 1024))
        if blocks is not None and blocks.size:
            yield "----- INDX bundle: tracebacks and error blocks from the lines left out above (the newest, at most %d kB) -----\n" % (tb_reserve // 1024)
            yield from blocks.lines()
        if stats is not None:
            stats.update(left_out_stats=counts["stats"], left_out_toolhead=counts["toolhead"], skipped_lines=skipped)
    finally:
        for h in handles:
            try:
                h.close()
            except OSError:
                pass
        for t in temps:
            try:
                os.remove(t)
            except OSError:
                pass


def _num(v, default=None):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _r(v, n=1):
    v = _num(v)
    return None if v is None else round(v, n)


class IndxData:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.max_changes = config.getint("max_changes", 200, minval=10, maxval=2000)
        self.klippy_kb = config.getint("klippy_kb", 2048, minval=64, maxval=16384)
        self.moonraker_kb = config.getint("moonraker_kb", 1024, minval=64, maxval=16384)
        self.keep = config.getint("keep", 3, minval=1, maxval=20)
        self.logs = os.path.join(os.path.expanduser("~"), "printer_data", "logs")
        self.ref = None            # "p<start>" of the print running (or the last one)
        self.cur = None            # the print being summarised
        self.last = {}             # the last summary written (short)
        self.prev_state = None
        self.prev_busy = False
        self.bundle = {"busy": False, "file": "", "bytes": 0, "at": 0, "error": ""}
        # [EL-DATA-016] the report's counts for the interface: where the file is, never its content
        self.report = {"busy": False, "file": "", "at": 0, "error": ""}
        self.report_yield = False        # a bundle took over from a report being made
        # a bundle being made when the printer goes (see _bundle_stop)
        self.bundle_gone = threading.Event()
        self.bundle_thread = None
        self.bundle_stop = False   # a print started: set on the reactor, read by the bundle's thread
        self.bundle_pos = None     # where the toolhead was commanded at the watch's first look
        self.printer.register_event_handler("klippy:ready", self._ready)
        self.printer.register_event_handler("klippy:shutdown", self._shutdown)
        self.printer.register_event_handler("klippy:disconnect", self._bundle_stop)
        gcode = self.printer.lookup_object("gcode")
        gcode.register_command("INDX_PRINT_SUMMARY", self.cmd_INDX_PRINT_SUMMARY,
                               desc="The last print's summary line (INDX log, type summary), in short. Moves: nothing")
        gcode.register_command("INDX_SUPPORT_BUNDLE", self.cmd_INDX_SUPPORT_BUNDLE,
                               desc="Write one zip in ~/printer_data/logs with the INDX log, the wear trends, the INDX "
                                    "settings and the tails of klippy.log and moonraker.log, network and personal values "
                                    "taken out. Nothing is uploaded. Not during a print. Moves: nothing")
        gcode.register_command("INDX_SUPPORT_REPORT", self.cmd_INDX_SUPPORT_REPORT,
                               desc="Count what the INDX log says (stops and errors with how often, parks and pickups per "
                                    "tool) by the support report's fixed rules, for the Help tab of the INDX Suite interface: written to "
                                    "~/printer_data/logs/indx_report.json. Nothing is uploaded. Not during a print. "
                                    "QUIET=1: the interface's own call. Moves: nothing")

    # ---- printer state, read without gcode ----
    def _obj(self, name):
        return self.printer.lookup_object(name, None)

    def _vars(self, macro):
        m = self._obj("gcode_macro " + macro)
        try:
            return m.variables if m is not None else {}
        except Exception:
            return {}

    def _sv(self):
        sv = self._obj("save_variables")
        try:
            return sv.allVariables if sv is not None else {}
        except Exception:
            return {}

    def _status(self, name, eventtime=None):
        # the time now unless given: print_stats works its print time out
        # from it and keeps a part of that [EL-PY-044]
        o = self._obj(name)
        try:
            if eventtime is None:
                eventtime = self.reactor.monotonic()
            return o.get_status(eventtime) if o is not None else {}
        except Exception:
            return {}

    def _ready(self):
        # Remove any orphaned .part files left by a bundle that was interrupted
        # before it could do os.replace(tmp, path)
        try:
            for f in os.listdir(self.logs):
                if re.match(r"^indx_support_.*\.zip\.part$", f):
                    try:
                        os.remove(os.path.join(self.logs, f))
                    except OSError:
                        pass
        except OSError:
            pass
        # [EL-DATA-016] a report from before the restart is still what the interface shows
        try:
            self.report.update(file=REPORT_FILE, at=int(os.path.getmtime(os.path.join(self.logs, REPORT_FILE))))
        except OSError:
            pass
        self.reactor.register_timer(self._tick, self.reactor.monotonic() + 2.0)

    def _tick(self, eventtime):
        try:
            self.poll(eventtime)
        except Exception:
            logging.exception("indx_data: print summary")
        busy = self.prev_state in ("printing", "paused")
        return eventtime + (1.0 if busy else 5.0)

    # ---- the print summary ----
    def poll(self, eventtime):
        st = self._status("print_stats", eventtime)
        state = st.get("state")
        was = self.prev_state in ("printing", "paused")
        if state in ("printing", "paused") and not was:
            self.start()
        elif was and state not in ("printing", "paused"):
            self.end({"complete": "complete", "cancelled": "cancelled"}.get(state, state or "error"), st)
        self.prev_state = state
        if self.cur is None:
            return
        busy = bool(int(_num(self._vars("_TOOLCHANGE_VARS").get("change_busy", 0), 0) or 0))
        if busy and not self.prev_busy:
            self.change_start()
        elif self.prev_busy and not busy:
            self.change_done()
        self.prev_busy = busy
        if time.time() - self.cur["mem_at"] >= MEM_EVERY:
            self._mem_sample()

    def _bucket(self):
        b = self._vars("_BUCKET")
        return b if b else None

    def _snap(self):
        """What a change is compared against: the park cooling, the bucket
        visit and the infill spot as they were before it."""
        b = self._bucket()
        api = self._obj("indx_api")
        return {"cool": repr(self._vars("_INDX_PARK_COOL").get("last")),
                "marks": repr(b.get("marks")) if b else None,
                "spot": repr(getattr(api, "tc_spot", None)),
                "refill": repr(self._vars("_TC_INFILL").get("last_refill"))}

    def start(self):
        now = time.time()
        sv = self._sv()
        hist = sv.get("z_touch_hist")
        self.ref = "p%d" % now
        self.cur = {"start": now, "rows": [], "cut": 0, "row": None, "spot_why": {},
                    "homes0": list(hist) if isinstance(hist, list) else [],
                    "scan0": repr(self._vars("_INDX_SCAN_MESH").get("last")),
                    "pellets0": int(_num(sv.get("bucket_pellets", 0), 0) or 0),
                    "avail_min": None, "rss_max": None, "mem_at": 0.0,
                    "tool0": int(_num(sv.get("active_tool", -1), -1) or 0)}
        self.prev_busy = False
        self._mem_sample()
        # [EL-DATA-010] the print's start marker in the INDX log (and its
        # kept copy): the ref this print's summary and print lines carry
        try:
            note = getattr(self._obj("indx_clog"), "note_print_start", None)
            if note is not None:
                note(self.ref, now)
        except Exception:
            logging.exception("indx_data: print start marker")

    def change_start(self):
        c = self.cur
        self._row_close()
        sv = self._sv()
        c["row"] = {"from": int(_num(sv.get("active_tool", -1), -1)), "snap": self._snap(), "done": False}

    def change_done(self):
        row = self.cur.get("row") if self.cur else None
        if row is None:
            return
        sv = self._sv()
        row["to"] = int(_num(sv.get("active_tool", -1), -1))
        lp = self._vars("_INDX_LOCK_PAST")
        frozen = int(_num(lp.get("frozen", 0), 0) or 0)
        row["frozen"] = frozen
        if frozen:
            short = _num(lp.get("target_mm"), None)
            end = _num(lp.get("end"), None)
            row["short_mm"] = round(max(0.0, short - end), 2) if short is not None and end is not None else None
        cool = self._vars("_INDX_PARK_COOL").get("last")
        if repr(cool) != row["snap"]["cool"] and isinstance(cool, (list, tuple)) and len(cool) >= 5:
            row["cool_from_c"], row["cool_c"], row["cool_s"] = _r(cool[1]), _r(cool[3]), _r(cool[4])
        row["done"] = True

    def _row_close(self):
        """The change before: its bucket visit and its return over the print
        have run by the next change (or the print's end)."""
        c = self.cur
        row = c.get("row") if c else None
        if row is None:
            return
        c["row"] = None
        snap = self._snap()
        b = self._bucket()
        if b is not None and snap["marks"] != row["snap"]["marks"]:
            m = b.get("marks") or []
            try:
                row["bucket_s"] = round(float(m[-1]) - float(m[0]), 1) if len(m) >= 2 else None
            except (TypeError, ValueError):
                row["bucket_s"] = None
            row["drag_g"] = _r(b.get("drag"), 0)
            row["flow_g"] = _r(b.get("flow_peak"), 0)
            row["purges"] = int(_num(b.get("flow_tries", 0), 0) or 0) + 1
        api = self._obj("indx_api")
        spot = getattr(api, "tc_spot", None)
        if snap["spot"] != row["snap"]["spot"] and isinstance(spot, dict):
            if "x" in spot:
                row["spot"] = 1
            else:
                row["spot"] = 0
                why = str(spot.get("why", "?"))[:40]
                c["spot_why"][why] = c["spot_why"].get(why, 0) + 1
        lr = self._vars("_TC_INFILL").get("last_refill")
        if snap["refill"] != row["snap"]["refill"] and isinstance(lr, (list, tuple)) and len(lr) >= 2:
            row["refill_mm"] = _r(lr[1], 2)
        if not row.get("done"):
            # change was never confirmed complete (no change_done/freeze call)
            return
        if len(c["rows"]) < self.max_changes:
            c["rows"].append([row.get(k) for k in CHANGE_KEYS])
        else:
            c["cut"] += 1

    def _mem_sample(self):
        c = self.cur
        c["mem_at"] = time.time()
        m = host_memory()
        if m.get("avail_mb") is not None:
            c["avail_min"] = m["avail_mb"] if c["avail_min"] is None else min(c["avail_min"], m["avail_mb"])
        if m.get("rss_mb") is not None:
            c["rss_max"] = m["rss_mb"] if c["rss_max"] is None else max(c["rss_max"], m["rss_mb"])

    def _stall(self):
        """The stall watch's stalls of this print: indx_clog's per-print
        numbers (its stall watch's summary, the same as the print line's
        "host": stalls, stall_max_s, stall_s), else the session's from its
        status (printer["indx_clog"].stalls: n, max_s). None without any."""
        o = self._obj("indx_clog")
        sw = getattr(o, "stall", None) if o is not None else None
        if sw is not None and hasattr(sw, "summary"):
            try:
                d = sw.summary() or {}
                n = int(_num(d.get("stalls", 0), 0) or 0)
                # the shorter main loop holds too (indx_clog HoldWatch) [EL-PY-029]
                holds = d.get("holds") if isinstance(d.get("holds"), dict) else None
                if not n and not holds:
                    return None
                out = {"n": n, "max_s": round(float(_num(d.get("stall_max_s", 0), 0) or 0), 2),
                       "s": round(float(_num(d.get("stall_s", 0), 0) or 0), 1)}
                if holds:
                    out["holds"] = holds
                return out
            except Exception:
                pass
        s = self._status("indx_clog").get("stalls")
        if isinstance(s, dict):
            n = int(_num(s.get("n", 0), 0) or 0)
            if n:
                return {"session_n": n, "session_max_s": round(float(_num(s.get("max_s", 0), 0) or 0), 1)}
        return None

    def summary(self, result, st):
        c = self.cur
        sv = self._sv()
        hist = sv.get("z_touch_hist")
        hist = list(hist) if isinstance(hist, list) else []
        old = c["homes0"]
        # the entries the print added (the list keeps the last 30)
        k = 0
        while k < len(old) and hist[:len(old) - k] != old[k:]:
            k += 1
        new = hist[len(old) - k:] if old else hist
        scan = self._vars("_INDX_SCAN_MESH").get("last")
        mem = host_memory()
        rec = {"type": "summary", "v": SUMMARY_VERSION, "id": sv.get("indx_telemetry_id", ""), "ref": self.ref,
               "start": round(c["start"]), "end": round(time.time()), "result": result,
               "secs": round(_num(st.get("print_duration", 0), 0) or 0), "filament_mm": _r(st.get("filament_used"), 0),
               "tool0": c["tool0"], "keys": list(CHANGE_KEYS), "changes": c["rows"]}
        if c["cut"]:
            rec["changes_cut"] = c["cut"]
        if c["spot_why"]:
            rec["spot_why"] = dict(list(c["spot_why"].items())[:10])
        if new:
            rec["homes"] = [list(x)[:3] for x in new[-HOMES_MAX:]]
        if isinstance(scan, dict) and scan and repr(scan) != c["scan0"]:
            rec["scanner"] = {k: v for k, v in scan.items() if k != "profile"}
        rec["host"] = {"rss_mb_max": max(x for x in (c["rss_max"], mem.get("rss_mb"), 0) if x is not None),
                       "hwm_mb": mem.get("hwm_mb"), "swap_mb": mem.get("swap_mb"),
                       "avail_mb_min": c["avail_min"], "total_mb": mem.get("total_mb")}
        stall = self._stall()
        if stall:
            rec["stall"] = stall
        pel = int(_num(sv.get("bucket_pellets", 0), 0) or 0)
        if pel != c["pellets0"]:
            rec["pellets"] = max(0, pel - c["pellets0"]) if pel >= c["pellets0"] else pel
        ti = self._vars("_TC_INFILL")
        live = ti.get("live_loss")
        rec["refill_loss_mm3"] = _r(live if isinstance(live, (int, float)) else ti.get("refill_loss_mm3"), 2)
        mode = self._vars("_INDX_PARK_COOL").get("mode")
        if mode is not None:
            rec["park_cool_mode"] = str(mode)
        return rec

    def end(self, result, st):
        if self.cur is None:
            return
        self._row_close()
        try:
            rec = self.summary(result, st)
        except Exception:
            logging.exception("indx_data: could not build the print summary")
            self.cur = None
            return
        self.cur = None
        self.prev_busy = False
        line = json.dumps(rec, separators=(",", ":"), default=str)
        clog = self._obj("indx_clog")
        if clog is not None:
            if hasattr(clog, "append_lines"):
                clog.append_lines([line])
            elif hasattr(clog, "_log_append"):
                logging.warning("indx_data: indx_clog has no append_lines(); falling back to _log_append")
                clog._log_append([line])
        self.last = {"ref": rec["ref"], "result": result, "changes": len(rec["changes"]), "bytes": len(line),
                     "homes": len(rec.get("homes", [])), "scanner": "scanner" in rec}
        return rec

    def _shutdown(self):
        if self.cur is not None:
            try:
                self.end("shutdown", self._status("print_stats"))
            except Exception:
                logging.exception("indx_data: summary at shutdown")

    def cmd_INDX_PRINT_SUMMARY(self, gcmd):
        if self.cur is not None:
            gcmd.respond_info("INDX print summary: this print (%s) so far %d tool change%s; written when it ends." % (
                self.ref, len(self.cur["rows"]), "" if len(self.cur["rows"]) == 1 else "s"))
            return
        if not self.last:
            gcmd.respond_info("INDX print summary: none since Klipper started. Each print's summary is a summary line in logs/indx_log.jsonl.")
            return
        l = self.last
        gcmd.respond_info("INDX print summary %s: %s, %d tool change%s, %d Z home%s%s, %d bytes in logs/indx_log.jsonl" % (
            l["ref"], l["result"], l["changes"], "" if l["changes"] == 1 else "s", l["homes"],
            "" if l["homes"] == 1 else "s", ", a scanner mesh" if l["scanner"] else "", l["bytes"]))

    # ---- the support bundle ----
    def _names(self):
        """Tool names (personal) to T<n> in the bundle's text, and the upload
        token to a word: it is secret wherever a log line has it."""
        sv = self._sv()
        names = {}
        opt = sv.get("indx_upload_optin")
        if isinstance(opt, dict) and isinstance(opt.get("token"), str):
            names[opt["token"]] = "<token>"
        for k, v in sv.items():
            m = re.match(r"^t(\d+)_name$", k)
            if m and isinstance(v, str) and len(v) > 2:
                names[v] = "T" + m.group(1)
        db = sv.get("indx_tools_db")
        if isinstance(db, dict):
            for i, k in enumerate(sorted(db.keys())):
                if isinstance(k, str) and len(k) > 2 and k not in names:
                    names[k] = "<lib:%d>" % i
        return dict(sorted(names.items(), key=lambda kv: -len(kv[0])))

    def _bundle_parts(self):
        """What a bundle needs from Klipper's objects, read on the reactor
        before its thread starts."""
        clog = self._obj("indx_clog")
        settings = {}
        if clog is not None and hasattr(clog, "_settings"):
            try:
                settings = clog._settings()
            except Exception:
                logging.exception("indx_data: settings snapshot")
        args = self.printer.get_start_args() if hasattr(self.printer, "get_start_args") else {}
        info = {"klipper": args.get("software_version", ""),
                "indx": clog._indx_version() if clog is not None and hasattr(clog, "_indx_version") else "",
                "id": self._sv().get("indx_telemetry_id", "")}
        return settings, self._names(), info, args.get("log_file") or os.path.join(self.logs, "klippy.log")

    def cmd_INDX_SUPPORT_BUNDLE(self, gcmd):
        st = self._status("print_stats").get("state")
        if st in ("printing", "paused"):
            raise gcmd.error("INDX_SUPPORT_BUNDLE: not during a print (it reads and packs several MB). Make it after the print.")
        if self.bundle["busy"]:
            raise gcmd.error("INDX_SUPPORT_BUNDLE: one is being made already.")
        if self.report["busy"]:
            # [EL-DATA-016] the interface's count gives way to a bundle someone asked
            # for: it stops at its next throttle point and is made again later
            self.report_yield = True
            self.bundle_stop = True
            th = self.bundle_thread
            if th is not None and th.is_alive():
                th.join(BUNDLE_JOIN_S)
            if th is not None and th.is_alive():
                raise gcmd.error("INDX_SUPPORT_BUNDLE: the support report for the INDX Suite interface is still being made. "
                                 "Make the bundle in a moment.")
            self.report["busy"] = False
        kb_k = gcmd.get_int("KLIPPY_KB", self.klippy_kb, minval=64, maxval=16384)
        kb_m = gcmd.get_int("MOONRAKER_KB", self.moonraker_kb, minval=64, maxval=16384)
        settings, names, info, klippy_log = self._bundle_parts()
        self.bundle.update(busy=True, error="")
        gcode = self.printer.lookup_object("gcode")
        gcmd.respond_info("INDX > Making the support bundle (a few seconds; nothing is uploaded)...")
        # [EL-DATA-012] the bundle stops when a print starts or the printer begins to
        # move: the reactor's timer below reads the state (the bundle's thread
        # never calls into Klipper's objects) and sets a flag the thread reads
        # at its throttle points
        self.bundle_stop = False
        self.bundle_pos = None
        timer = self.reactor.register_timer(self._bundle_watch, self.reactor.NOW)

        def done(eventtime, res):
            self.reactor.unregister_timer(timer)
            stopped = res.pop("stopped", False)
            self.bundle.update(busy=False, **res)
            if stopped:
                gcode.respond_info("INDX > The support bundle was stopped because a print started or the printer began "
                                   "to move. Make it again after the print.")
            elif res.get("error"):
                gcode.respond_info("INDX > The support bundle could not be made: %s" % res["error"])
            else:
                gcode.respond_info("INDX > Support bundle: logs/%s (%d kB). Download it from the INDX Suite interface (Help, "
                                   "Still stuck?) or the logs folder, and send it where you ask for help. REPORT.md "
                                   "in it is one page of what its logs say. Network "
                                   "addresses, host and user names, passwords, keys, Wi-Fi values and print file names are taken out; "
                                   "nothing was sent anywhere." % (res["file"], max(1, res["bytes"] // 1024)))

        gone = self.bundle_gone

        def work():
            try:
                # stops for either reason: the printer goes (a restart), or a
                # print started (the watch's flag)
                res = make_bundle(self.logs, settings, names, info, klippy_log, kb_k * 1024, kb_m * 1024, self.keep,
                                  stop=lambda: gone.is_set() or self.bundle_stop)
            except BundleStopped:
                if gone.is_set():
                    # the printer is going: its reactor is not called into
                    logging.info("indx_data: the support bundle stopped: Klipper restarts")
                    return
                res = {"error": BUNDLE_STOPPED, "stopped": True}
            except Exception as e:
                logging.exception("indx_data: support bundle")
                res = {"error": str(e)[:200]}
            if not gone.is_set():
                self.reactor.register_async_callback(lambda et: done(et, res))
        self.bundle_thread = threading.Thread(target=work, name="indx-bundle", daemon=True)
        self.bundle_thread.start()

    # ---- the report as data, for the Help tab of the INDX Suite interface [EL-DATA-016] ----
    def cmd_INDX_SUPPORT_REPORT(self, gcmd):
        """The counts of the support report from the INDX log alone, written
        to logs/indx_report.json for the interface. QUIET=1 is the interface's own
        call: it says nothing, and does nothing where a typed call would
        refuse, when the printer is busy, or when the file is fresh."""
        quiet = gcmd.get_int("QUIET", 0)
        st = self._status("print_stats").get("state")
        why = ""
        if st in ("printing", "paused"):
            why = "not during a print. Make it after the print."
        elif self.bundle["busy"]:
            why = "a support bundle is being made. Make it after that."
        elif self.report["busy"]:
            why = "one is being made already."
        if why:
            if quiet:
                return
            raise gcmd.error("INDX_SUPPORT_REPORT: " + why)
        if quiet and (self._status("idle_timeout").get("state") == "Printing"
                      or (self.report["at"] and not self.report["error"]
                          and 0 <= time.time() - self.report["at"] < REPORT_FRESH_S)):
            return
        clog = self._obj("indx_clog")
        args = self.printer.get_start_args() if hasattr(self.printer, "get_start_args") else {}
        info = {"klipper": args.get("software_version", ""),
                "indx": clog._indx_version() if clog is not None and hasattr(clog, "_indx_version") else "",
                "id": self._sv().get("indx_telemetry_id", "")}
        names = self._names()
        self.report.update(busy=True, error="")
        gcode = self.printer.lookup_object("gcode")
        # stopped like a bundle: a print starts or the printer begins to move
        self.bundle_stop = False
        self.bundle_pos = None
        timer = self.reactor.register_timer(self._bundle_watch, self.reactor.NOW)

        def done(eventtime, res):
            self.reactor.unregister_timer(timer)
            gave_way, self.report_yield = self.report_yield, False
            if gave_way and res.get("error"):
                self.report["busy"] = False             # stopped for a bundle: no error, nothing to say
                return
            self.report.update(busy=False, **dict((k, res[k]) for k in ("file", "at", "error") if k in res))
            if quiet:
                return
            if res.get("error"):
                gcode.respond_info("INDX > The support report could not be made: %s" % res["error"])
            else:
                gcode.respond_info("INDX > Support report: %d different stop message%s in the INDX log. The INDX Suite interface shows "
                                   "it under Help, What the Log Shows (logs/%s). It counts by fixed rules: no cause, no "
                                   "advice." % (res.get("stops", 0), "" if res.get("stops", 0) == 1 else "s", res["file"]))

        gone = self.bundle_gone

        def work():
            try:
                res = make_report_data(self.logs, names, info, stop=lambda: gone.is_set() or self.bundle_stop)
            except BundleStopped:
                if gone.is_set():
                    return
                res = {"error": REPORT_STOPPED}
            except Exception as e:
                logging.exception("indx_data: support report")
                # an OSError's own text names the file with its home folder: the reason alone
                res = {"error": (getattr(e, "strerror", None) or type(e).__name__ if isinstance(e, OSError) else str(e))[:200]}
            if not gone.is_set():
                self.reactor.register_async_callback(lambda et: done(et, res))
        self.bundle_thread = threading.Thread(target=work, name="indx-report", daemon=True)
        try:
            self.bundle_thread.start()
        except Exception:
            self.reactor.unregister_timer(timer)
            self.report.update(busy=False, error="the printer's computer could not start it")
            if quiet:
                return
            raise gcmd.error("INDX_SUPPORT_REPORT: the printer's computer could not start it. Try again.")

    def _bundle_stop(self):
        """klippy:disconnect: a bundle being made stops at its next line and
        its part file goes; joined for at most BUNDLE_JOIN_S (a restart does
        not wait on it longer: it ends by itself soon after). [EL-PY-037]"""
        self.bundle_gone.set()
        th, self.bundle_thread = self.bundle_thread, None
        if th is not None and th.is_alive():
            th.join(BUNDLE_JOIN_S)

    def _bundle_watch(self, eventtime):
        """While a bundle is made, on the reactor: a print started (print_stats
        printing or paused) or the printer began to move (the toolhead's
        commanded position left where it was at the watch's first look: the
        moves of a command just before the bundle do not count) stops it.
        Not idle_timeout's "Printing": a heater, fan, LED or output pin
        command sets that too without a move, and a printer whose own macros
        send one every second never got a bundle made [EL-DATA-017]."""
        try:
            if not (self.bundle["busy"] or self.report["busy"]) or self.bundle_stop:
                return self.reactor.NEVER
            state = self._status("print_stats", eventtime).get("state")
            pos = self._toolhead_pos()
            if self.bundle_pos is None:
                self.bundle_pos = pos
            moving = pos is not None and pos != self.bundle_pos
            if state in ("printing", "paused") or moving:
                self.bundle_stop = True
                return self.reactor.NEVER
        except Exception:
            logging.exception("indx_data: support bundle watch")
        return eventtime + BUNDLE_WATCH_S

    def _toolhead_pos(self):
        """The toolhead's commanded position (X, Y, Z, E and any extra axes),
        rounded to a micron, or None without a toolhead. A queued move,
        a home or an extrusion changes it; a heater, fan, LED or pin
        command does not."""
        th = self._obj("toolhead")
        try:
            return tuple(round(float(v), 3) for v in th.get_position()) if th is not None else None
        except Exception:
            return None

    def get_status(self, eventtime):
        return {"ref": self.ref, "printing": self.cur is not None, "last": dict(self.last), "bundle": dict(self.bundle),
                "report": dict(self.report)}


def host_memory():
    out = {}
    try:
        with open("/proc/self/status") as fh:
            for line in fh:
                k, _, v = line.partition(":")
                if k in ("VmRSS", "VmHWM", "VmSwap"):
                    out[{"VmRSS": "rss_mb", "VmHWM": "hwm_mb", "VmSwap": "swap_mb"}[k]] = int(v.split()[0]) // 1024
    except Exception:
        pass
    try:
        with open("/proc/meminfo") as fh:
            for line in fh:
                k, _, v = line.partition(":")
                if k in ("MemTotal", "MemAvailable"):
                    out[{"MemTotal": "total_mb", "MemAvailable": "avail_mb"}[k]] = int(v.split()[0]) // 1024
    except Exception:
        pass
    return out


# README.txt's first lines
INTRO = """INDX support bundle, made {when} on the printer by INDX_SUPPORT_BUNDLE.
Nothing in it was sent anywhere: you decide where it goes (a support ticket,
the Bondtech Discord)."""
README = """{intro}

Klipper: {klipper}
INDX: {indx}
Install id (random, tells logs from the same printer apart): {id}
Clock (the printer's, for the times in REPORT.md): {clock}

Files:
  REPORT.md         start here: one page of what the files below say,
                    counted and sorted by fixed rules. The stops and errors
                    and how often each came, the log's lines around the
                    last stop, parks by time on the head, a row per tool,
                    the prints, setup, the settings changed on the INDX
                    page, Klipper's shutdowns and tracebacks. It gives no
                    cause and no advice: the files below are the source.
                    It is made automatically and can be wrong or incomplete;
                    it is not a diagnosis and not a statement from Bondtech.
                    Made on the printer from these same files after the
                    redaction, so it is as safe to post as they are.
  indx_log.jsonl    INDX's own log: one line per print (type print), its
                    summary (type summary), setup steps, events and feedback.
                    A long print's log is kept in parts until the printer
                    is idle again; they are joined here, oldest first. A
                    line of type cut says how much was left out there.
  indx_log_kept.jsonl  copies of the lines that matter most from a long
                    print: errors, stops and warnings, shutdowns, feedback,
                    each print's start (type event, kind print_start, with
                    the print's ref) and settings lines, each with "kept":1.
                    A print of many days drops the middle of its log; these
                    stay. A line may be in both files. Only when there is
                    one.
  indx_trends.json  wear trends per tool (tool names replaced by T numbers)
  settings.json     the printer.cfg sections INDX reads, the INDX settings,
                    macro variables and saved calibration
  klippy.log        Klipper's log from its start, the whole current file.
                    The bulk is thinned: one Stats line in ten is kept, and
                    all of them in the minute before an error or a
                    shutdown; the toolhead limit lines are left out. A line
                    in the log says how many were left out and where.
                    Tracebacks and error messages are whole. Klipper writes
                    the whole config into the log at every start: the newest
                    dump is kept in full (about 1 MB), each earlier one is
                    one line that says how long it was and whether it was
                    the same. When the log is short (under {kk} kB of lines:
                    it is new, or Klipper was restarted often), the logs
                    before it are added, newest first and the oldest on top,
                    each under a line with its name, until {kk} kB are used.
                    A log of more than 24 MB after thinning is cut at its
                    oldest end, with a line that says so; its tracebacks
                    stay, at the end.
  moonraker.log     the last {mk} kB of Moonraker's log

Taken out of every file, line by line: IP addresses (v4 and v6), MAC
addresses, URLs, host names, passwords, tokens and API keys, Wi-Fi names and
keys, e-mail addresses, serial device ids, CAN uuids, user names (home
folders are shown as ~), tool names and print or model file names (a code
instead, the same for the same file). Not included: print files, the
console history (send a copy or screenshot of the console with it), camera
images, moonraker.conf.
{missing}"""


def _rename_tools(tools, names):
    """[EL-DATA-006] The trends' tool keys to T numbers: a known name takes its
    number from the bundle's name map, a T<n> stays, any other is "tool <i>"
    (sorted order, so the same each time)."""
    out = {}
    for i, k in enumerate(sorted(tools, key=str)):
        new = names.get(k) if isinstance(k, str) else None
        if new is None:
            new = k if re.match(r"^T\d+$", str(k)) else "tool %d" % i
        if new in out:
            new = "tool %d" % i
        out[new] = tools[k]
    return out


# a restart waits at most this long (s) for a bundle being made to stop
BUNDLE_JOIN_S = 2.0


def make_bundle(logs, settings, names, info, klippy_log, klippy_bytes, moonraker_bytes, keep, now=None,
                host=None, user=None, stop=None):
    """Write the bundle; returns {"file", "bytes", "at"} (runs in a thread).
    stop: called at the throttle points and at every line; when it returns True
    the partial zip is removed and BundleStopped is raised."""
    now = now or time.time()
    try:
        return _make_bundle(logs, settings, names, info, klippy_log, klippy_bytes, moonraker_bytes, keep, now,
                            host, user, stop)
    except Exception:
        try:
            os.remove(os.path.join(logs, _bundle_name(now) + ".part"))
        except OSError:
            pass
        raise


def make_report_data(logs, names, info, now=None, host=None, user=None, stop=None):
    """[EL-DATA-016] The support report's counts for the INDX Suite interface: the INDX
    log and its kept copies through the bundle's own redaction and
    indx_report.py's own counting, so the interface shows what a bundle's
    REPORT.md would say of the same log. klippy.log is not read (the interface
    has Klipper's state live, and it is the slow part of a bundle). Written
    whole to logs/indx_report.json, one file that is replaced each time.
    Runs in a thread; stop as in make_bundle. Returns {"file", "at", "stops"}."""
    now = now or time.time()
    try:
        host = host if host is not None else socket.gethostname()
    except Exception:
        host = ""
    try:
        user = user if user is not None else getpass.getuser()
    except Exception:
        user = ""
    red = Redactor(host, user, names, info.get("id", ""))
    rep = _report_module().Report()
    n = 0
    for kept, paths, budget in ((False, indx_log_files(logs), LOG_MAX_KB * 1024), (True, indx_kept_files(logs), KEPT_BUDGET)):
        for ln in indx_log_lines(paths, budget):
            n += 1
            if n % REPORT_PAUSE_LINES == 0:
                _pause(stop)
            rep.log_line(red.json_line(ln), kept=kept)
    if stop is not None and stop():
        raise BundleStopped()
    rep.set_info(when=time.strftime("%Y-%m-%d %H:%M", time.localtime(now)), klipper=red.version(info.get("klipper")),
                 indx=red.version(info.get("indx")), install_id=info.get("id", ""))
    rep.offset = getattr(time.localtime(now), "tm_gmtoff", None)
    data = rep.data()
    data["made"] = int(now)             # never ahead of the clock: QUIET=1 reads its age
    try:
        data["brief"] = rep.brief()
    except Exception:
        logging.exception("indx_data: support report, the short text")
        data["brief"] = ""
        data["failed"] = list(data.get("failed") or []) + ["brief"]
    path = os.path.join(logs, REPORT_FILE)
    tmp = path + ".part"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, path)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    stops = data.get("stops") or {}
    return {"file": REPORT_FILE, "at": data["made"], "stops": len(stops.get("rows") or ()) + int(stops.get("more") or 0)}


class NulMarks:
    """Replaces each run of NUL bytes in log text (a power cut leaves them in
    the file, and an editor then takes the whole file for UTF-16) with one
    marker, "[<n> NUL bytes removed]". A line at a time: a run that ends a
    piece of an overlong line is held, and joins the run that starts the next
    piece, so a run split between two reads is still one marker."""

    RX_RUN = re.compile("\0+")

    def __init__(self):
        self.held = 0

    @staticmethod
    def mark(n):
        return "[%d NUL bytes removed]" % n

    def clean(self, ln):
        if not self.held and "\0" not in ln:
            return ln
        pre = ""
        if self.held:
            lead = len(ln) - len(ln.lstrip("\0"))
            self.held += lead
            ln = ln[lead:]
            if not ln:
                return ""
            pre = self.mark(self.held)
            self.held = 0
        if ln.endswith("\0"):
            # no line end: the piece goes on in the next line
            tail = len(ln) - len(ln.rstrip("\0"))
            self.held = tail
            ln = ln[:-tail]
        return pre + self.RX_RUN.sub(lambda m: self.mark(len(m.group(0))), ln)

    def flush(self):
        """The marker of a run the file ended in, or ""."""
        n, self.held = self.held, 0
        return self.mark(n) if n else ""


def _bundle_name(now):
    return "indx_support_%s.zip" % time.strftime("%Y%m%d-%H%M%S", time.localtime(now))


def _make_bundle(logs, settings, names, info, klippy_log, klippy_bytes, moonraker_bytes, keep, now, host, user,
                 stop):
    try:
        host = host if host is not None else socket.gethostname()
    except Exception:
        host = ""
    try:
        user = user if user is not None else getpass.getuser()
    except Exception:
        user = ""
    red = Redactor(host, user, names, info.get("id", ""))
    name = _bundle_name(now)
    path = os.path.join(logs, name)
    tmp = path + ".part"
    missing = []
    if stop is not None and stop():
        raise BundleStopped()
    # [EL-DATA-015] the report reads each line as the zip gets it (after the
    # redaction): REPORT.md says what the files next to it say. A fault in it
    # never costs the bundle: it is logged and the bundle goes on without one.
    rep = None
    try:
        rep = _report_module().Report()
    except Exception:
        logging.exception("indx_data: the support report")

    def see(fn):
        def feed(ln):
            nonlocal rep
            if rep is not None:
                try:
                    fn(rep, ln)
                except Exception:
                    logging.exception("indx_data: the support report")
                    rep = None
        return feed
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        def add_lines(arcname, lines, feed=None, clean=red.line):
            n = 0
            nul = NulMarks()
            with zf.open(arcname, "w") as out:
                for ln in lines:
                    if stop is not None and stop():
                        raise BundleStopped()
                    ln = clean(nul.clean(ln))
                    out.write(ln.encode("utf-8"))
                    if feed is not None and ln:
                        feed(ln)
                    n += 1
                ln = nul.flush()
                if ln:
                    out.write(ln.encode("utf-8"))
                    if feed is not None:
                        feed(ln)
            return n

        # [EL-DATA-009] the INDX log: its parts in order (a long print's log
        # is rotated until the printer is idle again), as one file
        parts = indx_log_files(logs)
        if parts:
            add_lines("indx_log.jsonl", indx_log_lines(parts, LOG_MAX_KB * 1024), see(lambda r, ln: r.log_line(ln)), red.json_line)
        else:
            missing.append("indx_log.jsonl")
        # [EL-DATA-010] the kept copies: a file of its own, the same
        # redaction (the lines also in indx_log.jsonl are there twice)
        kept = indx_kept_files(logs)
        if kept:
            add_lines("indx_log_kept.jsonl", indx_log_lines(kept, KEPT_BUDGET), see(lambda r, ln: r.log_line(ln, kept=True)),
                      red.json_line)
        for arc, src, cap in (("klippy.log", klippy_log, klippy_bytes),
                              ("moonraker.log", os.path.join(logs, "moonraker.log"), moonraker_bytes)):
            if stop is not None and stop():
                raise BundleStopped()
            if src and os.path.exists(src):
                if arc == "klippy.log":
                    add_lines(arc, klippy_lines(src, cap, stop=stop), see(lambda r, ln: r.klippy_line(ln)))
                else:
                    add_lines(arc, tail_lines(src, cap))
            else:
                missing.append(arc)
        tpath = os.path.join(logs, "indx_trends.json")
        try:
            with open(tpath, encoding="utf-8") as fh:
                trends = json.load(fh)
            # [EL-DATA-006] the file is {"v": n, "tools": {<tool name>: {...}}}: the names are the keys one
            # level down, not the file's own keys; "v" and the rest stay
            tools = trends.pop("tools", None) if isinstance(trends, dict) else None
            trends = red.tree(trends)
            if isinstance(tools, dict):
                trends["tools"] = {k: red.tree(v) for k, v in _rename_tools(tools, names).items()}
            elif tools is not None:
                trends["tools"] = red.tree(tools, "free")
            add_lines("indx_trends.json", [json.dumps(trends, indent=1, sort_keys=True)], clean=str)
        except (OSError, ValueError):
            missing.append("indx_trends.json")
        if settings:
            # [EL-DATA-006] redacted as a whole, then written: each line of the file is only a part of its JSON.
            # The report reads the settings as the zip has them, like the logs
            settings = red.tree(json.loads(json.dumps(settings, sort_keys=True, default=str)), "settings")
            add_lines("settings.json", (ln + "\n" for ln in json.dumps(settings, indent=1, sort_keys=True,
                                                                       ensure_ascii=False).split("\n")), clean=str)
            if rep is not None:
                try:
                    rep.set_settings(settings)
                except Exception:
                    logging.exception("indx_data: the support report's settings")
        else:
            missing.append("settings.json")
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(now))
        clock = getattr(time.localtime(now), "tm_gmtoff", None)
        text = None
        if rep is not None:
            try:
                rep.set_info(when=when, klipper=red.version(info.get("klipper")),
                             indx=red.version(info.get("indx")), install_id=info.get("id", ""))
                rep.offset = clock
                text = rep.render()
            except Exception:
                logging.exception("indx_data: the support report")
        if text:
            # every line the report read was redacted, so it goes in as it is:
            # redacting it once more would only rewrite the report's own words
            # where a tool's name is one of them, and REPORT.md would no longer
            # be what indx_report.py gives for the finished zip
            if stop is not None and stop():
                raise BundleStopped()
            zf.writestr(_report_module().REPORT_NAME, text)
        else:
            missing.append("REPORT.md")
        zf.writestr("README.txt", README.format(
            intro=INTRO.format(when=when), klipper=red.version(info.get("klipper")),
            indx=red.version(info.get("indx")), id=info.get("id", ""),
            clock=_utc(clock), kk=klippy_bytes // 1024,
            mk=moonraker_bytes // 1024,
            missing=("\nNot found on this printer: %s\n" % ", ".join(missing)) if missing else ""))
    os.replace(tmp, path)
    # only the newest bundles stay (INDX's own files only)
    own = sorted(f for f in os.listdir(logs) if re.match(r"^indx_support_\d{8}-\d{6}\.zip$", f))
    for f in own[:-keep]:
        try:
            os.remove(os.path.join(logs, f))
        except OSError:
            pass
    return {"file": name, "bytes": os.path.getsize(path), "at": round(now)}


def load_config(config):
    return IndxData(config)
