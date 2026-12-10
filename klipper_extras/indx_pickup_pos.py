# INDX pickup position check: lost X/Y steps, seen at every sensed pickup.
#
# A head that sits off in X or Y meets the tool off its seat, so the clamp
# onset (SG_HOME_E ONSET_G, measured in every sensed lock) moves. Each dock
# keeps the onsets of its last good pickups (keep, per state: empty tool or
# tool with filament), each with the homing session it came from; a pickup
# further from the mean of the session means than the limit is off
# [EL-PY-002]:
#   limit = max(floor_mm, k_sigma * sqrt(s_w^2 * (1 + 1/n) + s_b^2 * (1 + 1/k)))
# n onsets from k homing sessions. s_w: the pooled spread inside the
# sessions (n - k degrees of freedom); s_b: the spread of the session means
# (k - 1 degrees of freedom; it holds the session means' own noise too, so
# it errs wide). Each at its upper 95 % bound (s * sqrt(df / chi2_05(df))):
# a short history widens the limit, never narrows it. (1 + 1/n) and
# (1 + 1/k): the mean's own uncertainty. One session: s_b is 0 and the rule
# is the earlier one, s_w at n - 1 degrees of freedom. On healthy printers
# the head lands 0.13 to 0.31 mm apart from one X/Y home to the next, while
# one session spreads about 0.02 mm: the limit has to count that shift
# [EL-TC-128].
#
# A homing session: the onsets between two X/Y homes. Every X or Y home
# (Klipper's homing:home_rails_begin with a stepper_x or stepper_y rail)
# counts home_seq up (in memory, wraps). A dock and state starts a new
# session label at its first learned onset after a home; the labels are
# kept beside the onsets ("s" in t<n>_pos_hist), at most keep of them, and
# wrap at LABEL_WRAP (only equality counts, and a history with its
# summaries spans at most keep + sessions_keep consecutive labels). A
# restart loses home_seq, but a restart unhomes X and Y, so the next pickup
# is a new session anyway. A history saved before the labels (no "s")
# counts as one session.
#
# Session summaries ("p" in t<n>_pos_hist): an onset that leaves the list
# of keep is folded into its session's summary [label, n, mean, m2] (m2 the
# sum of squared deviations from that session's mean; Chan's parallel
# combine). At most sessions_keep summaries per dock and state, the oldest
# (first in the list: order by position, never by the wrapping label)
# dropped first; each summary's n capped at SUMMARY_N_CAP with m2 scaled to
# keep its variance. The limit counts the list and the summaries, a session
# split between them once: a long print that fills the list from one homing
# session keeps the sessions before it, so the dock does not fall back to
# warn-only, and nothing grows with pickups or print time. A history saved
# before the summaries (no "p") has none [EL-TC-128].
#
# Phases per dock and state: below n_min onsets it only learns; below
# sessions_min homing sessions an off pickup only warns; from then on it
# can stop. Whatever the phase, the first off pickup never stops by itself:
# the macros park the tool and pick it up once more (FINAL=1 on that
# reading), and only that reading decides: off again stops (warns in the
# warn-only phase), normal goes on. More than hard_mm off on the final
# reading stops in any phase but learning (a bump or a slipped belt).
# What is learned: ok and learn readings, and a confirmed off reading in
# the warn-only phase (the dock's level in a new session); never a first
# off reading, a stop or a test shift. The history starts again when
# something else that moves the onset changes (fingerprint).
#
# INDX_CAL_DOCK_Y_FINE pickups at known Y offsets are never judged or
# learned; with three or more offsets their slope turns a deviation into mm
# of Y. slip_mm (status) is one motor slipping one electrical cycle (4 full
# steps); a dock whose Y limit is under it catches any single slip.
# A stop shows the XY drivers' last DRV_STATUS flags (Klipper's own read);
# the stallGuard flag only for an axis that homes sensorless (its
# endstop_pin a virtual_endstop): on an endstop switch it means nothing.
#
#   [indx_pickup_pos]          # optional; loaded by [tmc_sg_log] (full install)
#   #k_sigma: 5.2
#   #n_min: 10                 # good pickups per dock and state before it judges
#   #sessions_min: 3           # homing sessions per dock and state before it stops
#   #keep: 30                  # history length per dock and state
#   #sessions_keep: 8          # older homing sessions kept as summaries per dock
#                              # and state (at least sessions_min, at most 20)
#   #floor_mm: 0.35            # smallest limit, latch mm (just above the largest
#                              # healthy home to home shift measured, 0.31 mm)
#   #hard_mm: 1.0              # a confirmation pickup further off stops in any phase
#   #onset_g: 50               # the onset force, g [EL-PY-002]
#
#   INDX_PICKUP_POS TOOL=<n> MM=<onset> [FINAL=1] [OFFSET=<mm>]   (the pickup macros)
#     Judge and learn one pickup's onset. FINAL=1: the reading that decides
#     (the confirmation pickup, or one that cannot be repeated). Result in
#     printer.indx_pickup_pos.last: verdict learn|ok|off|warn|stop|fine, why
#     (limit, hard, sessions), mm, dev, limit, n, k (sessions), mean, state,
#     y_est, xy_drv. An onset that is not a number: verdict none, nothing
#     judged or saved. A warning or a stop also carries xy_agree: 1 when
#     another dock's last reading that decided, since the last X or Y home,
#     was off the same way (xy_with: those tools and their deviations), 0
#     when no other dock agrees and at least one read normal since that
#     home (xy_ok: those tools), -1 when no other dock has decided since
#     it. Only the stop's wording uses it; when it stops stays the same.
#   INDX_PICKUP_POS STATUS=1 [TOOL=<n>]   every dock's history (n, sessions,
#     the summarised ones, s_within, s_between, limit, phase) and slope
#   INDX_PICKUP_POS RESET=1 TOOL=<n>      forget one dock's history (support)
#   INDX_PICKUP_POS TEST_SHIFT=<mm> TOOL=<n>   printer test of the stop: the
#     next pickup of T<n> (and its confirmation pickup when that one reads
#     off) is judged as if its onset were that much off; in memory only,
#     used up by the reading that decides, never learned
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
import json
import logging
import math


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


