#!/usr/bin/env python3
# INDX indx.cfg upgrade: rewrites a machine's indx.cfg to the INDX Suite template,
# keeping the machine's values. install.sh runs it when an indx.cfg is
# already there, and the INDX Suite interface's Updates repair (moonraker_extras/indx.py)
# runs it after an update.
#
#   python3 indx_migrate.py [--dry-run] [--diff] [--json] <indx.cfg> [<template>]
#
# The template defaults to macros/indx.cfg next to this folder. The new file
# is the template's text (its comments and layout) with every option set to
# the machine's value where its file has the same section and option:
#   - options the template has and the file lacks get the template default
#     (INDX Suite settings an old file did not have: the INDX Suite interface sets them then);
#   - main's renamed options carry their value to the new name (RENAMED);
#     when the new name is there too, the renamed one wins (it was the one in
#     force) and the other is kept as a comment. This is only for a file with
#     no home_check_seat;
#   - a file from INDX main's public release is told apart by the options only
#     it has (MAIN_ONLY): trigger_offset, in every public version, and
#     seat_check_enabled, seat_min_force_g, seat_empty_max_g and
#     park_min_change_g (the check of every pickup and park), in the current
#     one. An INDX Suite file has home_check_seat and home_min_force_g too, so those
#     two say nothing; in an INDX Suite file they are the user's and are kept. In a
#     main file the four go to the commented block, as INDX Suite checks every pickup
#     and park from per-tool values. home_check_seat keeps a True and gets
#     INDX Suite's default for main's default False (never chosen). home_min_force_g
#     is never carried over: in main it is only the level of the check before
#     G28 Z, in INDX Suite it also judges every pickup, so INDX Suite's default is used and
#     the report says so with the old value;
#   - main's options INDX Suite does not read go to a commented block at the end of
#     the file, with their old values (OBSOLETE);
#   - the machine's tools stay as they are: tN_x / tN_dock_y pairs and
#     [gcode_macro T<n>] sections beyond the template are kept, template ones
#     the file lacks are left out;
#   - any other option of its own stays active, under a comment, and any
#     section the template lacks is appended unchanged;
#   - description lines come from the template;
#   - a value that is still an earlier template default the template has
#     since changed from measured data (RAISED) gets the new default, and
#     the report says so; any other value is the machine's and is kept.
#     A file whose only change is such a default is rewritten too.
# The old file is copied to <indx.cfg>.before-v1-<YYYYMMDD-HHMM> first. A file
# that already has every option the result would have is not touched, so it
# is safe to run again. A file that does not parse is not touched either
# (exit code 2); 0 means done or nothing to do.
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
import argparse
import difflib
import json
import os
import re
import shutil
import sys
import time

TP = "gcode_macro tool_positions"
# main's option -> INDX Suite's option (section TOOL_POSITIONS). The pickup check of
# main used seat_min_force_g and was switched with seat_check_enabled; INDX Suite
# checks pickups and G28 against home_min_force_g, switched by home_check_seat.
RENAMED = {
    (TP, "variable_seat_check_enabled"): "variable_home_check_seat",
    (TP, "variable_seat_min_force_g"): "variable_home_min_force_g",
}
# Current main: the check of every pickup and park. Not renamed onto anything.
PICKUP_PARK = ("variable_seat_check_enabled", "variable_seat_min_force_g", "variable_seat_empty_max_g",
               "variable_park_min_change_g")
PICKUP_PARK_WHY = "not used: INDX Suite checks every pickup and park from per-tool values measured in the setup"
# Options only a file of main's public release has (active lines; a line
# commented out by an earlier migration does not count). trigger_offset is in
# TOOL_POSITIONS of every public version and never in INDX Suite's.
MAIN_ONLY = PICKUP_PARK + ("variable_trigger_offset",)
# main's default of its homing check switch: in a main file it is not a choice.
MAIN_HOME_DEFAULT = {"variable_home_check_seat": "False"}
HOME_MIN_WHY = ("in INDX Suite this level also judges every pickup; set it again in the INDX Suite interface if you need another")