# chi square 5 % quantiles, 1 to 30 degrees of freedom
_CHI2_05 = [0.00393, 0.103, 0.352, 0.711, 1.145, 1.635, 2.167, 2.733, 3.325, 3.940,
            4.575, 5.226, 5.892, 6.571, 7.261, 7.962, 8.672, 9.390, 10.117, 10.851,
            11.591, 12.338, 13.091, 13.848, 14.611, 15.379, 16.151, 16.928, 17.708, 18.493]
# session labels in a history wrap at LABEL_WRAP (a history holds at most
# KEEP_MAX onsets and SESSIONS_KEEP_MAX older sessions, so never two
# sessions with one label); the in-memory home count wraps at HOME_WRAP.
# A session summary counts at most SUMMARY_N_CAP onsets [EL-TC-128]
KEEP_MAX = 200
SESSIONS_KEEP_MAX = 20
SUMMARY_N_CAP = 1000
LABEL_WRAP = 1000
HOME_WRAP = 1 << 20
assert KEEP_MAX + SESSIONS_KEEP_MAX < LABEL_WRAP // 2
def xy_agree(recent, t, seq, dev):
    """Did another dock agree with T's reading DEV off? recent: per tool the
    (home_seq, class, dev) of its last reading that decided, class "ok",
    "+" or "-". Only readings since the same X/Y home count. (1, with, ok)
    when one was off the same way, (0, [], ok) when none was and some read
    normal, (-1, [], []) when no other dock decided since that home."""
    sign = "+" if (dev or 0) > 0 else "-"
    agree, ok = [], []
    for o in sorted(recent):
        seq_o, cls, dev_o = recent[o]
        if o == t or seq_o != seq:
            continue
        if cls == sign:
            agree.append((o, dev_o))
        elif cls == "ok":
            ok.append(o)
    if agree:
        return 1, agree, ok
    if ok:
        return 0, agree, ok
    return -1, agree, ok


XY_FLAGS = ("ot", "otpw", "s2ga", "s2gb", "s2vsa", "s2vsb", "ola", "olb", "uv_cp", "stallguard")


def chi2_05(df):
    """The 5 % quantile of chi square with DF degrees of freedom."""
    if df < 1:
        return None
    if df <= len(_CHI2_05):
        return _CHI2_05[df - 1]
    # Wilson-Hilferty
    z = -1.6449
    a = 2.0 / (9.0 * df)
    return df * (1.0 - a + z * math.sqrt(a)) ** 3


def stats(hist):
    n = len(hist)
    if n == 0:
        return 0, None, None
    mean = sum(hist) / n
    if n < 2:
        return n, mean, None
    sd = math.sqrt(sum((x - mean) ** 2 for x in hist) / (n - 1))
    return n, mean, sd


def labels_for(vals, labels):
    """The session labels of a history: the saved ones when they match the
    onsets one to one, else every onset in one session (a history saved
    before the labels, or a damaged one) [EL-TC-128]."""
    if isinstance(labels, list) and len(labels) == len(vals) and all(isinstance(x, int) and not isinstance(x, bool) for x in labels):
        return labels
    return [0] * len(vals)


def _upper(s, df):
    """A standard deviation at its upper 95 % bound; 0 without one."""
    if s is None or df < 1:
        return 0.0
    return s * math.sqrt(df / chi2_05(df))


def merge(a, b):
    """Two parts (n, mean, m2) of one session as one (Chan's parallel
    combine; m2 the sum of squared deviations from the mean)."""
    na, ma, qa = a
    nb, mb, qb = b
    n = na + nb
    d = mb - ma
    return n, ma + d * nb / n, qa + qb + d * d * na * nb / n


def _cap(n, mean, m2):
    """A summary at most SUMMARY_N_CAP onsets, its m2 scaled so that the
    variance (m2 / (n - 1)) stays: one long session neither grows the saved
    numbers nor gives the spread within unlimited degrees of freedom."""
    if n > SUMMARY_N_CAP:
        m2 *= (SUMMARY_N_CAP - 1.0) / (n - 1.0)
        n = SUMMARY_N_CAP
    return n, mean, m2


def summaries_of(p):
    """The session summaries of one state, [label, n, mean, m2] each, as
    saved; damaged entries dropped, never an error; None or no list: none
    (a history saved before them) [EL-TC-128]."""
    out = []
    if type(p) is not list:
        return out
    num = (float, int)
    for e in p:
        # (type(), not isinstance(): a bool is no label, count or number)
        if type(e) is not list or len(e) != 4:
            continue
        lab, n, mean, m2 = e
        if type(lab) is not int or type(n) is not int or n < 1 or type(mean) not in num or type(m2) not in num:
            continue
        if not (math.isfinite(mean) and math.isfinite(m2) and m2 >= 0):
            continue
        if n > SUMMARY_N_CAP or type(mean) is int or type(m2) is int:
            n, mean, m2 = _cap(n, float(mean), float(m2))
            e = [lab, n, mean, m2]
        out.append(e)
    return out


def fold(summ, vals, labels, sessions_keep):
    """The summaries with the onsets VALS (labels LABELS) that left the list
    folded in: into the summary of their session, or a new one at the end.
    The oldest (first) summaries dropped past sessions_keep. New lists, the
    saved ones untouched [EL-TC-128]."""
    out = list(summ)
    for x, lab in zip(vals, labels):
        # (normally the newest summary, or none: a new session)
        for i in range(len(out) - 1, -1, -1):
            e = out[i]
            if e[0] == lab:
                n, mean, m2 = _cap(*merge((e[1], e[2], e[3]), (1, x, 0.0)))
                out[i] = [lab, n, round(mean, 4), round(m2, 5)]
                break
        else:
            out.append([lab, 1, round(x, 4), 0.0])
    return out[-sessions_keep:] if sessions_keep > 0 else []


def learn(h, st, x, lab, keep, sessions_keep):
    """Onset X of session LAB into h[st] (labels in h["s"][st]); what leaves
    the list of keep goes to the summaries h["p"][st] [EL-TC-128]."""
    vals = h[st] + [x]
    labs = h["s"][st] + [lab]
    drop = len(vals) - keep
    if drop > 0:
        h["p"][st] = fold(h["p"][st], vals[:drop], labs[:drop], sessions_keep)
        vals, labs = vals[drop:], labs[drop:]
    h[st], h["s"][st] = vals, labs