def from_main(opts):
    """True for the TOOL_POSITIONS options of a file of main's public release.
    The first generation (seat_check_enabled / seat_min_force_g without
    home_check_seat) has its own rename and is not counted here."""
    if "variable_home_check_seat" not in opts and any(o in opts for (_, o) in RENAMED):
        return False
    return any(o in opts for o in MAIN_ONLY)
# main's options with no INDX Suite setting, and why
OBSOLETE = {
    (TP, "variable_seat_empty_max_g"): "INDX Suite uses its own empty-head limit (per tool from its seat, at most retry_empty_max_g 250 g, in _INDX_CONSTANTS)",
    (TP, "variable_park_min_change_g"): "INDX Suite checks a park against its own limit (min_change_g, 380 g, in _INDX_PARK_CHECK)",
    (TP, "variable_trigger_offset"): "the dock approach is INDX hardware now: the magnet line 9 mm in front of dock_y (magnet_offset in _INDX_CONSTANTS)",
}
# Template defaults changed from measured data: (section, option) -> (the
# earlier default, why). Only that exact value moves to the template's; a
# value set in the INDX Suite interface is a saved override and is not in this file.
# [EL-TC-134]
RAISED = {
    (TP, "variable_lc_stick_g"): (80.0, "the park stick measured across printers (beta 10 to 13) has a median "
                                        "99th percentile of 140 g"),
}
TOOL_OPT = re.compile(r"^variable_t(\d+)_(x|dock_y)$")
TOOL_SEC = re.compile(r"^gcode_macro t(\d+)$")
HEADER = re.compile(r"^\[([^\]]+)\]\s*([#;].*)?$")
OPTION = re.compile(r"^([^\s:=#;\[][^:=]*?)\s*[:=]")
OLD_TITLE = "#  SETTINGS INDX v1 NO LONGER USES"
BANNER = "#" * 69


class ParseError(Exception):
    pass


def sec_key(name):
    return " ".join(name.split()).lower()


def short(sec, opt=None):
    """TOOL_POSITIONS home_check_seat for gcode_macro TOOL_POSITIONS variable_home_check_seat"""
    s = sec[12:] if sec.lower().startswith("gcode_macro ") else sec
    if opt is None:
        return s
    return "%s %s" % (s, opt[9:] if opt.startswith("variable_") else opt)


def split_value(line):
    """(prefix up to the value, value, inline comment with its spaces)"""
    m = OPTION.match(line)
    rest = line[m.end():]
    lead = len(rest) - len(rest.lstrip())
    prefix, rest = line[:m.end() + lead], rest[lead:]
    c = re.search(r"\s[#;]", rest)
    if c is None:
        return prefix, rest.rstrip(), ""
    return prefix, rest[:c.start()].rstrip(), rest[c.start():].rstrip()


def parse(lines, what):
    """Sections in file order: {key, name, head, opts: {option: (first, last)}}.
    Follows Klipper's config reader: options lower case, indented lines
    continue the option above (blank and comment lines in between too)."""
    secs, cur, i, n = [], None, 0, len(lines)
    while i < n:
        line = lines[i]
        s = line.strip()
        if not s or s[0] in "#;":
            i += 1
            continue
        if line[0] in " \t":
            raise ParseError("%s line %d: indented line outside an option: %s" % (what, i + 1, s[:60]))
        if s.startswith("["):
            m = HEADER.match(s)
            if not m:
                raise ParseError("%s line %d: bad section header: %s" % (what, i + 1, s[:60]))
            cur = {"key": sec_key(m.group(1)), "name": m.group(1).strip(), "head": i, "opts": {}}
            secs.append(cur)
            i += 1
            continue
        m = OPTION.match(line)
        if not m:
            raise ParseError("%s line %d: not a section, option or comment: %s" % (what, i + 1, s[:60]))
        if cur is None:
            raise ParseError("%s line %d: option before any section: %s" % (what, i + 1, s[:60]))
        last, j = i, i + 1
        while j < n:
            t = lines[j]
            if not t.strip() or (t[0] not in " \t" and t.lstrip()[0] in "#;"):
                j += 1
            elif t[0] in " \t":
                last = j
                j += 1
            else:
                break
        cur["opts"][m.group(1).strip().lower()] = (i, last)
        i = last + 1
    return secs