def session_stats(vals, labels=None, summ=None):
    """n, mean, k sessions, s_within (pooled, n - k df), s_between (the
    session means, k - 1 df) of a history and its session summaries
    (summaries_of); a session split between the list and a summary counts
    once. A spread is None without the degrees of freedom for it.
    mean: the mean of the session means [EL-TC-128]. The limit's
    s_b^2 (1 + 1/k) is that centre's own uncertainty, and with summaries a
    long session (up to SUMMARY_N_CAP onsets) would pull the mean of all
    onsets to its own level, so a new session would be judged against one
    session instead of all of them. With one session both means are the
    same number (a printer with one session judges as before). The
    centre's share of the spread within, s_w^2 * sum(1 / n_i) / k^2, is
    held by s_b^2 / k: s_b is taken from the session means, which carry
    that noise (s_w^2 / n_i each)."""
    labels = labels_for(vals, labels)
    n = len(vals)
    if not n and not summ:
        return {"n": 0, "mean": None, "k": 0, "s_w": None, "df_w": 0, "s_b": None, "df_b": 0, "n_list": 0, "k_summ": 0}
    groups = {}
    for x, lab in zip(vals, labels):
        groups.setdefault(lab, []).append(x)
    parts = {}
    for lab, g in groups.items():
        m = sum(g) / len(g)
        parts[lab] = (len(g), m, sum((x - m) ** 2 for x in g))
    for lab, sn, sm, sq in (summ or ()):
        parts[lab] = merge((sn, sm, sq), parts[lab]) if lab in parts else (sn, sm, sq)
    k = len(parts)
    n = sum(p[0] for p in parts.values())
    means = [p[1] for p in parts.values()]
    ss_w = sum(p[2] for p in parts.values())
    mean = sum(means) / k
    df_w, df_b = n - k, k - 1
    s_w = math.sqrt(ss_w / df_w) if df_w >= 1 else None
    s_b = None
    if df_b >= 1:
        s_b = math.sqrt(sum((m - mean) ** 2 for m in means) / df_b)
    return {"n": n, "mean": mean, "k": k, "s_w": s_w, "df_w": df_w, "s_b": s_b, "df_b": df_b,
            "n_list": len(vals), "k_summ": len(summ or ())}


def limits(vals, labels=None, k_sigma=5.2, floor_mm=0.35, summ=None):
    """The limit of a history with its sessions and their summaries
    [EL-TC-128]:
    max(floor_mm, k_sigma * sqrt(s_w_up^2 (1 + 1/n) + s_b_up^2 (1 + 1/k))),
    each spread at its upper 95 % bound. limit None below 2 onsets."""
    st = session_stats(vals, labels, summ)
    n, k = st["n"], st["k"]
    st.update(limit=None, sigma=None, s_w_up=None, s_b_up=None)
    if n < 2:
        return st
    s_w_up, s_b_up = _upper(st["s_w"], st["df_w"]), _upper(st["s_b"], st["df_b"])
    sigma = math.sqrt(s_w_up ** 2 * (1.0 + 1.0 / n) + s_b_up ** 2 * (1.0 + 1.0 / k))
    st.update(limit=max(floor_mm, k_sigma * sigma), sigma=sigma, s_w_up=s_w_up, s_b_up=s_b_up)
    return st


def limit_of(hist, k_sigma=5.2, floor_mm=0.35, labels=None):
    """(limit, mean, sigma, n) for a history; limit None below 2 values.
    sigma: the combined spread at its upper bound, times the mean's own
    uncertainty (the limit before the floor, over k_sigma)."""
    st = limits(hist, labels, k_sigma, floor_mm)
    return st["limit"], st["mean"], st["sigma"], st["n"]


def slope_of(fine):
    """Least squares slope of onset (latch mm) over Y offset (mm) from
    [offset, onset] pairs; None with fewer than 3 distinct offsets."""
    if len(set(round(p[0], 3) for p in fine)) < 3:
        return None
    n = float(len(fine))
    mx = sum(p[0] for p in fine) / n
    my = sum(p[1] for p in fine) / n
    sxx = sum((p[0] - mx) ** 2 for p in fine)
    if sxx <= 0:
        return None
    return sum((p[0] - mx) * (p[1] - my) for p in fine) / sxx


def judge_full(hist, mm, labels=None, final=True, k_sigma=5.2, n_min=10, floor_mm=0.35,
               hard_mm=1.0, sessions_min=3, summ=None):
    """One onset against its dock's history and session summaries
    [EL-TC-128]. verdict: learn (below n_min onsets, the summarised ones
    counted), ok, off (a first reading past the limit or hard_mm: pick up
    again), warn (a final reading off in the warn-only phase), stop (a final
    reading off from sessions_min sessions on, or past hard_mm). why: limit,
    hard or sessions (warned: too few sessions)."""
    st = limits(hist, labels, k_sigma, floor_mm, summ)
    n, mean, limit = st["n"], st["mean"], st["limit"]
    dev = (mm - mean) if mean is not None else None
    warn_only = st["k"] < sessions_min
    out = dict(st, dev=dev, warn_only=warn_only, why="")
    if n < n_min or limit is None:
        out["verdict"] = "learn"
        return out
    hard = abs(dev) > hard_mm
    if abs(dev) <= limit and not hard:
        out["verdict"] = "ok"
    elif not final:
        out.update(verdict="off", why="hard" if hard and abs(dev) <= limit else "limit")
    elif hard:
        out.update(verdict="stop", why="hard")
    elif warn_only:
        out.update(verdict="warn", why="sessions")
    else:
        out.update(verdict="stop", why="limit")
    return out


def judge(hist, mm, k_sigma=5.2, n_min=10, floor_mm=0.35, labels=None, final=True, hard_mm=1.0, sessions_min=1):
    """One onset against its dock's history: (verdict, dev, limit, mean, n).
    By default a final reading with no warn-only phase (sessions_min 1)."""
    r = judge_full(hist, mm, labels, final, k_sigma, n_min, floor_mm, hard_mm, sessions_min)
    return r["verdict"], r["dev"], r["limit"], r["mean"], r["n"]


def empty_hist(fp):
    """A history with nothing learned: onsets, labels, session summaries
    and fine pairs empty."""
    return {"fp": fp, "e": [], "l": [], "fine": [], "s": {"e": [], "l": []}, "p": {"e": [], "l": []}}


def fingerprint(svv, t):
    """What the onset of dock T depends on besides X/Y: the dock's position,
    the tool's lock and seat calibration, the latch homing threshold and the
    lock path, and an ooze stopper in the dock (t<n>_ooze_stopper: the
    nozzle sits on it, the clamp onset moves). A change starts the history
    again. The stopper adds "|s" only when one is fitted, so a dock without
    one keeps the history it had."""
    def f(k, nd=3):
        v = svv.get(k)
        try:
            return ("%." + str(nd) + "f") % float(v)
        except (TypeError, ValueError):
            return "-"
    try:
        stopper = int(float(svv.get("t%d_ooze_stopper" % t) or 0)) != 0
    except (TypeError, ValueError):
        stopper = False
    # The lock path field is fixed at "1": the close after the peel is the
    # only sensed pickup. A history kept from the lock in the dock ("0")
    # starts again; no saved value is read for it [EL-TC-085]
    return "|".join([f("t%d_dock_x" % t), f("t%d_dock_y" % t), f("t%d_seat_g" % t, 0),
                     f("t%d_lock_g" % t, 0), f("latch_sg_stop", 0),
                     "1"] + (["s"] if stopper else []))