def value_of(lines, span):
    """The option's value as Klipper reads it, and its continuation lines."""
    first, last = span
    return split_value(lines[first])[1], lines[first + 1:last + 1]


def old_block(lines):
    """(start, end) of the block of no longer used settings, or None."""
    for i, line in enumerate(lines):
        if line.rstrip() == OLD_TITLE:
            start = i - 1 if i > 0 and lines[i - 1].startswith("####") else i
            end = i + 1
            while end < len(lines) and (not lines[end].strip() or lines[end].lstrip()[0] in "#;"):
                end += 1
            return start, end
    return None


def migrate(user_text, tmpl_text, stamp):
    """(new text, report). Raises ParseError."""
    ul = user_text.splitlines()
    tl = tmpl_text.splitlines()
    ob = old_block(ul)
    old_lines = []
    if ob:
        old_lines = ul[ob[0] + 3:ob[1]]
        while old_lines and not old_lines[-1].strip():
            old_lines.pop()
    usecs = parse(ul, "your indx.cfg")
    tsecs = parse(tl, "the template")
    umap = {}
    for s in usecs:
        umap.setdefault(s["key"], {"name": s["name"], "opts": {}})["opts"].update(s["opts"])
    tkeys = {s["key"] for s in tsecs}
    rep = {"kept": 0, "added": [], "renamed": [], "obsolete": [], "own": [], "tools_kept": [], "sections_kept": [],
           "left_out": [], "seat_checks": [], "defaults": []}
    gone = []          # (section name, option, value, why) for the commented block
    pickup_gone = False

    # what goes where in the template
    drop_sec = set()
    before, after = {}, {}
    for s in tsecs:
        u = umap.get(s["key"])
        m = TOOL_SEC.match(s["key"])
        if m and u is None:
            drop_sec.add(s["key"])
            rep["left_out"].append(short(s["name"]))
            continue
        if u is None:
            continue
        topts = s["opts"]
        # a file of main's public release: no renames there
        cur_main = s["key"] == TP and from_main(u["opts"])
        s["cur_main"] = cur_main
        renamed_to = {} if cur_main else {RENAMED[(s["key"], o)]: o for o in u["opts"] if (s["key"], o) in RENAMED}
        tool_extra, own = [], []
        for o, span in u["opts"].items():
            if o in topts:
                continue
            val = value_of(ul, span)[0]
            if cur_main and o in PICKUP_PARK:
                rep["seat_checks"].append("%s %s: not carried over, INDX Suite checks every pickup and park from per-tool "
                                          "values measured in the setup (kept as a comment at the end)" % (o[9:], val))
                gone.append((s["name"], o, val, ""))
                pickup_gone = True
                continue
            if (s["key"], o) in RENAMED and not cur_main:
                new = RENAMED[(s["key"], o)]
                if new in topts:
                    rep["renamed"].append("%s %s -> %s" % (o[9:], val, new[9:]))
                    gone.append((s["name"], o, val, "now %s, which has this value" % new[9:]))
                    nv = value_of(ul, u["opts"][new])[0] if new in u["opts"] else None
                    if nv is not None and nv != val:
                        gone.append((s["name"], new, nv, "replaced by the value of %s" % o[9:]))
                    continue
            if (s["key"], o) in OBSOLETE:
                rep["obsolete"].append("%s %s" % (short(s["name"], o), val))
                gone.append((s["name"], o, val, "not used: " + OBSOLETE[(s["key"], o)]))
            elif TOOL_OPT.match(o):
                tool_extra.append((int(TOOL_OPT.match(o).group(1)), span))
                rep["tools_kept"].append(o[9:])
            else:
                own.append(span)
                rep["own"].append(short(s["name"], o))
        tool_spans = [v for o, v in topts.items() if TOOL_OPT.match(o)]
        if tool_extra:
            anchor = max(v[1] for v in tool_spans) if tool_spans else max(v[1] for v in topts.values())
            out, prev = [], None
            for t, span in sorted(tool_extra, key=lambda x: x[0]):
                if t != prev:
                    out.append("#")
                    prev = t
                out.extend(ul[span[0]:span[1] + 1])
            after.setdefault(anchor, []).extend(out)
        if own:
            out = ["# Kept from your indx.cfg: not in the INDX template"]
            for span in own:
                out.extend(ul[span[0]:span[1] + 1])
            if "gcode" in topts:
                before.setdefault(topts["gcode"][0], []).extend(out)
            else:
                after.setdefault(max(v[1] for v in topts.values()), []).extend(out)
        s["renamed_to"] = renamed_to

    # the template, with the machine's values
    out = []
    owner = {}
    for s in tsecs:
        for o, span in s["opts"].items():
            owner[span[0]] = (s, o, span)
    heads = {s["head"]: s for s in tsecs}
    skip_to = -1
    dropping = False
    for i, line in enumerate(tl):
        if i <= skip_to:
            if i in after:
                out.extend(after[i])
            continue
        if i in heads:
            dropping = heads[i]["key"] in drop_sec
        if dropping and (i in heads or i in owner):
            if i in owner:
                skip_to = owner[i][2][1]
            continue
        out.extend(before.get(i, []))
        if i in owner:
            s, o, span = owner[i]
            skip_to = span[1]
            u = umap.get(s["key"])
            src = None
            if u is not None and o != "description":
                if o in s.get("renamed_to", {}):
                    src = s["renamed_to"][o]
                elif o in u["opts"]:
                    src = o
            if src is None:
                if u is not None and TOOL_OPT.match(o) and o not in u["opts"]:
                    rep["left_out"].append(short(s["name"], o))
                    if out and out[-1].strip() == "#":
                        out.pop()
                else:
                    if o != "description":
                        rep["added"].append(short(s["name"], o))
                    out.extend(tl[span[0]:span[1] + 1])
            else:
                uval, ucont = value_of(ul, u["opts"][src])
                tprefix, tval, tcom = split_value(tl[span[0]])
                tcont = tl[span[0] + 1:span[1] + 1]
                if s.get("cur_main") and o == "variable_home_min_force_g" and src == o:
                    rep["seat_checks"].append("%s: your %s is not carried over, INDX Suite's default %s is used: %s"
                                              % (o[9:], uval, tval, HOME_MIN_WHY))
                    uval, ucont = tval, tcont
                elif s.get("cur_main") and o in MAIN_HOME_DEFAULT and src == o and not ucont:
                    if uval == MAIN_HOME_DEFAULT[o]:
                        rep["seat_checks"].append("%s: your %s is main's default, so INDX Suite's default %s is used"
                                                  % (o[9:], uval, tval))
                        uval = tval
                    else:
                        rep["seat_checks"].append("%s: your %s kept (it is not main's default %s)"
                                                  % (o[9:], uval, MAIN_HOME_DEFAULT[o]))
                elif (s["key"], o) in RAISED and src == o and not ucont and uval != tval:
                    old, why = RAISED[(s["key"], o)]
                    try:
                        was_default = float(uval) == old
                    except ValueError:
                        was_default = False
                    if was_default:
                        rep["defaults"].append("%s %s -> %s: %s" % (o[9:], uval, tval, why))
                        uval = tval
                rep["kept"] += 1
                if uval == tval and ucont == tcont:
                    out.extend(tl[span[0]:span[1] + 1])
                else:
                    first = tprefix + uval
                    if tcom and not ucont:
                        width = len(tprefix) + len(tval)
                        first = first.ljust(width) + tcom if len(first) < width else first + tcom
                    out.append(first.rstrip() if not uval else first)
                    out.extend(ucont)
            if i in after:
                out.extend(after[i])
            continue
        out.append(line)
        if i in after:
            out.extend(after[i])
    while out and not out[-1].strip():
        out.pop()

    # sections the template lacks: appended as they are, with the comment
    # lines right above their header
    seen = set()
    for s in usecs:
        if s["key"] in tkeys:
            continue
        end = max([v[1] for v in s["opts"].values()] + [s["head"]])
        start = s["head"]
        while start > 0 and ul[start - 1].strip() and ul[start - 1].lstrip()[0] in "#;" \
                and not (ob and ob[0] <= start - 1 < ob[1]):
            start -= 1
        out.append("")
        out.extend(ul[start:end + 1])
        if s["key"] not in seen:
            rep["sections_kept"].append(s["name"])
            seen.add(s["key"])

    if old_lines or gone:
        out += ["", BANNER, OLD_TITLE, BANNER]
        out += old_lines
        if gone:
            if old_lines:
                out.append("#")
            out.append("#  Moved here from your indx.cfg by indx_migrate.py (%s). INDX Suite does" % stamp)
            out.append("#  not read these; they are kept with their old values for reference.")
            for name, o, val, why in gone:
                out.append("#    [%s] %s: %s" % (name, o, val))
                if why:
                    out.append("#        %s" % why)
            if pickup_gone:
                out.append("#  Of these, " + PICKUP_PARK_WHY[len("not used: "):] + ".")
    return "\n".join(out) + "\n", rep