class PickupPos:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.k_sigma = config.getfloat("k_sigma", 5.2, minval=3.0)
        self.n_min = config.getint("n_min", 10, minval=5)
        self.keep = config.getint("keep", 30, minval=self.n_min, maxval=KEEP_MAX)
        self.floor_mm = config.getfloat("floor_mm", 0.35, minval=0.02)
        self.hard_mm = config.getfloat("hard_mm", 1.0, minval=0.3)
        self.sessions_min = config.getint("sessions_min", 3, minval=2, maxval=10)
        # older homing sessions kept as summaries; a long print's own
        # session takes one of them, so at least sessions_min keeps a dock
        # out of warn-only once it had them [EL-TC-128]
        self.sessions_keep = config.getint("sessions_keep", 8, minval=max(2, self.sessions_min),
                                           maxval=SESSIONS_KEEP_MAX)
        self.onset_g = config.getfloat("onset_g", 50.0, minval=20.0)
        self.last = {}
        self.test_shift = {}
        # homing sessions [EL-TC-128]: home_seq counts X/Y homes (wraps);
        # cur[(tool, state)] the home_seq of that history's last learned
        # onset. Both in memory, at most two entries per dock.
        self.home_seq = 0
        self.cur = {}
        # recent[tool]: (home_seq, "ok" / "+" / "-", dev) of that dock's last
        # reading that decided; one entry per tool, overwritten, in memory
        # only. For the stop's wording: does another dock agree that X or Y
        # moved, or is it this tool and its dock [EL-TC-145]
        self.recent = {}
        self._sensorless = None
        self.printer.register_event_handler("homing:home_rails_begin", self._home_begin)
        gcode = self.printer.lookup_object("gcode")
        gcode.register_command("INDX_PICKUP_POS", self.cmd_INDX_PICKUP_POS,
                               desc="Pickup position check (lost X/Y steps): judge a clamp onset, STATUS=1, RESET=1")

    def _home_begin(self, homing_state=None, rails=None, *args):
        """An X or Y home starts a new homing session [EL-TC-128]."""
        try:
            names = [str(r.get_name()) for r in (rails or [])]
        except Exception:
            names = []
        if names:
            xy = any(n.startswith(("stepper_x", "stepper_y")) for n in names)
        else:
            try:
                xy = any(a in (0, 1) for a in homing_state.get_axes())
            except Exception:
                xy = False
        if xy:
            self.home_seq = (self.home_seq + 1) % HOME_WRAP

    def _svv(self):
        sv = self.printer.lookup_object("save_variables", None)
        return sv.allVariables if sv is not None else {}

    def _hist(self, svv, t):
        h = svv.get("t%d_pos_hist" % t)
        fp = fingerprint(svv, t)
        if not isinstance(h, dict) or h.get("fp") != fp:
            # new, or something it depends on changed: start again (the
            # fine pairs belong to the dock position too)
            return empty_hist(fp), True
        # A copy of the saved dict, never the dict itself: the saved one may
        # already be with the variables file's writer (indx_tc_fast
        # save_later hands it over as it is), and a status or a reading that
        # is not learned leaves memory as the file has it. Shallow: the lists
        # inside are only ever replaced, never changed in place [EL-TC-128]
        h = dict(h)
        for k in ("e", "l", "fine"):
            if not isinstance(h.get(k), list):
                h[k] = []
        # the session labels; a history saved without them is one session
        # (kept, never dropped) [EL-TC-128]
        s = h.get("s") if isinstance(h.get("s"), dict) else {}
        h["s"] = {st: labels_for(h[st], s.get(st)) for st in ("e", "l")}
        # the session summaries; none in a history saved before them, and
        # none beside labels that were lost (their labels would not match);
        # at most sessions_keep, the newest
        p = h.get("p") if isinstance(h.get("p"), dict) else {}
        h["p"] = {st: summaries_of(p.get(st))[-self.sessions_keep:] if h["s"][st] is s.get(st) or not h[st] else []
                  for st in ("e", "l")}
        return h, False

    def _label(self, h, t, st):
        """The session label of an onset learned now into h[st]: the last
        one while no X/Y home came since this history's last onset (this
        boot), else the next."""
        labs = h["s"][st]
        summ = h.get("p", {}).get(st) or []
        if labs and self.cur.get((t, st)) == self.home_seq:
            lab = labs[-1]
        elif labs or summ:
            # after the newest label, in the list or else in the summaries
            lab = ((labs[-1] if labs else summ[-1][0]) + 1) % LABEL_WRAP
        else:
            lab = 0
        self.cur[(t, st)] = self.home_seq
        return lab

    def _save(self, gcode, t, h):
        # The history only refines a later judgement: held in memory and
        # written once the printer stands still (indx_tc_fast's save_later),
        # not in the pickup [EL-PY-032]. It takes the dict itself, so a
        # pickup neither writes nor parses the history as text [EL-TC-128]
        tf = self.printer.lookup_object("indx_tc_fast", None)
        if tf is not None and hasattr(tf, "save_later") and tf.save_later("t%d_pos_hist" % t, h):
            return
        # compact, double quotes only (the value sits in single quotes) and
        # no spaces: one gcode word that literal_eval reads back
        val = json.dumps(h, separators=(",", ":"))
        gcode.run_script_from_command("SAVE_VARIABLE VARIABLE=t%d_pos_hist VALUE='%s'" % (t, val))

    def sensorless(self):
        """{"x": bool, "y": bool}: the axis homes sensorless (its endstop_pin
        a virtual_endstop). Read once; unknown counts as sensorless."""
        if self._sensorless is None:
            out = {}
            try:
                cfg = self.printer.lookup_object("configfile").get_status(None)["settings"]
                for ax in ("x", "y"):
                    pin = (cfg.get("stepper_" + ax) or {}).get("endstop_pin")
                    out[ax] = pin is None or "virtual_endstop" in str(pin)
            except Exception:
                out = {"x": True, "y": True}
            self._sensorless = out
        return self._sensorless

    def xy_drv(self, eventtime):
        """The flags set in the X/Y drivers' last DRV_STATUS read; the
        stallGuard flag only for an axis that homes sensorless [EL-TC-128]."""
        out = []
        for name, obj in self.printer.lookup_objects():
            parts = name.split()
            if len(parts) != 2 or not parts[0].startswith("tmc") or not parts[1].startswith(("stepper_x", "stepper_y")):
                continue
            try:
                ds = (obj.get_status(eventtime) or {}).get("drv_status") or {}
            except Exception:
                continue
            flags = [f for f in XY_FLAGS if ds.get(f)]
            if "stallguard" in flags and not self.sensorless().get(parts[1][len("stepper_")], True):
                flags.remove("stallguard")
            if flags:
                out.append("%s %s" % (parts[1], ",".join(flags)))
        return "; ".join(out)

    def _status_lines(self, svv, tools):
        f3 = lambda v: ("%.3f" % v) if v is not None else "-"
        lines = []
        for t in tools:
            h, fresh = self._hist(svv, t)
            k = slope_of(h["fine"])
            for st in ("e", "l"):
                r = limits(h[st], h["s"][st], self.k_sigma, self.floor_mm, h["p"][st])
                n, lim = r["n"], r["limit"]
                if not n:
                    continue
                if n < self.n_min:
                    phase = "learning, judges from %d pickups" % self.n_min
                elif r["k"] < self.sessions_min:
                    phase = "warn only until %d homing sessions" % self.sessions_min
                else:
                    phase = "stops"
                y = (" = %.2f mm of Y" % (lim / abs(k))) if (lim is not None and k) else ""
                # the summarised sessions: n counts their onsets, at most
                # SUMMARY_N_CAP each [EL-TC-128]
                summ = (" (the last %d in the list, the older ones summarised per homing session)" % r["n_list"]) if r["k_summ"] else ""
                lines.append("T%d %s: %d pickups from %d homing sessions%s, mean of the sessions %.3f mm, spread within %s, between %s mm, limit %s mm%s (%s)" % (
                    t, "empty" if st == "e" else "loaded", n, r["k"], summ, r["mean"], f3(r["s_w"]), f3(r["s_b"]), f3(lim), y, phase))
            if k is not None:
                lines.append("T%d: onset slope %.3f latch mm per mm of Y (%d fine pickups)" % (t, k, len(h["fine"])))
            if fresh and svv.get("t%d_pos_hist" % t) is not None:
                lines.append("T%d: the dock or tool changed since its history: starts again at the next pickup" % t)
        return lines

    def cmd_INDX_PICKUP_POS(self, gcmd):
        gcode = self.printer.lookup_object("gcode")
        svv = self._svv()
        if gcmd.get_int("STATUS", 0):
            tools = [gcmd.get_int("TOOL")] if gcmd.get("TOOL", None) is not None else sorted(
                int(k[1:-9]) for k in svv if k.startswith("t") and k.endswith("_pos_hist") and k[1:-9].isdigit())
            lines = self._status_lines(svv, tools)
            if lines:
                lines.append("Limit: %.1f x the spread within and between homing sessions (each at its upper bound), at least %.2f mm. "
                             "A confirmation pickup more than %.2f mm off stops in any phase but learning." % (self.k_sigma, self.floor_mm, self.hard_mm))
            gcmd.respond_info("INDX pickup position check:\n" + ("\n".join(lines) or "no history yet"))
            return
        t = gcmd.get_int("TOOL", minval=0)
        if gcmd.get_int("RESET", 0):
            h, _ = self._hist(svv, t)
            self._save(gcode, t, empty_hist(h["fp"]))
            for st in ("e", "l"):
                self.cur.pop((t, st), None)
            gcmd.respond_info("INDX: T%d pickup position history cleared, it learns again from the next %d pickups" % (t, self.n_min))
            return
        if gcmd.get("TEST_SHIFT", None) is not None:
            shift = gcmd.get_float("TEST_SHIFT")
            if not math.isfinite(shift):
                raise gcmd.error("INDX_PICKUP_POS: TEST_SHIFT must be a number of mm")
            self.test_shift[t] = shift
            gcmd.respond_info("INDX: the next T%d pickup (and its confirmation pickup) is judged %+.2f mm off (test of the stop, not learned)" % (t, self.test_shift[t]))
            return
        mm = gcmd.get_float("MM")
        off = gcmd.get_float("OFFSET", None)
        final = bool(gcmd.get_int("FINAL", 0))
        st = "l" if str(svv.get("t%d_material" % t, "") or "") else "e"
        if not math.isfinite(mm) or (off is not None and not math.isfinite(off)):
            # not a reading: never judged or saved (the variables file could
            # not be read back with it); the pickup goes on as one without a
            # reading [EL-TC-128]
            logging.warning("INDX pickup pos: T%d onset %r offset %r is not a number: not judged, not saved", t, mm, off)
            self.last = {"tool": t, "verdict": "none", "why": "no reading", "final": int(final), "mm": None, "state": st}
            return
        h, _ = self._hist(svv, t)
        eventtime = self.printer.get_reactor().monotonic()
        k = slope_of(h["fine"])
        if off is not None:
            # INDX_CAL_DOCK_Y_FINE: a grab at a known offset, for the slope
            h["fine"] = (h["fine"] + [[round(off, 3), round(mm, 3)]])[-24:]
            self._save(gcode, t, h)
            self.last = {"tool": t, "verdict": "fine", "mm": mm, "offset": off, "state": st}
            logging.info("INDX pickup pos: T%d fine offset %.3f onset %.3f", t, off, mm)
            return
        # a test shift holds for the next pickup and, when that one reads
        # off, its confirmation pickup: the whole way to a stop is tested
        shift = self.test_shift.get(t)
        if shift is not None:
            mm += shift
        r = judge_full(h[st], mm, h["s"][st], final, self.k_sigma, self.n_min, self.floor_mm, self.hard_mm, self.sessions_min,
                       h["p"][st])
        verdict, dev, limit, mean, n = r["verdict"], r["dev"], r["limit"], r["mean"], r["n"]
        if shift is not None and verdict != "off":
            self.test_shift.pop(t, None)
        y_est = (dev / k) if (k and dev is not None) else None
        # the other docks since this X/Y home, for a warning's or a stop's
        # wording; then this reading as T's own, when it decided and was
        # judged (not learning, not a test shift) [EL-TC-145]
        agree = xy_agree(self.recent, t, self.home_seq, dev) if verdict in ("warn", "stop") else None
        if final and shift is None and dev is not None and verdict in ("ok", "warn", "stop"):
            self.recent[t] = (self.home_seq, "ok" if verdict == "ok" else ("+" if dev > 0 else "-"), round(dev, 3))
        self.last = {"tool": t, "verdict": verdict, "why": r["why"], "final": int(final), "mm": round(mm, 3), "state": st,
                     "n": n, "k": r["k"], "warn_only": int(r["warn_only"]),
                     "dev": round(dev, 3) if dev is not None else None,
                     "limit": round(limit, 3) if limit is not None else None,
                     "mean": round(mean, 3) if mean is not None else None,
                     "y_est": round(y_est, 2) if y_est is not None else None,
                     "y_limit": round(limit / abs(k), 2) if (k and limit is not None) else None,
                     "xy_drv": self.xy_drv(eventtime)}
        if agree is not None:
            self.last.update(xy_agree=agree[0],
                             xy_with=", ".join("T%d %+.2f mm" % (o, d) for o, d in agree[1]),
                             xy_ok=", ".join("T%d" % o for o in agree[2]))
        # every pickup: debug level, the support log has the same (a pickup_pos
        # line); a first reading off, a warning, a stop and a test shift stay
        # in klippy.log [EL-DATA-009]
        (logging.info if verdict in ("off", "warn", "stop") or shift is not None else logging.debug)("INDX pickup pos: %s", self.last)
        # a pickup that passed, is still learning, read off once or only
        # warned, in the support log: the onset, its deviation and the limit;
        # off and warn also the homing sessions, why and whether it was the
        # confirmation pickup (a stop has its own message) [EL-DATA-008]
        clog = self.printer.lookup_object("indx_clog", None)
        # A warning's line also says whether another dock agreed [EL-TC-145]
        if verdict != "stop" and shift is None and clog is not None and hasattr(clog, "log_event"):
            try:
                kw = dict(on_mm=round(mm, 3), dev_mm=self.last["dev"], lim_mm=self.last["limit"], n=n, v=verdict[:5])
                if verdict in ("off", "warn"):
                    kw.update(ses=r["k"], why=r["why"], fin=int(final))
                if agree is not None:
                    kw.update(xy_agree=agree[0], xy_with=self.last["xy_with"], xy_ok=self.last["xy_ok"])
                clog.log_event("pickup_pos", "T%d pickup position %s" % (t, verdict), force=True, tool=t, **kw)
            except Exception:
                logging.exception("INDX pickup pos: support log")
        if shift is not None:
            self.last["test_shift"] = shift
        elif verdict in ("learn", "ok", "warn"):
            # the last keep onsets; the older ones in their session's
            # summary, at most sessions_keep of them [EL-TC-128]
            learn(h, st, round(mm, 3), self._label(h, t, st), self.keep, self.sessions_keep)
            self._save(gcode, t, h)

    def slip_mm(self):
        """X and Y of one CoreXY motor slipping one electrical cycle."""
        try:
            cfg = self.printer.lookup_object("configfile").get_status(None)["settings"]["stepper_x"]
            return 4.0 * float(cfg["rotation_distance"]) / float(cfg.get("full_steps_per_rotation", 200)) / 2.0
        except Exception:
            return None

    def get_status(self, eventtime):
        # a template's copy reads the keys it reads (indx_vars.Status) [EL-PY-032]
        return _Status({"last": dict(self.last), "onset_g": self.onset_g, "n_min": self.n_min, "slip_mm": self.slip_mm(),
                        "floor_mm": self.floor_mm, "hard_mm": self.hard_mm, "sessions_min": self.sessions_min})


def load_config(config):
    return PickupPos(config)