def shape(lines, what):
    return {s["key"]: set(s["opts"]) for s in parse(lines, what)}


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Bring an indx.cfg up to the INDX Suite template, keeping its values.")
    ap.add_argument("cfg", help="the machine's indx.cfg")
    ap.add_argument("template", nargs="?", default=os.path.join(here, "..", "macros", "indx.cfg"),
                    help="the template (default: macros/indx.cfg of this INDX checkout)")
    ap.add_argument("--dry-run", action="store_true", help="say what would change, write nothing")
    ap.add_argument("--diff", action="store_true", help="also print the change as a diff")
    ap.add_argument("--json", action="store_true", help="one JSON line instead of text (for the INDX Suite interface)")
    a = ap.parse_args(argv)
    name = os.path.basename(a.cfg)

    def done(code, changed, msg, rep=None, backup=None):
        if a.json:
            print(json.dumps({"ok": code == 0, "changed": changed, "message": msg, "backup": backup, "report": rep}))
        else:
            print(msg)
            if rep and changed:
                for k, title in (("added", "added with the template default"), ("renamed", "renamed"),
                                 ("obsolete", "no longer used, kept as comments at the end"),
                                 ("tools_kept", "your extra tool positions kept"), ("own", "your own options kept"),
                                 ("sections_kept", "your own sections kept"),
                                 ("left_out", "template tools left out (not in your file)")):
                    if rep[k]:
                        print("  %s: %s" % (title, ", ".join(rep[k])))
                for line in rep["seat_checks"]:
                    print("  seat check: " + line)
                for line in rep["defaults"]:
                    print("  new default: " + line)
                print("  values kept from your file: %d" % rep["kept"])
        return code

    try:
        with open(a.cfg, encoding="utf-8") as fh:
            user = fh.read()
        with open(a.template, encoding="utf-8") as fh:
            tmpl = fh.read()
    except (OSError, UnicodeDecodeError) as e:
        return done(2, False, "%s: cannot read: %s" % (name, e))
    try:
        new, rep = migrate(user, tmpl, time.strftime("%Y-%m-%d"))
        ushape = shape(user.splitlines(), "your indx.cfg")
        nshape = shape(new.splitlines(), "the result")
    except ParseError as e:
        return done(2, False, "%s: not changed, it does not parse: %s" % (name, e))
    if ushape == nshape and not rep["defaults"]:
        return done(0, False, "%s: already has every INDX Suite setting, nothing changed" % name)
    if a.diff:
        sys.stdout.writelines(difflib.unified_diff(user.splitlines(True), new.splitlines(True), name, name + " (INDX Suite)"))
    if a.dry_run:
        return done(0, True, "%s: would be migrated to the INDX Suite template (dry run, nothing written)" % name, rep)
    backup = "%s.before-v1-%s" % (a.cfg, time.strftime("%Y%m%d-%H%M"))
    n = 2
    while os.path.exists(backup):
        backup = "%s.before-v1-%s-%d" % (a.cfg, time.strftime("%Y%m%d-%H%M"), n)
        n += 1
    tmp = a.cfg + ".indx-tmp"
    try:
        shutil.copy2(a.cfg, backup)
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(new)
        shutil.copymode(a.cfg, tmp)
        os.replace(tmp, a.cfg)
    except OSError as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return done(1, False, "%s: not changed, could not write it: %s" % (name, e))
    return done(0, True, "%s: migrated to the INDX Suite template, the old one is %s" % (name, os.path.basename(backup)),
                rep, os.path.basename(backup))


if __name__ == "__main__":
    sys.exit(main())
