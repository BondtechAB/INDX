# INDX clog watch: the head's load cell against the extruder's motion.
#
# Extrusion pulls the load cell negative, a retraction pushes it positive.
# Every load cell sample is read with the extruder's commanded speed at the
# same print time (Klipper's motion history), looking for:
#
#   skipping   the sawtooth of an extruder that cannot push: the force drops
#              by drop_g within drop_ms while the commanded speed stays up,
#              skip_count times inside skip_window seconds. One fall counts
#              once [EL-CLOG-012].
#   high       extrusion force over high_g for high_s seconds.
#
# Only steady extrusion counts: the commanded speed has been constant (no
# acceleration, no step over 5 %) for steady_ms before the sample, because
# pressure advance moves the force at every speed change [EL-CLOG-001]. It
# must also stay constant for the lookahead after the sample: smooth_time / 2
# plus lookahead_pa times the pressure advance, the extruder's live values
# [EL-CLOG-002]. A drop because the extruder slowed or stopped never counts.
#
# Deretractions are not extrusion [EL-CLOG-003]: an E+ move with no XY motion,
# or with more filament per XY mm than a printed line carries (DERET_SHARE),
# and the steady_ms after it count for no drop or high ("deretract" in the
# ring).
#
# Latch moves are not extrusion: the latch runs on the extruder motor.
# Samples inside a tool change (INDX_TC_EVENT start to done), a pickup or a
# park (INDX_CLOG_QUIET ON=1/0 REASON=, by print time) are not analysed
# [EL-CLOG-004]. A finding is reported once: after INDX_CLOG ACK only drops
# later than the motion queued at the ACK count.
#
# Findings are kept per tool (active_tool) and shown in printer["indx_clog"],
# so the tool change macros can warn or pause after the outgoing tool is
# parked (_INDX_CLOG_GATE). The module itself never pauses. The last record_s
# seconds of samples are kept in memory; INDX_CLOG_DUMP writes them as CSV to
# /dev/shm.
#
# Memory and CPU (long prints on small hosts): the samples sit in fixed-size C
# arrays (SampleRing), everything else kept is bounded, and the extruder's
# motion is read once per load cell batch. gc_freeze moves the start-up
# objects out of the garbage collector's reach once Klipper is ready; a
# restart unfreezes first. INDX_MEM shows what is kept [EL-CLOG-017].
#
# An error from a nested macro prints once, not once per macro level.
#
#   [indx_clog]
#   #tc_fast: True                with [tmc_sg_log]: also load indx_tc_fast
#                                 (faster tool changes); False: without
#   #retract_guard: True          hold back a retraction that is not INDX's
#                                 while a new tool's latch is still in mesh
#                                 (indx_retract_guard); False: without
#   #load_cell: load_cell_probe   the load cell object
#   #mode: warn                   off, warn or pause (read by _INDX_CLOG_GATE).
#                                 INDX_CLOG MODE= SAVE=1 (variables.cfg
#                                 indx_clog_mode) wins over this one
#   #drop_g: 220                  g, the drop of a skip
#   #drop_ms: 40                  ms, the most a skip's drop takes
#   #skip_count: 3                drops that make a finding
#   #skip_window: 3.0             s, the window they count in
#   #high_g: 3040                 g, the extrusion force limit
#   #high_g_cht: 4780             g, the limit for a CHT nozzle (t<n>_cht) [EL-CLOG-018]
#   #high_s: 0.5                  s over the limit that make a finding
#   #min_speed: 0.3               mm/s of filament that counts as extruding
#   #steady_ms: 150               ms at a constant commanded speed before a drop counts
#   #lookahead_pa: 2.0            times the pressure advance (plus smooth_time / 2)
#                                 the speed must stay constant after a sample
#   #record_s: 120                s of samples kept (5 to 600)
#   #gc_freeze: True              freeze the start-up objects for the garbage collector
#   #log_max_kb: 2048             the INDX log is condensed past this size
#   #trend_limit: 0.15            wear trends: drift from the baseline that warns,
#                                 plus TOOL_POSITIONS lc_stick_g in grams
#   #stall_late_s: 1.5            host stalls: a timer this late is a gap
#   #stall_mem_min_mb: 150        print start: warn under this much available
#   #stall_swap_max: 0.8          or with more of the swap used than this
#   #tap_threshold_g: 130         nozzle taps, see NOZZLE TAPS below
#   #tap_noise_g: 43
#   #tap_width_ms: 350
#   #tap_gap_min_ms: 120
#   #tap_gap_max_ms: 900
#   #tap_quiet_s: 0.8
#   #tap_after_s: 1.0
#   #tap_base_s: 1.5
#
#   INDX_CLOG [MODE=off|warn|pause [SAVE=1]] [RESET=1] [ACK=<tool>]
#       show, set the mode (SAVE=1 keeps it), clear the counts, or clear one
#       tool's finding (its counts stay)
#   INDX_MEM [TYPES=1]
#       the Klipper process's memory, the garbage collector and what INDX
#       keeps; TYPES=1 also counts the objects by type (not while printing)
#   INDX_CLOG_DUMP [SECONDS=<s>] [NAME=<label>] write the recent samples
#
# Every finding is also added to printer["indx_clog"].findings (the last 20),
# which the INDX Suite interface shows until it is dismissed there or the next print
# starts (a finding belongs to its print). In a print one entry per tool: the
# first finding, n how many, max_g the highest peak; the gate warns once per
# tool per print and the print's end says how many. Memory only.
#
# THE INDX LOG (~/printer_data/logs/indx_log.jsonl) is always kept on the
# printer for troubleshooting and support. INDX sends it nowhere: the person
# downloads it, or a support bundle with it, and hands it over themselves.
# Per print, gathered in memory and appended as one JSON line when it ends:
# the part cooling setting; per tool the extrusion force binned by filament
# speed and nozzle temperature (steady extrusion only), the pickups and their
# seat readings, filament pushed, skips and findings, and the tool's material,
# temperature, nozzle and flags. A "settings" line goes before it when the
# settings changed: printer.cfg hardware sections, INDX macro variables, the
# saved calibration, the load cell calibration, versions and macro file hashes.
# Left out: serial numbers, CAN ids, anything that looks like a password,
# token, key, URL or host, shell commands, gcode, mesh points and tool names;
# a /home/<user> path keeps only ~. A random install id only. Nothing is sent
# anywhere; the INDX Suite interface offers the file for download and clears it.
# Each print line carries the setup progress. "step" lines: each setup step
# that ends (how long, errors, progress after, the dock count: the measured
# step times replace the setup time estimates). [EL-SET-001] "event" lines: Klipper start,
# shutdown, error messages and INDX_NOTIFY warnings (the same one at most every
# 10 minutes).
#
# Size: past log_max_kb the log is condensed to 70 % once the printer is idle:
# prints older than the newest LOG_FULL_PRINTS lose their tables, old setup
# steps and events go (LOG_STEPS_OK, LOG_EVENTS, LOG_EVENTS_ERR), settings lines
# stay only when newest or named. Still too big: old condensed prints are summed
# per month ("rollup" lines), then the oldest lines go. It is condensed a line
# at a time (never the whole log in memory) in the writer thread. A long
# print never waits for that: each time the log passes LOG_ROTATE_X times
# log_max it is rotated. The first part stays (indx_log.0.jsonl: the log
# before the print and the print's start), then the newest part
# (indx_log.1.jsonl) and the live log; the parts between go, and the print
# line counts their lines by kind (log_cut). Once the printer is idle the
# parts are condensed into one log again. indx_log.state.json beside it
# keeps each part's size and line counts for the next start. [EL-DATA-009]
#
#   INDX_SUPPORT_LOG [CLEAR=1]     (INDX_TELEMETRY DELETE= too)
#   INDX_SUPPORT_LOG HEALTH=1 SINCE_TC= SINCE_H= SINCE_D= EVERY_TC= EVERY_H=
#       EVERY_D= DUE=tc|h|d|new|none   (a health check marked done in the interface)
#   INDX_SUPPORT_LOG TROUBLE=1 SYM= TOOL= TRIED= FIXED= RESULT=solved|open|ticket
#       MINUTES=   (the interface's Help tab: what was tried, what fixed it)
#   INDX_SUPPORT_LOG SETUP_MARK=1 STEP=xy|z|clean SRC=hand|none   (a setup
#       step marked done by hand, or the mark taken back) [EL-SET-074]
#   INDX_SUPPORT_LOG CAM_XY=1 ONE=0|1 REF= DRIFT= RUNFAIL= SAVED=0|1
#       RES=<tool>:pass|check|aside,...   (an automatic camera XY run on the
#       INDX Suite interface, one line per run) [EL-CAL-022]
#   INDX_SUPPORT_LOG HOT_CLEAN=1 TOOL= DONE= JUDGED= FIRST= CHECKS= HOT= LOW=
#       GROWTH= GROWTH_RAW= TARGET= RELATIVE= PASSES= PASS_MAX= REHOMED=
#       LOW_BED=   (a hot clean's verdict for one tool, passing or not,
#       _INDX_HOT_CLEAN_DONE) [EL-DATA-013]
#   INDX_SUPPORT_LOG FIL_MEASURE=1 TOOL= MAT= MAT_SRC= HC= DENSITY= TEMP=
#       APPLIED= [REJECTED=1]   (a filament measurement, LOAD_FILAMENT
#       MEASURE=1; REJECTED: outside the plausible range, not saved)
#       [EL-DATA-013]
#   INDX_SUPPORT_LOG LCP=1 ROUTE= CPG_OLD= CPG_NEW= RATIO= VERDICT=ok|far|range|weak
#       CHOICE= EST=0|1 LIMIT= LO= HI=   (a new load cell calibration's
#       plausibility verdict, _INDX_LC_PLAUSIBLE_LOG) [EL-LC-008]
#   INDX_SUPPORT_LOG PRIME_LOW=1 TOOL= ONE=0|1 COAST= [SECOND=] HOME= GOOD=0|1
#       MESH= OK_MM= MAX_MM= VERDICT=follow|zero|lane|high|unusable   (a purge
#       lane over 0.5 mm low and the tap beside the Z homing spot,
#       _PRIME_HOME_TAP_JUDGE) [EL-PRI-076]
#
#   INDX_FEEDBACK [OUTCOME=good|issues|failed] [AREA=] [CLEAR=yes|no]
#       [FIX=worked|failed|untried] [NOTE="..."] [SKIP=1] [OFF=1] [DONE=1]
#       without parameters: open the questions now
#
# FEEDBACK (beta): short questions, in two kinds.
#   after a print  that ended (finished, cancelled, error), and at the first
#                  start after a shutdown that was not an emergency stop: how
#                  it went, then "Could anything have been better?".
#   in context     after an INDX stop outside a print (_INDX_RAISE), a setup
#                  step that ended with errors, or a troubleshooting session:
#                  was the message clear, did the fix work. Each kind once per
#                  Klipper session, at most every FB_CTX_GAP. A stop during a
#                  setup step waits for the step's question.
# They appear only after FB_QUIET seconds idle (FB_QUIET_START after a start)
# with no other dialog open, never during a print. A print question wins over
# an in-context one. They only show a dialog (_INDX_FEEDBACK_ASK in
# indx_suite_clog.cfg): nothing moves or heats. Each answer is a "feedback" event
# line with what INDX knows of the print or event. The file name is never
# logged, only a hash salted with the install id; notes are cleaned like the
# rest of the log. _INDX_FEEDBACK.enabled turns the questions off;
# INDX_FEEDBACK by hand still works.
#
#   T<n> for every dock that exists and has no T<n> macro of its own (indx.cfg
#       defines T0 to T3): CHANGE_TOOL TOOL=<n>, following the dock count up
#       to 64, so interfaces show a tool button per real dock only
#
#   INDX_TC_EVENT PHASE=start|parked|done [FROM= TO=]
#       called by the tool change: times every change from the motion's print
#       time (park, pickup, total) with the lock force and the seat reading
#
# WEAR TRENDS: every pickup's seating force and latch lock force are followed
# per tool with a slow average against the tool's baseline (its first
# TREND_BASE_N pickups); a lock force drift over trend_limit (plus the load
# cell stick allowance, lc_stick_g) is a finding for the INDX
# page and INDX_NOTIFY. The seat force is only recorded, it never warns. Kept in logs/indx_trends.json. A baseline starts over
# when the load cell calibration or the tool's ooze stopper changes. A pickup
# whose lock stopped short of the release (frozen) counts for the seat trend
# only [EL-CLOG-007].
#
#   INDX_WEAR_RESET [TOOL=<n>]   start the baselines over (all tools, or one)
#
# HOST STALLS: a reactor timer due every 0.5 s that runs more than
# stall_late_s late means Klipper's main loop was held up. Each gap is kept
# (the last 20) with the host's memory, logged and counted in the print line.
# At print start a host under stall_mem_min_mb available or with swap over
# stall_swap_max used warns once. INDX_MEM lists the gaps. The wait before a
# requested restart (SAVE_CONFIG writing printer.cfg) is not a gap.
#
#   BED SOAK SKIP: INDX_PRINT_START soaks the bed in 5 s steps
#   (_INDX_SOAK_STEP), each reading printer["indx_clog"].soak. The macro holds
#   the gcode mutex, so the skip comes through the webhooks endpoint
#   indx/soak_skip (Moonraker: POST /server/indx/soak/skip), which runs at once.
#   _INDX_SOAK_STATE START=1 SECONDS= | SKIP=1 | END=1   (the soak macros)
#
#   INDX_LC_MEAN NAME=<name> [SECONDS=3]   average the load cell over the next
#       seconds (every sample), into printer["indx_clog"].lc_means[name]
#   INDX_LC_CAL_MARK   a spring calibration's empty-head zero: the mean raw
#       counts of the next second, kept for INDX_LC_CALIBRATE
#   INDX_LC_CALIBRATE GRAMS=<g>   the firmware's CALIBRATE GRAMS=, run only
#       when the lock moved the raw reading by 1 % of the sensor's range or
#       more since the mark. Under that the firmware refuses with its own
#       error (more force, or a higher sensor gain), which is not what is
#       wrong: the latch did not grip the tool. CALIBRATE is then not run and
#       _INDX_LC_PLAUSIBLE's weak is set; the macro asks [EL-LC-009]
#   INDX_LC_SET_CPG CPG=<counts per gram> [WHY=<word>] [SRC=<word>] [FORCE=1]
#       sets the load cell's counts per gram, keeping the empty-head reference
#       tare, live and for SAVE_CONFIG; then runs _INDX_LC_SYNC WHY= SRC=;
#       refuses a change over 30 % unless FORCE=1 (asked first: the known
#       weight, or a value kept past the plausibility check).
#       printer["indx_clog"].lc_cpg_only is true
#       while that is the only load cell change waiting for SAVE_CONFIG
#   INDX_TIP_VERDICT TOOL= MAT= ...   (the tip forming, _INDX_TIP_FORM_REST)
#       judges the final pull of a tip forming from the load cell samples: a
#       clean tip lets go in one sharp drop, a string fades in a long tail.
#       The result goes to printer["indx_clog"].tip and a "tip" log line.
#   INDX_SUPPORT_LOG TIP_PICKUP=1 TOOL= SHAPED= END= FROZEN=   (the next lock
#       of a tip shaped tool, _INDX_TIP_FEED)
#   INDX_SUPPORT_LOG TIP_GAP=1 TOOL= GAP= HIT= RETRACTED=   (INDX_TIP_GAP)
#
# NOZZLE TAPS: quick taps on the nozzle, read from the same load cell. Armed
# only while a hot clean session waits (INDX_CLEAN_ALL: 2 taps more heat, 3 the
# next tool, 4 done) or a dialog waits for a hand step (_INDX_TAP_CONFIRM: 3
# taps run its main button).
#   a tap      the force leaves the baseline (the median of the last
#              tap_base_s) by more than tap_noise_g, peaks over
#              tap_threshold_g and is back inside the noise band (for 40 ms)
#              within tap_width_ms [EL-CLOG-005].
#   a pattern  taps whose starts are tap_gap_min_ms to tap_gap_max_ms apart,
#              after tap_quiet_s without contact and followed by tap_after_s
#              without any: then the count decides. A longer contact or a tap
#              out of rhythm drops the taps so far; a contact under the
#              threshold keeps them but restarts the quiet time.
# Nothing is read while the head moves or has moves queued, nor for 0.3 s
# after. The watch turns off when the head moves, the tool changes, a print
# starts, on a gcode error or a shutdown, and in confirm mode when the dialog
# closes or another opens (or after 10 min). The action runs from the reactor
# as a gcode script, never from the sample callback. The last 12 contacts are
# in printer["indx_clog"].tap.taps.
#   INDX_TAP_WATCH [ENABLE=0|1 [MODE=clean|confirm CMD="<command>"] [QUIET=1]]
#       show the watch and the last contacts, or arm / disarm it
#   INDX_TAP_SET [THRESHOLD=g] [NOISE=g] [WIDTH=ms] [GAP_MIN=ms] [GAP_MAX=ms]
#       [QUIET=s] [AFTER=s]   until the next restart (keep them in [indx_clog])
#
# Copyright (C) 2026 Bondtech AB. GPLv3.
import bisect
import collections
import gc
import glob
import hashlib
import json
import logging
import math
import os
import re
import time
import uuid
from array import array

TELEMETRY_VERSION = 3
# the load cell's rate when it cannot be read from the sensor (Kalico's
# ads131m02 default)
DEFAULT_SPS = 500.0
# extruder moves read in one call per load cell batch (0.1 s); more than this
# in one batch falls back to one call per sample
PULL_MAX = 128
# a step in the commanded filament speed larger than this share ends steady
# extrusion (a line of another width, a junction)
STEADY_DV = 0.05
# the extruder's pressure advance and smoothing when they cannot be read
PA_DEFAULT = 0.04
PA_SMOOTH_DEFAULT = 0.04
# a batch reads the extruder's moves in at most this many calls of PULL_MAX
PULL_CALLS = 4
# the ring's event codes (INDX_CLOG_DUMP writes the words)
EVENTS = ("", "skip", "high", "latch", "deretract")
EV_SKIP, EV_HIGH, EV_LATCH, EV_DERET = 1, 2, 3, 4
# An E+ move is a deretraction when the head does not move in XY while it
# runs (Klipper keeps no toolhead move for an extruder-only move), or when its
# cross section (E mm x filament area / XY mm) is over DERET_SHARE of the
# extruder's max_extrude_cross_section, capped at DERET_D2 nozzle diameters
# squared, above any printed line [EL-CLOG-003]
DERET_SHARE = 0.5
DERET_D2 = 2.0
# steady drops by size in the print line (g per bin)
DROP_BIN_G = 100
# [EL-CLOG-026] The drop record: what the limits of a skip (drop_g, drop_ms,
# skip_count, skip_window) are tuned from. Logged only, nothing decides on
# it, and built only when a drop counts (_skip), never per sample. Per tool
# per print: the first DROP_HEAD and the last DROP_TAIL drops as rows in the
# order of DROP_KEYS; over every drop the peaks in DROP_PEAK_BIN g bins (the
# last one DROP_PEAK_MAX and over), the drop as a share of its peak in
# DROP_PCT_BIN % bins (100: all of it or more), the filament speed in the
# force table's 0.5 mm/s bins (the last one DROP_V_MAX / 2 mm/s and over),
# and the drops in the print start's priming; per finding of skipping its
# drops (at most DROP_FIND_ROWS) as [gap s, peak g, drop g], for the first
# DROP_FIND_HEAD and the last DROP_FIND_TAIL findings. Bounded by the tools,
# never by the drops, the changes or the print's length.
DROP_KEYS = ("s", "peak_g", "drop_g", "fall_ms", "v", "temp", "steady_ms", "z", "find")
DROP_HEAD = 20
DROP_TAIL = 10
DROP_PEAK_BIN = 500
DROP_PEAK_MAX = 10000
DROP_PCT_BIN = 10
DROP_V_MAX = 100
DROP_FIND_ROWS = 10
DROP_FIND_HEAD = 3
DROP_FIND_TAIL = 3
# a print's tool change rows, kept as tuples in this order until the print line
CHANGE_KEYS = ("from", "to", "total_s", "park_s", "pick_s", "lock_force", "lock_g", "seat_g", "seat_ok", "short")
# [EL-CLOG-029] The Share the log with Bondtech setting is gone: it changed
# nothing in the log or the bundle while nothing is uploaded, and a log a
# person hands over by hand needs no switch. A saved indx_log_share leaves
# the variables file once (_connect drops it, the next save writes the file
# without it); SHARE=/ENABLE= only say so. An automatic upload, if one comes,
# needs its own opt-in under a new variable [EL-CLOG-006]
SHARE_VAR_GONE = "indx_log_share"
LOG_FULL_PRINTS = 100      # the newest prints keep every detail
LOG_STEPS_OK = 300         # setup steps without errors kept
LOG_EVENTS = 300           # info and warning events kept
LOG_EVENTS_ERR = 1000      # error and shutdown events kept
LOG_SETTINGS = 20          # settings lines kept at most
# A long print is never condensed while it runs: the live log is rotated
# instead each time it passes LOG_ROTATE_X times log_max. The first rotation
# keeps its part as the head (indx_log.0.jsonl: the log before the print and
# the print's start), each later one as the newest part (indx_log.1.jsonl),
# dropping the part before it, so the log on disk stays under about
# 3 * LOG_ROTATE_X times log_max (three files of at most LOG_ROTATE_X times
# log_max and a line). The writer thread does all of it: constant work per
# line, nothing read. [EL-DATA-009]
LOG_ROTATE_X = 2
# [EL-DATA-010] The kept copies: a long print's rotation drops the middle of
# its log, and an error or a stop of day one is the line support needs most.
# The writer thread copies each line that records a fault or a stop, each
# print's start marker and each settings line into a small file of its own
# (indx_log_kept.jsonl, with indx_log_kept.0.jsonl its older part), with
# "kept":1 added. Its size on disk is bounded: KEEP_FRAC-th of log_max (at
# least KEEP_MIN) in two parts, the live one rotated the way the log is.
# Events of level error, stop, warn or warning are kept, as are the kinds in
# KEEP_KINDS at any level; KEEP_SKIP are the warnings a stalling host can
# write at every tick (the print line's host summary counts them).
KEEP_FRAC = 8
KEEP_MIN = 64 * 1024
KEEP_LEVELS = ("error", "stop", "warn", "warning")
KEEP_KINDS = ("shutdown", "start", "feedback", "trouble", "hold_stop", "print_start", "clog_finding")
KEEP_SKIP = ("stall", "memory")
RLEVEL = re.compile(r'"level":"(\w+)"')
LOG_TAIL = 64 * 1024       # the start-up scan reads this much of the log's end,
LOG_TAIL_WIDE = 1024 * 1024  # and this much once when a wanted line is not in it
# race_history [EL-TC-151]: each tool's last checked pickups, one letter
# each; tools 0 to RACE_HISTORY_TOOLS - 1 (the saved value's size is fixed)
RACE_HISTORY_N = 8
RACE_HISTORY_TOOLS = 64
# what Klipper says of a board's (MCU's) shutdown before it has the reason
MCU_SHUTDOWN = "MCU shutdown"
MCU_REASON_S = 0.2         # s the event waits for the reason at most (it comes in the same call)
# the heater model's shutdown (Kalico's INDX heater) [EL-TC-152]
RACE_DROP_RE = re.compile(r"Modelled \w+ temperature [-\d.]+ exceeds measured temperature")
LOG_SIDE_EVERY = 60.0      # s: the sidecar's counts are saved at most this often while they change
RKIND = re.compile(r'"kind":"(\w+)"')
# the print line's shape: version 4 keeps the change rows as lists under
# change_keys, the first CHANGE_HEAD and the last CHANGE_TAIL of them, with
# statistics over every change (CHANGE_STATS) [EL-DATA-009]
PRINT_VERSION = 4
CHANGE_HEAD = 200
CHANGE_TAIL = 100
CHANGE_STATS = ("total_s", "park_s", "pick_s", "lock_g", "seat_g")
# [EL-CLOG-023] Visits: one stay of a tool on the head in a print, from the end of
# the change that picked it up (or the print's start) to the start of the
# change that parks it (or the print's end). Logged only, nothing decides on
# them. A row per visit in the order of VISIT_KEYS, the first VISIT_HEAD and
# the last VISIT_TAIL of the print, and per tool statistics over every visit
# (VISIT_STATS, [n, mean, sd, min, max]) and the drops by their time from
# the visit's first extrusion (VISIT_DROP_BINS, s). Times are print times:
# the pickup's end is INDX_TC_EVENT done, its park INDX_TC_EVENT parked.
# stopped: the visit was interrupted, its times are not a stay's ("pause":
# the print was paused in it, a held pickup's included; "cancelled", "error",
# "shutdown": the print ended in it); such a row is kept, marked, and left
# out of the statistics. A tool on the head that changed without
# INDX_TC_EVENT (a tool manager that sends none) gives no row.
VISIT_KEYS = ("tool", "n", "pick_c", "dock_s", "heat_s", "ext_s", "len_s", "mm", "drops", "drop1_s", "drops30",
              "early_n", "early_g", "early_flow", "late_n", "late_g", "late_flow", "min_g", "min_at", "base_g", "ef",
              "stopped")
VISIT_HEAD = 100
VISIT_TAIL = 50
VISIT_STATS = ("pick_c", "dock_s", "heat_s", "ext_s", "len_s", "mm", "drops", "drops30", "drop1_s", "early_g",
               "late_g", "min_g", "base_g")
VISIT_EARLY_S = 20.0       # the early force: the visit's first 20 s of extrusion
VISIT_DROPS_S = 30.0       # drops30: the drops in its first 30 s of extrusion
VISIT_HEAT_BAND = 1.0      # C: the heater counts as at its target from 1 C under it
VISIT_DROP_BINS = (10.0, 30.0, 60.0, 120.0, 300.0)
# [EL-CLOG-031] Drops that are no sign of skipping: counted in the INDX log
# ("held_back": [below the resting force, in the settling], the highest peak
# of the settling ones), never toward a finding.
#  - a peak at or below the resting force (peak_g <= 0): the force climbed
#    the other way (the nozzle on the print or the bed, a retraction), not
#    an extruder losing its grip on the filament;
#  - SETTLE_S of a visit's first extrusion after a pickup whose lock stopped
#    short of the release (the lock mark's short, lock_short): the gears met
#    the filament held solid in the nozzle that cooled in its dock and
#    stopped there. That is the usual pickup of a loaded tool in a print, not
#    a fault: on a 3 h print with 358 changes, 190 of the 200 pickups the
#    clog watch saw had it. The first pushes carry the latch past the release
#    and build the melt's pressure again: 142 of the 151 drops kept came in
#    the first 3 s of a visit's extrusion (a visit's extrusion ran 9.8 s on
#    average), and 1 visit of the 10 after a pickup without it had drops. So
#    nearly every visit's first 3 s is held back: a skipping extruder goes on
#    skipping after them and is found then.
#  - [EL-CLOG-032] widened to SETTLE_S of the first extrusion after every
#    pickup in a print, short lock or not. Another printer (7 tools, ABS, a
#    completed 31 change print, 8 to 22 min in a dock) made 23 skipping
#    findings, one shortly after most pickups: the 60 of its 177 drops the
#    record kept with their time came 2.3 to 5.8 s into a visit's
#    extrusion, 175 of the 177 in a visit's first 10 s and none from 10 to
#    300 s, after pickups with a short lock and without one alike. The
#    visits' first 20 s pushed about 3 times the force of the rest (the
#    melt cooled in the dock). The 3 s rule still made the findings of all
#    6 visits whose drops were kept in full; 6 s holds back every drop kept
#    with its time. An extruder that cannot push goes on skipping past it
#    and is found then, at most 3 s later than before.
SETTLE_S = 6.0
# s: the print start's priming lasts this long past its flags (pa_start,
# PRIME_GRID active), which are set as the macro runs, ahead of the motion by
# the queued moves (Klipper queues up to about 2 s) and the load cell's batch
PRIME_GRACE_S = 3.0
# A print's high force finding is told once per tool, and again only when
# its peak is more than HIGH_AGAIN_RISE times the highest one told, or
# HIGH_AGAIN_S after the last one told: a rising force is never left
# unsaid, a steady one is not told over and over. Every finding still
# counts and is logged.
HIGH_AGAIN_RISE = 1.10
HIGH_AGAIN_S = 1800.0
# the saved variables that name a docked tool (64 docks at most)
NAME_KEYS = tuple("t%d_name" % i for i in range(64))
# a wear trend of a tool name that is in no dock, the library or the archive
# goes once it has been missing this long (a move between them saves twice)
TREND_GONE_S = 3600.0
FB_SEEN_MAX = 200          # in-context question kinds remembered in a session
EVENT_QUIET = 600.0        # the same event at most every 10 minutes
QUIET_MAX_S = 600.0        # a latch window never closed (a missed stop) ends after this (print time)
RTYPE = re.compile(r'^\{"type":\s*"(\w+)"')
# wear trends: the layout of indx_trends.json; a file of another version is
# started over once [EL-CLOG-007]
TREND_VERSION = 2
TREND_KEYS = ("seat", "lock")
TREND_NAMES_MAX = 48       # tool names with a wear baseline kept (status and file) [EL-PY-032]
TREND_BASE_N = 20          # pickups that make a tool's baseline
TREND_STICK_G = 140.0      # lc_stick_g when TOOL_POSITIONS has none [EL-TC-073, EL-TC-134]
# a tool's baseline starts over when the load cell calibration it was taken
# under changes: counts per gram by more than this share, or the empty-head
# reference tare by more than this many grams
TREND_CPG_TOL = 0.01
TREND_REF_G = 25.0
# host stalls: Klipper's main loop held up (memory and swap full, a macro
# reload). A reactor timer due every STALL_PERIOD_S that runs more than
# stall_late_s late is a gap; the last STALL_KEEP are kept.
STALL_PERIOD_S = 0.5
STALL_KEEP = 20
# the hold after a stall: INDX starts no setup or calibration motion by hand
# while Klipper's MCU clocks settle (_INDX_STALL_HOLD in the macros).
# Kalico's clocksync asks each MCU for its 32-bit clock about once a second
# and extends it by the difference to the last answer, modulo 2^32: more than
# 2^32 ticks between two answers (10.7 s at 400 MHz, 8.3 s at 520 MHz) lose a
# wrap. The clock regression then takes minutes to come back: the estimate
# runs ahead for about 25 s, then falls behind the MCU, up to 1.5 s about
# 60 s after the stall, and every move queued while it is behind is "Timer
# too close". The error is under 0.01 s again after about 290 s.
#   HOLD_STALL_S  a stall this long (s) starts a hold (hold_stall_s)
#   HOLD_S        how long when no MCU can have lost a wrap (hold_s)
#   HOLD_WRAP_S   how long when one can have (hold_wrap_s)
#   WRAP_SLACK_S  the time between two clock answers is at most this much
#                 longer than the stall measured: the watch's period and the
#                 time between two clock requests
#   HOLD_START_S  this long after the watch starts only a stall that can have
#                 lost a wrap starts a hold: a slow host is busy then
HOLD_STALL_S = 5.0
HOLD_S = 60.0
HOLD_WRAP_S = 300.0
WRAP_SLACK_S = STALL_PERIOD_S + 1.0
HOLD_START_S = 60.0
# reactor holds far shorter than a stall: a load cell probe dies ("Timer too
# close") from a main loop hold of about 0.1 s. A second timer due every
# HOLD_PERIOD_S: how late it runs is how long the loop was held (at least
# that, up to one period less than the hold). Counted from HOLD_BINS[0] in
# the bins, the HOLD_TOP longest kept with when and what ran. [EL-PY-029]
HOLD_PERIOD_S = 0.05
HOLD_BINS = (0.05, 0.1, 0.25, 0.5, 1.5)
HOLD_TOP = 5
# a requested restart (SAVE_CONFIG parses and writes printer.cfg holding the
# main loop, then restarts): a late stall or hold timer within this long (s)
# after the request is the restart's, not the host's, and is not recorded
# [EL-PY-037]
RESTART_HOLD_S = 15.0
# a restart waits at most this long (s) for the INDX log writer to end; a slow
# card's write goes on in the background and the next printer's writer waits
# for it first. _LATE holds that writer (the thread only, one at most: a
# thread lets its target go when it ends). [EL-PY-037]
CLOSE_JOIN_S = 2.0
_LATE = {}
# A print file's name in a log text [EL-DATA-011]: the forms indx_data.RX_FILE
# takes, so an apostrophe or a space inside a name leaves none of it behind:
# "..." (apostrophes inside), '...' (word-internal apostrophes, a possessive
# plural's when more follows), a name with spaces after file, filename,
# printing, print, opened, selected, uploaded, loading or loaded (up to 8
# words), and one word. An unquoted name with spaces and no such word before
# it goes from its last space only.
_GEXT = r"\.(?:gcode|gco|g|bgcode)\b"
GCODE_FILE = re.compile(r""""[^"\n]*?""" + _GEXT + r""""|(?<!\w)'(?:[^'\n]|(?<=\w)'(?=\w)|(?<=[sS])'(?=\s))*?""" + _GEXT + r"""'"""
                        r"""|\b(?P<pre>(?:file|filename|printing|print|opened|selected|uploaded|loading|loaded)(?:: ?|=| ))"""
                        r"""(?!["'])(?:[^\s"=:;,<>\[\]]+\s+){0,7}[^\s"=:;,<>\[\]]+""" + _GEXT +
                        r"""|\S+""" + _GEXT, re.I)


_GHAS = re.compile(_GEXT, re.I)


def scrub_files(text):
    """text with every print file name in it as <file> (the word before it, file or printing, stays)"""
    if not _GHAS.search(text):
        return text
    return GCODE_FILE.sub(lambda m: (m.group("pre") or "") + "<file>", text)


# settings snapshot: what is left out
SKIP_SECTIONS = re.compile(r"^(gcode_macro|menu|delayed_gcode|gcode_shell_command|homing_override|"
                           r"bed_mesh .+|display_template|display_data|board_pins|respond|save_variables)\b")
SKIP_KEYS = re.compile(r"(^serial$|canbus_uuid|canbus_interface|passw|token|secret|api_?key|^key$|url|host|"
                       r"moonraker|path|ssid|email|^gcode$|_gcode$|^description$|^text$)", re.I)
# values that name a place on the network (URL, IP address, host name) go
# whatever their key; a home directory keeps only ~
NET_VALUE = re.compile(r"(://|\b\d{1,3}(\.\d{1,3}){3}\b|\b[0-9a-f]{0,4}::[0-9a-f:]*|"
                       r"\b[a-z0-9][a-z0-9-]*(\.[a-z0-9-]+)*\.(local|lan|home|internal|localdomain|"
                       r"com|net|org|io|se|de|uk|eu|us|cn|dev|app|cloud)\b)", re.I)
HOME_PATH = re.compile(r"/home/[^/\s\"']+")
# INDX macros whose variable_* values are settings
INDX_MACROS = re.compile(r"^gcode_macro (_?indx|tool_positions|load_filament|_?prime|_toolchange_vars|_tc_|"
                         r"_?cal_z|_cz_|_?soak|_pickup|_park|tool_clean_heat|tool_z_measure|_loadcell|print_toolchange)")
_DROP = object()
# archived tools and docks the settings snapshot lists (a count, no names)
ARCHIVE_KEEP = 50
# saved variables that are personal or kept elsewhere (indx_log_share: the
# setting that is gone, dropped at start-up [EL-CLOG-029]; indx_upload_optin:
# a secret token, where a build that recorded that choice saved one)
SKIP_VARS = re.compile(r"^(t\d+_name|t\d+_spool|indx_tools_db|indx_archive|indx_telemetry_id|indx_telemetry|indx_log_share|indx_upload_optin)$")

from klippy import chelper

try:
    import numpy
except ImportError:
    numpy = None

MODES = ("off", "warn", "pause")
# The tip verdict (INDX_TIP_VERDICT): a final pull that peaks under TIP_MIN_G
# met nothing; a clean break falls at least TIP_DROP_FRAC of its peak within
# TIP_DROP_MS and is at rest within TIP_TAIL_CLEAN_MS of the move's end; a
# string fades over more than TIP_TAIL_WISP_MS or holds TIP_END_G after it.
TIP_MIN_G = 40.0
TIP_DROP_FRAC = 0.4
TIP_DROP_MS = 40.0
TIP_TAIL_CLEAN_MS = 150.0
TIP_TAIL_WISP_MS = 400.0
TIP_END_G = 30.0
TAP_SETTLE = 0.04          # s inside the noise band that ends a contact
TAP_KEEP = 12              # contacts kept in the status
TAP_CONFIRM_S = 600.0      # a dialog's tap confirm lapses after 10 min
# The records that carry the temperatures and the last stall reading
# (_record_context) [EL-DATA-018]
CONTEXT_KINDS = ("park", "pickup", "home_seat", "confirm_empty", "lc_plausible", "lc_weight")
# [EL-LC-009] The firmware's CALIBRATE refuses a reading under 1 % of the
# sensor's range from its TARE. On the 12 printers measured a tool held at
# the spring force moves it 3.5 to 5.7 % (197 to 324 counts per gram); the
# two refused calibrations of one printer moved it 0.90 and 0.96 %.
LC_CAL_MIN_PCT = 1.0
LC_CAL_SECONDS = 1.0
TAP_CPG_PROVISIONAL = 200.0  # counts per gram assumed while the load cell is
                           # not calibrated [EL-CLOG-015]
# feedback questions (beta)
FB_QUIET = 10.0            # s idle after a print or a stop before they appear
FB_QUIET_START = 30.0      # s after a start: the browser reconnects first
FB_KEEP = 6 * 3600.0       # unasked questions lapse (no idle moment came)
FB_DIALOG_STALE = 600.0    # a dialog open longer than this was closed unseen
FB_CTX_GAP = 900.0         # in-context questions at most every 15 min
FB_SHUTDOWN_AGE = 24 * 3600.0
FB_AREAS = {"tool_change": "tool change", "prime": "prime and purge", "first_layer": "first layer and Z",
            "quality": "print quality", "filament": "filament and loading", "other": "something else",
            "none": "nothing, it was fine"}
FB_OUTCOMES = ("good", "issues", "failed")
# what a finished print looked like (the first question): blobs and starving
# are the answer, other goes on to the area question [EL-CLOG-008]
FB_SIGNS = {"blobs": "blobs", "starving": "starving", "other": "other"}
FB_CLEAR = {"yes": "message clear", "no": "message unclear"}
FB_FIX = {"worked": "fix worked", "failed": "fix did not work", "untried": "fix not tried"}
EMAIL = re.compile(r"\S+@\S+\.\w+")
# characters an action:prompt line or a gcode parameter cannot carry
PROMPT_BAD = re.compile(r"[\"|#;*^\r\n{}\\]")
# INDX_TAP_SET parameter: the setting it changes (same units)
TAP_SET = {"THRESHOLD": "threshold_g", "NOISE": "noise_g", "WIDTH": "width_ms", "GAP_MIN": "gap_min_ms",
           "GAP_MAX": "gap_max_ms", "QUIET": "quiet_s", "AFTER": "after_s"}

# The clean flag (t<n>_clean): a tool flagged clean (1) is flagged dirty (0)
# once its nozzle heats above the Tg of its filament (or t<n>_last_material),
# checked on the temperature so every heating path counts [EL-CLOG-009]
TG_DEFAULT = 60.0          # C, a material INDX has no Tg for
# the same table as _INDX_PARK_COOL materials, for when the macro is missing
TG_TABLE = {"PLA": 60, "PETG": 80, "PCTG": 80, "ABS": 105, "ASA": 100, "HIPS": 100, "PA": 70, "PC": 145, "PVA": 75}


FLOWS_MAX = 64             # tools (docks) in FLOWS= at most


def parse_flows(text):
    """INDX_PRINT_START's FLOWS= (the slicer's flow ratio per tool, a comma
    list; an empty entry is a tool the print does not use): a list of
    numbers and None, or None when it is not such a list (no error)."""
    try:
        parts = str(text).replace(" ", "").split(",")
        if parts and parts[-1] == "":
            parts = parts[:-1]
        if not parts or len(parts) > FLOWS_MAX:
            return None
        out = []
        for p in parts:
            if p == "":
                out.append(None)
                continue
            v = float(p)
            if not (0.0 < v < 10.0):
                return None
            out.append(round(v, 4))
        return out if any(v is not None for v in out) else None
    except (TypeError, ValueError):
        return None


HOT_CLEAN_CHECKS = 20       # cold Z checks kept in a hot_clean line at most [EL-DATA-013]


def parse_floats(text, most):
    """A comma list of numbers (a macro's join) as a list of at most `most`
    numbers rounded to 4 decimals; an entry that is not a number is left
    out, and "none" or nothing is an empty list (no error)."""
    out = []
    for p in str(text or "").replace(" ", "").split(","):
        if len(out) >= most:
            break
        try:
            v = float(p)
        except (TypeError, ValueError):
            continue
        if v == v and abs(v) < 1e6:
            out.append(round(v, 4))
    return out


def _status_types():
    # the status a template reads at the cost of what it reads
    # (indx_vars.py, next to this module) [EL-PY-032]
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


def tg_of(material, table=None, default=TG_DEFAULT):
    """Glass transition of a recorded material, matched as _INDX_PARK_COOL
    does: exactly, then its first word (PLA-CF: PLA), then the longest known
    name it starts with (PA12: PA). Unknown or empty: default."""
    table = table or TG_TABLE
    mat = str(material or "").strip().upper()
    if not mat or mat == "NONE":
        return float(default)
    if mat in table:
        return float(table[mat])
    first = mat.replace("+", " ").replace("-", " ").split(" ")[0]
    if first in table:
        return float(table[first])
    best = ""
    for k in table:
        if mat.startswith(k) and len(k) > len(best):
            best = k
    return float(table[best]) if best else float(default)


def heated_dirty(temp, target, tg):
    """The nozzle is being heated above Tg: the heater asks for more than Tg
    and the nozzle is there. A nozzle cooling down from a clean (heater off)
    stays clean however warm it still is."""
    try:
        return float(target) > tg and float(temp) > tg
    except (TypeError, ValueError):
        return False


def clean_material(sv, tool):
    """The material whose Tg counts for a tool: the one in it, else the last
    one that was in it."""
    m = str(sv.get("t%d_material" % tool, "") or "")
    if m and m.upper() != "NONE":
        return m
    return str(sv.get("t%d_last_material" % tool, "") or "")


def deret_ratio(ext):
    """E mm per XY mm over which an E+ move on an XY move is a deretraction
    (DERET_SHARE, DERET_D2), from the extruder's own settings."""
    nd = float(getattr(ext, "nozzle_diameter", 0.4) or 0.4)
    area = float(getattr(ext, "filament_area", 0.0) or 0.0) or math.pi * 1.75 ** 2 / 4.0
    mx = float(getattr(ext, "max_extrude_ratio", 0.0) or 0.0) or 4.0 * nd * nd / area
    return min(DERET_SHARE * mx, DERET_D2 * nd * nd / area)


class SampleRing(object):
    """The newest load cell samples in fixed-size C arrays: print time,
    force, extruder position and speed (doubles), the tool (a signed byte) and
    an event code (EVENTS). No Python object per sample. Iterating gives
    (time, force, e_pos, e_speed, tool, event word) tuples, oldest first."""

    def __init__(self, cap):
        self.cap = cap = max(16, int(cap))
        z = array("d", [0.0]) * cap
        self.t, self.f, self.e, self.v = z, array("d", z), array("d", z), array("d", z)
        self.tool = array("b", [0]) * cap
        self.code = array("B", [0]) * cap
        self.i = 0                  # the next slot
        self.n = 0

    def append(self, pt, force, epos, ev, tool, code=0):
        i = self.i
        self.t[i] = pt
        self.f[i] = force
        self.e[i] = epos
        self.v[i] = ev
        self.tool[i] = tool if -128 <= tool <= 127 else -1
        self.code[i] = code
        i += 1
        self.i = 0 if i == self.cap else i
        if self.n < self.cap:
            self.n += 1

    def __len__(self):
        return self.n

    def __bool__(self):
        return self.n > 0
    __nonzero__ = __bool__

    def newest(self):
        return self.t[self.i - 1] if self.n else None

    def _order(self):
        # slot indexes oldest first
        start = (self.i - self.n) % self.cap
        if start + self.n <= self.cap:
            return range(start, start + self.n)
        return list(range(start, self.cap)) + list(range(0, self.i))

    def rows(self, t0=None, t1=None):
        t = self.t
        for k in self._order():
            pt = t[k]
            if (t0 is not None and pt < t0) or (t1 is not None and pt > t1):
                continue
            yield (pt, self.f[k], self.e[k], self.v[k], self.tool[k], EVENTS[self.code[k]])

    def __iter__(self):
        return self.rows()

    def forces(self, t0, t1):
        t, f = self.t, self.f
        return [f[k] for k in self._order() if t0 <= t[k] <= t1]

    def nbytes(self):
        return sum(a.itemsize * len(a) for a in (self.t, self.f, self.e, self.v, self.tool, self.code))


def read_meminfo(path="/proc/meminfo"):
    """The host's memory in MB: MemTotal, MemAvailable, SwapTotal, SwapFree ({} without /proc)."""
    host = {}
    try:
        with open(path) as fh:
            for line in fh:
                k, _, v = line.partition(":")
                if k in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"):
                    host[k] = int(v.split()[0]) // 1024
    except Exception:
        pass
    return host


def read_proc_status(path="/proc/self/status"):
    """Klipper's own memory in MB: VmRSS, VmHWM, VmSwap ({} without /proc)."""
    proc = {}
    try:
        with open(path) as fh:
            for line in fh:
                k, _, v = line.partition(":")
                if k in ("VmRSS", "VmHWM", "VmSwap"):
                    proc[k] = int(v.split()[0]) // 1024
    except Exception:
        pass
    return proc


def host_now(meminfo=read_meminfo, status=read_proc_status):
    """(MB available, swap MB used, swap MB total, Klipper MB resident); None where unreadable."""
    h, p = meminfo(), status()
    st = h.get("SwapTotal")
    return (h.get("MemAvailable"), (st - h.get("SwapFree", st)) if st is not None else None, st, p.get("VmRSS"))


class HoldWatch(object):
    """Reactor holds from HOLD_BINS[0] up: tick() runs from a timer due every
    period_s. The common run is one subtraction and one comparison; only a
    late run records (a bin count, the longest kept). For the session and
    for the print running."""

    def __init__(self, period_s=HOLD_PERIOD_S, bins=HOLD_BINS, top=HOLD_TOP):
        self.period_s = float(period_s)
        self.bins = tuple(bins)
        self.min_s = self.bins[0]
        self.top_n = int(top)
        self.due = None
        self.counts = [0] * len(self.bins)
        self.top = []                  # [late s, wall time, what], longest first
        self.print_reset()

    def print_reset(self):
        self.print_counts = [0] * len(self.bins)
        self.print_top = []

    def tick(self, now):
        """Returns (next wake time, how late this run was, or None when under min_s)."""
        due, self.due = self.due, now + self.period_s
        if due is None or now - due < self.min_s:
            return self.due, None
        return self.due, now - due

    def record(self, late, wall, what="", printing=False):
        k = 0
        while k + 1 < len(self.bins) and late >= self.bins[k + 1]:
            k += 1
        row = [round(late, 3), round(wall, 1), what or ""]
        self.counts[k] += 1
        self.top = sorted(self.top + [row], key=lambda r: -r[0])[:self.top_n]
        if printing:
            self.print_counts[k] += 1
            self.print_top = sorted(self.print_top + [row], key=lambda r: -r[0])[:self.top_n]

    @staticmethod
    def _sum(bins, counts, top):
        return {"bins_s": list(bins), "n": list(counts), "max_s": top[0][0] if top else 0.0,
                "top": [list(r) for r in top]}

    def status(self):
        """The session's holds (printer["indx_clog"].stalls.holds)."""
        return self._sum(self.bins, self.counts, self.top)

    def summary(self):
        """The print's holds for its line in the support log; None without any."""
        if not any(self.print_counts):
            return None
        return self._sum(self.bins, self.print_counts, self.print_top)

    def describe(self, counts=None, top=None):
        counts = self.counts if counts is None else counts
        top = self.top if top is None else top
        edges = list(self.bins) + [None]
        parts = ["%s %d" % (("%.2f-%.2f s" % (edges[k], edges[k + 1])) if edges[k + 1] else
                            ("%.2f s or more" % edges[k]), n)
                 for k, n in enumerate(counts) if n]
        longest = ", ".join("%.2f s %s%s" % (r[0], time.strftime("%H:%M:%S", time.localtime(r[1])),
                                             (" (" + r[2] + ")") if r[2] else "") for r in top)
        return "%s; the longest: %s" % (", ".join(parts), longest) if parts else "none"


class StallWatch(object):
    """Host stalls. tick() runs from a reactor timer due every period_s; when
    it runs more than late_s late, Klipper's main loop was held up that long
    (nothing else ran meanwhile) and the gap is kept with the host's memory,
    read from /proc only then. Bounded: the last `keep` gaps and a few
    counters, for the whole session and for the print running. A long gap
    also starts the hold (hold_note, hold_status); wrap_s: the shortest time
    in which an MCU's 32-bit clock wraps, None when unknown."""

    def __init__(self, late_s=1.5, period_s=STALL_PERIOD_S, keep=STALL_KEEP, host=host_now,
                 hold_stall_s=HOLD_STALL_S, hold_s=HOLD_S, hold_wrap_s=HOLD_WRAP_S, wrap_s=None):
        self.late_s, self.period_s = float(late_s), float(period_s)
        self.hold_stall_s, self.hold_s = float(hold_stall_s), float(hold_s)
        self.hold_wrap_s, self.wrap_s = float(hold_wrap_s), wrap_s
        self.started = None        # reactor time of the first tick
        self.held = None           # (stall s, reactor time it was seen, reactor time the hold ends)
        self.host = host
        self.gaps = collections.deque(maxlen=keep)   # (wall time, late s, avail MB, swap MB, swap total MB, rss MB, printing)
        self.due = None
        self.total = 0
        self.longest = 0.0
        self.in_print = False
        self.holds = HoldWatch()
        self.print_reset()

    def print_reset(self):
        self.holds.print_reset()
        self.print_n = 0
        self.print_max = 0.0
        self.print_s = 0.0
        self.print_mem = None      # (avail MB, swap MB used) at the print's start

    def tick(self, eventtime, wall, printing=False):
        """Returns (next wake time, the gap tuple or None)."""
        gap = None
        if self.started is None:
            self.started = eventtime
        if self.due is not None:
            late = eventtime - self.due
            self.held = self.hold_note(late, eventtime)
            if late > self.late_s:
                try:
                    avail, swap, swap_total, rss = self.host()
                except Exception:
                    avail = swap = swap_total = rss = None
                gap = (round(wall, 1), round(late, 2), avail, swap, swap_total, rss, bool(printing))
                self.gaps.append(gap)
                self.total += 1
                self.longest = max(self.longest, late)
                if printing:
                    self.print_n += 1
                    self.print_max = max(self.print_max, late)
                    self.print_s += late
        self.due = eventtime + self.period_s
        return self.due, gap

    def hold_note(self, late, now):
        """The hold as it is after a gap of late s seen at now: a longer one
        than the hold already on replaces it, so a later stall starts the
        window again and a short one never ends a long hold early."""
        if late < self.hold_stall_s:
            return self.held
        if self.wrap_s is not None and late + WRAP_SLACK_S >= self.wrap_s:
            end = now + self.hold_wrap_s
        elif self.started is None or now - self.started < HOLD_START_S:
            return self.held
        else:
            end = now + self.hold_s
        if self.held is not None and end <= self.held[2]:
            return self.held
        return (late, now, end)

    def hold_status(self, now):
        """stall_s: how long the stall behind the hold was, at and until: the
        reactor times it was seen and the hold ends, left: whole seconds to go
        (0: no hold). All 0 before the first one, and unchanged between
        stalls once left is 0. A stall whose tick has not run yet counts: the
        command behind a reload in one script runs before any timer."""
        held = self.held
        if self.due is not None and now - self.due >= self.hold_stall_s:
            held = self.hold_note(now - self.due, now)
        if held is None:
            return {"stall_s": 0.0, "at": 0.0, "until": 0.0, "left": 0}
        return {"stall_s": round(held[0], 1), "at": round(held[1], 1), "until": round(held[2], 1),
                "left": max(0, int(math.ceil(held[2] - now)))}

    def summary(self):
        """The print's stalls for its line in the support log."""
        d = {"stalls": self.print_n, "stall_max_s": round(self.print_max, 2), "stall_s": round(self.print_s, 1)}
        if self.print_mem is not None:
            d["mem_mb"], d["swap_mb"] = self.print_mem
        holds = self.holds.summary()
        if holds:
            d["holds"] = holds
        return d

    @staticmethod
    def describe(gap):
        at, late, avail, swap, swap_total, rss, printing = gap
        mem = []
        if avail is not None:
            mem.append("%d MB available" % avail)
        if swap_total:
            mem.append("swap %d of %d MB" % (swap or 0, swap_total))
        if rss is not None:
            mem.append("Klipper %d MB resident" % rss)
        return "%s: Klipper stalled %.1f s%s%s" % (
            time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(at)), late, " while printing" if printing else "",
            (" (" + ", ".join(mem) + ")") if mem else "")


class IndxClog:
    # when a restart was asked for (set in __init__ too)
    restart_at = None
    # an install id made at this start, until _ready has it saved
    new_id = None

    def __init__(self, config):
        self.printer = config.get_printer()
        # indx_tc_fast (the same steps without queue drains) loads with
        # [tmc_sg_log] unless tc_fast: False [EL-CLOG-010]
        self.tc_fast = None
        if config.getboolean("tc_fast", True) and config.has_section("tmc_sg_log"):
            try:
                self.tc_fast = self.printer.load_object(config, "indx_tc_fast")
            except Exception:
                logging.exception("indx_clog: could not load indx_tc_fast; tool changes run without it")
        # the print summary and support bundle (indx_data), the little
        # extras (indx_fun) and the remap and spool join (indx_remap,
        # [EL-PRI-047]) come with the full install; a checkout whose update has
        # not linked them yet starts without them
        for mod in ("indx_data", "indx_fun", "indx_remap"):
            try:
                self.printer.load_object(config, mod)
            except Exception:
                logging.exception("indx_clog: could not load %s; INDX runs without it", mod)
        # the retraction guard: a retraction that is not INDX's is held back
        # while a new tool's latch is still in mesh (indx_retract_guard)
        # [EL-TC-105]
        if config.getboolean("retract_guard", True):
            try:
                self.printer.load_object(config, "indx_retract_guard")
            except Exception:
                logging.exception("indx_clog: could not load indx_retract_guard; INDX runs without it")
        self.lc_name = config.get("load_cell", "load_cell_probe")
        self.mode = config.getchoice("mode", {m: m for m in MODES}, "warn")
        self.drop_g = config.getfloat("drop_g", 220.0, above=0.0)
        self.drop_s = config.getfloat("drop_ms", 40.0, above=0.0) / 1000.0
        self.skip_count = config.getint("skip_count", 3, minval=1)
        self.skip_window = config.getfloat("skip_window", 3.0, above=0.0)
        self.high_g = config.getfloat("high_g", 3040.0, above=0.0)
        self.high_g_cht = config.getfloat("high_g_cht", 4780.0, above=0.0)
        self.high_s = config.getfloat("high_s", 0.5, above=0.0)
        self.min_speed = config.getfloat("min_speed", 0.3, above=0.0)
        self.steady_s = config.getfloat("steady_ms", 150.0, minval=0.0) / 1000.0
        self.lookahead_pa = config.getfloat("lookahead_pa", 2.0, minval=0.0)
        self.record_s = config.getfloat("record_s", 120.0, minval=5.0, maxval=600.0)
        self.gc_freeze = config.getboolean("gc_freeze", True)
        self.gc_frozen = False
        self.sps = DEFAULT_SPS
        self.ring = SampleRing(self.record_s * self.sps)
        self.pulls = None
        # latch moves (tool changes, pickups, parks): print time windows the
        # clog watch does not analyse; open ones by reason, closed ones kept
        # for record_s
        self.quiet_open = {}
        self.quiet = []
        self.quiet_gen = 0             # counts stops: a window opened before one never opens after it
        # INDX_LC_MEAN results by name: mean, sd, n of the load cell force
        self.lc_means = {}
        # a spring calibration of the load cell: the raw counts collected
        # while one of its two reads runs (None: nothing collected), and the
        # empty-head mark [EL-LC-009]
        self.cal_raw = None
        self.cal_mark = None
        self.tip = {}                  # the last tip forming's verdict (INDX_TIP_VERDICT)
        self.etrapq = None
        # the toolhead's motion history: tells deretractions (no XY, or far
        # more filament than a line per XY mm) from extrusion
        self.thtrapq = None
        self.thpulls = None
        self.deret_ratio = deret_ratio(None)
        self.save_vars = None
        self.print_stats = None
        self.ffi_main = self.ffi_lib = None
        self.pull = None
        self.findings = []
        self.tc = None                 # the tool change being timed
        self.print_flows = None        # the slicer's flow ratios of this print (FLOWS=)
        self.trend_path = os.path.join(os.path.expanduser("~"), "printer_data", "logs", "indx_trends.json")
        self.trend_limit = config.getfloat("trend_limit", 0.15, above=0.0)
        self.trends = self._trend_load()
        self.trend_dirty = self.trend_upgraded      # an old file: written anew once
        if self.trend_upgraded:
            logging.info("indx_clog: wear baselines start over (trend file version %d)", TREND_VERSION)
        self.trend_said = {}
        self.wear = []
        self.trend_saved_at = 0.0
        logs = os.path.join(os.path.expanduser("~"), "printer_data", "logs")
        self.log_path = os.path.join(logs, "indx_log.jsonl")
        self.old_log_path = os.path.join(logs, "indx_telemetry.jsonl")   # the beta's first name
        self.log_max = config.getint("log_max_kb", 2048, minval=128) * 1024
        # written by the writer thread only (published, never changed in place)
        self.log_bytes = 0
        self.log_counts = {}
        self._log_cache = {"bytes": 0, "max": self.log_max, "counts": {}, "file": "indx_log.jsonl", "parts": []}
        self._w = None                  # the writer thread's own log state (_w_state)
        self._compact_queued = False
        self._compact_backoff = False
        self._compact_wait = 0.0
        self.event_said = {}
        self.t_cmds = set()             # the T<n> commands this module registered
        self.last_settings = None
        self._cached_files = {}         # indx config file hashes, refreshed in background
        self.extruder = None
        self.lc_store = None
        self.indx_state = None
        self.step = None
        self._reset()
        self.printer.register_event_handler("klippy:connect", self._connect)
        self.printer.register_event_handler("klippy:disconnect", self._gc_unfreeze)
        self.printer.register_event_handler("klippy:disconnect", self._file_close)
        self.restart_at = None          # when a restart was asked for (reactor time)
        self.printer.register_event_handler("gcode:request_restart", self._restart_requested)
        gcode = self.printer.lookup_object("gcode")
        _quiet_nested_errors(gcode)
        gcode.register_command("INDX_MEM", self.cmd_INDX_MEM,
                               desc="Klipper's memory (resident, swapped), the garbage collector, what INDX keeps and the host stalls seen; TYPES=1 counts objects by type (not while printing)")
        gcode.register_command("INDX_WEAR_RESET", self.cmd_INDX_WEAR_RESET,
                               desc="Wear trends: start the baselines over, every tool or TOOL=<n> (after a repair or new parts). Moves: nothing")
        # host stalls (Klipper's main loop held up) and the host's memory at print start
        self.stall = StallWatch(config.getfloat("stall_late_s", 1.5, minval=0.5),
                                hold_stall_s=config.getfloat("hold_stall_s", HOLD_STALL_S, minval=2.0),
                                hold_s=config.getfloat("hold_s", HOLD_S, minval=0.0, maxval=900.0),
                                hold_wrap_s=config.getfloat("hold_wrap_s", HOLD_WRAP_S, minval=0.0, maxval=900.0))
        self.stall_mem_min = config.getfloat("stall_mem_min_mb", 150.0, minval=0.0)
        self.stall_swap_max = config.getfloat("stall_swap_max", 0.8, minval=0.0, maxval=1.0)
        gcode.register_command("INDX_CLOG", self.cmd_INDX_CLOG,
                               desc="Clog watch: show findings, MODE=off|warn|pause, RESET=1")
        gcode.register_command("INDX_CLOG_DUMP", self.cmd_INDX_CLOG_DUMP,
                               desc="Write the recent load cell samples with the extruder speed to /dev/shm as CSV")
        gcode.register_command("INDX_TC_EVENT", self.cmd_INDX_TC_EVENT,
                               desc="Inner: tool change timings for the telemetry (PHASE=start|parked|done)")
        gcode.register_command("INDX_CLOG_QUIET", self.cmd_INDX_CLOG_QUIET,
                               desc="Inner: the clog watch skips the motion queued from here (ON=1) to here (ON=0): latch moves. REASON=")
        gcode.register_command("INDX_LC_MEAN", self.cmd_INDX_LC_MEAN,
                               desc="Average the load cell force over SECONDS= (3) into lc_means[NAME=] (the weight calibration)")
        gcode.register_command("INDX_LC_CAL_MARK", self.cmd_INDX_LC_CAL_MARK,
                               desc="Inner: a spring calibration of the load cell: keep the empty head's raw reading (after its TARE)")
        gcode.register_command("INDX_LC_CALIBRATE", self.cmd_INDX_LC_CALIBRATE,
                               desc="Inner: the firmware's CALIBRATE GRAMS=, not run when the lock moved the load cell under 1 % of its range")
        gcode.register_command("INDX_LC_SET_CPG", self.cmd_INDX_LC_SET_CPG,
                               desc="Set the load cell counts per gram (keeps the reference tare), live and for SAVE_CONFIG")
        self.cfg_held = {}
        gcode.register_command("_INDX_CFG_HOLD", self.cmd_INDX_CFG_HOLD,
                               desc="Inner: SECTION= OPTIONS=a,b SNAP=1 keeps what SAVE_CONFIG would write for those options; RESTORE=1 puts that back (a calibration result INDX does not keep)")
        gcode.register_command("INDX_TIP_VERDICT", self.cmd_INDX_TIP_VERDICT,
                               desc="Inner: judge the final pull of a tip forming from the load cell samples and record it (the tip shaping)")
        gcode.register_command("INDX_SUPPORT_LOG", self.cmd_INDX_LOG,
                               desc="The INDX log on the printer: its size, CLEAR=1 empties it")
        gcode.register_command("INDX_TELEMETRY", self.cmd_INDX_LOG,
                               desc="Old name of INDX_SUPPORT_LOG (DELETE= is CLEAR=)")
        # the bed soak of INDX_PRINT_START: the macro holds the gcode mutex while it
        # soaks, so a typed command waits; the webhooks endpoint runs at once
        self.soak = {"active": False, "skip": False, "until": 0.0}
        gcode.register_command("_INDX_SOAK_STATE", self.cmd_INDX_SOAK_STATE,
                               desc="Inner: the print start bed soak (START=1 SECONDS=, SKIP=1, END=1)")
        self.printer.lookup_object("webhooks").register_endpoint("indx/soak_skip", self._ep_soak_skip)
        # feedback questions after a print (beta)
        self.fb = None              # the questions waiting or shown: ref, end, text, file, ctx, asked, answered
        self.fb_print = None        # the print running: start, tc0, pauses, errors, error, stops, stop, file
        self.fb_prev = None         # print_stats state at the last look
        self.fb_quiet = None        # since when the printer is idle
        self.fb_dialog = 0.0        # when a dialog opened (0: none open)
        self.fb_ctx_last = -FB_CTX_GAP  # when the last in-context question was set up
        self.fb_seen = set()            # event kinds asked about in this Klipper session
        self.fb_last_err = (0.0, "")    # the last error line in the console: when, text
        self.fb_shutdown = None     # from the log at connect: a shutdown not yet asked about
        self.race_drop = ""         # from the log at connect: a heater model shutdown in race mode [EL-TC-152]
        gcode.register_command("INDX_FEEDBACK", self.cmd_INDX_FEEDBACK,
                               desc="Feedback for the support log: no parameters opens the questions; OUTCOME=good|issues|failed "
                                    "AREA=, CLEAR=yes|no, FIX=worked|failed|untried, NOTE=\"...\", SKIP=1, "
                                    "OFF=1 (do not ask by itself). Moves: nothing")
        # nozzle taps (hot cleaning, hand steps)
        self.lc = None
        self.tap_cfg = {
            "threshold_g": config.getfloat("tap_threshold_g", 130.0, above=0.0),
            "noise_g": config.getfloat("tap_noise_g", 43.0, above=0.0),
            "width_ms": config.getfloat("tap_width_ms", 350.0, above=0.0),
            "gap_min_ms": config.getfloat("tap_gap_min_ms", 120.0, minval=0.0),
            "gap_max_ms": config.getfloat("tap_gap_max_ms", 900.0, above=0.0),
            "quiet_s": config.getfloat("tap_quiet_s", 0.8, minval=0.0),
            "after_s": config.getfloat("tap_after_s", 1.0, above=0.0),
            "base_s": config.getfloat("tap_base_s", 1.5, minval=0.3)}
        self.tap_armed = self.tap_busy = False
        self.tap_mode, self.tap_cmd = "clean", ""
        self.tap_pos = self.tap_tool = None
        self.tap_since = 0.0
        self.tap_log = []
        self.tap_last = None
        self._tap_clear()
        gcode.register_command("INDX_TAP_WATCH", self.cmd_INDX_TAP_WATCH,
                               desc="Nozzle taps: show, or ENABLE=0|1 [MODE=clean|confirm CMD=\"...\"] (hot cleaning, hand steps)")
        gcode.register_command("INDX_TAP_SET", self.cmd_INDX_TAP_SET,
                               desc="Nozzle taps: THRESHOLD= NOISE= (g) WIDTH= GAP_MIN= GAP_MAX= (ms) QUIET= AFTER= (s), until restart")
        self.printer.register_event_handler("gcode:command_error", self._tap_error)
        self.printer.register_event_handler("gcode:command_error", self._quiet_error)

    def _reset(self):
        # per-tool findings since the last reset (a new print resets)
        self.tools = {}
        # the resting force (no extrusion) is kept: it follows drift slowly
        self.base = getattr(self, "base", None)
        self.peak_t = None        # time and force of the current climb's peak
        self.peak_f = 0.0
        # after a counted drop: the bottom of the fall so far (None: armed)
        self.fall_min = None
        self.high_since = None
        self.steady = False       # the last analysed sample was steady extrusion
        # steady extrusion: since when the commanded speed has been constant
        self.steady_from = getattr(self, "steady_from", 0.0)
        self.prev_ev = getattr(self, "prev_ev", 0.0)
        # the last deretraction sample: no drop or high until steady_s after it
        self.deret_t = getattr(self, "deret_t", -1e9)
        self.last_state = getattr(self, "last_state", None)
        # telemetry of this print, per tool; the change rows past the first
        # CHANGE_HEAD (in tele["_changes"]): the last CHANGE_TAIL, and the
        # statistics over every change [EL-DATA-009]
        self.tele = {}
        self._tele_rows_reset()
        self.tele_start = time.time()
        self.tele_tc0 = None
        self.last_tool = None
        self.last_seat = None
        self.last_epos = None
        # the print start's priming (see _priming): running, and when it ended
        self.prime_on = False
        self.prime_off_at = None

    def _tool(self, t):
        # skip_times, skip_peaks: the drops in the window and the force each
        # dropped from; peak_g: the peak of the finding (max_g is the print's);
        # ack_pt: drops at or before this print time belong to a reported
        # finding and never count again
        k = str(t)
        r = self.tools.get(k)
        if r is None:
            r = self.tools[k] = {"skips": 0, "skip_times": [], "skip_peaks": [], "highs": 0, "max_g": 0.0,
                                 "suspect": "", "peak_g": 0.0, "at": 0.0, "ack_pt": -1.0}
        return r

    # ---- latch moves: not extrusion ----
    def _quiet_at(self, pt):
        for t0, t1 in self.quiet:
            if t0 <= pt <= t1:
                return True
        for r, t0 in list(self.quiet_open.items()):
            if pt >= t0:
                if pt - t0 > QUIET_MAX_S:
                    # never closed (a stop the error hook missed): at most
                    # QUIET_MAX_S of the watch is lost
                    self.quiet_open.pop(r, None)
                    self.quiet.append((t0, t0 + QUIET_MAX_S))
                    return pt <= t0 + QUIET_MAX_S
                return True
        return False

    def _quiet_prune(self, newest):
        if self.quiet and self.quiet[0][1] < newest - self.record_s:
            self.quiet = [w for w in self.quiet if w[1] >= newest - self.record_s]

    def quiet_on(self, reason, pt):
        if pt is not None and reason not in self.quiet_open:
            self.quiet_open[reason] = pt

    def quiet_off(self, reason, pt):
        t0 = self.quiet_open.pop(reason, None)
        if t0 is not None and pt is not None:
            self.quiet.append((t0, max(t0, pt)))

    def _quiet_error(self, *args):
        # a stop inside a pickup or park: the moves already queued still run
        # (and are latch moves), the windows end where they end; a window
        # whose start is still waiting in the lookahead never opens
        self.quiet_gen = getattr(self, "quiet_gen", 0) + 1
        if self.quiet_open:
            pt = self._print_time()
            for r in list(self.quiet_open):
                self.quiet_off(r, pt)

    def _at_queue_end(self, cb):
        # cb(print time where the motion queued so far ends), without
        # flushing the lookahead queue: get_last_move_time() plans the queue
        # to a stop, a standstill where the bucket's way back hands over to
        # the print (the push-back rides on those moves) [EL-CLOG-011]
        th = self.printer.lookup_object("toolhead", None)
        if th is not None and hasattr(th, "register_lookahead_callback"):
            th.register_lookahead_callback(cb)
        else:
            cb(self._print_time())

    def cmd_INDX_CLOG_QUIET(self, gcmd):
        reason = gcmd.get("REASON", "latch").lower()[:20]
        gen = getattr(self, "quiet_gen", 0)
        if gcmd.get_int("ON", 1):
            self._at_queue_end(lambda pt: self.quiet_on(reason, pt) if gen == getattr(self, "quiet_gen", 0) else None)
        else:
            self._at_queue_end(lambda pt: self.quiet_off(reason, pt))

    def _connect(self):
        # the log, the setup step watch and T<n> work with or without a load cell
        self.save_vars = self.printer.lookup_object("save_variables", None)
        self.print_stats = self.printer.lookup_object("print_stats", None)
        self.indx_state = self.printer.lookup_object("gcode_macro _INDX_STATE", None)
        self.step = None          # (name, start time, errors) of the setup step running
        if self.save_vars is not None:
            m = self.save_vars.allVariables.get("indx_clog_mode")
            if m in MODES:
                self.mode = m
            self._drop_share_var()
            self._make_install_id()
        self.printer.lookup_object("gcode").register_output_handler(self._gcode_out)
        # the inductive XY sensor confirms a hand step as 3 taps do
        ta = self.printer.lookup_object("indx_tool_align", None)
        self.sensor_confirm = ta is not None and hasattr(ta, "register_trigger_handler")
        if self.sensor_confirm:
            ta.register_trigger_handler(self._sensor_trigger)
        self.printer.register_event_handler("klippy:ready", self._ready)
        self.printer.register_event_handler("klippy:shutdown", self._shutdown)
        # a board's own reason comes in an event of its own, right after
        # klippy:shutdown: its name in Kalico now, and its earlier one
        for ev in ("klippy:analyze_shutdown", "klippy:notify_mcu_shutdown"):
            self.printer.register_event_handler(ev, self._shutdown_reason)
        # a Z home whose first approach stopped on a trigger that was not the
        # bed: said in plain words before Klipper's own error [EL-HOM-032]
        self._zhome = None
        self.printer.register_event_handler("homing:home_rails_begin", self._zhome_session)
        self.printer.register_event_handler("homing:homing_move_end", self._zhome_move_end)
        self._log_open()
        try:
            lcp = self.printer.lookup_object(self.lc_name)
        except Exception:
            logging.info("indx_clog: no [%s], clog watch off", self.lc_name)
            return
        lc = getattr(lcp, "_load_cell", None) or getattr(lcp, "load_cell", None)
        if lc is None and hasattr(lcp, "get_load_cell"):
            lc = lcp.get_load_cell()
        if lc is None:
            logging.info("indx_clog: %s has no load cell stream", self.lc_name)
            return
        # the extruder's own motion queue keeps its recent moves (Klipper
        # keeps 30 s of history), so the speed at any sample time is there
        ext = self.printer.lookup_object("extruder", None)
        self.etrapq = ext.get_trapq() if ext is not None and hasattr(ext, "get_trapq") else None
        self.extruder = ext
        self.lc_store = self.printer.lookup_object("gcode_macro _INDX_LC_STORE", None)
        self.ffi_main, self.ffi_lib = chelper.get_ffi()
        self.pull = self.ffi_main.new("struct pull_move[1]")
        self.pulls = self.ffi_main.new("struct pull_move[%d]" % PULL_MAX)
        th = self.printer.lookup_object("toolhead", None)
        self.thtrapq = th.get_trapq() if th is not None and hasattr(th, "get_trapq") else None
        if self.thtrapq is not None:
            self.thpulls = self.ffi_main.new("struct pull_move[%d]" % PULL_MAX)
        self.deret_ratio = deret_ratio(ext)
        self.lc = lc
        sps = None
        try:
            sps = float(lc.sensor.get_samples_per_second())
        except Exception:
            pass
        self._lc_ready(sps or DEFAULT_SPS)
        lc.add_client(self._samples)

    def _lc_ready(self, sps):
        # the ring holds record_s at the load cell's own rate
        self.sps = max(10.0, min(float(sps), 8000.0))
        cap = int(self.record_s * self.sps) + int(self.sps)
        if cap != self.ring.cap:
            self.ring = SampleRing(cap)

    # ---- the garbage collector: start-up objects out of its reach ----
    def _gc_freeze(self):
        if not self.gc_freeze or not hasattr(gc, "freeze"):
            return
        try:
            gc.collect()
            gc.freeze()
            self.gc_frozen = True
            logging.info("indx_clog: %d start-up objects frozen for the garbage collector (gc_freeze)",
                         gc.get_freeze_count())
        except Exception:
            logging.exception("indx_clog: gc.freeze")

    def _gc_freeze_timer(self, eventtime):
        # once, after the start (other modules ready), with nothing moving:
        # the full collection before the freeze pauses Klipper [EL-CLOG-017]
        it = self.printer.lookup_object("idle_timeout", None)
        busy = it is not None and it.get_status(eventtime).get("state") == "Printing"
        if busy or self.printer.is_shutdown():
            return eventtime + 10.0
        self._gc_freeze()
        return self.printer.get_reactor().NEVER

    def _gc_unfreeze(self):
        # a restart builds a new printer in this process: the old one's
        # objects must be collectable again
        if self.gc_frozen and hasattr(gc, "unfreeze"):
            try:
                gc.unfreeze()
            except Exception:
                pass
            self.gc_frozen = False

    def _tool_cmd(self, n):
        def cmd(gcmd):
            tc = int(self.printer.lookup_object("gcode_macro TOOL_POSITIONS").get_status(0.0).get("tool_count", 0))
            # a remapped print: the slicer's T<n> goes to the tool it is mapped to [EL-PRI-047]
            rm = self.printer.lookup_object("indx_remap", None)
            d = rm.slicer_to_dock(n) if rm is not None else n
            if d >= tc:
                raise gcmd.error("T%d: there are %d docks (T0 to T%d). Add one in the INDX Suite interface first." % (d, tc, tc - 1))
            # KEEP_F=1: as CHANGE_TOOL, the feedrate of the call back at the end [EL-TC-117]
            self.printer.lookup_object("gcode").run_script_from_command("_INDX_CHANGE_TOOL TOOL=%d KEEP_F=1" % d)
        return cmd

    def _sync_t_commands(self, eventtime=None):
        # T<n> for every dock that exists and has no T macro (indx.cfg defines
        # T0 to T3): interfaces list each T command as a tool button, so only
        # real docks get one. Follows the dock count when docks are added or
        # removed (checked every 5 s).
        gcode = self.printer.lookup_object("gcode")
        try:
            tc = int(self.printer.lookup_object("gcode_macro TOOL_POSITIONS").get_status(0.0).get("tool_count", 0))
        except Exception:
            tc = 0
        tc = max(0, min(tc, 64))
        for n in range(64):
            name = "T%d" % n
            ours = name in self.t_cmds
            if n < tc and not ours and name not in gcode.ready_gcode_handlers:
                try:
                    gcode.register_command(name, self._tool_cmd(n), desc="Change to T%d (CHANGE_TOOL TOOL=%d)" % (n, n))
                    self.t_cmds.add(name)
                except Exception:
                    logging.exception("indx_clog: could not register %s", name)
            elif n >= tc and ours:
                try:
                    gcode.register_command(name, None)
                except Exception:
                    pass
                self.t_cmds.discard(name)
        return (eventtime or self.printer.get_reactor().monotonic()) + 5.0

    def _ready(self):
        self._sync_t_commands()
        reactor = self.printer.get_reactor()
        # [EL-PY-029] none of them may raise out of the reactor
        pr = self.printer
        reactor.register_timer(reactor_safe(pr, "indx_clog: T commands", self._sync_t_commands, 5.0),
                               reactor.monotonic() + 5.0)
        reactor.register_timer(reactor_safe(pr, "indx_clog: log compaction", self._compact_timer, 600.0),
                               reactor.monotonic() + 30.0)
        reactor.register_timer(self._fb_timer, reactor.monotonic() + 5.0)
        self.stall.wrap_s = self._clock_wrap_s()
        reactor.register_timer(reactor_safe(pr, "indx_clog: stall watch", self._stall_timer, 1.0),
                               reactor.monotonic() + 1.0)
        reactor.register_timer(reactor_safe(pr, "indx_clog: hold watch", self._hold_timer, HOLD_PERIOD_S),
                               reactor.monotonic() + 1.0)
        if self.gc_freeze:
            reactor.register_timer(reactor_safe(pr, "indx_clog: gc freeze", self._gc_freeze_timer, reactor.NEVER),
                                   reactor.monotonic() + 15.0)
        self._fb_after_shutdown()
        if self.trend_upgraded:
            self.log_event("wear", "wear baselines start over (trend file version %d)" % TREND_VERSION)
        # an install id made at connect goes into the file (commands run only
        # once Klipper is ready)
        if self.new_id:
            reactor.register_callback(reactor_safe(self.printer, "indx_clog: install id", self._save_install_id))
        args = self.printer.get_start_args() if hasattr(self.printer, "get_start_args") else {}
        # setup_rev: the release the setup was made with (indx_setup_rev;
        # None until INIT_STATE has stamped it) [EL-SET-051]
        self.log_event("start", "Klipper started", force=True, klipper=args.get("software_version", ""),
                       setup_rev=self.save_vars.allVariables.get("indx_setup_rev") if self.save_vars is not None else None)

    # -- Z home: a first approach that did not stop on the bed [EL-HOM-032] --
    # Klipper homes Z in two approaches: a long one from wherever the bed is,
    # then, after a short retract, a second one of twice that retract. The
    # load cell is zeroed once at the start of each. On a long first approach
    # (the bed far down after a restart) the cell has time to drift past its
    # trigger force, more so under a tool that is still cooling: the approach
    # stops in the air, the second finds nothing, and Klipper says only "No
    # trigger on z after full movement" and turns the motors off. Seen on a
    # tester's printer after 207 mm of travel. Nothing here changes the home:
    # it reads the two travels and says what they mean.
    def _zhome_session(self, homing_state=None, rails=None, *args):
        self._zhome = None
        try:
            rail = (rails or [None])[0]
            if rail is None or not str(rail.get_name()).startswith("stepper_z"):
                return
            lo, hi = rail.get_range()
            info = rail.get_homing_info()
            full = 1.5 * ((info.position_endstop - lo) if info.positive_dir else (hi - info.position_endstop))
            self._zhome = {"full": abs(full), "retract": float(info.retract_dist), "moves": []}
        except Exception:
            logging.exception("INDX: Z home watch (session)")
            self._zhome = None

    def _zhome_move_end(self, hmove):
        z = self._zhome
        if z is None:
            return
        try:
            sp = [p_ for p_ in hmove.stepper_positions if str(p_.stepper_name).startswith("stepper_z")]
            if not sp or sp[0].halt_pos is None:
                return
            z["moves"].append(abs(sp[0].halt_pos - sp[0].start_pos) * sp[0].stepper.get_step_dist())
            verdict = zhome_verdict(z["moves"], z["full"], z["retract"])
            if verdict is None:
                return
            self._zhome = None
            first, second = z["moves"][0], z["moves"][1]
            text = ("Z home: the first approach stopped on its trigger after %.1f mm of travel and the second found nothing "
                    "within %.1f mm, so the first stop was not the bed. " % (first, second))
            if verdict == "long":
                text += ("On a long approach the load cell has time to drift past its trigger force, and a tool that is still "
                         "cooling drifts more. The bed is now %.0f mm closer: home again (G28)." % first)
            else:
                text += ("Something soft or loose under the nozzle, or a knock on the head, can do that. Look at the nozzle "
                         "and the bed, then home again (G28).")
            temp = None
            try:
                th = self.printer.lookup_object("toolhead")
                temp = round(th.get_extruder().get_heater().get_status(self.printer.get_reactor().monotonic())["temperature"], 1)
            except Exception:
                pass
            # said first: the line must come even if the log cannot be written
            self.printer.lookup_object("gcode").respond_raw("!! INDX ! " + text)
            self.log_event("z_home", "first approach stopped in the air", level="error", force=True,
                           first_mm=round(first, 2), second_mm=round(second, 2), full_mm=round(z["full"], 1),
                           retract_mm=z["retract"], nozzle_c=temp)
        except Exception:
            logging.exception("INDX: Z home watch (move end)")

    def _race_history_add(self, tool, ok, short, seat_low=0):
        """[EL-TC-151] One letter per checked pickup in race_history, the
        tool's last RACE_HISTORY_N: o seated, s seated after a short lock, f
        not seated. Only a pickup with the seat check gets here (race
        pickups have none). Held in memory and saved with the next save
        that writes anyway (save_later): no write of its own in a pickup.
        Fixed size: RACE_HISTORY_N letters per tool. seat_low: the seat
        after the lock read under the old "did not seat" level
        (home_min_force_g): recorded f as before the one floor, so the race
        guard's warning keeps its meaning [EL-TC-169]."""
        sv = getattr(self, "save_vars", None)
        if tool < 0 or tool >= RACE_HISTORY_TOOLS or sv is None:
            return
        tf = getattr(self, "tc_fast", None) or self.printer.lookup_object("indx_tc_fast", None)
        if tf is None or not hasattr(tf, "save_later"):
            return
        old = sv.allVariables.get("race_history")
        hist = dict(old) if isinstance(old, dict) else {}
        code = "f" if (not ok or seat_low) else ("s" if short else "o")
        hist[str(tool)] = (str(hist.get(str(tool), "")) + code)[-RACE_HISTORY_N:]
        try:
            tf.save_later("race_history", hist)
            # [EL-TC-160] the tool on the head at the heater model shutdown
            # that turned race mode off has now seated in a checked pickup
            if code != "f" and sv.allVariables.get("race_dropped") == tool:
                tf.save_later("race_dropped", -1)
        except Exception:
            logging.exception("INDX: race_history")

    def _toolchange_mode(self):
        # the speed mode now (_TOOLCHANGE_VARS mode), "" when unreadable
        try:
            m = self.printer.lookup_object("gcode_macro _TOOLCHANGE_VARS", None)
            return str(m.variables.get("mode", "")) if m is not None else ""
        except Exception:
            return ""

    def _state_line(self):
        # the first line of Klipper's state message, "" when unreadable
        try:
            m = self.printer.get_state_message()
            return str((m[0] if isinstance(m, tuple) else m) or "").strip().split("\n")[0]
        except Exception:
            return ""

    _mcu_stop = None            # a board's shutdown whose reason has not come yet

    def _shutdown(self):
        self.tap_armed = False
        msg = self._state_line()
        # mode: the speed mode at the shutdown, for the next start's race
        # drop (_log_race_drop) [EL-TC-152]
        more = {"mode": self._toolchange_mode()}
        if msg == MCU_SHUTDOWN:
            # a board (MCU) shut down. Klipper has only these two words yet:
            # the reason comes once every handler of klippy:shutdown has run
            # (_shutdown_reason). The event waits for it, with the time, print
            # state and tool of now. The timer and the restart (_file_close)
            # write it when no reason comes
            self._mcu_stop = dict(more, at=round(time.time()))
            try:
                self._mcu_stop.update(tool=self._active(), state=self._ps_now().get("state"))
            except Exception:
                logging.exception("indx_clog: the print state at a shutdown")
            try:
                reactor = self.printer.get_reactor()
                reactor.register_callback(reactor_safe(self.printer, "indx_clog: a board's shutdown", lambda e: self._shutdown_log()),
                                          reactor.monotonic() + MCU_REASON_S)
            except Exception:
                logging.exception("indx_clog: the wait for a shutdown's reason")
                self._shutdown_log()
        else:
            self.log_event("shutdown", msg or "shutdown", level="error", force=True, **more)
        if self.last_state in ("printing", "paused"):
            self._tele_write("shutdown")
            self.last_state = "shutdown"

    def _shutdown_reason(self, msg=None, details=None, *args):
        # every shutdown comes here: only a board's has an event that waits
        if self._mcu_stop is None:
            return
        text = ""
        try:
            if isinstance(details, dict) and details.get("reason"):
                # the words of Klipper's own message (error_mcu.py), which may not have it yet
                text = "%sMCU '%s' shutdown: %s" % ("Previous " if details.get("event_type") == "is_shutdown" else "",
                                                   details.get("mcu", "?"), str(details["reason"]).strip().split("\n")[0])
        except Exception:
            logging.exception("indx_clog: a shutdown's reason")
        if text or self._state_line() != MCU_SHUTDOWN:
            self._shutdown_log(text)

    def _shutdown_log(self, text=""):
        """The event of a board's shutdown, once: with the reason, else with
        what Klipper's state message says by now. Never raises."""
        more, self._mcu_stop = self._mcu_stop, None
        if more is None:
            return
        try:
            self.log_event("shutdown", text or self._state_line() or MCU_SHUTDOWN, level="error", force=True, **more)
        except Exception:
            logging.exception("indx_clog: the shutdown event")

    def _gcode_out(self, msg):
        if "action:prompt_" in msg:
            # a dialog's tap confirm ends with the dialog (closed, a button, another one)
            if self.tap_armed and self.tap_mode == "confirm" and ("prompt_end" in msg or "prompt_begin" in msg):
                self.tap_armed = False
            # the feedback questions never cover another dialog
            if "prompt_end" in msg:
                self.fb_dialog = 0.0
            elif "prompt_show" in msg:
                self.fb_dialog = time.time()
        if not msg.startswith("!!"):
            return
        # a stop's short message can point back to it ("see above")
        self.fb_last_err = (time.time(), msg[2:].strip())
        # errors during a print, for the feedback context
        p = self.fb_print
        if p is not None and self.fb_prev in ("printing", "paused"):
            p["errors"] += 1
            p["error"] = msg[2:].strip()[:300]
        # errors raised while a setup step runs
        if self.step is not None and len(self.step[2]) < 5:
            self.step[2].append(msg[2:].strip()[:200])
        self.log_event("error", msg[2:].strip(), level="error")

    def _progress(self):
        try:
            s = self.indx_state.get_status(0.0)
            return {"done": int(s.get("done", 0)), "total": int(s.get("total", 0)),
                    "steps": {k: v for k, v in (s.get("steps") or [])}}, (s.get("running") or "")
        except Exception:
            return {}, ""

    def _step_watch(self):
        prog, running = self._progress()
        if self.step is None and running:
            self.step = (running, time.time(), [])
        elif self.step is not None and running != self.step[0]:
            name, t0, errs = self.step
            self.step = (running, time.time(), []) if running else None
            sv = self.save_vars.allVariables if self.save_vars is not None else {}
            try:
                tools = int(self.printer.lookup_object("gcode_macro TOOL_POSITIONS").get_status(0.0).get("tool_count", 0))
            except Exception:
                tools = None
            rec = {"type": "step", "v": TELEMETRY_VERSION, "id": sv.get("indx_telemetry_id", ""), "step": name,
                   "start": round(t0), "seconds": round(time.time() - t0), "errors": errs, "setup": prog,
                   "tools": tools}
            self._log_append([json.dumps(rec, separators=(",", ":"), default=str)])
            if errs:
                self._fb_context("step", "step " + str(name), "Setup step %s ended with an error: %s" % (name, errs[-1]),
                                 {"step": str(name)[:40], "stop": self._fb_clean(errs[-1]), "step_errors": len(errs)})

    # extruder position and speed (mm of filament, mm/s) at a print time
    def _extruder(self, pt):
        if self.etrapq is None:
            return 0.0, 0.0, 0.0
        if not self.ffi_lib.trapq_extract_old(self.etrapq, self.pull, 1, 0.0, pt):
            return 0.0, 0.0, 0.0
        m = self.pull[0]
        mt = max(0.0, min(m.move_t, pt - m.print_time))
        v = m.start_v + m.accel * mt
        pos = m.start_x + m.x_r * (m.start_v + 0.5 * m.accel * mt) * mt
        return pos, v * m.x_r, m.accel

    def _active(self):
        if self.save_vars is None:
            return -1
        try:
            return int(self.save_vars.allVariables.get("active_tool", -1))
        except Exception:
            return -1

    def _samples(self, msg):
        data = msg.get("data") or []
        if not data:
            return True
        if getattr(self, "cal_raw", None) is not None:
            # a spring calibration reads the raw counts, calibrated or not;
            # only while one of its reads runs, one second each [EL-LC-009]
            try:
                self.cal_raw.extend(row[2] for row in data if len(row) > 2 and row[2] is not None)
            except Exception:
                self.cal_raw = None
        # Kalico sends force None until the load cell is calibrated (a fresh
        # install, or an upgrade from a setup without one). An exception here
        # runs in the reactor and shuts Klipper down at every start, before
        # the calibration can run: such samples are skipped, said once.
        if any(row[1] is None for row in data):
            data = [row for row in data if row[1] is not None]
            if not getattr(self, "uncal_said", False):
                self.uncal_said = True
                logging.info("indx_clog: the load cell sends no force yet (not calibrated): its samples are skipped until it is")
            if not data:
                return True
        if self.tap_armed:
            try:
                self._tap_batch(data)
            except Exception:
                logging.exception("indx_clog: tap watch")
                self._tap_stop("an internal error (klippy.log)")
        printing = False
        if self.indx_state is not None:
            self._step_watch()
        if self.print_stats is not None:
            st = self._ps_now().get("state")
            was = self.last_state in ("printing", "paused")
            if st == "printing" and not was:
                self._reset()
                # [EL-CLOG-024] a finding belongs to its print: the interface shows the
                # last print's until the next one starts, never during it
                self.findings = []
                self.tele_tc0 = self._tc_count()
                # the extrusion factor (M221) at the print's start; the tool
                # on the head starts the print's first visit
                self.vis_ef = self.vis_ef0 = self._extrude_factor()
                self._visit_begin(self._active(), data[0][0], None)
                # the log lines a rotation drops from here on go into the print line
                self._file_job(self._w_print_start)
            elif was and st not in ("printing", "paused"):
                self._tele_write(st)
                self._trend_save()
                ends = self._clog_end_lines()
                if ends:
                    gcode = self.printer.lookup_object("gcode")
                    self.printer.get_reactor().register_callback(
                        lambda e, s="\n".join(ends): gcode.respond_info(s))
            self.last_state = st
            printing = st in ("printing", "paused")
            if printing:
                self._prime_watch()
            if st == "paused":
                # a pause in a visit (its stay goes on, but not as printing)
                v = getattr(self, "visit", None)
                if v is not None and v["end"] is None and not v.get("stopped"):
                    v["stopped"] = "pause"
            now = time.time()
            if not printing and self.trend_dirty and self.tc is None and now - self.trend_saved_at > 60:
                self.trend_saved_at = now
                self._trend_save()
        tool = self._active()
        tele = printing and tool >= 0
        temp = None
        vis = None
        if tele:
            self._tele_batch(tool)
            temp, target = self._nozzle_status()
            tt = self._tt(tool)
            vis = self._visit_batch(tool, temp, target, data[-1][0])
        # the batch's nozzle temperature for the drop record (no read per drop)
        self.drop_temp = temp
        analyse = self.mode != "off"
        if not analyse:
            self.steady = False
        # per batch, not per sample: the tool's record and its force limit
        trec = self._tool(tool) if (analyse and tool >= 0) else None
        hl = self._high_limit(tool) if trec is not None else 0.0
        # the moves up to the lookahead after the batch: when the commanded
        # speed changes next (pressure advance reaches ahead of it)
        la = self._lookahead() if analyse else 0.0
        moves = self._ext_moves(data[0][0], data[-1][0] + la, data[-1][0])
        nm = len(moves) if moves is not None else 0
        j = 0
        changes = self._changes(moves) if la > 0.0 else None
        if changes:
            nc = len(changes)
            ci = bisect.bisect_right(changes, data[0][0])
        ahead = True
        ring_add = self.ring.append
        quiet = self.quiet or self.quiet_open
        thq = getattr(self, "thtrapq", None)
        # the visit's lowest force from its start (vt0); per sample one
        # subtraction and two comparisons, what the motion was a third only
        # when the lowest moves
        vt0 = vis["t0"] if vis is not None else 0.0
        vmin = vis["min_g"] if vis is not None else 0.0
        ms = self.min_speed
        for row in data:
            pt, force = row[0], row[1]
            dr = False
            if moves is None:
                epos, ev, acc = self._extruder(pt)
                if ev > 0.0 and thq is not None:
                    dr = self._deret_at(pt, ev, self.pull[0].print_time + self.pull[0].move_t > pt)
            elif nm:
                # the newest move that started before the sample (as
                # trapq_extract_old(..., 1, 0, pt) finds it)
                while j + 1 < nm and moves[j + 1][0] < pt:
                    j += 1
                m = moves[j]
                mt = pt - m[0]
                if mt <= 0.0:
                    # no move before this sample in the history
                    epos = ev = acc = 0.0
                else:
                    if mt > m[1]:
                        mt = m[1]
                    else:
                        # inside the move (not the standstill after it)
                        dr = m[6]
                    acc = m[3]
                    epos = m[4] + m[5] * (m[2] + 0.5 * acc * mt) * mt
                    ev = (m[2] + acc * mt) * m[5]
            else:
                epos = ev = acc = 0.0
            if quiet and self._quiet_at(pt):
                # a latch move: not extrusion, no finding, no telemetry
                self.peak_t = self.fall_min = None
                self.high_since = None
                self.steady_from = pt
                self.prev_ev = ev
                ring_add(pt, force, epos, ev, tool, EV_LATCH)
                continue
            if vis is not None and pt >= vt0:
                b = self.base
                if b is not None and b - force < vmin:
                    # 1 extruding, -1 retracting, 2 a deretraction, 0 no
                    # extruder motion (a travel and a standstill are not told apart)
                    vmin = vis["min_g"] = b - force
                    vis["min_at"] = 2 if dr else (1 if ev >= ms else (-1 if ev <= -ms else 0))
            if dr:
                # a deretraction: the pressure rebuilding is no clog; drops
                # and highs wait for steady_s after it (_analyse), and so
                # does the steady time
                self.peak_t = self.fall_min = None
                self.high_since = None
                self.steady_from = self.deret_t = pt
                self.prev_ev = ev
                ring_add(pt, force, epos, ev, tool, EV_DERET)
                continue
            if changes:
                while ci < nc and changes[ci] <= pt:
                    ci += 1
                ahead = ci < nc and changes[ci] - pt >= la
            code = self._analyse(pt, force, ev, acc, tool, trec, hl, ahead) if analyse else 0
            ring_add(pt, force, epos, ev, tool, code)
            if tele:
                self._tele_sample(tt, force, epos, ev, acc, temp, pt, vis)
        self._quiet_prune(data[-1][0])
        if vis is not None and vis["end"] is not None and data[-1][0] >= vis["end"]:
            # the visit's last samples are in: its row
            self._visit_end(vis)
        return True

    def _ext_moves(self, t0, t1, t_mark=None):
        # The extruder's moves from t0 to t1 (oldest first, each
        # (print_time, move_t, start_v, accel, start_x, x_r, deretraction)),
        # plus the move before t0 when none covers it; deretractions marked
        # up to t_mark (the batch's last sample, default t1). Read in up to
        # PULL_CALLS calls; None: read per sample (no trapq here, or more
        # moves than that in one batch).
        if self.etrapq is None or self.pulls is None:
            return None
        lib, p = self.ffi_lib, self.pulls
        moves = []
        end = t1
        for _ in range(PULL_CALLS):
            n = lib.trapq_extract_old(self.etrapq, p, PULL_MAX, t0, end)
            moves.extend([q.print_time, q.move_t, q.start_v, q.accel, q.start_x, q.x_r, False]
                         for q in (p[i] for i in range(n)))
            if n < PULL_MAX:
                break
            # full: the older ones next (the call skips moves from end on)
            end = p[n - 1].print_time
        else:
            return None
        moves.reverse()
        if not moves or moves[0][0] >= t0:
            if lib.trapq_extract_old(self.etrapq, self.pull, 1, 0.0, t0):
                q = self.pull[0]
                moves.insert(0, [q.print_time, q.move_t, q.start_v, q.accel, q.start_x, q.x_r, False])
        if moves and getattr(self, "thtrapq", None) is not None:
            self._deret_mark(moves, t1 if t_mark is None else t_mark)
        return moves

    def _changes(self, moves):
        # The print times where the commanded filament speed changes, from a
        # batch's moves (oldest first): an acceleration starts or ends, a
        # step over STEADY_DV between moves, a standstill (a gap in the
        # history) starts or ends; the end of the last move read closes the
        # list (after it the speed is not known yet: a change). None: no
        # moves read (the lookahead is then not applied).
        if not moves:
            return None
        out = []
        pe = pv = None
        pa = 0.0
        floor = self.min_speed
        for m in moves:
            t, a = m[0], m[3]
            v = m[2] * m[5]
            if pe is None or t - pe > 1e-6:
                if pe is not None:
                    out.append(pe)
                out.append(t)
            elif a or pa or abs(v - pv) > STEADY_DV * max(abs(v), abs(pv), floor):
                out.append(t)
            pe = t + m[1]
            pa = a
            pv = (m[2] + a * m[1]) * m[5]
        out.append(pe)
        return out

    def _lookahead(self):
        # how long the commanded speed must stay constant after a sample:
        # smooth_time / 2 plus lookahead_pa times the pressure advance, the
        # extruder's live values [EL-CLOG-002]
        pa, st = self._pa()
        return 0.5 * st + getattr(self, "lookahead_pa", 2.0) * pa

    def _pa(self):
        ext = getattr(self, "extruder", None)
        es = getattr(ext, "extruder_stepper", None)
        try:
            return float(es.pressure_advance), float(es.pressure_advance_smooth_time)
        except Exception:
            pass
        try:
            s = ext.get_status(0.0)
            return float(s["pressure_advance"]), float(s["smooth_time"])
        except Exception:
            return PA_DEFAULT, PA_SMOOTH_DEFAULT

    def _deret_mark(self, moves, t1):
        # Marks the E+ moves that are deretractions (DERET_SHARE): the
        # toolhead's moves over the same time read in one call, each E move
        # compared with the toolhead move running at its middle (both queues
        # split a move into the same accel, cruise and decel parts, so E
        # speed / XY speed is the move's E per XY mm all through it).
        th = None
        for m in moves:
            if m[0] >= t1:
                break                     # after the batch's samples: not used
            ve = (m[2] + 0.5 * m[3] * m[1]) * m[5]
            if ve <= 0.0:
                continue
            if th is None:
                th = self._th_moves(moves[0][0], t1)
                k, nth = 0, (len(th) if th else 0)
            tm = m[0] + 0.5 * m[1]
            if th is False:
                m[6] = self._deret_at(tm, ve)
                continue
            while k < nth and th[k][0] + th[k][1] <= tm:
                k += 1
            if k >= nth or th[k][0] > tm:
                m[6] = True               # no toolhead move: extruder only
                continue
            q = th[k]
            vxy = (q[2] + q[3] * (tm - q[0])) * q[4]
            m[6] = ve > self.deret_ratio * vxy

    def _th_moves(self, t0, t1):
        # the toolhead's moves from t0 to t1, oldest first, each (print_time,
        # move_t, start_v, accel, XY share); False: too many for one call
        p = self.thpulls
        n = self.ffi_lib.trapq_extract_old(self.thtrapq, p, PULL_MAX, t0, t1)
        if n >= PULL_MAX:
            return False
        return [(q.print_time, q.move_t, q.start_v, q.accel, math.hypot(q.x_r, q.y_r))
                for q in (p[i] for i in range(n - 1, -1, -1))]

    def _deret_at(self, pt, ve, inside=True):
        # one E+ speed at a print time against the toolhead's move then (the
        # per sample path, and a batch with more than PULL_MAX toolhead moves)
        if not inside:
            return False
        q = self.pull
        if not self.ffi_lib.trapq_extract_old(self.thtrapq, q, 1, 0.0, pt):
            return True
        q = q[0]
        if q.print_time + q.move_t <= pt:
            return True
        vxy = (q.start_v + q.accel * (pt - q.print_time)) * math.hypot(q.x_r, q.y_r)
        return ve > self.deret_ratio * vxy

    def _analyse(self, pt, force, ev, acc=0.0, tool=-1, trec=None, hl=None, ahead=True):
        # returns the ring's event code (0, EV_SKIP, EV_HIGH)
        # steady extrusion: no acceleration and no step in the commanded speed
        # for steady_s before the sample, and none for the lookahead after it
        # (ahead: _samples)
        pev = self.prev_ev
        if acc != 0.0 or abs(ev - pev) > STEADY_DV * max(abs(ev), abs(pev), self.min_speed):
            self.steady_from = pt
        self.prev_ev = ev
        self.steady = False
        extruding = ev >= self.min_speed
        if abs(ev) < 0.05:
            # no extruder motion: the resting force, followed slowly (drift)
            self.base = force if self.base is None else self.base + 0.02 * (force - self.base)
        if self.base is None or tool < 0:
            self.peak_t = self.fall_min = None
            return 0
        if trec is None:
            trec = self._tool(tool)
            hl = self._high_limit(tool)
        f = self.base - force                  # extrusion force, positive
        event = 0
        if extruding and pt - self.deret_t < self.steady_s:
            # just after a deretraction: the pressure is still building
            self.peak_t = self.fall_min = None
            self.high_since = None
            if f > trec["max_g"]:
                trec["max_g"] = round(f, 1)
        elif extruding:
            steady = self.steady = ahead and pt - self.steady_from >= self.steady_s
            if not steady:
                # pressure advance moves the force at every speed change: no
                # climb or drop counts until the speed has held steady_s, nor
                # in the lookahead before the next change
                self.peak_t = self.fall_min = None
            elif self.fall_min is not None:
                # One fall counts once: follow it to its bottom; a new drop
                # needs a new climb of half drop_g first. A slipping extruder
                # climbs back each tooth, so every slip still counts
                # [EL-CLOG-012]
                if f < self.fall_min:
                    self.fall_min = f
                elif f - self.fall_min >= 0.5 * self.drop_g:
                    self.fall_min = None
                    self.peak_t, self.peak_f = pt, f
            elif self.peak_t is None or f > self.peak_f:
                self.peak_t, self.peak_f = pt, f
            elif self.peak_f - f >= self.drop_g and pt - self.peak_t <= self.drop_s:
                event = EV_SKIP
                # the fall time, the speed and its steady time: for the drop record only
                self._skip(tool, pt, self.peak_f, self.peak_f - f, pt - self.peak_t, ev, pt - self.steady_from)
                self.fall_min = f
            elif pt - self.peak_t > self.drop_s:
                # the climb has gone flat: follow the force from here
                self.peak_t, self.peak_f = pt, f
            if f > hl:
                if self.high_since is None:
                    self.high_since = pt
                elif pt - self.high_since >= self.high_s:
                    event = event or EV_HIGH
                    self._high(tool, pt, f)
                    self.high_since = None
            else:
                self.high_since = None
            if f > trec["max_g"]:
                trec["max_g"] = round(f, 1)
        else:
            self.peak_t = self.fall_min = None
            self.high_since = None
        return event

    def _high_limit(self, tool):
        # per nozzle type: a CHT nozzle pushes harder in normal printing.
        # t<n>_cht in save_variables is the tool's nozzle kind (its number in
        # _INDX_HEAT_MODEL kinds); the kind table says whether it is a CHT
        # nozzle. Without the table, as before: any kind but the first
        # [EL-HEAT-010]
        try:
            n = int(self.save_vars.allVariables.get("t%d_cht" % tool, 0) or 0) if self.save_vars else 0
        except Exception:
            n = 0
        cht = n
        try:
            hm = self.printer.lookup_object("gcode_macro _INDX_HEAT_MODEL", None)
            kinds = hm.variables.get("kinds") if hm is not None else None
            table = hm.variables.get("kind_table") if hm is not None else None
            if isinstance(kinds, list) and isinstance(table, dict) and kinds:
                k = kinds[n] if 0 <= n < len(kinds) else kinds[0]
                cht = int((table.get(k) or {}).get("cht", 0) or 0)
        except Exception:
            cht = n
        return self.high_g_cht if cht else self.high_g

    def _skip(self, tool, pt, peak_g=0.0, drop_g=0.0, fall_s=None, ev=None, steady_s=None):
        # fall_s, ev, steady_s: the fall's time from its peak, the commanded
        # filament speed and how long it had held steady (_analyse); the drop
        # record only, nothing here decides on them
        t = self._tool(tool)
        tt = self.tele.get(str(tool)) if self.tele else None
        why = self._held_back(tool, pt, peak_g)
        if why is not None:
            # [EL-CLOG-031] no sign of skipping: counted and kept in the drop
            # record, never toward a finding
            if tt is not None:
                hb = tt.setdefault("held_back", [0, 0, 0.0])
                hb[why] += 1
                if why == 1 and peak_g > hb[2]:
                    hb[2] = round(peak_g, 1)
                try:
                    self._drop_rec(tt, tool, pt, peak_g, drop_g, fall_s, ev, steady_s, None)
                except Exception:
                    logging.exception("indx_clog: drop record")
            return
        t["skips"] += 1
        # every steady drop by size, per print, for the INDX log (the data
        # behind drop_g and skip_count)
        if tt is not None:
            tt["drops"] = tt.get("drops", 0) + 1
            b = int(drop_g // DROP_BIN_G) * DROP_BIN_G
            h = tt.setdefault("drop_hist", {})
            h[b] = h.get(b, 0) + 1
            if getattr(self, "visit", None) is not None:
                self._visit_drop(tool, pt)
        found = None
        if pt > t.get("ack_pt", -1.0):
            # (data from before the last report: never a new finding)
            keep = [i for i, x in enumerate(t["skip_times"]) if pt - x <= self.skip_window]
            peaks = t.get("skip_peaks") or [0.0] * len(t["skip_times"])
            t["skip_times"] = [t["skip_times"][i] for i in keep] + [pt]
            t["skip_peaks"] = [peaks[i] if i < len(peaks) else 0.0 for i in keep] + [round(peak_g, 1)]
            if len(t["skip_times"]) >= self.skip_count and not t["suspect"]:
                self._flag(tool, t, "skipping: %d force drops in %.1f s" % (len(t["skip_times"]), self.skip_window),
                           max(t["skip_peaks"]))
                found = t["skip_times"]
        if tt is not None:
            try:
                self._drop_rec(tt, tool, pt, peak_g, drop_g, fall_s, ev, steady_s, found)
            except Exception:
                logging.exception("indx_clog: drop record")

    def _held_back(self, tool, pt, peak_g):
        # [EL-CLOG-031] a drop that is no sign of skipping: 0 its peak is at
        # or below the resting force, 1 in the settling after a pickup in a
        # print (SETTLE_S of the visit's first extrusion, short lock or not
        # [EL-CLOG-032]); None: it counts. The print start's first visit has no
        # pickup (its priming counts apart, _priming)
        if peak_g <= 0.0:
            return 0
        v = getattr(self, "visit", None)
        if (v is not None and v["tool"] == tool and v.get("pick") and v["ext"] is not None
                and 0.0 <= pt - v["ext"] < SETTLE_S):
            return 1
        return None

    def _drop_rec(self, tt, tool, pt, peak_g, drop_g, fall_s, ev, steady_s, found):
        # [EL-CLOG-026] the drop record (DROP_KEYS): one drop that counted, into the
        # tool's telemetry of this print; found: the drops' print times of the
        # finding this drop made (None: it made none). Bounded (see DROP_HEAD).
        d = tt.get("dr")
        if d is None:
            d = tt["dr"] = {"head": [], "tail": collections.deque(maxlen=DROP_TAIL), "pk": {}, "pc": {}, "v": {},
                            "prime": 0, "win": collections.deque(maxlen=DROP_FIND_ROWS),
                            "fh": [], "ft": collections.deque(maxlen=DROP_FIND_TAIL), "fn": 0}
        v = getattr(self, "visit", None)
        s = None
        if v is not None and v["tool"] == tool and v["ext"] is not None and pt >= v["ext"]:
            s = round(pt - v["ext"], 1)
        temp = getattr(self, "drop_temp", None)
        row = (s, int(round(peak_g)), int(round(drop_g)),
               None if fall_s is None else int(round(fall_s * 1000.0)),
               None if ev is None else round(ev, 2),
               None if temp is None else round(temp, 1),
               None if steady_s is None else int(round(steady_s * 1000.0)),
               self._z_at(pt), 1 if found else 0)
        if len(d["head"]) < DROP_HEAD:
            d["head"].append(row)
        else:
            d["tail"].append(row)
        k = min(int(max(peak_g, 0.0) // DROP_PEAK_BIN) * DROP_PEAK_BIN, DROP_PEAK_MAX)
        d["pk"][k] = d["pk"].get(k, 0) + 1
        k = min(int(100.0 * drop_g / peak_g // DROP_PCT_BIN) * DROP_PCT_BIN, 100) if peak_g > 0.0 else 100
        d["pc"][k] = d["pc"].get(k, 0) + 1
        if ev is not None:
            k = min(max(int(round(ev * 2.0)), 0), DROP_V_MAX)
            d["v"][k] = d["v"].get(k, 0) + 1
        if self._priming():
            d["prime"] += 1
        d["win"].append((pt, peak_g, drop_g))
        if found:
            at = set(found)
            rows, last = [], None
            for x in d["win"]:
                if x[0] in at:
                    rows.append([None if last is None else round(x[0] - last, 3), int(round(x[1])), int(round(x[2]))])
                    last = x[0]
            d["fn"] += 1
            if len(d["fh"]) < DROP_FIND_HEAD:
                d["fh"].append(rows)
            else:
                d["ft"].append(rows)

    def _z_at(self, pt):
        # the head's Z at a print time from the toolhead's motion history (one
        # call, a drop only); None when not at hand
        thq = getattr(self, "thtrapq", None)
        q = getattr(self, "pull", None)
        if thq is None or q is None:
            return None
        try:
            if not self.ffi_lib.trapq_extract_old(thq, q, 1, 0.0, pt):
                return None
            m = q[0]
            mt = max(0.0, min(m.move_t, pt - m.print_time))
            return round(m.start_z + m.z_r * (m.start_v + 0.5 * m.accel * mt) * mt, 2)
        except Exception:
            return None

    def _high(self, tool, pt, f):
        t = self._tool(tool)
        t["highs"] += 1
        if pt <= t.get("ack_pt", -1.0):
            return
        if not t["suspect"]:
            self._flag(tool, t, "high extrusion force: %.0f g" % f, f, high=True)

    def _prime_watch(self):
        # [EL-CLOG-024] once per batch in a print: is the print start still running?
        # INDX_PRINT_START holds the pressure advance gate shut until its last
        # step (indx_tc_fast pa_start) and PRIME_GRID marks its own run
        # (active): either one is the print start. Both are set as the macro
        # runs, ahead of the motion by the queued moves, so the print start's
        # priming lasts PRIME_GRACE_S longer than the flags.
        on = False
        tf = getattr(self, "tc_fast", None) or self.printer.lookup_object("indx_tc_fast", None)
        if tf is not None and getattr(tf, "pa_start", False):
            on = True
        else:
            pg = self.printer.lookup_object("gcode_macro PRIME_GRID", None)
            try:
                on = pg is not None and bool(int(pg.variables.get("active", 0) or 0))
            except (TypeError, ValueError):
                on = False
        if on:
            self.prime_off_at = None
        elif getattr(self, "prime_on", False):
            self.prime_off_at = time.monotonic()
        self.prime_on = on

    def _priming(self):
        """True while the print start's priming runs (and PRIME_GRACE_S after)."""
        if getattr(self, "prime_on", False):
            return True
        off = getattr(self, "prime_off_at", None)
        return off is not None and time.monotonic() - off < PRIME_GRACE_S

    def _flag(self, tool, t, why, peak_g=None, high=False):
        t["suspect"] = why
        t["at"] = time.time()
        # the finding's own peak, not the print's running maximum [EL-CLOG-013]
        t["peak_g"] = round(peak_g if peak_g is not None else t["max_g"], 1)
        job = ""
        if self.print_stats is not None:
            job = self._ps_now().get("filename", "") or ""
        # [EL-CLOG-024] Once per tool per print: in a print the tool's record counts
        # its findings (found, by kind, the highest peak; the record is reset
        # at the print's start, one per tool), the first one is shown and the
        # gate warns for it; later ones only count, into the same entry of
        # findings, and the print's end says how many (_clog_end_lines).
        # Outside a print every finding is its own entry, as before.
        # [EL-CLOG-024] The print start's priming (_priming) counts apart, in
        # found_prime / prime_* and an entry of its own (prime 1): its first
        # finding warns as a print's first does, and the print proper starts
        # with a clean count, so a tool's first finding once the print prints
        # warns too. A pause (mode pause) pauses on every finding either way.
        in_print = self.last_state in ("printing", "paused")
        # A high force finding outside a print (a load, a purge, a test
        # extrusion by hand): logged and counted as before, no notice (no
        # console line, no entry for the interface's bell). Inside a print
        # nothing changes here, and a sign of skipping is told anywhere
        quiet = not in_print and high
        first = told = True
        t["prime"] = 0
        t["first"] = 1
        if in_print:
            prime = self._priming()
            n_key, pre = ("found_prime", "prime_") if prime else ("found", "found_")
            t["prime"] = 1 if prime else 0
            t[n_key] = t.get(n_key, 0) + 1
            kind = pre + ("skip" if why.startswith("skipping") else "high")
            t[kind] = t.get(kind, 0) + 1
            t[pre + "peak"] = max(t.get(pre + "peak", 0.0), t["peak_g"])
            first = t[n_key] == 1
            # high force: told again on a rise or after HIGH_AGAIN_S; the
            # highest peak told and when, per tool and count (the tool's
            # record, reset with the print: two numbers, nothing grows)
            again = False
            if high:
                told_g, told_at = t.get(pre + "told_g", 0.0), t.get(pre + "told_at")
                again = not first and (t["peak_g"] > HIGH_AGAIN_RISE * told_g or told_at is None
                                       or t["at"] - told_at >= HIGH_AGAIN_S)
                if first or again:
                    t[pre + "told_g"] = max(told_g, t["peak_g"])
                    t[pre + "told_at"] = t["at"]
            told = first or again
            t["first"] = 1 if told else 0
            ent = None
            if not first:
                for f in reversed(self.findings):
                    if f.get("tool") == tool and "n" in f and bool(f.get("prime")) == prime:
                        ent = f
                        break
            if ent is not None:
                # a new dict, the list a new list: a status copy already
                # handed out keeps what it had
                ent2 = dict(ent, n=t[n_key], max_g=t[pre + "peak"])
                if again:
                    # told again: the interface's entry shows this finding
                    # (a new time is a new notification there)
                    ent2.update(at=round(t["at"], 1), why=why, peak_g=t["peak_g"])
                self.findings = [ent2 if f is ent else f for f in self.findings]
            else:
                ent = {"at": round(t["at"], 1), "tool": tool, "why": why, "peak_g": t["peak_g"], "job": job,
                       "n": t[n_key], "max_g": t[pre + "peak"]}
                if prime:
                    ent["prime"] = 1
                self.findings = (self.findings + [ent])[-20:]
        elif not quiet:
            self.findings = (self.findings + [{"at": round(t["at"], 1), "tool": tool, "why": why,
                                               "peak_g": t["peak_g"], "job": job}])[-20:]
        # [EL-DATA-010] one queued line per finding (a tool's next one waits
        # for the print's next reset): the kept file holds it past a rotation.
        # notice 0: a high force finding outside a print, told to no one
        try:
            self.log_event("clog_finding", "T%d %s" % (tool, why), level="warn", force=True, tool=tool,
                           peak_g=t["peak_g"], **({"notice": 0} if quiet else {}))
        except Exception:
            logging.exception("indx_clog: finding line")
        if self.mode != "off" and told and not quiet:
            gcode = self.printer.lookup_object("gcode")
            msg = "INDX clog watch: T%d %s%s" % (tool, why, " (in the print start's priming)" if t["prime"] else "")
            self.printer.get_reactor().register_callback(lambda e: gcode.respond_info(msg))

    def _who(self, tool):
        # T<n> and the tool's name; the name once only when it is not T<n>
        # itself, nor only the tool's number ("T0", not "T0 0") [EL-CLOG-027]
        try:
            name = str(self.save_vars.allVariables.get("t%d_name" % tool, "") or "").strip() if self.save_vars else ""
        except Exception:
            name = ""
        return "T%d" % tool + ((" " + name) if name and name.upper() != "T%d" % tool and name != "%d" % tool else "")

    def _print_findings(self):
        # the print line's findings: one entry per tool in a print, its first
        # finding, n the findings in all, max_g the highest peak of them
        # (prime 1: in the print start's priming, counted apart)
        return [dict({"tool": f["tool"], "why": f["why"], "peak_g": f["peak_g"]},
                     **({"n": f["n"], "max_g": f.get("max_g", f["peak_g"])} if "n" in f else {}),
                     **({"prime": 1} if f.get("prime") else {}))
                for f in self.findings if f["at"] >= self.tele_start - 0.1]     # at: rounded to 0.1 s

    def _clog_end_lines(self):
        # [EL-CLOG-024] the print's end: one console line per tool the clog watch
        # found something on in this print, how many times (the gate warned
        # for the first only)
        # (the print start's priming on a line of its own)
        out = []
        for k in sorted(self.tools, key=lambda x: int(x) if str(x).lstrip("-").isdigit() else 999):
            r = self.tools[k]
            for n_key, pre, where in (("found_prime", "prime_", "in the print start's priming"),
                                      ("found", "found_", "in this print")):
                n = int(r.get(n_key, 0) or 0)
                if n <= 0:
                    continue
                ns, nh = int(r.get(pre + "skip", 0) or 0), int(r.get(pre + "high", 0) or 0)
                times = "%d time%s" % (n, "" if n == 1 else "s")
                pk = int(round(r.get(pre + "peak", 0.0) or 0.0))
                try:
                    who = self._who(int(k))
                except ValueError:
                    who = "T%s" % k
                if nh == 0:
                    out.append("INDX > %s gave the clog watch's skipping sign %s %s (highest peak %d g)." % (who, times, where, pk))
                elif ns == 0:
                    out.append("INDX > %s gave the clog watch's high force sign %s %s (highest peak %d g)." % (who, times, where, pk))
                else:
                    out.append("INDX > %s gave the clog watch's signs %s %s (%d skipping, %d high force; highest peak %d g)."
                               % (who, times, where, ns, nh, pk))
        return out

    # ---- print summaries for the log ----
    def _tc_count(self):
        try:
            return int(self.save_vars.allVariables.get("toolchange_count", 0))
        except Exception:
            return 0

    def _nozzle_temp(self):
        try:
            return self.extruder.get_heater().get_status(0.0)["temperature"]
        except Exception:
            return None

    def _filament_area(self):
        # mm2 of the extruder's filament (its filament_diameter), for the
        # visits' volumetric flow
        a = getattr(self.extruder, "filament_area", None)
        try:
            return float(a) if a else math.pi * 0.875 ** 2
        except (TypeError, ValueError):
            return math.pi * 0.875 ** 2

    def _nozzle_status(self):
        # the temperature and the target, from the one status read a batch
        try:
            s = self.extruder.get_heater().get_status(0.0)
            return s["temperature"], s.get("target")
        except Exception:
            return None, None

    # ---- visits [EL-CLOG-023]: what a tool does from its pickup to its park ----
    def _extrude_factor(self):
        # Klipper's extrusion factor (M221): the gcode_move attribute, no gcode
        gm = self.printer.lookup_object("gcode_move", None)
        try:
            v = getattr(gm, "extrude_factor", None)
            if v is None:
                v = gm.get_status(0.0).get("extrude_factor")
            return round(float(v), 4)
        except Exception:
            return None

    def _pa_wanted(self):
        # the pressure advance and smooth time wanted for printing: indx_tc_fast's
        # pa_want; without it the value _INDX_PA_HOLD saved while a change
        # holds it at 0, else the extruder's own
        tf = getattr(self, "tc_fast", None) or self.printer.lookup_object("indx_tc_fast", None)
        pw = getattr(tf, "pa_want", None)
        try:
            if pw:
                return [round(float(pw[0]), 4), round(float(pw[1]), 4)]
            pa, st = self._pa()
            m = self.printer.lookup_object("gcode_macro _INDX_PA_HOLD", None)
            if m is not None and m.variables.get("owner"):
                pa = float(m.variables.get("saved", pa))
            return [round(float(pa), 4), round(float(st), 4)]
        except Exception:
            return None

    def _visit_begin(self, tool, t0, c, paused=False, frozen=0):
        # a visit of tool from print time t0: after a change c (its pickup
        # on its way in vpick, its park times), or the print's start (c None);
        # paused: the print is paused (a held pickup, or its redo in RESUME);
        # frozen: its pickup's lock stopped short of the release; pick: it
        # began with a pickup (its first SETTLE_S of extrusion settle)
        if tool is None or tool < 0 or getattr(self, "vis_tail", None) is None:
            return
        v = {"tool": tool, "n": self.tele_cn if c is not None else 0, "t0": t0, "end": None, "frozen": 1 if frozen else 0,
             "pick": 1 if c is not None else 0,
             "pick_c": None, "dock_s": None, "reach": None, "heat_s": None, "ext": None, "base_g": None,
             "mm0": None, "drops": 0, "drop1_s": None, "drops30": 0,
             "early": [0, 0.0, 0.0], "late": [0, 0.0, 0.0], "min_g": 0.0, "min_at": None, "ef": None,
             "stopped": "pause" if paused else None}
        if c is not None:
            p = self.vpick
            if p is not None and p["tool"] == tool:
                v["pick_c"] = p["pick_c"]
                v["reach"] = p["reach"]
            # in its dock from its park to this pickup's start (the park of
            # the tool before it, or the change's start)
            back = self.vpark.get(tool)
            start = c.get("parked") or c.get("t0")
            if back is not None and start is not None:
                v["dock_s"] = round(start - back, 1)
            ef = self._extrude_factor()
            if ef is not None and ef != self.vis_ef:
                v["ef"] = self.vis_ef = ef
        self.vpick = None
        self.visit = v

    def _visit_batch(self, tool, temp, target, pt):
        # per batch: the pickup on its way (the first batch with a new tool
        # on the head holds its temperature before the pickup heats it), when
        # the heater reached its target; the open visit when it is this tool's
        self.vis_last_pt = pt
        v = self.visit
        if v is not None and v["tool"] != tool and v["end"] is None and self.tc is None:
            # another tool on the head with no change between (a tool
            # manager that sends no INDX_TC_EVENT, a tool swapped by hand in
            # a pause): where the visit ended is not known, so no row
            self.visit = v = None
        p = self.vpick
        if (v is None or v["tool"] != tool) and (p is None or p["tool"] != tool) and self.tc is not None:
            p = self.vpick = {"tool": tool, "pick_c": None if temp is None else round(temp, 1), "reach": None}
        hot = temp is not None and target is not None and target > 0 and temp >= target - VISIT_HEAT_BAND
        if p is not None and p["tool"] == tool and p["reach"] is None and hot:
            p["reach"] = pt
        if v is None or v["tool"] != tool:
            return None
        if v["heat_s"] is None:
            if v["reach"] is None and hot:
                v["reach"] = pt
            if v["reach"] is not None:
                # negative: at its target before the pickup ended
                v["heat_s"] = round(v["reach"] - v["t0"], 1) + 0.0
        return v

    def _visit_drop(self, tool, pt):
        # a drop of the clog watch (_skip): the visit's count, its first, the
        # early ones, and the tool's drops by time from first extrusion
        v = self.visit
        if v is None or v["tool"] != tool or v["ext"] is None or pt < v["t0"]:
            return
        dt = pt - v["ext"]
        v["drops"] += 1
        if v["drop1_s"] is None:
            v["drop1_s"] = round(dt, 1)
        if dt < VISIT_DROPS_S:
            v["drops30"] += 1
        h = self.vis_hist.get(tool)
        if h is None:
            h = self.vis_hist[tool] = [0] * (len(VISIT_DROP_BINS) + 1)
        h[bisect.bisect_right(VISIT_DROP_BINS, dt)] += 1

    def _visit_end(self, v, end=None):
        # the visit's row: the first VISIT_HEAD as they are, the last
        # VISIT_TAIL, and per tool statistics over all (constant work)
        if self.visit is v:
            self.visit = None
        if end is None:
            end = v["end"] if v["end"] is not None else self.vis_last_pt
        tool = v["tool"]
        t = self.tele.get(str(tool))
        e, l_ = v["early"], v["late"]
        r = lambda x, n=1: None if x is None else round(x, n)
        area = self._filament_area()          # flow in mm3/s
        row = {"tool": tool, "n": v["n"], "pick_c": v["pick_c"], "dock_s": v["dock_s"], "heat_s": v["heat_s"],
               "ext_s": r(v["ext"] - v["t0"]) if v["ext"] is not None else None,
               "len_s": r(end - v["t0"]) if end is not None else None,
               "mm": r(t["mm"] - v["mm0"]) if t and v["mm0"] is not None else None,
               "drops": v["drops"], "drop1_s": v["drop1_s"], "drops30": v["drops30"],
               "early_n": e[0], "early_g": r(e[1] / e[0]) if e[0] else None,
               "early_flow": r(area * e[2] / e[0]) if e[0] else None,
               "late_n": l_[0], "late_g": r(l_[1] / l_[0]) if l_[0] else None,
               "late_flow": r(area * l_[2] / l_[0]) if l_[0] else None,
               "min_g": r(v["min_g"]) if v["min_at"] is not None else None, "min_at": v["min_at"],
               "base_g": r(v["base_g"]), "ef": v["ef"], "stopped": v.get("stopped")}
        tup = tuple(row[k] for k in VISIT_KEYS)
        if len(self.vis_head) < VISIT_HEAD:
            self.vis_head.append(tup)
        else:
            self.vis_tail.append(tup)
        self.vis_n += 1
        if row["stopped"]:
            # interrupted: the row says so; its times stay out of the statistics
            return
        cs = self.vis_stats.get(tool)
        if cs is None:
            cs = self.vis_stats[tool] = {}
        for k in VISIT_STATS:
            x = row[k]
            if x is None:
                continue
            s = cs.get(k)
            if s is None:
                cs[k] = [1, x, x * x, x, x]
            else:
                s[0] += 1
                s[1] += x
                s[2] += x * x
                if x < s[3]:
                    s[3] = x
                if x > s[4]:
                    s[4] = x
        # every visit's early and late samples of the tool together
        fo = self.vis_force.get(tool)
        if fo is None:
            fo = self.vis_force[tool] = [0, 0.0, 0.0, 0, 0.0, 0.0]
        for i, x in enumerate(e + l_):
            fo[i] += x
        if tool not in self.vis_pa:
            self.vis_pa[tool] = self._pa_wanted()

    def _visit_close(self, end_state=None):
        # the print's end: the open visit ends at the last sample seen; a
        # print that did not complete stopped it (unless a change had ended
        # it already: then its stay was whole)
        v = getattr(self, "visit", None)
        if v is not None:
            if v["end"] is None and end_state not in (None, "complete") and not v.get("stopped"):
                v["stopped"] = str(end_state)
            self._visit_end(v, v["end"] if v["end"] is not None else self.vis_last_pt)

    def _tt(self, tool):
        k = str(tool)
        t = self.tele.get(k)
        if t is None:
            # force: bins by speed and temperature (int key, see _tele_sample);
            # steady_n: samples of steady extrusion (the drops' time base)
            t = self.tele[k] = {"mm": 0.0, "force": {}, "pickups": 0, "seats": [],
                                "skips": 0, "highs": 0, "max_g": 0.0, "steady_n": 0}
        return t

    def _tele_batch(self, tool):
        t = self._tt(tool)
        if self.last_tool is not None and tool != self.last_tool:
            t["pickups"] += 1
        self.last_tool = tool
        # a new pickup reading (the macros store it at every pickup)
        if self.lc_store is not None:
            try:
                s = self.lc_store.get_status(0.0)
                seat = (s.get("seated_g"), s.get("empty_g"))
            except Exception:
                seat = None
            if seat and seat != self.last_seat and seat[0]:
                if self.last_seat is not None:
                    ok = None
                    sc = self.printer.lookup_object("gcode_macro _INDX_SEAT_CHECK", None)
                    if sc is not None:
                        ok = sc.get_status(0.0).get("ok")
                    if len(t["seats"]) < 200:
                        t["seats"].append([round(float(seat[0]), 1), round(float(seat[1] or 0), 1), ok])
                self.last_seat = seat

    def _tele_model(self, t):
        # [EL-DATA-013] the filament heat capacity and density the INDX
        # heater's model runs with for this tool, read once per visit at its
        # first extrusion (after the pickup applied the tool's values, or
        # left the last ones), for the print line: the last read, and
        # fil_varied 1 when a visit of the same print read other values.
        # Fixed keys in the tool's telemetry, nothing grows
        m = self._model()
        if not m:
            return
        try:
            hc, d = round(float(m["filament_heat_capacity"]), 4), round(float(m["filament_density"]), 4)
        except (KeyError, TypeError, ValueError):
            return
        if "fil_hc" in t and (t["fil_hc"], t["fil_density"]) != (hc, d):
            t["fil_varied"] = 1
        t["fil_hc"], t["fil_density"] = hc, d

    def _tele_sample(self, t, force, epos, ev, acc, temp, pt=0.0, vis=None):
        # t: the tool's telemetry (_tt). Per sample: no string, no new object
        # unless a bin is new. vis: the tool's visit (_visit_batch) or None.
        if self.last_epos is not None and epos > self.last_epos:
            t["mm"] += epos - self.last_epos
        self.last_epos = epos
        ext = None
        if vis is not None:
            ext = vis["ext"]
            if ext is None and pt >= vis["t0"]:
                # before the visit's first extrusion: its filament from its
                # first sample after the pickup's end (the jump into it, the
                # change's latch moves or a station's push, is not the
                # visit's); the first extrusion, and the resting force the
                # watch measures its forces against then
                if vis["mm0"] is None:
                    vis["mm0"] = t["mm"]
                if self.base is not None and ev >= self.min_speed:
                    ext = vis["ext"] = pt
                    vis["base_g"] = self.base
                    self._tele_model(t)
        if self.base is None or ev < self.min_speed or acc != 0.0 or temp is None:
            return
        if self.steady:
            t["steady_n"] += 1
        f = self.base - force
        if ext is not None:
            # the same samples as the force bins: early (the first
            # VISIT_EARLY_S of extrusion) or late, count, force and speed
            e = vis["early"] if pt - ext < VISIT_EARLY_S else vis["late"]
            e[0] += 1
            e[1] += f
            e[2] += ev
        # the bin: speed in 0.5 mm/s and temperature in 5 C steps, as one int
        # (written as "<speed>|<temp>" in the print line)
        key = int(round(ev * 2.0)) * 1000 + int(round(temp / 5.0))
        b = t["force"].get(key)
        if b is None:
            t["force"][key] = [1, f, f * f, f, f]
        else:
            b[0] += 1
            b[1] += f
            b[2] += f * f
            if f < b[3]:
                b[3] = f
            if f > b[4]:
                b[4] = f

    def _cooling(self):
        # the part cooling set in Settings, Machine, Part cooling fan (_INDX_MACHINE)
        m = self.printer.lookup_object("gcode_macro _INDX_MACHINE", None)
        try:
            return str(m.variables.get("part_cooling", "not_set")) if m is not None else ""
        except Exception:
            return ""

    def _clean(self, d):
        out = {}
        for k, v in d.items():
            if SKIP_KEYS.search(k):
                continue
            v = self._scrub(v)
            if v is not _DROP:
                out[k] = v
        return out

    def _scrub(self, v):
        if isinstance(v, str):
            return _DROP if NET_VALUE.search(v) else HOME_PATH.sub("~", v)
        if isinstance(v, (list, tuple)):
            v = [self._scrub(x) for x in v]
            return _DROP if any(x is _DROP for x in v) else v
        return v

    def _settings(self):
        # the INDX file hashes from the cache (_refresh_files_cache reads the files)
        cfg, sv, lc, args, _ = self._settings_inputs()
        return self._settings_from(cfg, sv, lc, args, self._cached_files)

    def _settings_inputs(self, sv=None):
        # what the settings snapshot is made from, read on the main thread:
        # the config (Klipper never changes it after the start), a copy of
        # the saved variables, the load cell's status, the start arguments
        # and the file hashes. _settings_from then runs anywhere (the print
        # line's settings in the writer thread) [EL-DATA-009]
        cfg = self.printer.lookup_object("configfile").get_status(0.0).get("settings", {})
        if sv is None:
            sv = dict(self.save_vars.allVariables) if self.save_vars is not None else {}
        lc = {}
        try:
            lc = self.printer.lookup_object(self.lc_name).get_status(0.0)
            lc = {k: v for k, v in lc.items() if not isinstance(v, (list, dict)) or k == "force_g_per_channel"}
        except Exception:
            pass
        args = self.printer.get_start_args() if hasattr(self.printer, "get_start_args") else {}
        return cfg, sv, lc, args, self._cached_files

    def _settings_from(self, cfg, sv, lc, args, files):
        hw, macros = {}, {}
        for sec, vals in cfg.items():
            if INDX_MACROS.match(sec):
                v = self._clean({k[9:]: x for k, x in vals.items() if k.startswith("variable_")})
                if v:
                    macros[sec[12:]] = v
            elif not SKIP_SECTIONS.match(sec) and isinstance(vals, dict):
                hw[sec] = self._clean(vals)
        saved = {k: v for k, v in sv.items() if not SKIP_VARS.match(k)}
        # usage per dock and in storage, without the tool names
        db = sv.get("indx_tools_db") or {}
        def usage(e):
            return {"slot": e.get("slot", -1), "g": e.get("g", 0), "ab": e.get("ab", 0), "abt": e.get("abt", 0),
                    "tc": e.get("tc", 0), "pk": e.get("pk", 0), "fs": e.get("fs", 0), "fz": e.get("fz", 0),
                    "s": e.get("s", 0), "nz": e.get("nz")}
        if isinstance(db, dict):
            saved["tools_usage"] = sorted([usage(e) for e in db.values() if isinstance(e, dict)],
                                          key=lambda e: (e["slot"] < 0, e["slot"]))
        # [EL-UI-046] the archive's shape without anything personal: how many
        # tools and which docks were archived. A tool: its usage counts (no
        # name, no note). A dock: its archive id and dock number, its place and
        # whether a tool went with it (not the tool's name). At most
        # ARCHIVE_KEEP entries of each.
        arc = sv.get("indx_archive")
        if isinstance(arc, dict):
            atools, adocks = arc.get("tools"), arc.get("docks")
            num = (int, float)
            saved["archive"] = {
                "tools": [usage(e) for e in list(atools.values())[:ARCHIVE_KEEP] if isinstance(e, dict)] if isinstance(atools, dict) else [],
                "docks": {str(k)[:8]: dict({f: e.get(f) for f in ("t", "x", "y", "ym", "new") if isinstance(e.get(f), num) or e.get(f) is None},
                                           tool=bool(e.get("tool")))
                          for k, e in list(adocks.items())[:ARCHIVE_KEEP] if isinstance(e, dict)} if isinstance(adocks, dict) else {}}
        return {"klipper": args.get("software_version", ""), "printer_cfg": hw, "indx_macros": macros,
                "saved": saved, "load_cell": lc, "indx_files": files}

    def _refresh_files_cache(self):
        """Scan and hash the INDX config files; called from _file_job so the
        blocking glob and open do not run in the reactor thread."""
        args = self.printer.get_start_args() if hasattr(self.printer, "get_start_args") else {}
        cdir = os.path.dirname(args.get("config_file", "") or "")
        files = {}
        for path in sorted(glob.glob(os.path.join(cdir, "indx", "*.cfg")) + glob.glob(os.path.join(cdir, "indx_*.cfg"))):
            try:
                with open(path, "rb") as fh:
                    files[os.path.basename(path)] = hashlib.sha1(fh.read()).hexdigest()[:12]
            except Exception:
                pass
        self._cached_files = files

    def _tele_write(self, end_state):
        try:
            self._tele_write_now(end_state)
        except Exception:
            logging.exception("indx_clog: could not write the print line")
            self.tele = {}
            self._tele_rows_reset()

    def _tele_rows_reset(self):
        self.tele_tail = collections.deque(maxlen=CHANGE_TAIL)
        self.tele_cs = {}
        self.tele_cn = 0
        # the visits of this print: the open one, the pickup on its way (the
        # tool on the head before its change has ended), each tool's last
        # park (print time), the rows (the first VISIT_HEAD, the last
        # VISIT_TAIL), per tool statistics, drop times and early and late
        # force, the pressure advance at each tool's first visit. Bounded by
        # the tools, never by the visits.
        self.visit = None
        self.vpick = None
        self.vpark = {}
        self.vis_head = []
        self.vis_tail = collections.deque(maxlen=VISIT_TAIL)
        self.vis_n = 0
        self.vis_stats = {}
        self.vis_hist = {}
        self.vis_force = {}
        self.vis_pa = {}
        self.vis_ef = None
        self.vis_ef0 = None
        self.vis_last_pt = None

    def _tele_row(self, row):
        # a change row of this print: the first CHANGE_HEAD as they are, the
        # last CHANGE_TAIL, and the statistics over all (constant work)
        if getattr(self, "tele_tail", None) is None:
            self._tele_rows_reset()
        tup = tuple(row.get(k) for k in CHANGE_KEYS)
        ch = self.tele.setdefault("_changes", [])
        if isinstance(ch, list) and len(ch) < CHANGE_HEAD:
            ch.append(tup)
        else:
            self.tele_tail.append(tup)
        self.tele_cn += 1
        cs = self.tele_cs
        for k in CHANGE_STATS:
            v = row.get(k)
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                continue
            s = cs.get(k)
            if s is None:
                cs[k] = [1, v, v * v, v, v]
            else:
                s[0] += 1
                s[1] += v
                s[2] += v * v
                if v < s[3]:
                    s[3] = v
                if v > s[4]:
                    s[4] = v
        if row.get("seat_ok") in (0, False):
            cs["seat_fail"] = cs.get("seat_fail", 0) + 1
        if row.get("short"):
            cs["short"] = cs.get("short", 0) + 1

    def _tele_write_now(self, end_state):
        # The main thread only gathers (the print's data is already bounded:
        # CHANGE_HEAD + CHANGE_TAIL rows, the force bins, 200 seat rows per
        # tool); the writer thread builds the settings snapshot and the print
        # line and writes them, a part at a time (_w_print_line) [EL-DATA-009]
        # the slicer's flow ratios of this print (INDX_SUPPORT_LOG FLOWS=):
        # this print's only
        flows, self.print_flows = getattr(self, "print_flows", None), None
        if not self.tele:
            return
        self._visit_close(end_state)
        sv = dict(self.save_vars.allVariables) if self.save_vars is not None else {}
        cfg = self.printer.lookup_object("configfile").get_status(0.0).get("settings", {})
        tele, self.tele = self.tele, {}
        head = tele.pop("_changes", []) if isinstance(tele.get("_changes"), list) else []
        if getattr(self, "tele_tail", None) is None:
            self._tele_rows_reset()
        tail, cs, cn = list(self.tele_tail), self.tele_cs, self.tele_cn
        # the visits: the lists and dicts themselves (the reset makes new ones)
        visits = {"head": self.vis_head, "tail": list(self.vis_tail), "n": self.vis_n, "stats": self.vis_stats,
                  "hist": self.vis_hist, "force": self.vis_force, "pa": self.vis_pa, "ef0": self.vis_ef0,
                  "flows": flows, "area": self._filament_area()}
        self._tele_rows_reset()
        ct = {k: (self.tools.get(k, {}).get("skips", 0), self.tools.get(k, {}).get("highs", 0),
                  self.tools.get(k, {}).get("max_g", 0.0)) for k in tele}
        rec = {
            "type": "print", "settings": None,
            # the same print's summary line (indx_data)
            "ref": getattr(self.printer.lookup_object("indx_data", None), "ref", None),
            "v": PRINT_VERSION, "id": sv.get("indx_telemetry_id", ""),
            "start": round(self.tele_start), "end": round(time.time()), "result": end_state,
            "kinematics": cfg.get("printer", {}).get("kinematics", ""),
            "cooling": self._cooling(),
            "load_cell": cfg.get(self.lc_name, {}).get("sensor_type", ""),
            "setup": self._progress()[0],
            "change_keys": list(CHANGE_KEYS), "changes": None,
            "tool_changes": self._tc_count() - (self.tele_tc0 or 0),
            "tool_changes_total": self._tc_count(),
            "host": self.stall.summary() if getattr(self, "stall", None) is not None else {},
            "findings": self._print_findings(),
            "tools": None}
        rm = self.printer.lookup_object("indx_remap", None)
        rr = rm.record() if rm is not None else {}
        if rr:
            # a remapped print or a spool join: slicer tool -> tool, the joins [EL-PRI-047]
            rec["remap"] = rr
        snap = {"rec": rec, "tele": tele, "head": head, "tail": tail, "cs": cs, "cn": cn, "ct": ct, "sv": sv, "visits": visits,
                "sps": self.sps, "settings_in": self._settings_inputs(sv), "at": time.time()}
        self._file_job(lambda: self._w_print_line(snap))
        self._file_job(self._refresh_files_cache)

    @staticmethod
    def _dumps_sorted(v, depth=2):
        # json.dumps(v, sort_keys=True, separators=(",", ":"), default=str),
        # character for character, its first levels written key by key: no
        # single call holds the interpreter for the whole settings snapshot
        if depth > 0 and isinstance(v, dict) and all(isinstance(k, str) for k in v):
            return "{" + ",".join(json.dumps(k) + ":" + IndxClog._dumps_sorted(v[k], depth - 1)
                                  for k in sorted(v)) + "}"
        return json.dumps(v, sort_keys=True, separators=(",", ":"), default=str)

    @staticmethod
    def _print_line_text(rec):
        # the print line, a top-level field (a change row, a tool) at a time
        dumps = lambda x: json.dumps(x, separators=(",", ":"), default=str)
        out = []
        for k, v in rec.items():
            if k in ("changes", "visits") and isinstance(v, list):
                txt = "[" + ",".join(dumps(r) for r in v) + "]"
            elif k == "tools" and isinstance(v, dict):
                txt = "{" + ",".join(json.dumps(str(t)) + ":" + dumps(d) for t, d in v.items()) + "}"
            else:
                txt = dumps(v)
            out.append(json.dumps(k) + ":" + txt)
        return "{" + ",".join(out) + "}"

    @staticmethod
    def _w_tool_visits(out, k, vs):
        # a tool's visit fields in the print line [EL-CLOG-023]: the slicer's flow
        # ratio (FLOWS=), the pressure advance at its first visit, statistics
        # over every visit, the drops by time from first extrusion, and every
        # visit's early and late force with its flow
        if vs is None:
            return
        try:
            tool = int(k)
        except (TypeError, ValueError):
            return
        fl = vs.get("flows")
        out["flow"] = fl[tool] if isinstance(fl, list) and 0 <= tool < len(fl) else None
        out["pa"] = vs["pa"].get(tool)
        st = {}
        for key, s in (vs["stats"].get(tool) or {}).items():
            n = s[0]
            mean = s[1] / n
            st[key] = [n, round(mean, 2), round(math.sqrt(max(0.0, s[2] / n - mean * mean)), 2), s[3], s[4]]
        out["visit_stats"] = st
        h = vs["hist"].get(tool)
        out["drop_t_hist"] = list(h) if h else None
        fo = vs["force"].get(tool)
        area = vs.get("area") or 1.0
        if fo:
            out["early"] = [fo[0], round(fo[1] / fo[0], 1) if fo[0] else None, round(area * fo[2] / fo[0], 1) if fo[0] else None]
            out["late"] = [fo[3], round(fo[4] / fo[3], 1) if fo[3] else None, round(area * fo[5] / fo[3], 1) if fo[3] else None]

    @staticmethod
    def _w_tool_drops(out, d):
        # [EL-CLOG-026] a tool's drop record in the print line (see DROP_KEYS), only
        # for a tool with drops; True when it has rows
        if not d:
            return False
        out["drop_rows"] = [list(r) for r in d["head"]] + [list(r) for r in d["tail"]]
        out["drop_head"] = len(d["head"])
        out["drop_peak_hist"] = {str(b): n for b, n in sorted(d["pk"].items())}
        out["drop_pct_hist"] = {str(b): n for b, n in sorted(d["pc"].items())}
        out["drop_v_hist"] = {"%.1f" % (b / 2.0): n for b, n in sorted(d["v"].items())}
        out["drop_prime"] = d["prime"]
        out["drop_finds"] = list(d["fh"]) + list(d["ft"])
        out["drop_finds_n"] = d["fn"]
        return bool(out["drop_rows"])

    def _w_print_line(self, snap):
        # in the writer thread: the print line (and the settings line before
        # it when the settings changed, or when a rotation dropped the part
        # that held the last one) [EL-DATA-009]
        w = self._w_state()
        rec, sv = snap["rec"], snap["sv"]
        tools = {}
        for k, t in snap["tele"].items():
            force = {}
            for key, b in t["force"].items():
                n = b[0]
                mean = b[1] / n
                sd = math.sqrt(max(0.0, b[2] / n - mean * mean))
                if isinstance(key, int):
                    key = "%.1f|%d" % ((key // 1000) / 2.0, (key % 1000) * 5)
                force[key] = [n, round(mean, 1), round(sd, 1), round(b[3], 1), round(b[4], 1)]
            skips, highs, max_g = snap["ct"].get(k, (0, 0, 0.0))
            tools[k] = {
                "material": sv.get("t%s_material" % k, ""), "temp": sv.get("t%s_temp" % k, 0),
                "nozzle": sv.get("t%s_nozzle" % k), "cht": int(sv.get("t%s_cht" % k, 0) or 0),
                "abrasive": int(sv.get("t%s_abrasive" % k, 0) or 0),
                "mm": round(t["mm"], 1), "pickups": t["pickups"], "seats": t["seats"],
                "skips": skips, "highs": highs, "max_g": max_g,
                # steady extrusion time and the drops in it by size (g bins):
                # the data that sets drop_g and skip_count with a margin
                "steady_s": round(t.get("steady_n", 0) / snap["sps"], 1),
                "drops": t.get("drops", 0),
                "drop_hist": {str(b): n for b, n in sorted((t.get("drop_hist") or {}).items())},
                # drops that are no sign of skipping [EL-CLOG-031]: below the
                # resting force, in the settling after a pickup, and the
                # highest peak of those
                "held_back": list(t.get("held_back") or [0, 0, 0.0]),
                "force": force}
            if "fil_hc" in t:
                # the heater model's filament values for this tool (_tele_model);
                # fil_saved 1: the tool has measured values saved (t<n>_fil_hc),
                # 0: the model ran with what it had (the last tool's, or the default)
                tools[k].update(fil_hc=t["fil_hc"], fil_density=t["fil_density"],
                                fil_saved=1 if ("t%s_fil_hc" % k) in sv and ("t%s_fil_density" % k) in sv else 0,
                                fil_varied=t.get("fil_varied", 0))
            if self._w_tool_drops(tools[k], t.get("dr")):
                rec["drop_keys"] = list(DROP_KEYS)
            self._w_tool_visits(tools[k], k, snap.get("visits"))
        lines = []
        sh = None
        try:
            text = self._dumps_sorted(self._settings_from(*snap["settings_in"]))
            sh = hashlib.sha1(text.encode()).hexdigest()[:12]
            if sh != self.last_settings or w["set_gone"]:
                lines.append('{"type":"settings","v":%d,"id":%s,"at":%d,"hash":"%s","data":%s}' % (
                    TELEMETRY_VERSION, json.dumps(sv.get("indx_telemetry_id", "")), snap["at"], sh, text))
        except Exception:
            logging.exception("indx_clog: telemetry settings snapshot")
            sh = None
        rows = [list(r) for r in snap["head"]] + [list(r) for r in snap["tail"]]
        stats = {}
        for k, s in snap["cs"].items():
            if isinstance(s, list):
                n = s[0]
                mean = s[1] / n
                stats[k] = [n, round(mean, 2), round(math.sqrt(max(0.0, s[2] / n - mean * mean)), 2), s[3], s[4]]
            else:
                stats[k] = s
        rec["settings"] = sh
        rec["changes"] = rows
        # every change of the print, the first changes_head rows and the
        # last ones, the rows between them not kept (changes_cut)
        rec["changes_n"] = snap["cn"]
        rec["changes_head"] = len(snap["head"])
        rec["changes_cut"] = snap["cn"] - len(rows)
        rec["change_stats"] = stats
        vs = snap.get("visits")
        if vs is not None:
            # [EL-CLOG-023] the visits: the first VISIT_HEAD rows and the last ones,
            # the rows between them not kept (visits_cut); the extrusion
            # factor at the print's start (a row's ef only when it changed)
            vrows = [list(r) for r in vs["head"]] + [list(r) for r in vs["tail"]]
            rec["visit_keys"] = list(VISIT_KEYS)
            rec["visits"] = vrows
            rec["visits_n"] = vs["n"]
            rec["visits_head"] = len(vs["head"])
            rec["visits_cut"] = vs["n"] - len(vrows)
            rec["extrude_factor"] = vs["ef0"]
        rec["tools"] = tools
        cut = self._w_cut()
        if cut is not None:
            # the per-change lines (and any other) a rotation dropped from
            # the log during this print: counted here by kind
            rec["log_cut"] = cut
        lines.append(self._print_line_text(rec))
        self._w_append(lines)
        if sh:
            self.last_settings = sh
            if lines[0].startswith('{"type":"settings"'):
                w["set_gone"] = False

    # ---- tool change timings ----
    def _print_time(self):
        try:
            return self.printer.lookup_object("toolhead").get_last_move_time()
        except Exception:
            return None

    def cmd_INDX_TC_EVENT(self, gcmd):
        phase = gcmd.get("PHASE", "").lower()
        pt = self._print_time()
        if pt is None:
            return
        # [EL-CLOG-023] the visits: the one on the head ends where this change's
        # motion starts (its row once its last samples are in), the parked
        # tool's park time, a new visit from the change's end. Values at
        # hand only: no gcode, no wait.
        vis = getattr(self, "visit", None)
        if phase == "start":
            self.quiet_on("tc", pt)
            self.tc = {"from": gcmd.get_int("FROM", -1), "to": gcmd.get_int("TO", -1), "t0": pt, "parked": None}
            if vis is not None and vis["end"] is None:
                vis["end"] = pt
        elif phase == "parked" and self.tc:
            self.tc["parked"] = pt
            if getattr(self, "vpark", None) is not None and self.tc["from"] >= 0:
                self.vpark[self.tc["from"]] = pt
        elif phase == "done":
            self.quiet_off("tc", pt)
        if phase == "done" and self.tc:
            c, self.tc = self.tc, None
            lock = self.printer.lookup_object("gcode_macro _INDX_LOCK_MARK", None)
            seat = self.printer.lookup_object("gcode_macro _INDX_SEAT_CHECK", None)
            ls = lock.get_status(0.0) if lock else {}
            ss = seat.get_status(0.0) if seat else {}
            row = {"from": c["from"], "to": c["to"], "total_s": round(pt - c["t0"], 2),
                   "park_s": round(c["parked"] - c["t0"], 2) if c["parked"] else None,
                   "pick_s": round(pt - c["parked"], 2) if c["parked"] else round(pt - c["t0"], 2),
                   "lock_force": ls.get("lock_force"), "lock_g": ls.get("lock_force_g"),
                   "seat_g": ss.get("force_g"), "seat_ok": ss.get("ok"),
                   # the lock stopped short of the release (frozen filament):
                   # its lock_g is where the latch met the plug, not a lock
                   "short": 1 if self._int(ss.get("lock_short")) or self._int(ls.get("short")) else 0}
            ps = self._ps_now().get("state")
            if ps in ("printing", "paused"):
                self._tele_row(row)
                if vis is not None:
                    # its last samples never came (the next tool was on the
                    # head first): ended where the change started
                    self._visit_end(vis)
                if c["to"] >= 0 and self._active() == c["to"]:
                    self._visit_begin(c["to"], pt, c, paused=ps == "paused", frozen=row["short"])
            self._trend_add(c["to"], row)

    # ---- wear trends per tool ----
    # indx_trends.json: {"v": TREND_VERSION, "tools": {name: {"seat": e,
    # "lock": e, "cal": the load cell calibration the baseline was taken
    # under, "stopper": the ooze stopper fitted then ("" none)}}}, e =
    # {"n", "base", "avg"}. A baseline starts over when the calibration or
    # the stopper changes, and on INDX_WEAR_RESET.
    @staticmethod
    def _int(v):
        try:
            return int(float(v))
        except (TypeError, ValueError):
            return 0

    def _trend_load(self):
        self.trend_upgraded = False
        try:
            with open(self.trend_path) as fh:
                d = json.load(fh)
        except Exception:
            return {}
        if isinstance(d, dict) and d.get("v") == TREND_VERSION and isinstance(d.get("tools"), dict):
            return d["tools"]
        # an older file: start over once
        self.trend_upgraded = bool(d)
        return {}

    def _trend_save(self):
        if not self.trend_dirty:
            return
        path, text = self.trend_path, json.dumps({"v": TREND_VERSION, "tools": self.trends}, separators=(",", ":"))
        dirty_ref = [self]  # mutable cell so the closure can clear the flag

        def job():
            with open(path, "w") as fh:
                fh.write(text)
            dirty_ref[0].trend_dirty = False   # clear only after a successful write
        self._file_job(job)

    def _lc_cal(self):
        # the load cell calibration now: counts per gram and the empty-head
        # reference tare (summed over the channels); None without a load cell
        lc = getattr(self, "lc", None)
        if lc is None:
            return None
        try:
            cpg = float(lc.get_counts_per_gram())
        except Exception:
            return None
        if not cpg:
            return None
        ref = None
        try:
            r = self._empty_ref()
            if r:
                ref = int(sum(r))
        except Exception:
            pass
        return {"cpg": round(cpg, 5), "ref": ref}

    @staticmethod
    def _cal_changed(old, new):
        if not old or not new:
            return False
        try:
            oc, nc = float(old.get("cpg") or 0.0), float(new["cpg"])
        except (TypeError, ValueError, KeyError, AttributeError):
            return False
        if oc <= 0.0 or nc <= 0.0:
            return False
        if abs(nc / oc - 1.0) > TREND_CPG_TOL:
            return True
        if old.get("ref") is not None and new.get("ref") is not None:
            return abs(new["ref"] - old["ref"]) / abs(nc) > TREND_REF_G
        return False

    @staticmethod
    def _stopper(sv, tool):
        # t<n>_ooze_stopper: "" when none is fitted
        v = sv.get("t%d_ooze_stopper" % tool)
        t = str(v).strip() if v is not None else ""
        return "" if t.lower() in ("", "0", "0.0", "none", "false", "no", "off") else t[:40]

    def _stick_g(self):
        # TOOL_POSITIONS lc_stick_g (indx.cfg, INDX_SETTING), else 140 g [EL-TC-134]
        try:
            m = self.printer.lookup_object("gcode_macro TOOL_POSITIONS", None)
            v = m.variables.get("lc_stick_g") if m is not None else None
            return max(0.0, float(v)) if v is not None else TREND_STICK_G
        except Exception:
            return TREND_STICK_G

    def _trend_forget(self, name):
        # the tool's said drifts and wear notes go with its baseline
        self.trend_said = {k: v for k, v in self.trend_said.items() if k[0] != name}
        self.wear = [w for w in self.wear if w.get("name") != name]

    def _trend_cap(self, sv):
        # One baseline per tool name, and a name that is never used again
        # kept them for ever: the status (and indx_trends.json) grew with
        # every tool renamed. Before a new name gets one, the oldest names
        # past TREND_NAMES_MAX go, never one of a tool in a dock now
        # [EL-PY-032]
        if len(self.trends) < TREND_NAMES_MAX:
            return
        docked = set(str(v) for k, v in sv.items() if k.startswith("t") and k.endswith("_name") and v)
        for old in [n for n in self.trends if n not in docked][:len(self.trends) - TREND_NAMES_MAX + 1]:
            self.trends.pop(old, None)
            self._trend_forget(old)
        self.trend_dirty = True

    def _trend_add(self, tool, row):
        sv = self.save_vars.allVariables if self.save_vars is not None else {}
        name = sv.get("t%d_name" % tool) or ("T%d" % tool)
        if name not in self.trends:
            self._trend_cap(sv)
        tr = self.trends.setdefault(name, {})
        cal = self._lc_cal()
        stopper = self._stopper(sv, tool)
        why = None
        more = {}
        if self._cal_changed(tr.get("cal"), cal):
            why = "the load cell calibration changed"
            # the calibration before and after (counts per gram, reference
            # tare) [EL-DATA-008]
            old = tr.get("cal") or {}
            more = {"cpg_old": old.get("cpg"), "cpg_new": cal.get("cpg"), "ref_old": old.get("ref"), "ref_new": cal.get("ref")}
        elif "stopper" in tr and tr["stopper"] != stopper:
            why = ("an ooze stopper was fitted" if not tr["stopper"] else
                   "the ooze stopper was removed" if not stopper else "the ooze stopper changed")
        if why:
            tr.clear()
            self._trend_forget(name)
            msg = "INDX > wear: %s (T%d) starts its baseline over: %s" % (name, tool, why)
            logging.info("indx_clog: " + msg)
            self.printer.lookup_object("gcode").respond_info(msg)
            self.log_event("wear", "T%d baseline starts over: %s" % (tool, why), **more)
        if cal is not None and not tr.get("cal"):
            tr["cal"] = cal
        tr["stopper"] = stopper
        vals = [("seat", row.get("seat_g"))]
        if not self._int(row.get("short")):
            vals.append(("lock", row.get("lock_g")))   # a frozen pickup's lock_g is the plug, not the lock
        for key, val in vals:
            if val is None:
                continue
            try:
                val = abs(float(val))
            except (TypeError, ValueError):
                continue
            if val <= 0:
                continue
            e = tr.setdefault(key, {"n": 0, "base": 0.0, "avg": 0.0})
            e["n"] += 1
            if e["n"] <= TREND_BASE_N:
                e["base"] += (val - e["base"]) / e["n"]   # the first 20: the tool's own normal
                e["avg"] = e["base"]
            else:
                e["avg"] += 0.05 * (val - e["avg"])       # slow: about the last 20 pickups
                if key != "lock":
                    # the seat is recorded but never judged: its baseline is
                    # cold, empty setup pickups and what it is compared with
                    # is hot, loaded in-print pickups (mostly against a frozen
                    # plug), so the drift measured the change of conditions,
                    # not wear [EL-CLOG-025]
                    continue
                drift = (e["avg"] - e["base"]) / e["base"] if e["base"] else 0.0
                said = self.trend_said.get((name, key))
                # the baseline comes from one stretch of pickups: a load cell
                # stick can shift a whole session, so it is allowed on top
                # [EL-TC-073]
                lim = self.trend_limit + (self._stick_g() / e["base"] if e["base"] else 0.0)
                if abs(drift) > lim and (said is None or abs(drift - said) > 0.05):
                    self.trend_said[(name, key)] = drift
                    why = ("locks %.0f %% %s than its baseline (%.0f g, was %.0f g%s): check the dock magnets, the spring and the latch"
                           % (abs(drift) * 100, "weaker" if drift < 0 else "harder", e["avg"], e["base"],
                              ", ooze stopper fitted" if stopper else ""))
                    self.wear = (self.wear + [{"at": round(time.time(), 1), "tool": tool, "name": name, "why": why}])[-20:]
                    gcode = self.printer.lookup_object("gcode")
                    self.printer.get_reactor().register_callback(reactor_safe(
                        self.printer, "indx_clog: wear notice", lambda ev, m=why, nm=name: gcode.run_script(
                            'INDX_NOTIFY LEVEL=warn TITLE="%s" MSG="%s"' % (nm, m)) if "INDX_NOTIFY" in gcode.ready_gcode_handlers else None))
        self.trend_dirty = True

    def cmd_INDX_WEAR_RESET(self, gcmd):
        t = gcmd.get("TOOL", None)
        if t is None:
            names = list(self.trends)
        else:
            sv = self.save_vars.allVariables if self.save_vars is not None else {}
            try:
                n = int(t)
                name = sv.get("t%d_name" % n) or ("T%d" % n)
            except ValueError:
                name = t
            names = [name] if name in self.trends else []
            if not names:
                gcmd.respond_info("INDX_WEAR_RESET: no wear baseline kept for %s" % name)
                return
        for name in names:
            self.trends.pop(name, None)
            self._trend_forget(name)
        self.trend_dirty = True
        self._trend_save()
        self.log_event("wear", "baselines reset by hand: %s" % (", ".join(names) or "none kept"), force=True)
        gcmd.respond_info("INDX ok wear: baseline%s of %s start over; the next %d pickups of each make the new one"
                          % ("" if len(names) == 1 else "s", ", ".join(names) or "no tool", TREND_BASE_N))

    def cmd_INDX_LC_MEAN(self, gcmd):
        # every sample of the next SECONDS, from the stream this module keeps:
        # a macro can only read the status, about 10 times a second
        name = gcmd.get("NAME")
        secs = gcmd.get_float("SECONDS", 3.0, minval=0.5, maxval=20.0)
        if getattr(self, "lc", None) is None:
            raise gcmd.error("INDX_LC_MEAN: no load cell stream")
        reactor = self.printer.get_reactor()
        mcu = self.printer.lookup_object("mcu")
        t0 = mcu.estimated_print_time(reactor.monotonic())
        t1 = t0 + secs
        until = reactor.monotonic() + secs + 2.0
        while (not self.ring or self.ring.newest() < t1) and reactor.monotonic() < until:
            reactor.pause(reactor.monotonic() + 0.05)
        v = self.ring.forces(t0, t1)
        if len(v) < 10:
            raise gcmd.error("INDX_LC_MEAN: only %d load cell samples in %.1f s" % (len(v), secs))
        m = sum(v) / len(v)
        sd = (sum((x - m) ** 2 for x in v) / len(v)) ** 0.5
        self.lc_means[name] = {"mean": round(m, 2), "sd": round(sd, 2), "n": len(v)}
        gcmd.respond_info("INDX_LC_MEAN %s: %.1f g, sd %.1f g, %d samples" % (name, m, sd, len(v)))

    def _cal_raw_mean(self, secs=LC_CAL_SECONDS):
        # the mean raw counts of the load cell samples of the next secs,
        # calibrated or not; None when there is no stream or too few arrive
        if getattr(self, "lc", None) is None:
            return None
        reactor = self.printer.get_reactor()
        buf = self.cal_raw = []
        until = reactor.monotonic() + secs
        try:
            while reactor.monotonic() < until:
                reactor.pause(reactor.monotonic() + 0.05)
        finally:
            self.cal_raw = None
        if len(buf) < 10:
            return None
        return sum(buf) / float(len(buf))

    def cmd_INDX_LC_CAL_MARK(self, gcmd):
        # [EL-LC-009] the empty head, just after the calibration's TARE
        self.cal_mark = self._cal_raw_mean()
        if self.cal_mark is None:
            logging.info("indx_clog: load cell calibration: no raw reading of the empty head (the lock is not checked before CALIBRATE)")
        else:
            logging.info("indx_clog: load cell calibration: empty head at %.0f raw counts", self.cal_mark)

    def cmd_INDX_LC_CALIBRATE(self, gcmd):
        # [EL-LC-009] see the header. Whatever cannot be read leaves the
        # firmware's CALIBRATE to judge, as before.
        grams = gcmd.get_float("GRAMS", above=0.0)
        mark, self.cal_mark = self.cal_mark, None
        pct = None
        if mark is not None:
            now = self._cal_raw_mean()
            rng = None
            try:
                rng = abs(float(self.lc.sensor.get_range()[1]))
            except Exception:
                pass
            if now is not None and rng:
                pct = abs(now - mark) / rng * 100.0
                logging.info("indx_clog: load cell calibration: the lock moved the raw reading %.0f counts, %.2f %% of the range (CALIBRATE needs %.1f %%)",
                             now - mark, pct, LC_CAL_MIN_PCT)
        gcode = self.printer.lookup_object("gcode")
        weak = pct is not None and pct < LC_CAL_MIN_PCT
        if not weak:
            try:
                gcode.run_script_from_command("CALIBRATE GRAMS=%.3f" % grams)
            except self.printer.command_error as e:
                # the firmware's own refusal of the same thing (its reading
                # differs a little from the one above)
                if "less than 1%" not in str(e):
                    raise
                weak = True
        if weak:
            gcode.run_script_from_command("SET_GCODE_VARIABLE MACRO=_INDX_LC_PLAUSIBLE VARIABLE=weak_pct VALUE=%.2f" % (pct or 0.0))
            gcode.run_script_from_command("SET_GCODE_VARIABLE MACRO=_INDX_LC_PLAUSIBLE VARIABLE=weak VALUE=1")

    def cmd_INDX_TIP_VERDICT(self, gcmd):
        # The macro runs this right after the final pull (M400 before it). The
        # samples of the pull and 0.4 s after it come from the ring; the
        # extruder speed stored with each sample finds the pull itself.
        tool = gcmd.get_int("TOOL", -1)
        mat = gcmd.get("MAT", "-")[:20]
        after = 0.4
        info = {"tool": tool, "material": mat, "temp_c": gcmd.get_float("TEMP", 0.0),
                "cool_c": gcmd.get_float("COOL", 0.0), "retract_mm": gcmd.get_float("RETRACT", 0.0),
                "purge_mm": gcmd.get_float("PURGE", 0.0), "ram": gcmd.get_int("RAM", 0),
                "sep_mm": gcmd.get_float("SEP", 0.0), "speed_mms": gcmd.get_float("SPEED", 0.0),
                "cool_n": gcmd.get_int("COOLN", 0), "final_mm": gcmd.get_float("FINAL", 0.0),
                "unload": gcmd.get_int("UNLOAD", 0), "fan": gcmd.get_int("FAN", 1)}
        min_g = gcmd.get_float("MIN_G", TIP_MIN_G)
        if getattr(self, "lc", None) is None:
            self.tip = dict(info, verdict="none", why="no load cell stream")
            gcmd.respond_info("INDX_TIP_VERDICT: no load cell stream, the tip is not judged")
            return
        reactor = self.printer.get_reactor()
        mcu = self.printer.lookup_object("mcu")
        t_now = mcu.estimated_print_time(reactor.monotonic())
        until = reactor.monotonic() + after + 2.0
        while (not self.ring or self.ring.newest() < t_now + after) and reactor.monotonic() < until:
            reactor.pause(reactor.monotonic() + 0.05)
        rows = list(self.ring.rows(t_now - 6.0, t_now + after))
        # the last retraction in the window: the final pull
        end_i = None
        for i in range(len(rows) - 1, -1, -1):
            if rows[i][3] < -0.5:
                end_i = i
                break
        if end_i is None:
            self.tip = dict(info, verdict="none", why="no pull found in the samples")
            gcmd.respond_info("INDX_TIP_VERDICT: no retraction in the last samples, the tip is not judged")
            return
        start_i = end_i
        while start_i > 0 and rows[start_i - 1][3] < -0.5:
            start_i -= 1
        t0, t1 = rows[start_i][0], rows[end_i][0]
        base_v = [r[1] for r in rows if t0 - 0.35 <= r[0] < t0 - 0.02]
        if len(base_v) < 10:
            base_v = [r[1] for r in rows[:max(10, start_i)]]
        base_v.sort()
        base = base_v[len(base_v) // 2]
        bm = sum(base_v) / len(base_v)
        sd = max(15.0, (sum((x - bm) ** 2 for x in base_v) / len(base_v)) ** 0.5 * 3.0)
        pull = [(r[0], r[1] - base) for r in rows if t0 <= r[0] <= t1 + after]
        peak = max(f for _, f in pull)
        # the steepest fall over TIP_DROP_MS anywhere in the pull and its tail
        drop = 0.0
        j = 0
        for i, (pt, f) in enumerate(pull):
            while j < len(pull) and pull[j][0] <= pt + TIP_DROP_MS / 1000.0:
                j += 1
            if j > i + 1:
                drop = max(drop, f - min(x for _, x in pull[i + 1:j]))
        # tail: from the move's end until the force stays inside the noise band
        tail_ms = -1.0
        quiet = None
        for pt, f in pull:
            if pt < t1:
                continue
            if abs(f) <= sd:
                if quiet is None:
                    quiet = pt
                elif pt - quiet >= 0.04:
                    tail_ms = (quiet - t1) * 1000.0
                    break
            else:
                quiet = None
        end_v = [f for pt, f in pull if pt >= t1 + after - 0.15]
        end_g = sum(end_v) / len(end_v) if end_v else 0.0
        if peak < min_g:
            verdict, why = "free", "the pull met only %.0f g: nothing held the tip" % peak
        elif 0.0 <= tail_ms <= TIP_TAIL_CLEAN_MS and drop >= TIP_DROP_FRAC * peak:
            verdict, why = "clean", "held %.0f g, let go in one drop of %.0f g, at rest %.0f ms after the pull" % (peak, drop, tail_ms)
        elif tail_ms < 0 or tail_ms > TIP_TAIL_WISP_MS or end_g > TIP_END_G:
            verdict, why = "wisp", "%.0f g peak, %s, %.0f g still on the filament %.1f s after the pull" % (
                peak, "no rest within the window" if tail_ms < 0 else "faded over %.0f ms" % tail_ms, end_g, after)
        else:
            verdict, why = "uncertain", "%.0f g peak, drop %.0f g, at rest after %.0f ms" % (peak, drop, tail_ms)
        res = dict(info, verdict=verdict, why=why, peak_g=round(peak, 1), drop_g=round(drop, 1),
                   tail_ms=round(tail_ms), end_g=round(end_g, 1), noise_g=round(sd, 1),
                   pull_s=round(t1 - t0, 3), samples=len(pull), at=round(time.time(), 1))
        self.tip = res
        self.log_event("tip", "T%d %s tip %s" % (tool, mat, verdict), force=True,
                       **{k: v for k, v in res.items() if k != "at"})
        gcmd.respond_info("INDX > T%d tip %s: %s" % (tool, verdict, why))

    def cmd_INDX_CFG_HOLD(self, gcmd):
        """SNAP=1: keep, per option of SECTION=, its value in the SAVE_CONFIG
        block (None when absent) and its staged value (None when not staged).
        RESTORE=1: put both back, so a calibration that staged a result INDX
        does not keep (a part fan term under the plausibility floor) leaves
        SAVE_CONFIG as it was. Kalico's configfile has no call to unstage one
        option: its autosave config and status_save_pending are set back the
        way configfile.set and remove_section keep them. [EL-HEAT-013]"""
        sec = gcmd.get("SECTION").strip()
        opts = [o.strip() for o in gcmd.get("OPTIONS").split(",") if o.strip()]
        key = (sec, tuple(opts))
        cf = self.printer.lookup_object("configfile")
        fc = cf.autosave.fileconfig
        if gcmd.get_int("SNAP", 0):
            pend = (cf.status_save_pending.get(sec) or {})
            self.cfg_held[key] = {
                "auto": {o: (fc.get(sec, o) if fc.has_section(sec) and fc.has_option(sec, o) else None) for o in opts},
                "pend": {o: pend.get(o) for o in opts},
                "had_sec": fc.has_section(sec),
                "sec_pending": sec in cf.status_save_pending,
                "flag": bool(cf.save_config_pending)}
            return
        if not gcmd.get_int("RESTORE", 0):
            raise gcmd.error("_INDX_CFG_HOLD: SNAP=1 or RESTORE=1")
        snap = self.cfg_held.pop(key, None)
        if snap is None:
            raise gcmd.error("_INDX_CFG_HOLD: nothing kept for [%s] %s" % (sec, ",".join(opts)))
        for o, v in snap["auto"].items():
            if v is None:
                if fc.has_section(sec) and fc.has_option(sec, o):
                    fc.remove_option(sec, o)
            else:
                if not fc.has_section(sec):
                    fc.add_section(sec)
                fc.set(sec, o, v)
        if fc.has_section(sec) and not fc.options(sec) and not snap["had_sec"]:
            fc.remove_section(sec)
        pending = dict(cf.status_save_pending)
        ps = dict(pending.get(sec) or {})
        for o, v in snap["pend"].items():
            if v is None:
                ps.pop(o, None)
            else:
                ps[o] = v
        if ps:
            pending[sec] = ps
        elif sec in pending and pending[sec] is not None and not snap["sec_pending"]:
            del pending[sec]
        elif sec in pending and pending[sec] is not None:
            pending[sec] = ps
        cf.status_save_pending = pending
        cf.save_config_pending = bool(pending) or snap["flag"]
        logging.info("INDX: SAVE_CONFIG items of [%s] %s set back", sec, ",".join(opts))

    def cmd_INDX_LC_SET_CPG(self, gcmd):
        lc = getattr(self, "lc", None)
        if lc is None:
            raise gcmd.error("INDX_LC_SET_CPG: no load cell")
        cpg = gcmd.get_float("CPG")
        old = lc.get_counts_per_gram()
        ref = getattr(lc, "reference_tare_counts_per_channel", None)
        if not old or ref is None:
            raise gcmd.error("INDX_LC_SET_CPG: the load cell is not calibrated yet (INDX_CAL_LOADCELL)")
        if not cpg > 0:
            raise gcmd.error("INDX_LC_SET_CPG: CPG= must be above 0")
        # FORCE=1: a change over 30 % the person was asked about (the known
        # weight, the trusted route, or one kept past the plausibility
        # check for a new or replaced load cell) [EL-LC-008]
        if abs(cpg / old - 1.0) > 0.3 and not gcmd.get_int("FORCE", 0):
            raise gcmd.error("INDX_LC_SET_CPG: %.3f is more than 30 %% from %.3f. Calibrate again instead (INDX_CAL_LOADCELL)." % (cpg, old))
        # Only counts per gram changes. The reference tare saved with it is
        # the empty-head one (_empty_ref), never the live one, which INDX
        # re-zeroes with a tool seated; the live zero is put back unsaved
        # [EL-CLOG-014]
        empty = self._empty_ref() or tuple(ref)
        live = tuple(ref)
        lc.set_calibration(cpg, empty, save=True)
        if empty != live:
            lc.set_reference_tare_counts(live, save=False)
        gcmd.respond_info("INDX ok load cell: %.5f counts per gram (was %.5f). SAVE_CONFIG keeps it." % (cpg, old))
        # every saved gram value follows at once, also when this is typed in
        # by hand (WHY= and SRC= are passed on: one word each)
        why = gcmd.get("WHY", "set")
        src = gcmd.get("SRC", "")
        if not re.match(r"^\w+$", why):
            why = "set"
        if not re.match(r"^\w*$", src):
            src = ""
        if self.printer.lookup_object("gcode_macro _INDX_LC_SYNC", None) is not None:
            self.printer.lookup_object("gcode").run_script_from_command(
                "_INDX_LC_SYNC WHY=%s%s" % (why, (" SRC=" + src) if src else ""))

    # ---- the INDX log: always kept on the printer, condensed to stay small ----
    # [EL-DATA-009] The writer thread owns the log's files and their counts:
    # every line, the rotation of a long print's log, the compaction and the
    # sidecar (indx_log.state.json: each part's size and line counts, so a
    # start never counts the whole log). The main thread queues lines and
    # reads what the writer publishes (log_bytes, log_counts, _log_cache).
    def _log_part(self, i):
        base, ext = os.path.splitext(self.log_path)
        return "%s.%d%s" % (base, i, ext)

    def _keep_path(self, old=False):
        base, ext = os.path.splitext(self.log_path)
        return "%s_kept%s%s" % (base, ".0" if old else "", ext)

    def _keep_files(self):
        """The kept copies' files, oldest first (indx_log_kept.0.jsonl, then
        indx_log_kept.jsonl). The compaction and the log's readers leave
        them to their own cap; the support bundle adds them as a file."""
        return [p for p in (self._keep_path(True), self._keep_path()) if os.path.exists(p)]

    def _log_side_path(self):
        return os.path.splitext(self.log_path)[0] + ".state.json"

    def _log_files(self):
        """The INDX log's files, oldest first: the head part of a long print
        (indx_log.0.jsonl), its newest rotated part (indx_log.1.jsonl), the
        live log. Every reader takes them in this order."""
        return [p for p in (self._log_part(0), self._log_part(1), self.log_path) if os.path.exists(p)]

    def _log_open(self):
        # at connect, on the main thread: the end of the log only (the last
        # shutdown, start and feedback events, the last settings hash) and the
        # file sizes; the counts, the recovery of an interrupted rotation or
        # compaction and the carry-over of the beta's first file name run in
        # the writer thread
        files = self._log_files()
        old = self.old_log_path if os.path.exists(self.old_log_path) else None
        last, sh = self._log_scan_tail(files + ([old] if old else []))
        self._log_fb_shutdown(last)
        self.race_drop = self._log_race_drop(last)
        self.last_settings = sh
        size = 0
        for p in files + ([old] if old else []):
            try:
                size += os.path.getsize(p)
            except OSError:
                pass
        self.log_bytes = size
        self._log_cache = dict(self._log_cache, bytes=size,
                               parts=[os.path.basename(p) for p in files if p != self.log_path])
        self._w = None
        self._file_job(lambda: self._w_start(old))
        self._file_job(self._refresh_files_cache)

    def _log_fb_shutdown(self, last):
        # the first start after a shutdown asks about it (an emergency stop,
        # M112 or the interface's button, was meant)
        s = last.get("shutdown")
        after = lambda k: (last.get(k) or {}).get("at", 0) >= (s or {}).get("at", 0)
        text = str((s or {}).get("text", ""))
        if (s and not after("start") and not after("feedback") and "M112" not in text
                and "webhooks request" not in text and time.time() - s.get("at", 0) < FB_SHUTDOWN_AGE):
            self.fb_shutdown = s

    @staticmethod
    def _log_race_drop(last):
        """[EL-TC-152] The shutdown this start follows, when it was the
        heater model's (Kalico's INDX heater: the modelled nozzle
        temperature ran too far above the measured one) with race mode on:
        its text, else "". From the start-up scan the log gets anyway (no
        read of its own): the newest shutdown event with no start after it,
        and the mode the shutdown event recorded. INIT_STATE then restores
        normal instead of race. A shutdown the log did not get (a power cut
        at that moment) or one from before the mode was recorded drops
        nothing. The tool on the head at the shutdown leads the text."""
        s = last.get("shutdown") or {}
        if not s or (last.get("start") or {}).get("at", 0) >= s.get("at", 0):
            return ""
        text = str(s.get("text", ""))
        if str(s.get("mode", "")).lower() != "race" or not RACE_DROP_RE.search(text):
            return ""
        try:
            tool = int(s.get("tool") if s.get("tool") is not None else -1)
        except (TypeError, ValueError):
            tool = -1
        return (("T%d on the head, " % tool) if tool >= 0 else "") + text[:200]

    @staticmethod
    def _tail_read(files, nbytes):
        """The lines of the last nbytes of the files taken as one (oldest
        first), from a line start; and whether that is all of them."""
        chunks, need, whole = [], nbytes, True
        for path in reversed(files):
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            if size <= 0:
                continue
            if need <= 0:
                whole = False
                break
            try:
                with open(path, "rb") as fh:
                    if size > need:
                        fh.seek(size - need)
                        data = fh.read(need)
                        data = data[data.find(b"\n") + 1:] if b"\n" in data else b""
                        whole = False
                    else:
                        data = fh.read()
            except OSError:
                continue
            chunks.append(data)
            need -= size
            if not whole:
                break
        text = b"".join(reversed(chunks)).decode("utf-8", "replace")
        return text.splitlines(True), whole

    def _log_scan_tail(self, files):
        """[EL-DATA-009] The start-up scan: from the end of the log only
        (LOG_TAIL bytes, widened once to LOG_TAIL_WIDE when a settings line
        or a start or shutdown event is not in it), the newest shutdown, start
        and feedback events and the newest settings line's hash. The same as
        the whole log's when those lines are in the end read; a settings hash
        older than it reads None (the next print end writes the settings line
        once more)."""
        last, sh = {}, None
        for nbytes in (LOG_TAIL, LOG_TAIL_WIDE):
            lines, whole = self._tail_read(files, nbytes)
            last, sh = {}, None
            for line in lines:
                if line.startswith('{"type":"settings"'):
                    m = re.search(r'"hash":"([^"\\]*)"', line[:300])
                    if m:
                        sh = m.group(1)
                    else:
                        try:
                            sh = json.loads(line).get("hash")
                        except ValueError:
                            pass
                    continue
                m = RTYPE.match(line)
                if m and m.group(1) == "event":
                    for k in ("shutdown", "start", "feedback"):
                        if '"kind":"%s"' % k in line:
                            try:
                                last[k] = json.loads(line)
                            except ValueError:
                                pass
            if whole or (sh is not None and ("start" in last or "shutdown" in last)):
                break
        return last, sh

    def _log_info(self):
        w = self._w
        if w is None:
            return dict(self._log_cache)
        parts = [os.path.basename(self._log_part(i)) for i, k in ((0, "head"), (1, "recent")) if w[k] is not None]
        return {"bytes": self.log_bytes, "max": self.log_max, "counts": dict(self.log_counts),
                "file": os.path.basename(self.log_path), "parts": parts,
                "kept": w.get("keep_old", 0) + w.get("keep_live", 0)}

    def _file_job(self, fn):
        # file writes run in one background thread, in order: an SD card
        # write can block Klipper's main loop and starve motion [EL-PY-003]
        import queue as _q
        import threading as _t
        if getattr(self, "_fileq", None) is None:
            if getattr(self, "_file_closed", False):
                self._file_late(fn)
                return
            self._fileq = q = _q.Queue()
            prev = _LATE.pop("indx-log", None)

            def work():
                if prev is not None:
                    # the writer of the printer before a restart had not
                    # finished in time: its lines first, one writer at a time
                    prev.join()
                while True:
                    job = q.get()
                    if job is None:
                        return         # _file_close: every line before it is written
                    try:
                        job()
                    except Exception:
                        logging.exception("indx_clog: file write")
            self._filet = _t.Thread(target=work, name="indx-log", daemon=True)
            self._filet.start()
        self._fileq.put(fn)

    def _file_close(self):
        """klippy:disconnect (RESTART, FIRMWARE_RESTART, SAVE_CONFIG, an
        exit): Klipper builds a new printer in the same process, and a writer
        that never ends keeps this whole printer in memory, one more at every
        restart. The writer writes every line queued before, in order, then
        ends, and is joined for at most CLOSE_JOIN_S. Not at a shutdown: the
        log records it and keeps working until the restart. [EL-PY-037]"""
        self._shutdown_log()            # a shutdown still waiting for its reason
        q, th = getattr(self, "_fileq", None), getattr(self, "_filet", None)
        self._file_closed = True
        self._fileq = None
        if q is None:
            return
        q.put(None)
        th.join(CLOSE_JOIN_S)
        if th.is_alive():
            _LATE["indx-log"] = th
            logging.warning("indx_clog: the INDX log writer did not end within %.0f s of the restart;"
                            " it finishes in the background", CLOSE_JOIN_S)

    def _file_late(self, fn):
        # a line after _file_close (the main loop has ended): written here
        # once the writer has ended, never beside it
        th = getattr(self, "_filet", None)
        if th is not None and th.is_alive():
            logging.info("indx_clog: a log write after the restart was not done (the writer is still busy)")
            return
        try:
            fn()
        except Exception:
            logging.exception("indx_clog: file write")

    def _log_append(self, lines, kind=None):
        # the main thread queues the lines: the writer thread writes, counts
        # and rotates (constant work per line, nothing read) [EL-DATA-009]
        lines = list(lines)
        self._file_job(lambda: self._w_append(lines, kind))
        return True

    def append_lines(self, lines):
        """Public interface for other modules to append pre-formatted JSON lines
        to the INDX log.  Returns True on success (same as _log_append)."""
        return self._log_append(lines)

    # -- the writer thread's side of the log --
    @staticmethod
    def _meta():
        # one file of the log: bytes, lines, lines by type, and by event kind
        # (the type for a line that is not an event)
        return {"bytes": 0, "lines": 0, "counts": {}, "by": {}}

    @staticmethod
    def _meta_add(m, o, sign=1):
        m["bytes"] += sign * o["bytes"]
        m["lines"] += sign * o["lines"]
        for key in ("counts", "by"):
            d = m[key]
            for k, n in o[key].items():
                v = d.get(k, 0) + sign * n
                if v:
                    d[k] = v
                else:
                    d.pop(k, None)

    @staticmethod
    def _meta_line(m, line, kind=None):
        mt = RTYPE.match(line)
        t = mt.group(1) if mt else "print"
        m["counts"][t] = m["counts"].get(t, 0) + 1
        if t == "event":
            if kind is None:
                mk = RKIND.search(line, 0, 400)
                kind = mk.group(1) if mk else "?"
            t = kind
        m["by"][t] = m["by"].get(t, 0) + 1
        m["lines"] += 1
        m["bytes"] += len(line) + 1

    def _w_state(self):
        if self._w is None:
            self._w_start(None)
        return self._w

    def _w_start(self, old):
        """The first log job after a connect: finishes a rotation or a
        compaction a crash interrupted, carries over the beta's first file
        name, and takes each part's counts from the sidecar (the live log's
        lines after the sidecar's size counted) or counts the part."""
        live, head, recent = self.log_path, self._log_part(0), self._log_part(1)
        side = self._side_read()
        # a rotation stopped between its link and the new log: both names
        # are the same file, the new log is made now
        for p in (head, recent):
            try:
                if os.path.exists(p) and os.path.exists(live) and os.path.samefile(p, live):
                    self._w_new_live()
            except OSError:
                logging.exception("indx_clog: INDX log rotation recovery")
        # a compaction stopped between replacing the log and removing the
        # parts it had merged: the parts go
        mg = side.get("merging")
        if isinstance(mg, dict):
            try:
                if os.path.exists(live) and os.stat(live).st_ino == mg.get("ino"):
                    for name in mg.get("parts") or []:
                        p = os.path.join(os.path.dirname(live), os.path.basename(str(name)))
                        if p in (head, recent) and os.path.exists(p):
                            os.remove(p)
            except OSError:
                logging.exception("indx_clog: INDX log compaction recovery")
            side = {}
        for p in (live + ".tmp", live + ".new"):
            try:
                os.remove(p)
            except OSError:
                pass
        if old and os.path.exists(old):
            try:
                import shutil
                with open(old) as src, open(live, "a", newline="\n") as dst:
                    shutil.copyfileobj(src, dst, 64 * 1024)
                os.remove(old)
            except Exception:
                logging.exception("indx_clog: could not carry over %s", old)
        sparts = side.get("parts") if isinstance(side.get("parts"), dict) else {}
        w = {"live": None, "head": None, "recent": None, "drop": self._meta(), "cut0": None, "set_gone": False,
             "side_at": time.time(), "side_dirty": False, "keep_old": 0, "keep_live": 0}
        self._w_keep_start(w)
        for key, path in (("head", head), ("recent", recent), ("live", live)):
            try:
                st = os.stat(path)
            except OSError:
                w[key] = self._meta() if key == "live" else None
                continue
            m, start = None, 0
            e = sparts.get(os.path.basename(path)) if key != "live" else side.get("live")
            if isinstance(e, dict) and isinstance(e.get("counts"), dict) and isinstance(e.get("by"), dict):
                ok = (st.st_size == e.get("bytes")) if key != "live" else (
                    e.get("ino") == st.st_ino and 0 <= (e.get("bytes") or 0) <= st.st_size)
                if ok:
                    m = self._meta()
                    m["counts"], m["by"] = dict(e["counts"]), dict(e["by"])
                    m["lines"] = sum(m["counts"].values())
                    m["bytes"] = start = e.get("bytes") or 0
            if m is None:
                m = self._meta()
            if start < st.st_size:
                self._w_count(path, start, m)
            m["bytes"] = st.st_size
            w[key] = m
        self._w = w
        self._w_publish()
        self._w_side_save()

    def _w_keep_start(self, w):
        # [EL-DATA-010] the kept file at a start: a rotation a crash stopped
        # between its link and the new live file (both names one file) is
        # finished; the sizes are the files' (stat only, nothing is read)
        live, old = self._keep_path(), self._keep_path(True)
        try:
            if os.path.exists(old) and os.path.exists(live) and os.path.samefile(old, live):
                self._w_keep_new_live()
        except OSError:
            logging.exception("indx_clog: kept file rotation recovery")
        try:
            os.remove(live + ".new")
        except OSError:
            pass
        for key, p in (("keep_old", old), ("keep_live", live)):
            try:
                w[key] = os.path.getsize(p)
            except OSError:
                w[key] = 0

    def _w_keep_new_live(self):
        new = self._keep_path() + ".new"
        open(new, "w").close()
        os.replace(new, self._keep_path())

    @staticmethod
    def _keep_copy(line, kind=None):
        """[EL-DATA-010] The kept copy of a log line, or None when it is not
        one that must survive a long print: a regular expression on the line's
        start, nothing parsed."""
        mt = RTYPE.match(line)
        t = mt.group(1) if mt else "print"
        if t != "settings" and t != "event":
            return None
        if t == "event":
            if kind is None:
                mk = RKIND.search(line, 0, 400)
                kind = mk.group(1) if mk else "?"
            if kind not in KEEP_KINDS:
                ml = RLEVEL.search(line, 0, 400)
                if ml is None or ml.group(1) not in KEEP_LEVELS or kind in KEEP_SKIP:
                    return None
        if not line.endswith("}"):
            return None
        return line[:-1] + ',"kept":1}'

    def _w_keep(self, w, lines, kind=None):
        # the kept copies of the lines just appended: one write, the size
        # counted, rotated at half the cap (two parts, so the cap holds)
        out = [c for c in (self._keep_copy(x, kind) for x in lines) if c is not None]
        if not out:
            return
        data = "\n".join(out) + "\n"
        try:
            with open(self._keep_path(), "a", newline="\n") as fh:
                fh.write(data)
        except OSError:
            logging.exception("indx_clog: could not write the kept lines")
            return
        w["keep_live"] += len(data.encode("utf-8"))
        if w["keep_live"] > self._keep_cap() // 2:
            self._w_keep_rotate(w)

    def _keep_cap(self):
        return max(KEEP_MIN, self.log_max // KEEP_FRAC)

    def _w_keep_rotate(self, w):
        # the log's rotation, for two files: the live file becomes the older
        # part (the part before it goes), a new empty live file in its place:
        # a hard link first, then the new file; at every step each line is in
        # one of the files and the live file is never missing
        live, old = self._keep_path(), self._keep_path(True)
        try:
            if os.path.exists(old):
                os.remove(old)
            try:
                os.link(live, old)
                self._w_keep_new_live()
            except (OSError, AttributeError, NotImplementedError):
                os.replace(live, old)
                open(live, "a").close()
        except OSError:
            logging.exception("indx_clog: could not rotate the kept file")
            return
        w["keep_old"], w["keep_live"] = w["keep_live"], 0

    def note_print_start(self, ref, at):
        """[EL-DATA-010] The print's start marker (indx_data calls it when a
        print begins and has its ref): one line a print, queued like any
        other, with the ref the print's summary and print lines carry."""
        sv = self.save_vars.allVariables if self.save_vars is not None else {}
        rec = {"type": "event", "v": TELEMETRY_VERSION, "id": sv.get("indx_telemetry_id", ""), "at": round(at),
               "kind": "print_start", "level": "info", "text": "print started", "ref": ref}
        line = json.dumps(rec, separators=(",", ":"), default=str)
        self._log_append([line], "print_start")

    def _w_count(self, path, start, m):
        # a part's lines from start, a line at a time (a regular expression
        # on each, nothing parsed): a part without a sidecar entry, or the
        # live log's lines after the sidecar's size
        try:
            with open(path, "rb") as fh:
                fh.seek(start)
                for raw in fh:
                    self._meta_line(m, raw.decode("utf-8", "replace").rstrip("\n"))
        except OSError:
            logging.exception("indx_clog: could not count the INDX log")

    def _w_publish(self):
        w = self._w
        total = self._meta()
        for k in ("head", "recent", "live"):
            if w[k] is not None:
                self._meta_add(total, w[k])
        self.log_bytes = total["bytes"]
        self.log_counts = total["counts"]
        self._log_cache = self._log_info()

    def _w_append(self, lines, kind=None):
        w = self._w_state()
        if not lines:
            return
        with open(self.log_path, "a", newline="\n") as fh:
            fh.write("\n".join(lines) + "\n")
        m = w["live"]
        for x in lines:
            self._meta_line(m, x, kind)
        w["side_dirty"] = True
        self._w_keep(w, lines, kind)
        if m["bytes"] > LOG_ROTATE_X * self.log_max:
            self._w_rotate()
        elif time.time() - w["side_at"] > LOG_SIDE_EVERY:
            self._w_side_save()
        self._w_publish()

    def _w_new_live(self):
        # an empty live log in place of the one there (atomic: never missing)
        new = self.log_path + ".new"
        open(new, "w").close()
        os.replace(new, self.log_path)

    def _w_rotate(self):
        """[EL-DATA-009] The live log has passed LOG_ROTATE_X times log_max:
        the first time it becomes the head part, each later time the newest
        part, the part before it dropped (its lines counted in w["drop"] by
        kind, for the print line). Hard link first, then a new empty live
        log in its place: at every step each line is in one of the files and
        the live log is never missing. A crash between the link and the new
        log leaves two names on one file, finished at the next start."""
        w = self._w
        make_head = w["head"] is None
        target = self._log_part(0 if make_head else 1)
        live = self.log_path
        if not make_head and w["recent"] is not None:
            gone = w["recent"]
            self._meta_add(w["drop"], gone)
            # the newest settings line was in the dropped part: the print end
            # writes it again
            if gone["counts"].get("settings") and not w["live"]["counts"].get("settings"):
                w["set_gone"] = True
        try:
            if not os.path.exists(live):
                open(live, "a").close()
            if os.path.exists(target):
                os.remove(target)
            try:
                os.link(live, target)
                self._w_new_live()
            except (OSError, AttributeError, NotImplementedError):
                # no hard links on this file system: renamed, a new log at once
                os.replace(live, target)
                open(live, "a").close()
        except OSError:
            logging.exception("indx_clog: could not rotate the INDX log")
            return
        if make_head:
            w["head"] = w["live"]
        else:
            w["recent"] = w["live"]
        w["live"] = self._meta()
        logging.info("indx_clog: INDX log rotated to %s (%d lines dropped so far)", os.path.basename(target),
                     w["drop"]["lines"])
        self._w_side_save()

    def _w_print_start(self):
        w = self._w_state()
        w["cut0"] = {"lines": w["drop"]["lines"], "bytes": w["drop"]["bytes"], "by": dict(w["drop"]["by"])}

    def _w_cut(self):
        # the lines a rotation dropped since the print started, by kind
        w = self._w_state()
        c0 = w["cut0"] or {"lines": 0, "bytes": 0, "by": {}}
        d = w["drop"]
        n = d["lines"] - c0["lines"]
        if n <= 0:
            return None
        by = {k: v - c0["by"].get(k, 0) for k, v in d["by"].items() if v - c0["by"].get(k, 0) > 0}
        return {"lines": n, "bytes": d["bytes"] - c0["bytes"], "by": by}

    def _side_read(self):
        try:
            with open(self._log_side_path()) as fh:
                d = json.load(fh)
            return d if isinstance(d, dict) and d.get("v") == 1 else {}
        except (OSError, ValueError):
            return {}

    def _side_write(self, d):
        path = self._log_side_path()
        tmp = path + ".tmp"
        try:
            with open(tmp, "w") as fh:
                json.dump(d, fh, separators=(",", ":"))
            os.replace(tmp, path)
        except OSError:
            logging.exception("indx_clog: could not write %s", path)

    def _w_side_save(self, merging=None):
        # the sidecar: each part's size and counts as they are on disk now
        # (the live log's file id too, so a log replaced by hand is counted)
        w = self._w
        d = {"v": 1, "parts": {}}
        for key, i in (("head", 0), ("recent", 1)):
            m = w[key]
            if m is not None:
                try:
                    size = os.path.getsize(self._log_part(i))
                except OSError:
                    continue
                d["parts"][os.path.basename(self._log_part(i))] = {"bytes": size, "counts": m["counts"],
                                                                   "by": m["by"]}
        try:
            st = os.stat(self.log_path)
            d["live"] = {"bytes": st.st_size, "ino": st.st_ino, "counts": w["live"]["counts"], "by": w["live"]["by"]}
        except OSError:
            pass
        if merging:
            d["merging"] = merging
        self._side_write(d)
        w["side_at"] = time.time()
        w["side_dirty"] = False

    def _w_clear(self):
        # INDX_SUPPORT_LOG CLEAR=1: every part, the sidecar
        for p in (self._log_part(0), self._log_part(1), self.log_path, self._log_side_path(),
                  self._keep_path(True), self._keep_path(), self._keep_path() + ".new"):
            try:
                os.remove(p)
            except FileNotFoundError:
                pass
        self.last_settings = None
        w = self._w_state()
        w.update(live=self._meta(), head=None, recent=None, set_gone=False, keep_old=0, keep_live=0)
        self._w_publish()

    def _compact_timer(self, eventtime):
        if self._compact_backoff:
            # the last compaction failed or could not shrink it: not every 10 s
            self._compact_backoff = False
            self._compact_wait = eventtime + 600.0
        w = self._w
        if w is not None and w["side_dirty"] and time.time() - w["side_at"] > LOG_SIDE_EVERY:
            self._file_job(self._w_side_tick)
        self._trend_prune(eventtime)
        if self.log_bytes > self.log_max and not self._compact_queued and eventtime >= self._compact_wait:
            it = self.printer.lookup_object("idle_timeout", None)
            busy = it is not None and it.get_status(eventtime).get("state") == "Printing"
            if not busy and self.print_stats is not None:
                busy = self.print_stats.get_status(eventtime).get("state") in ("printing", "paused")
            if not busy:
                self._log_compact()
        return eventtime + 10.0

    def _w_side_tick(self):
        w = self._w_state()
        if w["side_dirty"]:
            self._w_side_save()

    def _names_table(self):
        """[EL-DATA-009] The tool names the log leaves out, longest first:
        a docked tool's name -> its T number, a library tool's and an archived
        tool's -> a neutral word. Built once, built again only when the saved
        variables can name a tool differently: Klipper (and indx_tc_fast)
        replace the saved variables dictionary on every SAVE_VARIABLE; a new
        dictionary is checked on its name keys (t<n>_name, the library and the
        archive, which a save replaces whole, and the count of keys) before
        the table is built again."""
        sv = self.save_vars.allVariables if self.save_vars is not None else {}
        nt = getattr(self, "_nt", None)
        if nt is not None and nt["sv"] is sv:
            return nt["table"]
        db = sv.get("indx_tools_db")
        arc = sv.get("indx_archive")
        arc_tools = arc.get("tools") if isinstance(arc, dict) else None
        extra = nt["extra"] if nt is not None else ()
        sig = (len(sv), tuple(sv.get(k) for k in NAME_KEYS), tuple(sv.get(k) for k in extra))
        if nt is not None and nt["sig"] == sig and nt["db"] is db and nt["arc"] is arc_tools:
            nt["sv"] = sv
            return nt["table"]
        names = {}
        extra = []
        for k, v in sv.items():
            m = re.match(r"^t(\d+)_name$", k)
            if m:
                if k not in NAME_KEYS:
                    extra.append(k)
                if isinstance(v, str) and len(v) > 2:
                    names[v] = "T" + m.group(1)
        for k in (db if isinstance(db, dict) else {}):
            if isinstance(k, str) and len(k) > 2 and k not in names:
                names[k] = "a library tool"
        for k in (arc_tools if isinstance(arc_tools, dict) else {}):
            if isinstance(k, str) and len(k) > 2 and k not in names:
                names[k] = "an archived tool"
        # longest first, so a name inside another name is not split
        table = [(k, names[k]) for k in sorted(names, key=len, reverse=True)]
        extra = tuple(extra)
        self._nt = {"sv": sv, "db": db, "arc": arc_tools, "extra": extra, "table": table,
                    "sig": (len(sv), tuple(sv.get(k) for k in NAME_KEYS), tuple(sv.get(k) for k in extra)),
                    "all": set(v for k, v in sv.items() if re.match(r"^t\d+_name$", k) and isinstance(v, str))
                    | set(k for k in (db if isinstance(db, dict) else {}) if isinstance(k, str))
                    | set(k for k in (arc_tools if isinstance(arc_tools, dict) else {}) if isinstance(k, str))}
        return table

    def _clean_text(self, text):
        # no tool names or file names in the log: a docked tool becomes its T
        # number, a tool in the library or the archive a neutral word
        for k, v in self._names_table():
            if k in text:
                text = text.replace(k, v)
        return scrub_files(text)

    def _trend_prune(self, now):
        # [EL-DATA-009] a wear trend (and its said drifts) of a tool name that
        # is in no dock, the library or the archive goes once it has been
        # missing TREND_GONE_S; a T<n> name (a tool without one) stays
        if self.save_vars is None or not getattr(self, "trends", None):
            return
        self._names_table()
        have = self._nt["all"]
        gone = getattr(self, "_trend_gone", None)
        if gone is None:
            gone = self._trend_gone = {}
        for name in list(self.trends):
            if name in have or re.match(r"^T\d+$", str(name)):
                gone.pop(name, None)
                continue
            t0 = gone.setdefault(name, now)
            if now - t0 >= TREND_GONE_S:
                self.trends.pop(name, None)
                self._trend_forget(name)
                gone.pop(name, None)
                self.trend_dirty = True
        for name in list(gone):
            if name not in self.trends:
                gone.pop(name, None)

    def log_event(self, kind, text, level="info", force=False, **extra):
        """An event line in the INDX log (other INDX modules call this too)."""
        now = time.time()
        text = self._clean_text(str(text or ""))[:300]
        key = (kind, text[:80])
        if not force and now - self.event_said.get(key, 0.0) < EVENT_QUIET:
            return
        self.event_said[key] = now
        if len(self.event_said) > 200:
            self.event_said = {k: v for k, v in self.event_said.items() if now - v < EVENT_QUIET}
        sv = self.save_vars.allVariables if self.save_vars is not None else {}
        rec = {"type": "event", "v": TELEMETRY_VERSION, "id": sv.get("indx_telemetry_id", ""), "at": round(now),
               "kind": kind, "level": level, "text": text,
               "state": self._ps_now().get("state"),
               "tool": self._active()}
        if kind == "error":
            rec.update(self._motion_state())
        rec.update(extra)
        # the records a load cell zero is read or judged by: the temperatures
        # the printer has and the last stall reading, from memory, nothing
        # read for them; never over a field the record set itself
        # [EL-DATA-018]
        if kind in CONTEXT_KINDS:
            for k, v in self._record_context().items():
                rec.setdefault(k, v)
        # every line names the INDX version (read once, then cached) and
        # whether its tool had filament recorded (ld 1, empty 0; none without
        # a tool) [EL-DATA-008]
        if getattr(self, "_ver_cached", None) is None:
            self._ver_cached = self._indx_version()
        rec["ver"] = self._ver_cached
        try:
            t = int(rec.get("tool") if rec.get("tool") is not None else -1)
        except (TypeError, ValueError):
            t = -1
        if t >= 0:
            rec["ld"] = 1 if str(sv.get("t%d_material" % t) or "").strip() else 0
        self._log_append([json.dumps(rec, separators=(",", ":"), default=str)])

    def _context_sources(self):
        """The temperature sensors a record carries, found once from the
        config (names are the user's own, none is assumed): bed_c the bed
        heater; chamber_c the sensor park cooling names, else one whose name
        says chamber; coil_c an INDX sensor on the scanner coil (indx_sensor
        ldc_coil), else one whose name says coil; board_c an INDX sensor on
        the tool board (indx_sensor board), else the MCU sensor of the
        latch's MCU, else one named for a tool board. Absent: left out.
        [EL-DATA-018]"""
        out = []
        pr = self.printer
        try:
            cf = pr.lookup_object("configfile").get_status(None).get("settings", {})
        except Exception:
            cf = {}
        if not isinstance(cf, dict):
            cf = {}
        sensors = []
        for prefix in ("temperature_sensor", "heater_generic"):
            try:
                sensors.extend(pr.lookup_objects(prefix))
            except Exception:
                pass

        def opt(full, name):
            return str((cf.get(full.lower()) or {}).get(name, "")).strip().lower()

        def pick(test):
            for full, obj in sensors:
                if " " in full and test(full, full.split(" ", 1)[1].strip().lower()):
                    return obj
            return None
        bed = pr.lookup_object("heater_bed", None)
        if bed is not None:
            out.append(("bed_c", bed))
        want = ""
        try:
            pk = pr.lookup_object("gcode_macro _INDX_PARK_COOL", None)
            want = str(getattr(pk, "variables", {}).get("sensor") or "").strip().lower()
        except Exception:
            pass
        cham = pick(lambda full, n: n == want) if want else None
        if cham is None:
            cham = pick(lambda full, n: "chamber" in n)
        if cham is not None:
            out.append(("chamber_c", cham))
        coil = pick(lambda full, n: opt(full, "sensor_type") == "indx" and opt(full, "indx_sensor") == "ldc_coil")
        if coil is None:
            coil = pick(lambda full, n: "coil" in n)
        if coil is not None:
            out.append(("coil_c", coil))
        board = pick(lambda full, n: opt(full, "sensor_type") == "indx" and opt(full, "indx_sensor") == "board")
        if board is None:
            mcu = (str((cf.get("tmc_sg_log") or {}).get("trigger_mcu", "")).strip().lower() or "indxmcu")
            board = pick(lambda full, n: opt(full, "sensor_type") == "temperature_mcu" and opt(full, "sensor_mcu") == mcu)
        if board is None:
            board = pick(lambda full, n: any(w in n for w in ("tool_board", "toolboard", "indx_board")))
        if board is not None:
            out.append(("board_c", board))
        return out

    def _record_context(self):
        """bed_c, chamber_c, coil_c, board_c (each when the printer has that
        sensor and it reads a plausible value) and the last stall reading
        of a latch move that stopped on StallGuard: sg (the reading at the
        stop), sg_mean (the mean at speed before it) and sg_s (seconds
        since). At most seven numbers, from statuses already in memory: no
        sensor or driver read, no G-code [EL-DATA-018]"""
        out = {}
        pr = getattr(self, "printer", None)
        if pr is None:
            return out
        try:
            if getattr(self, "_ctx_src", None) is None:
                self._ctx_src = self._context_sources()
            now = pr.get_reactor().monotonic()
            for key, obj in self._ctx_src:
                try:
                    t = obj.get_status(now).get("temperature")
                except Exception:
                    continue
                if isinstance(t, (int, float)) and not isinstance(t, bool) and -40.0 < t < 400.0:
                    out[key] = round(float(t), 1)
            tsl = pr.lookup_object("tmc_sg_log", None)
            st = getattr(tsl, "last_stall", None) if tsl is not None else None
            if isinstance(st, dict) and st.get("sg") is not None:
                out["sg"] = st["sg"]
                if st.get("mean") is not None:
                    out["sg_mean"] = st["mean"]
                if st.get("at") is not None:
                    out["sg_s"] = max(0, int(round(now - st["at"])))
        except Exception:
            logging.exception("INDX log: record context")
        return out

    def _motion_state(self):
        # The motion state at an error, for the support log [EL-CLOG-022]: a "Move out of
        # range" whose end point lies inside the configured axis ranges can
        # only come from the kinematics' runtime limits, the homed axes or
        # the gcode offsets, so they are recorded with it. Every part is read
        # on its own and never raises (this runs in reactor callbacks).
        out = {}

        def r3(v):
            return [round(float(x), 3) for x in v]
        th = self.printer.lookup_object("toolhead", None)
        if th is None:
            return out
        try:
            out["th_pos"] = r3(th.get_position())
        except Exception:
            pass
        try:
            kin = th.get_kinematics()
            lim = getattr(kin, "limits", None)
            if lim is not None:
                out["kin_limits"] = [r3(p) for p in lim]
            st = kin.get_status(self.printer.get_reactor().monotonic())
            out["homed"] = st.get("homed_axes", "")
            out["axis_min"] = r3(st.get("axis_minimum", [])[:3])
            out["axis_max"] = r3(st.get("axis_maximum", [])[:3])
        except Exception:
            pass
        try:
            gm = self.printer.lookup_object("gcode_move", None)
            if gm is not None:
                out["gcode_base"] = r3(gm.base_position[:3])
                out["gcode_last"] = r3(gm.last_position[:3])
        except Exception:
            pass
        return out

    def _indx_version(self):
        # the INDX checkout's commit, read from .git without running git; a
        # beta zip has no .git (the support bundle said "INDX: "), so the
        # VERSION file tools/make_beta_zip.py writes comes first: its first
        # line is the beta's name, the second "commit <hash> (<ref>)"
        try:
            repo = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
            vfile = os.path.join(repo, "VERSION")
            if os.path.exists(vfile):
                with open(vfile, encoding="utf-8") as fh:
                    lines = [ln.strip() for ln in fh.read().splitlines() if ln.strip()]
                if lines:
                    commit = lines[1].split()[1][:9] if len(lines) > 1 and lines[1].startswith("commit ") and len(lines[1].split()) > 1 else ""
                    return ("%s %s" % (lines[0], commit)).strip()[:60]
            with open(os.path.join(repo, ".git", "HEAD")) as fh:
                head = fh.read().strip()
            if not head.startswith("ref: "):
                return head[:9]
            ref = head[5:]
            path = os.path.join(repo, ".git", ref)
            if os.path.exists(path):
                with open(path) as fh:
                    return "%s %s" % (ref.replace("refs/heads/", ""), fh.read().strip()[:9])
            with open(os.path.join(repo, ".git", "packed-refs")) as fh:
                for line in fh:
                    if line.strip().endswith(" " + ref):
                        return "%s %s" % (ref.replace("refs/heads/", ""), line[:9])
        except Exception:
            pass
        return ""

    @staticmethod
    def _slim(r):
        # an older print keeps its totals, not its tables
        if r.get("slim"):
            return
        for t in (r.get("tools") or {}).values():
            f = t.pop("force", None) or {}
            n = sum(b[0] for b in f.values())
            t["force_n"] = n
            t["force_mean"] = round(sum(b[0] * b[1] for b in f.values()) / n, 1) if n else None
            t["force_max"] = max((b[4] for b in f.values()), default=None)
            seats = t.pop("seats", None) or []
            g = [abs(x[0] - (x[1] or 0)) for x in seats if x and x[0] is not None]   # seated minus empty head
            t["seat_n"] = len(seats)
            t["seat_mean"] = round(sum(g) / len(g), 1) if g else None
            t["seat_min"] = min(g, default=None)
            t["seat_fail"] = sum(1 for x in seats if len(x) > 2 and x[2] in (0, False, "0", "False"))
        # the visit rows and per tool tables go; the per tool early and
        # late force, drop times and flow stay [EL-CLOG-023]
        for k in ("visits", "visit_keys", "visits_head", "drop_keys"):
            r.pop(k, None)
        for t in (r.get("tools") or {}).values():
            if isinstance(t, dict):
                t.pop("visit_stats", None)
                # [EL-CLOG-026] the drop record's rows go (the drops and the findings'),
                # its histograms and counts stay
                for k in ("drop_rows", "drop_head", "drop_finds"):
                    t.pop(k, None)
        ch = r.pop("changes", None) or []
        if isinstance(r.get("change_keys"), list):
            # a print line of version 4 [EL-DATA-009]: the rows are lists and
            # some of them; the statistics cover every change
            r.pop("change_keys")
            r.pop("changes_head", None)
            st = (r.get("change_stats") or {}).get("total_s")
            st = st if isinstance(st, list) and len(st) > 4 else None
            r["changes_n"] = r.get("changes_n", len(ch))
            r["change_s_mean"] = st[1] if st else None
            r["change_s_max"] = st[4] if st else None
            r["slim"] = 1
            return
        tt = [c.get("total_s") for c in ch if isinstance(c, dict) and c.get("total_s") is not None]
        r["changes_n"] = len(ch)
        r["change_s_mean"] = round(sum(tt) / len(tt), 2) if tt else None
        r["change_s_max"] = max(tt, default=None)
        r["slim"] = 1

    @staticmethod
    def _rollup(rollups, r):
        # a condensed print summed into its month
        m = time.strftime("%Y-%m", time.gmtime(r.get("end") or r.get("start") or 0))
        g = rollups.get(m)
        if g is None:
            g = rollups[m] = {"type": "rollup", "v": TELEMETRY_VERSION, "id": r.get("id", ""), "month": m, "prints": 0,
                              "results": {}, "hours": 0.0, "tool_changes": 0, "findings": 0, "seat_fail": 0, "mm": {}}
        g["prints"] += 1
        res = r.get("result", "?")
        g["results"][res] = g["results"].get(res, 0) + 1
        g["hours"] = round(g["hours"] + max(0, (r.get("end") or 0) - (r.get("start") or 0)) / 3600.0, 2)
        g["tool_changes"] += r.get("tool_changes") or 0
        # an entry with n stands for n findings of one tool in the print
        g["findings"] += sum((int(f.get("n", 1) or 1) if isinstance(f, dict) else 1) for f in (r.get("findings") or []))
        g["stalls"] = g.get("stalls", 0) + ((r.get("host") or {}).get("stalls") or 0)
        for t in (r.get("tools") or {}).values():
            mat = t.get("material") or "?"
            g["mm"][mat] = round(g["mm"].get(mat, 0.0) + (t.get("mm") or 0.0), 1)
            g["seat_fail"] += t.get("seat_fail") or 0

    def _log_compact(self):
        # in the writer thread, after the appends queued before it
        self._compact_queued = True

        def job():
            try:
                res = self._log_compact_now()
                if res is not None and res > self.log_max:
                    self._compact_backoff = True
            except Exception:
                # a line of an unexpected shape must not take Klipper down
                logging.exception("indx_clog: could not condense the INDX log")
                self._compact_backoff = True
            finally:
                self._compact_queued = False
        self._file_job(job)

    def _log_compact_now(self):
        """[EL-DATA-009] Condenses the log's parts (oldest first) into one
        live log of at most 70 % of log_max, streaming: a line at a time in
        each pass, so the memory is bounded whatever the log's size (the
        largest line, the newest LOG_FULL_PRINTS prints' settings hashes, the
        month sums). The same lines as condensing it whole in memory:
          pass 1  counts the prints, steps, events and settings lines, and
                  which settings the newest full prints name
          pass 2  decides each line (condensed, kept, dropped), the settings
                  lines kept, the size, the month sums already there
          pass 3  (only when still too big) the old condensed prints summed
                  into their month, the size after, what the last resort drops
          pass 4  writes a temporary file, which replaces the log; the parts
                  merged into it go after (a crash between: the sidecar's
                  merging mark finishes it at the next start).
        Returns the new size (None when there was nothing to condense)."""
        files = self._log_files()
        if not files:
            return None
        target = self.log_max * 0.7
        dumps = lambda r: json.dumps(r, separators=(",", ":"), default=str)
        keep_ev = lambda r: r.get("level") in ("error", "stop") or r.get("kind") == "feedback"

        def records():
            for path in files:
                with open(path) as fh:
                    for line in fh:
                        try:
                            r = json.loads(line)
                        except ValueError:
                            continue
                        if isinstance(r, dict):
                            r.setdefault("type", "print")
                            yield r
        # pass 1
        n_pr = n_ok = n_ev = n_evk = n_set = 0
        last_prints = collections.deque(maxlen=LOG_FULL_PRINTS)
        for r in records():
            t = r["type"]
            if t == "print":
                n_pr += 1
                last_prints.append((bool(r.get("slim")), r.get("settings")))
            elif t == "step" and not r.get("errors"):
                n_ok += 1
            elif t == "event":
                if keep_ev(r):
                    n_evk += 1
                else:
                    n_ev += 1
            elif t == "settings":
                n_set += 1
        # the settings the full prints name (the older prints are condensed)
        want = set(h for slim, h in last_prints if not slim)
        del last_prints

        def walk(keep_sets):
            # each record, kept or not, and a settings line's number (pass 2,
            # 3 and 4 decide alike); a print older than the newest
            # LOG_FULL_PRINTS is condensed here
            o = [0, 0, 0, 0, 0]       # prints, steps without errors, events, vital events, settings
            for r in records():
                t = r["type"]
                keep, j = True, None
                if t == "print":
                    if o[0] < n_pr - LOG_FULL_PRINTS:
                        self._slim(r)
                    o[0] += 1
                elif t == "step" and not r.get("errors"):
                    keep = o[1] >= n_ok - LOG_STEPS_OK
                    o[1] += 1
                elif t == "event":
                    if keep_ev(r):
                        keep = o[3] >= n_evk - LOG_EVENTS_ERR
                        o[3] += 1
                    else:
                        keep = o[2] >= n_ev - LOG_EVENTS
                        o[2] += 1
                elif t == "settings":
                    j = o[4]
                    o[4] += 1
                    keep = keep_sets is None or j in keep_sets
                yield r, keep, j
        # pass 2: the settings kept are the newest LOG_SETTINGS of those the
        # full prints name or the newest of all
        sets = collections.deque(maxlen=LOG_SETTINGS)
        total = 0
        rolls = {}
        for r, keep, j in walk(None):
            if j is not None:
                if r.get("hash") in want or j == n_set - 1:
                    sets.append((j, len(dumps(r)) + 1))
                continue
            if not keep:
                continue
            total += len(dumps(r)) + 1
            if r["type"] == "rollup":
                rolls[r["month"]] = r
        keep_sets = set(j for j, sz in sets)
        total += sum(sz for j, sz in sets)
        last_set = n_set - 1 if n_set else None
        del sets

        def vital(r, j):
            return (r["type"] == "rollup" or (j is not None and j == last_set) or (r["type"] == "step" and r.get("errors"))
                    or (r["type"] == "event" and keep_ev(r)))
        # pass 3: still too big, the old condensed prints summed per month
        # (the oldest first, until the size would fit), then what the last
        # resort drops: ordinary lines from the oldest, then vital ones
        step6 = total > target
        rolled = 0
        mode = None
        if step6:
            over = total - target
            body = ordinary = 0
            for r, keep, j in walk(keep_sets):
                if not keep or r["type"] == "rollup":
                    continue
                if r["type"] == "print" and r.get("slim") and over > 0:
                    self._rollup(rolls, r)
                    over -= len(dumps(r)) + 1
                    rolled += 1
                    continue
                sz = len(dumps(r)) + 1
                body += sz
                if not vital(r, j):
                    ordinary += sz
            total2 = body + sum(len(dumps(g)) + 1 for g in rolls.values())
            if total2 > target:
                # 1: dropping old ordinary lines is enough; 2: all of them go
                # and the oldest vital ones after
                mode = (1 if total2 - ordinary <= target else 2, total2, total2 - ordinary)
        # pass 4: a temporary file, then in place of the log
        live = self.log_path
        tmp = live + ".tmp"
        out = self._meta()
        try:
            with open(tmp, "w", newline="\n") as fh:
                def put(r):
                    s = dumps(r)
                    fh.write(s + "\n")
                    k = r.get("kind")
                    self._meta_line(out, s, k if r["type"] == "event" and isinstance(k, str) else None)
                if step6:
                    for m in sorted(rolls):
                        put(rolls[m])
                running = mode[1] if mode else 0
                running2 = mode[2] if mode else 0
                k = 0
                for r, keep, j in walk(keep_sets):
                    if not keep:
                        continue
                    t = r["type"]
                    if step6:
                        if t == "rollup":
                            continue
                        if t == "print" and r.get("slim") and k < rolled:
                            k += 1
                            continue
                    if mode is not None:
                        if not vital(r, j):
                            if mode[0] == 2 or running > target:
                                running -= len(dumps(r)) + 1
                                continue
                        elif mode[0] == 2 and t != "rollup" and j != last_set and running2 > target:
                            running2 -= len(dumps(r)) + 1
                            continue
                    put(r)
            st = os.stat(tmp)
            parts = [os.path.basename(p) for p in files if p != live]
            if parts:
                # the mark that finishes this at the next start if it stops
                # between the replace and the removal of the parts
                self._w_state()
                self._w_side_save(merging={"parts": parts, "ino": st.st_ino})
            os.replace(tmp, live)
            for p in files:
                if p != live:
                    try:
                        os.remove(p)
                    except FileNotFoundError:
                        pass
        except Exception:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise
        w = self._w_state()
        out["bytes"] = st.st_size
        w.update(live=out, head=None, recent=None)
        self._w_publish()
        self._w_side_save()
        logging.info("indx_clog: INDX log condensed to %d bytes", self.log_bytes)
        return self.log_bytes

    def _drop_share_var(self):
        """[EL-CLOG-029] A saved indx_log_share (the sharing setting that is
        gone) leaves memory at start-up; the next save of any variable writes
        the file without it. One look at the saved variables, at start-up
        only; nothing is written here."""
        sv = self.save_vars
        old = getattr(sv, "allVariables", None)
        if not isinstance(old, dict) or SHARE_VAR_GONE not in old:
            return
        # a new dictionary, as every save does: nothing holds the old one
        # in place [EL-PY-032]
        sv.allVariables = {k: v for k, v in old.items() if k != SHARE_VAR_GONE}
        logging.info("indx_clog: dropped %s (the sharing setting is gone); the next save writes the file without it", SHARE_VAR_GONE)

    def _make_install_id(self):
        """The random install id, made once for a variables file. In memory
        from connect on, so that the first line any module logs (some log at
        klippy:ready before _ready here) has it; _ready saves the same value.
        Any save before that writes it too: each one starts from this
        dictionary."""
        sv = self.save_vars
        old = getattr(sv, "allVariables", None)
        if not isinstance(old, dict) or old.get("indx_telemetry_id"):
            return
        self.new_id = uuid.uuid4().hex[:12]
        # a new dictionary, as every save does [EL-PY-032]
        sv.allVariables = dict(old, indx_telemetry_id=self.new_id)

    def _save_install_id(self, eventtime):
        """Save the id made at connect, unless something has put another one in
        its place since. Looked at with the G-code lock held: a script that runs
        until then can be what sets it."""
        gcode, new_id, self.new_id = self.printer.lookup_object("gcode"), self.new_id, None
        with gcode.get_mutex():
            if self.save_vars.allVariables.get("indx_telemetry_id") in (None, "", new_id):
                gcode.run_script_from_command("SAVE_VARIABLE VARIABLE=indx_telemetry_id VALUE='\"%s\"'" % new_id)

    def cmd_INDX_LOG(self, gcmd):
        if gcmd.get("SHARE", None) is not None or gcmd.get("ENABLE", None) is not None:
            # [EL-CLOG-029] the setting is gone: said, nothing saved, and the
            # log's size below as without it
            gcmd.respond_info("INDX_SUPPORT_LOG: there is no sharing setting any more. The log stays on the printer "
                              "and INDX sends it nowhere: download it or a support bundle and send it where you ask for help.")
        flows = gcmd.get("FLOWS", None)
        if flows is not None:
            # [EL-CLOG-023] INDX_PRINT_START's FLOWS=: the slicer's flow ratio per
            # tool (dock), into this print's line. Only during a print; a
            # value that is not a list of numbers is left out, no error
            st = self._ps_now().get("state")
            self.print_flows = parse_flows(flows) if st in ("printing", "paused") else None
            return
        if gcmd.get_int("SETUP_MARK", 0):
            # a setup step marked done by hand (INDX_SETUP_MARK_DONE), or such
            # a mark taken back by the step that ran (src none), so a later
            # problem can be traced to it [EL-SET-074]
            step = str(gcmd.get("STEP", "?"))[:20]
            src = str(gcmd.get("SRC", "hand"))[:10]
            self.log_event("setup_mark", "%s %s" % (step, "marked done by hand" if src == "hand" else "no longer marked"),
                           force=True, step=step, src=src, tool_changes_total=self._tc_count())
            return
        if gcmd.get_int("HEALTH", 0):
            # a health check marked done in the INDX Suite interface: how far each counter had come
            self.log_event("health", "health check done", force=True,
                           since_tc=gcmd.get_int("SINCE_TC", -1), since_h=gcmd.get_float("SINCE_H", -1.0),
                           since_d=gcmd.get_float("SINCE_D", -1.0), due=gcmd.get("DUE", "")[:8],
                           every=[gcmd.get_int("EVERY_TC", 0), gcmd.get_float("EVERY_H", 0.0), gcmd.get_float("EVERY_D", 0.0)],
                           tool_changes_total=self._tc_count())
            gcmd.respond_info("INDX health check recorded in the support log")
            return
        if gcmd.get_int("PICKUP", 0):
            # every pickup's seat check: seat weight, lock force and where the
            # latch stopped, so lock targets and wear come from real pickups;
            # the empty head it weighed against (empty_g, from the park check:
            # empty_park) and, with its own reading, the shift from the last
            # park's (relax_g, relax_s apart): the stick indicator [EL-TC-073]
            ok = gcmd.get_int("OK", 1)
            # the MCU latch stop's records (SHADOW or live) since the last
            # pickup record, when INDX_LC_MCU turned it on (tmc_sg_log)
            more = {}
            tsl = self.printer.lookup_object("tmc_sg_log", None)
            if tsl is not None and hasattr(tsl, "pop_lc_mcu_records"):
                try:
                    recs = tsl.pop_lc_mcu_records()
                except Exception:
                    recs = None
                if recs:
                    more["lc_mcu"] = recs
            # every sensed latch move since the last pickup record, oldest
            # first: [why it stopped, mm/s, MCU stop live, trigger mm, moved
            # mm, longest wait between polls ms, between new load cell
            # readings ms]. A lock that pressed too hard is explained by a
            # late host stop or it is not [EL-TC-103]
            if tsl is not None and hasattr(tsl, "pop_move_records"):
                try:
                    moves = tsl.pop_move_records()
                except Exception:
                    moves = None
                if moves:
                    more["sensed"] = [[m.get("why"), m.get("speed"), m.get("live"), m.get("trig_mm"), m.get("moved_mm"),
                                       m.get("poll_ms"), m.get("lc_ms")] for m in moves]
            # the close after the peel: the hold out of the dock (g against
            # the empty head), the latch position it was read at and whether
            # it was a loading pickup. The latch homing's stop only when this
            # pickup homed the latch, the dock skew only on a dock check's
            # pickups (its in-dock reading); none otherwise [EL-TC-109]
            if gcmd.get_float("HOLD", -99999.0) > -99999.0:
                more["hold_g"] = gcmd.get_float("HOLD")
                more["hold_pos"] = gcmd.get_float("CPOS", -1.0)
                more["loading"] = gcmd.get_int("LOADP", 0)
            # [EL-DATA-008] what the check held it to (out of the dock: pass,
            # confirm, loose; over-force and the close peak's need for an
            # empty tool; the hold's need) and the forces by where they were
            # read: dock_* in the dock (the clamp sense), lock_* out of it
            # (the sensed lock of a tool with filament). Each only where it
            # applies. What the seat check went by since [EL-TC-166]: one
            # floor (FLOOR) against P, the larger of the seat and the hold;
            # the other levels are logged for the data, they decide nothing.
            for key, name in (("FLOOR", "floor_g"), ("P", "p_g"), ("PASS", "pass_g"), ("CONF", "conf_g"), ("LOOSE", "loose_g"), ("OVER", "over_g"),
                              ("PEAK", "peak_g"), ("PEAK_NEED", "peak_need_g"), ("HNEED", "hold_need_g"),
                              ("HSHIFT", "hold_shift_g"),
                              ("DBUILT", "dock_built_g"), ("DPUSH", "dock_push_g"),
                              ("LBUILT", "lock_built_g"), ("LPUSH", "lock_push_g")):
                if gcmd.get(key, None) is not None:
                    more[name] = gcmd.get_float(key)
            for key, name in (("LOOSE_T", "loose_t"), ("LOOSE_HIT", "loose_hit")):
                if gcmd.get(key, None) is not None:
                    more[name] = gcmd.get_int(key)
            if gcmd.get_float("LATCH_STOP", -1.0) >= 0:
                more["latch_stop"] = gcmd.get_float("LATCH_STOP")
            # where the clamp started, mm from the latch stop: logged only,
            # since the pickup position check is gone [EL-TC-167]
            if gcmd.get("ONSET", None) is not None:
                more["onset_mm"] = gcmd.get_float("ONSET")
            if gcmd.get_float("SKEW", -99999.0) > -99999.0:
                more["dock_skew_g"] = gcmd.get_float("SKEW")
            self.log_event("pickup", "T%d %s" % (gcmd.get_int("TOOL", -1), "seated" if ok else "not seated"),
                           level="info" if ok else "error", force=True,
                           tool=gcmd.get_int("TOOL", -1), seat_g=gcmd.get_float("SEAT_G", 0.0),
                           lock_g=gcmd.get_float("LOCK_G", 0.0), lock_pos=gcmd.get_float("LOCK_POS", -1.0),
                           lock_force=gcmd.get_int("LOCK_FORCE", -1), ok=ok, short=gcmd.get_int("SHORT", 0),
                           ambiguous=gcmd.get_int("AMBIGUOUS", 0), fast=gcmd.get_int("FAST", 0),
                           empty_g=(None if gcmd.get_float("EMPTY", -99999.0) <= -99999.0 else gcmd.get_float("EMPTY")),
                           empty_park=gcmd.get_int("EMPTY_PARK", 0),
                           relax_g=(None if gcmd.get_float("RELAX", -99999.0) <= -99999.0 else gcmd.get_float("RELAX")),
                           relax_s=(None if gcmd.get_float("RELAX_S", -1.0) < 0 else gcmd.get_float("RELAX_S")),
                           tool_changes_total=self._tc_count(), **more)
            self._race_history_add(gcmd.get_int("TOOL", -1), ok, gcmd.get_int("SHORT", 0), gcmd.get_int("SEAT_LOW", 0))
            return
        if gcmd.get_int("PARKCOOL", 0):
            # park cooling: what each park's cooling reached, so the
            # defaults (blast time, share, maximum wait, material floors)
            # come from data. mode blast: a fixed blast, no target
            mode = gcmd.get("MODE", "target")[:10]
            self.log_event("park_cool", "T%d %s" % (gcmd.get_int("TOOL", -1), ("blasted %.1f s" % gcmd.get_float("SECS", 0.0)) if mode == "blast" else ("cooled" if gcmd.get_int("OK", 0) else "wait ran out")),
                           force=True, tool=gcmd.get_int("TOOL", -1), material=gcmd.get("MAT", "-")[:20],
                           from_c=gcmd.get_float("FROM", 0.0), target_c=gcmd.get_float("TARGET", 0.0),
                           reached_c=gcmd.get_float("REACHED", 0.0), seconds=gcmd.get_float("SECS", 0.0),
                           ok=gcmd.get_int("OK", 0), chamber_c=gcmd.get_float("CHAMBER", 0.0),
                           where=gcmd.get("WHERE", "dock")[:10], mode=mode, fan_pct=gcmd.get_int("FAN", 100),
                           tool_changes_total=self._tc_count())
            return
        if gcmd.get_int("TIP_PICKUP", 0):
            # the lock after a tip shaping: where the latch ended and whether
            # it met the plug (frozen), the real test of the shaped tip
            frozen = gcmd.get_int("FROZEN", 0)
            self.log_event("tip_pickup", "T%d tip shaped %.1f mm, lock %s" % (
                gcmd.get_int("TOOL", -1), gcmd.get_float("SHAPED", 0.0), "met the plug" if frozen else "passed"),
                level="warning" if frozen else "info", force=True, tool=gcmd.get_int("TOOL", -1),
                shaped_mm=gcmd.get_float("SHAPED", 0.0), lock_end_mm=gcmd.get_float("END", -1.0),
                frozen=frozen, fed_mm=gcmd.get_float("FED", 0.0), tool_changes_total=self._tc_count())
            return
        if gcmd.get_int("TIP_GAP", 0):
            # INDX_TIP_GAP: how far a tip shaped tool's filament moved before
            # it met the plug, against the recorded retraction (development,
            # the margin data of the tip shaping)
            self.log_event("tip_gap", "T%d gap %.2f mm" % (gcmd.get_int("TOOL", -1), gcmd.get_float("GAP", 0.0)),
                           force=True, tool=gcmd.get_int("TOOL", -1), gap_mm=gcmd.get_float("GAP", 0.0),
                           hit=gcmd.get_int("HIT", 0), retracted_mm=gcmd.get_float("RETRACTED", 0.0),
                           temp_c=gcmd.get_float("TEMP", 0.0), tool_changes_total=self._tc_count())
            return
        if gcmd.get_int("HOLD_STOP", 0):
            # the hold after the peel stopped a pickup (out of the dock): the
            # hold, what it needed, the reference it came from (cal 0: the
            # default seat_ref_min_g), where the latch held it [EL-DATA-008].
            # The empty head it was read against and the park's shift, a
            # second reading in the band, the print held [EL-TC-142]
            more = {}
            for key, name in (("SHIFT", "shift_g"), ("ESHIFT", "empty_shift_g"), ("HOLD2", "hold2_g")):
                if gcmd.get(key, None) is not None:
                    more[name] = gcmd.get_float(key)
            if gcmd.get_float("EMPTY", -99999.0) > -99999.0:
                more["empty_g"] = gcmd.get_float("EMPTY")
            for key, name in (("EMPTY_PARK", "empty_park"), ("HELD", "held")):
                if gcmd.get(key, None) is not None:
                    more[name] = gcmd.get_int(key)
            self.log_event("hold_stop", "T%d weak hold after the peel" % gcmd.get_int("TOOL", -1), level="error", force=True,
                           tool=gcmd.get_int("TOOL", -1), hold_g=gcmd.get_float("HOLD", 0.0), need_g=gcmd.get_float("NEED", 0.0),
                           ref_g=gcmd.get_float("REF", 0.0), cal=gcmd.get_int("CAL", 0), hold_pos=gcmd.get_float("CPOS", -1.0),
                           tool_changes_total=self._tc_count(), **more)
            return
        if gcmd.get_int("LATCH_NOSTOP", 0):
            # a park's latch homing in the dock found no stop: the band it
            # ran in, the threshold, what it did not judge, and whether it
            # was the second try after a back-off [EL-TC-143]
            self.log_event("latch_nostop", "T%d latch homing in the dock found no stop%s" % (
                gcmd.get_int("TOOL", -1), " (second try)" if gcmd.get_int("AGAIN", 0) else ""), level="warn", force=True,
                           tool=gcmd.get_int("TOOL", -1), again=gcmd.get_int("AGAIN", 0), moved_mm=gcmd.get_float("MOVED", 0.0),
                           thresh=gcmd.get_float("THRESH", -1.0), band_min=gcmd.get_float("BMIN", -1.0), band_max=gcmd.get_float("BMAX", -1.0),
                           band_mean=gcmd.get_float("BMEAN", -1.0), band_n=gcmd.get_int("BN", 0), slow_n=gcmd.get_int("SLOW", 0),
                           early_n=gcmd.get_int("EARLY", 0), low_n=gcmd.get_int("LOW", 0), tool_changes_total=self._tc_count())
            return
        if gcmd.get_int("LATCH_AGAIN", 0):
            # a park's second latch homing in the dock found a stop: where,
            # the latch travel both searches made up, what the unlock ran
            # short by when that is what they made up, and whether the stop
            # was used (the head is probed after the exit) [EL-TC-148]
            short = gcmd.get_float("SHORT", 0.0)
            self.log_event("latch_again", "T%d second latch homing in the dock: stop %.2f mm in%s%s" % (
                gcmd.get_int("TOOL", -1), gcmd.get_float("STOP", -1.0), (", the unlock %.2f mm short" % short) if short > 0 else "",
                "" if gcmd.get_int("USED", 0) else ", not trusted"), level="warn", force=True,
                           tool=gcmd.get_int("TOOL", -1), stop_mm=gcmd.get_float("STOP", -1.0), first_mm=gcmd.get_float("FIRST", 0.0),
                           total_mm=gcmd.get_float("TOTAL", 0.0), short_mm=short, used=gcmd.get_int("USED", 0),
                           tool_changes_total=self._tc_count())
            return
        if gcmd.get_int("REZERO", 0):
            # the pickup's load cell re-zero (_INDX_PICKUP_CHECK): its move from
            # the last seated zero (base 1) or the calibration (base 0) and the
            # jump that counts as a lost tool [EL-DATA-008]
            self.log_event("rezero", "T%d re-zero %+.0f g" % (gcmd.get_int("TOOL", -1), gcmd.get_float("G", 0.0)), force=True,
                           tool=gcmd.get_int("TOOL", -1), rz_g=gcmd.get_float("G", 0.0), limit_g=gcmd.get_float("LIMIT", 0.0),
                           base=gcmd.get_int("BASE", 0), weak=gcmd.get_int("WEAK", 0))
            return
        if gcmd.get_int("HOME_SEAT", 0):
            # every seat read of G28 (and of a tool change or park with Z not
            # homed) that had a reading: the force, the level and what it
            # read as (ok 1 seated against every zero used) [EL-DATA-008];
            # against a recent park's empty head: the reading against the
            # calibration, that zero and its age [EL-HOM-044]; strict 1 when
            # that zero only made it stricter (a tool recorded), forced 1
            # when it turned a pass into the push test [EL-HOM-048]; the
            # lock mark as it stood (lock_short saved, the mark's short and
            # cleared, lock_pos). The text says what the read found, never
            # "passed" for a read that stops (OK= absent: a macro before
            # this one, which logged passes only)
            tool = gcmd.get_int("TOOL", -1)
            ok = gcmd.get_int("OK", 1)
            forced = gcmd.get_int("FORCED", 0)
            more = {"ok": ok}
            if gcmd.get("ZERO", None) is not None:
                more.update({"cal_g": gcmd.get_float("CAL", 0.0), "zero_g": gcmd.get_float("ZERO", 0.0),
                             "zero_s": gcmd.get_float("ZERO_S", 0.0)})
                if gcmd.get_int("STRICT", 0):
                    more["strict"] = 1
            if forced:
                more["forced"] = 1
            if gcmd.get("LSHORT", None) is not None:
                more.update({"lock_short": gcmd.get_int("LSHORT", 0), "mark_short": gcmd.get_int("MSHORT", 0),
                             "mark_cleared": gcmd.get_int("MCLEARED", 0), "lock_pos": gcmd.get_float("LPOS", -1.0)})
            if tool < 0:
                text = "G28 seat read: like a tool held, no tool recorded" if ok else "G28 seat read: empty head"
            elif forced:
                text = "G28 seat read: T%d seated against the calibration, not against the park's empty head (push test next)" % tool
            else:
                text = ("G28 seat read: T%d seated" % tool) if ok else ("G28 seat read: T%d under the seated level (push test next)" % tool)
            self.log_event("home_seat", text, level="warning" if (tool < 0 and ok) else "info", force=True,
                           tool=tool, seat_g=gcmd.get_float("G", 0.0), min_g=gcmd.get_float("MIN", 0.0), **more)
            return
        if gcmd.get_int("CONFIRM_EMPTY", 0):
            # INDX_CONFIRM_EMPTY used by a seat check: what the load cell read
            # against the calibration and how old the confirm was. A person's
            # word stood in for the weight once [EL-HOM-049]
            self.log_event("confirm_empty", "head confirmed empty by hand for one seat check", level="warning", force=True,
                           tool=-1, seat_g=gcmd.get_float("G", 0.0), age_s=gcmd.get_float("AGE", 0.0))
            return
        if gcmd.get_int("LCW", 0):
            # a weight calibration (INDX_CAL_LOADCELL_WEIGHT): the weight, every
            # cycle's change and empty flip, the result and the seat weights it
            # rescales [EL-CLOG-020]; the result's verdict and the limits it
            # was judged against (cycles used, spread %, flip g, change) [EL-DATA-008]
            judged = {}
            if gcmd.get("OK", None) is not None:
                judged = {"ok": gcmd.get_int("OK", 0), "used_min": gcmd.get_int("USED_MIN", 2),
                          "spread_max": gcmd.get_float("SPREAD_MAX", 0.0), "flip_max_g": gcmd.get_float("FLIP_MAX", 0.0),
                          "chg_max": gcmd.get_float("CHG_MAX", 0.0)}
            self.log_event("lc_weight", "load cell weight calibration", force=True,
                           grams=gcmd.get_float("GRAMS", 0.0), cpg_old=gcmd.get_float("CPG_OLD", 0.0),
                           cpg_new=gcmd.get_float("CPG_NEW", 0.0), deltas=gcmd.get("DELTAS", "")[:200],
                           flips=gcmd.get("FLIPS", "")[:200], used=gcmd.get_int("USED", 0),
                           spread_pct=gcmd.get_float("SPREAD", 0.0), saved=gcmd.get_int("SAVED", 0),
                           seats=gcmd.get("SEATS", "")[:200], tool_changes_total=self._tc_count(), **judged)
            return
        if gcmd.get_int("LCP", 0):
            # [EL-LC-008] a new load cell calibration's plausibility verdict
            # (_INDX_LC_PLAUSIBLE_LOG): the route, the counts per gram in use
            # and the new one, their ratio, the verdict (ok, far: beyond the
            # limit from the one in use, range: a first one outside the range
            # measured across printers), the limits and the answer
            verdict = gcmd.get("VERDICT", "ok")[:10]
            # [EL-LC-009] weak: the lock hardly moved the load cell, nothing
            # was calibrated; pct is its change in % of the sensor's range
            more = {"pct": gcmd.get_float("PCT", 0.0)} if verdict == "weak" else {}
            # [EL-LC-010] a refinement's temperatures where the printer has
            # them (bed, the park cooling's chamber sensor, the latch driver)
            # and cold 1 when it was taken on a cold printer; verdict cold: a
            # change over cold_change then
            for key, name in (("BED", "bed_c"), ("CHAMBER", "chamber_c"), ("DRV", "drv_c")):
                val = gcmd.get_float(key, None)
                if val is not None:
                    more[name] = round(val, 1)
            if gcmd.get_int("COLD", 0):
                more["cold"] = 1
            self.log_event("lc_plausible", "load cell calibration %s: %s, %s" % (
                gcmd.get("ROUTE", "-")[:10], verdict, gcmd.get("CHOICE", "auto")[:10]),
                level="info" if verdict == "ok" else "warning", force=True, **more,
                route=gcmd.get("ROUTE", "-")[:10], cpg_old=gcmd.get_float("CPG_OLD", 0.0),
                cpg_new=gcmd.get_float("CPG_NEW", 0.0), ratio=gcmd.get_float("RATIO", 0.0),
                verdict=verdict, choice=gcmd.get("CHOICE", "auto")[:10], est=gcmd.get_int("EST", 0),
                limit=gcmd.get_float("LIMIT", 0.0), lo=gcmd.get_float("LO", 0.0), hi=gcmd.get_float("HI", 0.0),
                tool_changes_total=self._tc_count())
            return
        if gcmd.get_int("CAM_XY", 0):
            # [EL-CAL-022] an automatic camera XY run in the INDX Suite interface: per
            # tool pass, check (its own check failed) or aside (no nozzle
            # found, left for the person), the reference tool and its drift
            # (mm, first to last visit), how many run-level checks failed and
            # whether the run's results were saved. One line per run
            res = gcmd.get("RES", "")[:120]
            self.log_event("cam_xy", "camera XY run: %s" % (res or "none"), force=True,
                           ref=gcmd.get_int("REF", -1), one=gcmd.get_int("ONE", 0),
                           drift_mm=gcmd.get_float("DRIFT", 0.0), runfail=gcmd.get_int("RUNFAIL", 0),
                           saved=gcmd.get_int("SAVED", 0), res=res)
            return
        if gcmd.get_int("HOT_CLEAN", 0):
            # [EL-DATA-013] a hot clean's verdict for one tool (INDX_HOT_CLEAN,
            # INDX_CAL_CLEAN), passing or not, so its target and the settle
            # rules come from real runs: done 1 clean, 2 settled, 0 neither;
            # judged 0 while its taps still read the bed lower than Z0
            # (low_bed_mm). The first tap, every pass's cold Z check (at most
            # HOT_CLEAN_CHECKS, one per pass), the hot tap and the growth, mm
            # against the expected contact; a value the run did not reach
            # (its 99 / -1) is left out. One line per tool and run
            done = gcmd.get_int("DONE", 0)
            judged = gcmd.get_int("JUDGED", 1)
            rel = gcmd.get_int("RELATIVE", 0)
            n = gcmd.get_int("PASSES", 0)
            checks = parse_floats(gcmd.get("CHECKS", ""), HOT_CLEAN_CHECKS)
            hot = gcmd.get_float("HOT", 99.0)
            low = gcmd.get_float("LOW", 99.0)
            growth = gcmd.get_float("GROWTH", -1.0)
            if not judged:
                verdict = "not judged (the bed read lower than Z0)"
            else:
                verdict = {1: "clean", 2: "settled"}.get(done, "not clean")
            more = {}
            if hot < 90:
                more["hot_mm"] = hot
            if low < 90:
                more["low_mm"] = low
            if growth >= 0:
                more["growth_mm"] = growth
                more["growth_raw_mm"] = gcmd.get_float("GROWTH_RAW", 0.0)
            if not judged:
                more["low_bed_mm"] = gcmd.get_float("LOW_BED", 0.0)
            self.log_event("hot_clean", "T%d %s after %d pass%s%s" % (
                gcmd.get_int("TOOL", -1), verdict, n, "" if n == 1 else "es", " (setup)" if rel else ""),
                force=True, tool=gcmd.get_int("TOOL", -1), done=done, judged=judged,
                first_mm=gcmd.get_float("FIRST", 0.0), checks_mm=checks, target_mm=gcmd.get_float("TARGET", 0.0),
                relative=rel, passes=n, pass_max=gcmd.get_int("PASS_MAX", 0), rehomed=gcmd.get_int("REHOMED", 0),
                **more)
            return
        if gcmd.get_int("PRIME_FLOW", 0):
            # [EL-DATA-013] a PRIME_CLEAN flow check, passing or not: the
            # peak of every try (g, at most 12), the idle noise (the same
            # reading with the extruder still before the first try), the
            # resting force, the feed it took and the verdict, with the
            # tool's material and nozzle as saved. One line per check
            try:
                peaks = [round(float(v), 1) for v in str(gcmd.get("PEAKS", "")).split(",")
                         if v.strip() not in ("", "none")][:12]
            except ValueError:
                peaks = []
            tool = gcmd.get_int("TOOL", -1)
            sv = self.save_vars.allVariables if self.save_vars is not None else {}
            self.log_event("prime_flow", "T%d flow check %s after %d tr%s" % (
                tool, "passed" if gcmd.get_int("OK", 0) else "failed", len(peaks), "y" if len(peaks) == 1 else "ies"),
                force=True, tool=tool, ok=gcmd.get_int("OK", 0), peaks_g=peaks,
                idle_g=gcmd.get_float("IDLE", 0.0), rest_g=gcmd.get_float("REST", 0.0),
                fed_mm=gcmd.get_float("FED", 0.0), material=str(sv.get("t%d_material" % tool) or "")[:20],
                nozzle=str(sv.get("t%d_nozzle" % tool) or "")[:12], cht=1 if sv.get("t%d_cht" % tool) else 0)
            return
        if gcmd.get_int("PRIME_LOW", 0):
            # [EL-PRI-076] a purge lane that read more than 0.5 mm lower than
            # Z0 says, and the tap beside the Z homing spot that tells a low
            # lane from a wrong Z0 (_PRIME_HOME_TAP_JUDGE), whatever was
            # decided, so the limits come from real ones: the taps in mm
            # against the expected contact (second: the wipe tap, or the line
            # start for a tool that is only primed; left out when the coast
            # tap alone was under max_mm), the mesh's Z at the extra tap and
            # the limits in force. One line per such tap
            tool = gcmd.get_int("TOOL", -1)
            verdict = str(gcmd.get("VERDICT", "?"))[:10]
            coast, home = gcmd.get_float("COAST", 0.0), gcmd.get_float("HOME", 0.0)
            more = {}
            if gcmd.get("SECOND", None) is not None:
                more["second_mm"] = gcmd.get_float("SECOND")
            self.log_event("prime_low", "T%d purge lane %+.2f mm, beside the Z homing spot %+.2f mm: %s" % (
                tool, coast, home, {"follow": "the lane is low, followed", "zero": "Z homed wrong, stopped",
                                    "lane": "the lane is too low, stopped", "high": "high there, stopped",
                                    "unusable": "tap not usable, stopped"}.get(verdict, verdict)),
                force=True, tool=tool, one=gcmd.get_int("ONE", 0), coast_mm=coast, home_mm=home,
                good=gcmd.get_int("GOOD", 0), mesh_mm=gcmd.get_float("MESH", 0.0), ok_mm=gcmd.get_float("OK_MM", 0.0),
                max_mm=gcmd.get_float("MAX_MM", 0.0), verdict=verdict, **more)
            return
        if gcmd.get_int("FIL_MEASURE", 0):
            # [EL-DATA-013] a filament measurement (LOAD_FILAMENT MEASURE=1):
            # the material it measured (mat_src: type when TYPE= named it,
            # recorded from the tool's record, none: CUSTOM), the heat capacity
            # and density as applied (read back from the live heater model;
            # left out with applied 0 when it could not be read) and the load
            # temperature. One line per measurement
            applied = gcmd.get_int("APPLIED", 0)
            mat = str(gcmd.get("MAT", "CUSTOM"))[:20]
            more = {}
            if applied and gcmd.get_float("HC", -1.0) >= 0:
                more["fil_hc"] = gcmd.get_float("HC")
            if applied and gcmd.get_float("DENSITY", -1.0) >= 0:
                more["fil_density"] = gcmd.get_float("DENSITY")
            if "fil_hc" in more and "fil_density" in more:
                more["fil_dhc"] = round(more["fil_hc"] * more["fil_density"], 4)
            # rejected: outside the plausible range, not saved [EL-HEAT-017]
            if gcmd.get_int("REJECTED", 0):
                more["rejected"] = 1
            self.log_event("fil_measure", "T%d %s measured%s%s" % (
                gcmd.get_int("TOOL", -1), mat, (", heat capacity %.3f J/g/K applied" % more["fil_hc"]) if "fil_hc" in more else ", not read back",
                ", rejected as implausible" if more.get("rejected") else ""),
                force=True, tool=gcmd.get_int("TOOL", -1), material=mat, mat_src=str(gcmd.get("MAT_SRC", "none"))[:10],
                temp_c=gcmd.get_float("TEMP", 0.0), applied=applied, tool_changes_total=self._tc_count(), **more)
            return
        if gcmd.get_int("TROUBLE", 0):
            # a troubleshooting session in the INDX Suite interface: the problem, the steps
            # tried with their outcome (r run, t ticked, y/n answered, g/b a
            # good/bad measurement), the step that fixed it
            self.log_event("trouble", gcmd.get("SYM", "?")[:20], force=True,
                           tool=gcmd.get_int("TOOL", -1), tried=gcmd.get("TRIED", "")[:200],
                           fixed=gcmd.get_int("FIXED", -1), result=gcmd.get("RESULT", "open")[:10],
                           minutes=gcmd.get_int("MINUTES", 0))
            gcmd.respond_info("INDX troubleshooting recorded in the support log")
            sym, res = gcmd.get("SYM", "?")[:20], gcmd.get("RESULT", "open")[:10]
            self._fb_context("trouble", "trouble " + sym, "Troubleshooting in the INDX Suite interface: %s, %s." % (
                sym, {"solved": "solved", "ticket": "a support ticket prepared"}.get(res, "not solved yet")),
                {"trouble": sym, "result": res})
            return
        i = self._log_info()
        if gcmd.get_int("CLEAR", 0) or gcmd.get_int("DELETE", 0):
            # every part, in the writer thread after the lines queued before
            self._file_job(self._w_clear)
            i = dict(i, bytes=0, counts={}, parts=[], kept=0)
        c = i["counts"]
        parts = i.get("parts") or []
        gcmd.respond_info("INDX log: %d print%s, %d setup step%s, %d event%s, %d of %d kB in logs/%s%s." % (
            c.get("print", 0), "" if c.get("print", 0) == 1 else "s", c.get("step", 0), "" if c.get("step", 0) == 1 else "s",
            c.get("event", 0), "" if c.get("event", 0) == 1 else "s", round(i["bytes"] / 1024.0), i["max"] // 1024,
            i["file"], (" and %s (a long print's log, joined again once the printer is idle)" % ", ".join(parts))
            if parts else "") + (
            (" Copies of errors, stops and print starts: %d kB in logs/%s (kept past a long print's rotation, cleared with the log)." % (
                round(i["kept"] / 1024.0), os.path.basename(self._keep_path()))) if i.get("kept") else ""))

    def _ps_now(self):
        """print_stats' status at the time now, {} without one. Its get_status
        keeps the time before the first extrusion from the time it is given:
        with 0.0 the print's own time (print_duration) came out too long by
        the time the host has been up. Never call it with 0.0 [EL-PY-044]."""
        ps = self.print_stats
        return ps.get_status(self.printer.get_reactor().monotonic()) if ps is not None else {}

    # ---- nozzle taps: hot cleaning and hand steps ----
    def _tap_clear(self):
        self.tap_raw_said = getattr(self, "tap_raw_said", False)
        self.tap_ring = collections.deque()     # (print time, force) for the baseline
        self.tap_exc = None                     # the contact being followed
        self.tap_taps = []                      # start times of the taps so far
        self.tap_quiet_from = None              # end of the last contact
        self.tap_hold = 0.0                     # nothing counts before this print time

    def _tap_say(self, text):
        gcode = self.printer.lookup_object("gcode")
        self.printer.get_reactor().register_callback(lambda e: gcode.respond_info(text))

    def _tap_stop(self, why):
        if not self.tap_armed:
            return
        self.tap_armed = False
        logging.info("indx_clog: tap watch off: %s", why)
        self._tap_say("INDX > Tap watch off: %s. %s" % (why, "INDX_CLEAN_NEXT and INDX_CLEAN_DONE still work."
                                                        if self.tap_mode == "clean" else "The dialog's buttons still work."))

    def _tap_error(self, *args):
        # any gcode error turns the watch off (an action of its own: _tap_run)
        if self.tap_armed and not self.tap_busy:
            self._tap_stop("after a gcode error")

    def _tap_batch(self, data):
        c = self.tap_cfg
        if self._ps_now().get("state") in ("printing", "paused"):
            return self._tap_stop("a print is running")
        if self.tap_mode == "confirm" and time.time() - self.tap_since > TAP_CONFIRM_S:
            return self._tap_stop("no taps for 10 min")
        if self._active() != self.tap_tool:
            return self._tap_stop("the tool on the head changed")
        th = self.printer.lookup_object("toolhead")
        if max(abs(a - b) for a, b in zip(th.get_position()[:3], self.tap_pos)) > 0.5:
            return self._tap_stop("the head moved")
        if hasattr(th, "check_busy"):
            ptime, est, empty = th.check_busy(self.printer.get_reactor().monotonic())
            if ptime > est or not empty:
                # moves running or queued (a dwell too): nothing counts until 0.3 s after
                self.tap_hold = max(self.tap_hold, ptime + 0.3)
                self.tap_exc = None
                self.tap_taps = []
        ring = self.tap_ring
        rows = []
        for row in data:
            g = self._tap_force(row)
            if g is None:
                continue
            rows.append((row[0], g))
            ring.append((row[0], g))
        if not ring:
            return
        while ring[-1][0] - ring[0][0] > c["base_s"]:
            ring.popleft()
        if ring[-1][0] - ring[0][0] < 0.5:
            return
        f = [r[1] for r in ring]
        base = float(numpy.median(f)) if numpy is not None else sorted(f)[len(f) // 2]
        for pt, g in rows:
            self._tap_sample(pt, abs(g - base))

    def _tap_force(self, row):
        # rows are [time, grams, sum counts, tare counts, ...]; grams is None
        # until the cell is calibrated: then raw counts over a provisional
        # counts per gram (a tap is a relative jump) [EL-CLOG-015]
        g = row[1]
        if g is not None:
            return g
        try:
            raw = (row[2] - (row[3] or 0)) / TAP_CPG_PROVISIONAL
        except (TypeError, IndexError):
            return None
        if not self.tap_raw_said:
            self.tap_raw_said = True
            logging.info("indx_clog: tap watch on raw counts (load cell not calibrated), %.0f counts per gram assumed" % TAP_CPG_PROVISIONAL)
        return raw

    def _tap_sample(self, pt, d):
        c = self.tap_cfg
        if pt < self.tap_hold:
            self.tap_quiet_from = None
            return
        if self.tap_quiet_from is None:
            self.tap_quiet_from = pt
        e = self.tap_exc
        if d >= c["noise_g"]:
            if e is None:
                e = self.tap_exc = {"t0": pt, "peak": d, "long": False}
            e["t1"] = pt
            e["peak"] = max(e["peak"], d)
            if not e["long"] and pt - e["t0"] > c["width_ms"] / 1000.0:
                e["long"] = True           # brushing, wiping, a press: no pattern
                self.tap_taps = []
            return
        if e is not None:
            if pt - e["t1"] >= TAP_SETTLE:
                self.tap_exc = None
                self._tap_end(e)
        elif self.tap_taps and pt - self.tap_quiet_from >= c["after_s"]:
            self._tap_decide()

    def _tap_end(self, e):
        c = self.tap_cfg
        width = e["t1"] - e["t0"]
        quiet = e["t0"] - self.tap_quiet_from
        if e["long"] or width > c["width_ms"] / 1000.0:
            kind = "long"
            self.tap_taps = []
            self.tap_quiet_from = e["t1"]
        elif e["peak"] < c["threshold_g"]:
            # a light touch, or the load cell ringing after a tap: changes
            # nothing [EL-CLOG-005]
            kind = "small"
        else:
            self.tap_quiet_from = e["t1"]
            taps = self.tap_taps
            gap = e["t0"] - taps[-1] if taps else 0.0
            if taps and c["gap_min_ms"] / 1000.0 <= gap <= c["gap_max_ms"] / 1000.0:
                taps.append(e["t0"])
                kind = "tap"
            else:
                # out of rhythm, or the first: a new count starts here
                self.tap_taps = [e["t0"]]
                kind = "tap" if quiet >= c["quiet_s"] else "restart"
        row = {"at": round(time.time(), 2), "t": round(e["t0"], 3), "kind": kind, "peak_g": int(round(e["peak"])),
               "width_ms": int(round(width * 1000)), "quiet_s": round(quiet, 2), "n": len(self.tap_taps)}
        self.tap_log = (self.tap_log + [row])[-TAP_KEEP:]
        logging.debug("indx_clog: nozzle contact %s", row)

    def _tap_decide(self):
        n = len(self.tap_taps)
        self.tap_taps = []
        act = n in ((2, 3, 4) if self.tap_mode == "clean" else (3,)) and not self.tap_busy
        self.tap_last = {"at": round(time.time(), 1), "count": n, "mode": self.tap_mode, "acted": act}
        logging.debug("indx_clog: %d nozzle tap(s), %s, %s", n, self.tap_mode, "acted on" if act else "ignored")
        if not act:
            return
        logging.info("indx_clog: %d nozzle taps (%s)", n, self.tap_mode)
        self.tap_busy = True
        if self.tap_mode == "confirm":
            self.tap_armed = False
            script = '_INDX_TAP_ACK COUNT=3 MSG="3 taps: confirmed"\n_INDX_PROMPT_END\n' + self.tap_cmd
        else:
            script = "_INDX_CLEAN_TAP COUNT=%d" % n
        # never from the sample callback: the reactor runs it as a gcode script
        self.printer.get_reactor().register_callback(lambda e: self._tap_run(script))

    def _sensor_trigger(self, eventtime, triggered):
        # metal held over the inductive XY sensor while a hand step waits
        # (confirm mode): the same as 3 taps. Only a change to triggered
        # counts, at least 0.5 s after the watch was armed
        if not (triggered and self.tap_armed and self.tap_mode == "confirm") or self.tap_busy:
            return
        if time.time() - self.tap_since < 0.5:
            return
        logging.info("indx_clog: XY sensor triggered: confirmed")
        self.tap_last = {"at": round(time.time(), 1), "count": 0, "mode": "sensor", "acted": True}
        self.tap_busy = True
        self.tap_armed = False
        script = '_INDX_TAP_ACK COUNT=1 MSG="XY sensor: confirmed"\n_INDX_PROMPT_END\n' + self.tap_cmd
        self.printer.get_reactor().register_callback(lambda e: self._tap_run(script))

    def _tap_run(self, script):
        try:
            self.printer.lookup_object("gcode").run_script(script)
        except Exception:
            # the error itself is already on the console
            if self.tap_armed:
                self.tap_armed = False
                self._tap_say("INDX > Tap watch off after the error.")
        finally:
            self.tap_busy = False

    def _tap_status(self):
        return dict(self.tap_cfg, available=self.lc is not None, armed=self.tap_armed, mode=self.tap_mode,
                    sensor=bool(getattr(self, "sensor_confirm", False)),
                    busy=self.tap_busy, count=len(self.tap_taps), taps=list(self.tap_log), last=self.tap_last)

    def _tap_report(self, gcmd):
        c = self.tap_cfg
        lines = ["INDX tap watch: %s%s. A tap: over %.0f g (noise band %.0f g), under %.0f ms. Taps %.0f to %.0f ms apart, "
                 "%.1f s quiet before, %.1f s after." % (
                     ("on (%s)" % self.tap_mode) if self.tap_armed else "off", ", an action is running" if self.tap_busy else "",
                     c["threshold_g"], c["noise_g"], c["width_ms"], c["gap_min_ms"], c["gap_max_ms"], c["quiet_s"], c["after_s"])]
        if self.lc is None:
            lines.append("No load cell stream: taps cannot be read.")
        for r in self.tap_log[-8:]:
            lines.append("  %s: %d g, %d ms, %.2f s quiet before (taps so far %d)" % (
                r["kind"], r["peak_g"], r["width_ms"], r["quiet_s"], r["n"]))
        if self.tap_last:
            lines.append("Last pattern: %d tap%s, %s" % (self.tap_last["count"], "" if self.tap_last["count"] == 1 else "s",
                                                         "acted on" if self.tap_last["acted"] else "ignored"))
        gcmd.respond_info("\n".join(lines))

    def cmd_INDX_TAP_WATCH(self, gcmd):
        en = gcmd.get_int("ENABLE", None, minval=0, maxval=1)
        if en == 1:
            if self.lc is None:
                raise gcmd.error("INDX_TAP_WATCH: no load cell stream (%s): taps cannot be read" % self.lc_name)
            mode = gcmd.get("MODE", "clean").lower()
            cmd = gcmd.get("CMD", "").strip()
            if mode not in ("clean", "confirm") or (mode == "confirm" and not cmd):
                raise gcmd.error("INDX_TAP_WATCH: MODE=clean, or MODE=confirm with CMD=\"<command>\"")
            self.tap_pos = list(self.printer.lookup_object("toolhead").get_position()[:3])
            self.tap_tool = self._active()
            self.tap_mode, self.tap_cmd = mode, (cmd if mode == "confirm" else "")
            self.tap_since = time.time()
            self._tap_clear()
            self.tap_armed = True
        elif en == 0:
            self.tap_armed = False
        if en is None or not gcmd.get_int("QUIET", 0):
            self._tap_report(gcmd)

    def cmd_INDX_TAP_SET(self, gcmd):
        new = dict(self.tap_cfg)
        for p, k in TAP_SET.items():
            v = gcmd.get_float(p, None, minval=0.0)
            if v is not None:
                new[k] = v
        if new["noise_g"] >= new["threshold_g"] or new["gap_min_ms"] >= new["gap_max_ms"] or new["width_ms"] <= 0:
            raise gcmd.error("INDX_TAP_SET: NOISE must be under THRESHOLD, GAP_MIN under GAP_MAX, WIDTH over 0")
        self.tap_cfg = new
        self._tap_report(gcmd)

    # ---- the print start bed soak ----
    def _soak_status(self):
        s = self.soak
        left = max(0, int(math.ceil(s["until"] - time.time())))
        # a soak cut short by an error has no END: it lapses a minute after its end
        active = s["active"] and time.time() < s["until"] + 60
        return {"active": bool(active), "skip": bool(s["skip"]), "left": left if active else 0}

    def _soak_skip(self):
        was = self._soak_status()["active"] and not self.soak["skip"]
        self.soak["skip"] = True
        if was:
            self.printer.lookup_object("gcode").respond_info("INDX > Print start: bed soak skipped")
        return was

    def _ep_soak_skip(self, web_request):
        # webhooks run in the reactor, not behind the gcode mutex: this works
        # while INDX_PRINT_START is soaking
        was = self._soak_skip()
        web_request.send({"skipped": was, "soak": self._soak_status()})

    def cmd_INDX_SOAK_STATE(self, gcmd):
        if gcmd.get_int("START", 0):
            self.soak = {"active": True, "skip": False,
                         "until": time.time() + gcmd.get_float("SECONDS", 0.0, minval=0.0)}
        if gcmd.get_int("SKIP", 0) and not self._soak_skip():
            gcmd.respond_info("INDX > No bed soak is running. A typed INDX_SOAK_SKIP waits until a running print "
                              "start has finished: use Skip soak in the INDX Suite interface, or POST /server/indx/soak/skip.")
        if gcmd.get_int("END", 0):
            self.soak["active"] = False

    # ---- feedback questions after a print (beta) ----
    def _fb_enabled(self):
        m = self.printer.lookup_object("gcode_macro _INDX_FEEDBACK", None)
        if m is None:
            return False            # older macros: no dialog to show
        return m.variables.get("enabled", True) not in (False, 0, "0", "False", "false")

    def _fb_clean(self, text, n=300):
        # what the log may keep of a message or a note
        text = self._clean_text(str(text or ""))
        text = HOME_PATH.sub("~", NET_VALUE.sub("<net>", EMAIL.sub("<email>", text)))
        return " ".join(text.split())[:n]

    @staticmethod
    def _fb_safe(text):
        # a dialog line carries no quotes, |, #, ; or the like
        return " ".join(PROMPT_BAD.sub(" ", str(text or "")).split())

    @staticmethod
    def _fb_dur(s):
        s = int(s or 0)
        if s < 60:
            return "%d s" % s
        h, m = s // 3600, s % 3600 // 60
        return ("%d h %d min" % (h, m)) if h else ("%d min" % m)

    def _fb_status(self):
        f = self.fb
        if f is None:
            return {}
        return {"ref": f["ref"], "end": f["end"], "text": f["text"], "file": f["file"],
                "asked": f["asked"], "answered": f["answered"]}

    def _fb_new(self, ref, end, text, ctx, file="", quiet=FB_QUIET):
        # the file name is shown in the dialog, never written to the log
        self.fb = {"ref": ref, "end": end, "text": self._fb_safe(text)[:400],
                   "file": self._fb_safe(os.path.basename(file or ""))[:80], "ctx": ctx,
                   "asked": False, "answered": False, "hand": False, "at": time.time(), "quiet": quiet}
        self.fb_quiet = None

    def _fb_general(self):
        self._fb_new("h%d" % time.time(), "general", "Anything about INDX: what worked, what got in the way.", {})

    def _fb_print_start(self, st):
        self.fb_print = {"start": time.time(), "tc0": self._tc_count(), "pauses": 0, "errors": 0, "error": "",
                         "stops": 0, "stop": "", "file": st.get("filename", "") or ""}
        self.fb = None              # a new print: the last one is not asked about any more

    def _fb_end(self, end, st):
        # a print ended: its questions wait for an idle moment
        p = self.fb_print or {"start": time.time(), "tc0": None, "pauses": 0, "errors": 0, "error": "",
                              "stops": 0, "stop": "", "file": ""}
        self.fb_print = None
        tc = self._tc_count()
        # print_duration can run past total_duration: never more than the
        # wall clock [EL-CLOG-016]
        tot = int(st.get("total_duration", 0) or 0)
        ctx = {"seconds": min(int(st.get("print_duration", 0) or 0), tot or 10 ** 9), "total_s": tot,
               "tool_changes": (tc - p["tc0"]) if p["tc0"] is not None else None,
               "pauses": p["pauses"], "errors": p["errors"], "stops": p["stops"]}
        why = p["stop"] or p["error"] or (st.get("message", "") if end == "fault" else "")
        if why:
            ctx["stop"] = self._fb_clean(why)
        name = p["file"] or st.get("filename", "")
        # the print's summary line in the log (indx_data), so the answer
        # joins it
        sm = self.printer.lookup_object("indx_data", None)
        if sm is not None and getattr(sm, "ref", None):
            ctx["print_ref"] = sm.ref
        if name:
            # the same print matches across answers; salted with the install
            # id, so a name cannot be looked up from another printer's log
            sv = self.save_vars.allVariables if self.save_vars is not None else {}
            ctx["file_hash"] = hashlib.sha1(("%s:%s" % (sv.get("indx_telemetry_id", ""), name)).encode("utf-8")).hexdigest()[:12]
        n = ctx["tool_changes"]
        tcs = "" if n is None else ", %d tool change%s" % (n, "" if n == 1 else "s")
        text = {"finished": "Finished: %s%s.", "cancelled": "Cancelled after %s%s."}.get(
            end, "Stopped with an error after %s%s.") % (self._fb_dur(ctx["seconds"]), tcs)
        if p["pauses"]:
            text += " Paused %d time%s on the way." % (p["pauses"], "" if p["pauses"] == 1 else "s")
        if why:
            text += " Last error: " + ctx["stop"][:200]
        self._fb_new("p%d" % p["start"], end, text, ctx, file=name)

    def _fb_stop(self, msg):
        # an INDX stop (_INDX_RAISE): part of the print's context, or outside
        # a print an in-context question; during a setup step the step's own
        # question at its end covers it
        msg = self._fb_clean(msg)
        st = self._ps_now()
        if st.get("state") in ("printing", "paused"):
            if self.fb_print is None:
                self._fb_print_start(st)
            self.fb_print["stops"] += 1
            self.fb_print["stop"] = msg
            return
        if self.step is None:
            # the dialog shows the message the console showed: a short one
            # that says "see above" is shown as the error line just before
            # it (the full message) [EL-UI-015]
            shown = msg
            at, last = self.fb_last_err
            if re.search(r"see above\W*$", msg) and last and time.time() - at < 30.0:
                shown = self._fb_clean(last, 380)
            # the kind of stop: its message without the numbers (tool, grams, mm)
            self._fb_context("stop", "stop " + re.sub(r"\d+(\.\d+)?", "#", msg)[:60], "The message: " + shown,
                             {"stop": msg})

    def _fb_context(self, end, kind, text, ctx):
        # an in-context question: each kind once per Klipper session, at most
        # every FB_CTX_GAP, never over a print question still waiting
        now = time.time()
        if (not self._fb_enabled() or kind in self.fb_seen or now - self.fb_ctx_last < FB_CTX_GAP
                or (self.fb is not None and not self.fb["asked"])):
            return
        if len(self.fb_seen) >= FB_SEEN_MAX:
            # a very long session: the kinds start over (still at most one
            # question every FB_CTX_GAP) [EL-DATA-009]
            self.fb_seen = set()
        self.fb_seen.add(kind)
        self.fb_ctx_last = now
        self._fb_new("%s%d" % (end[0], now), end, text, ctx)

    def _fb_after_shutdown(self):
        # the first start after a shutdown (found in the log at connect)
        s, self.fb_shutdown = self.fb_shutdown, None
        if s is None:
            return
        during = s.get("state") in ("printing", "paused")
        msg = self._fb_clean(s.get("text", ""))
        self._fb_new("k%d" % s.get("at", 0), "shutdown",
                     "Klipper shut down%s: %s" % (" during a print" if during else "", msg[:250]),
                     {"stop": msg, "during_print": int(during), "shutdown_at": s.get("at", 0)}, quiet=FB_QUIET_START)

    def _fb_timer(self, eventtime):
        try:
            self._fb_tick(eventtime)
        except Exception:
            logging.exception("indx_clog: feedback")
        try:
            self._clean_tick(eventtime)
        except Exception:
            logging.exception("indx_clog: clean flag")
        return eventtime + 2.0

    # ---- the clean flag: dirty once heated above Tg ----
    def _clean_tick(self, eventtime):
        if self.save_vars is None:
            return
        sv = self.save_vars.allVariables
        act = self._active()
        if act < 0:
            return
        try:
            if int(sv.get("t%d_clean" % act, 0)) != 1:
                return              # already dirty (or never cleaned): nothing to write
        except (TypeError, ValueError):
            return
        try:
            heater = self.printer.lookup_object("toolhead").get_extruder().get_heater()
            st = heater.get_status(eventtime)
        except Exception:
            return
        table = None
        pk = self.printer.lookup_object("gcode_macro _INDX_PARK_COOL", None)
        if pk is not None:
            try:
                table = {str(k).upper(): float(v) for k, v in (pk.get_status(eventtime).get("materials") or {}).items()}
            except Exception:
                table = None
        mat = clean_material(sv, act)
        tg = tg_of(mat, table)
        if not heated_dirty(st.get("temperature"), st.get("target"), tg):
            return
        self._save_var("t%d_clean" % act, "0")
        self.printer.lookup_object("gcode").respond_info(
            "INDX > T%d heated above %.0f C (the Tg of %s): flagged as needing cleaning"
            % (act, tg, mat or "an unknown material"))

    def _save_var(self, name, value):
        # straight through the SAVE_VARIABLE handler, not a queued script: a
        # script would wait for the running macro (a whole G28) and could
        # land after a clean that flagged the tool clean again. It runs only
        # when a tool's clean state changes (a small JSON write), not every
        # tick; a reactor callback would block the same way and lose the order.
        gcode = self.printer.lookup_object("gcode")
        handler = gcode.ready_gcode_handlers.get("SAVE_VARIABLE")
        if handler is None:
            return
        line = "SAVE_VARIABLE VARIABLE=%s VALUE=%s" % (name, value)
        gcmd = gcode.create_gcode_command("SAVE_VARIABLE", line, {"VARIABLE": name, "VALUE": value})
        handler(gcmd)

    def _fb_tick(self, eventtime):
        if self.indx_state is not None and getattr(self, "lc", None) is None:
            self._step_watch()       # with a load cell stream the sample callback does it
        st = self.print_stats.get_status(eventtime) if self.print_stats is not None else {}
        state = st.get("state")
        was = self.fb_prev in ("printing", "paused")
        if state == "printing" and not was:
            self._fb_print_start(st)
        elif state == "paused" and self.fb_prev == "printing" and self.fb_print is not None:
            self.fb_print["pauses"] += 1
        elif was and state not in ("printing", "paused"):
            self._fb_end({"complete": "finished", "cancelled": "cancelled"}.get(state, "fault"), st)
        self.fb_prev = state
        f = self.fb
        if f is None or f["asked"]:
            return
        now = time.time()
        if now - f["at"] > FB_KEEP or not self._fb_enabled():
            self.fb = None
            return
        # idle: no print, nothing running, no other dialog open, for a while
        it = self.printer.lookup_object("idle_timeout", None)
        busy = (state in ("printing", "paused") or self.printer.is_shutdown()
                or (it is not None and it.get_status(eventtime).get("state") == "Printing")
                or (self.fb_dialog and now - self.fb_dialog < FB_DIALOG_STALE))
        if busy:
            self.fb_quiet = None
            return
        if self.fb_quiet is None:
            self.fb_quiet = now
        if now - self.fb_quiet < f["quiet"]:
            return
        f["asked"] = True
        gcode = self.printer.lookup_object("gcode")
        if "_INDX_FEEDBACK_ASK" in gcode.ready_gcode_handlers:
            gcode.run_script("_INDX_FEEDBACK_ASK")

    def _fb_record(self, outcome, area="", note="", label="", **extra):
        # one answer, one line in the INDX log
        f = self.fb or {"ref": "", "end": "general", "ctx": {}, "hand": True}
        sv = self.save_vars.allVariables if self.save_vars is not None else {}
        prog = self._progress()[0]
        rec = dict(f["ctx"])
        rec.update(extra)
        self.log_event("feedback", label or (outcome + ((": " + FB_AREAS[area]) if area else "")), force=True,
                       ref=f["ref"], end=f["end"], outcome=outcome, area=area, note=note,
                       how="hand" if f.get("hand") else "auto", tc_mode=sv.get("tc_mode", "normal"),
                       setup="%s/%s" % (prog.get("done", "?"), prog.get("total", "?")),
                       tool_changes_total=self._tc_count(), **rec)

    def _fb_repeat(self, key):
        # The same answer to the same question again (a double click, or a
        # stale dialog still on another screen): recorded once only, not three
        # times at the same second. A different answer
        # (the area after the outcome) is not a repeat.
        seen = self.fb.setdefault("seen", set())
        if key in seen:
            return True
        seen.add(key)
        return False

    def cmd_INDX_FEEDBACK(self, gcmd):
        thanks = 'INDX > Thanks, that is in the support log. To add a few words: Feedback in Settings, About in the INDX Suite interface.'
        if gcmd.get_int("STOP", 0):
            # from _INDX_RAISE: nothing here may keep the stop from raising
            try:
                self._fb_stop(gcmd.get("MSG", ""))
            except Exception:
                logging.exception("indx_clog: feedback stop")
            return
        gcode = self.printer.lookup_object("gcode")
        st = self._ps_now()
        printing = st.get("state") in ("printing", "paused")
        note = gcmd.get("NOTE", None)
        if note is not None:
            note = self._fb_clean(note)
            if not note:
                raise gcmd.error('INDX_FEEDBACK: NOTE= is empty. For example INDX_FEEDBACK NOTE="T2 oozed onto the print"')
            self._fb_record("note", note=note, printing=int(printing))
            gcmd.respond_info("INDX > Thanks, your note is in the support log.")
            return
        skip, off = gcmd.get_int("SKIP", 0), gcmd.get_int("OFF", 0)
        if skip or off or gcmd.get_int("DONE", 0):
            gcode.run_script_from_command("_INDX_PROMPT_END")
            if (skip or off) and self.fb is not None and not self.fb["answered"]:
                self._fb_record("skipped")
                self.fb["answered"] = True
            if off:
                gcode.run_script_from_command("INDX_SETTING MACRO=_INDX_FEEDBACK VAR=enabled VALUE=0")
                gcmd.respond_info("INDX > No more questions after prints and stops. To turn them back on: Settings, "
                                  "About, Feedback in the INDX Suite interface, or INDX_SETTING MACRO=_INDX_FEEDBACK VAR=enabled "
                                  "VALUE=1. INDX_FEEDBACK still opens them by hand.")
            elif not skip:
                gcmd.respond_info(thanks)
            return
        clear, fix = gcmd.get("CLEAR", None), gcmd.get("FIX", None)
        if clear is not None or fix is not None:
            # the in-context questions: was the message clear, did the fix work
            v = (clear if clear is not None else fix).lower()
            table = FB_CLEAR if clear is not None else FB_FIX
            if v not in table:
                raise gcmd.error("INDX_FEEDBACK: %s= one of %s" % ("CLEAR" if clear is not None else "FIX", ", ".join(table)))
            if self.fb is None:
                self._fb_general()
                self.fb["hand"] = True
            if self._fb_repeat(("clear" if clear is not None else "fix", v)):
                gcode.run_script_from_command("_INDX_PROMPT_END")
                return
            self._fb_record(("clear_" if clear is not None else "fix_") + v, label=table[v])
            self.fb["answered"] = self.fb["asked"] = True
            if clear is not None:
                gcode.run_script_from_command("_INDX_FEEDBACK_FIX")
                return
            gcode.run_script_from_command("_INDX_PROMPT_END")
            gcmd.respond_info(thanks)
            return
        outcome = gcmd.get("OUTCOME", None)
        if outcome is not None:
            outcome, area = outcome.lower(), gcmd.get("AREA", "").lower()
            sign = gcmd.get("SIGN", "").lower()
            if outcome not in FB_OUTCOMES:
                raise gcmd.error("INDX_FEEDBACK: OUTCOME=good, issues or failed")
            if area and area not in FB_AREAS:
                raise gcmd.error("INDX_FEEDBACK: AREA= one of %s" % ", ".join(sorted(FB_AREAS)))
            if sign and sign not in FB_SIGNS:
                raise gcmd.error("INDX_FEEDBACK: SIGN= one of %s" % ", ".join(sorted(FB_SIGNS)))
            if self.fb is None:
                self._fb_general()
                self.fb["hand"] = True
            if self._fb_repeat(("outcome", outcome, area, sign)):
                gcode.run_script_from_command("_INDX_PROMPT_END")
                return
            more = {"sign": sign} if sign else {}
            self._fb_record(outcome, area=area, label=(outcome + ": " + FB_SIGNS[sign]) if sign and not area else "", **more)
            self.fb["answered"] = self.fb["asked"] = True
            if not area and sign in ("blobs", "starving"):
                # the sign is the answer: no area question
                gcode.run_script_from_command("_INDX_PROMPT_END")
                gcmd.respond_info(thanks)
                return
            if not area:
                # then: could anything have been better (after a good one too)
                gcode.run_script_from_command("_INDX_FEEDBACK_AREA OUTCOME=%s" % outcome)
                return
            gcode.run_script_from_command("_INDX_PROMPT_END")
            gcmd.respond_info(thanks)
            return
        # no parameters: the questions now, about the last print if it has
        # no answer yet, else about INDX in general
        if printing:
            raise gcmd.error('INDX_FEEDBACK: the questions open after the print. A note works now: INDX_FEEDBACK NOTE="..."')
        if self.fb is None or self.fb["answered"]:
            self._fb_general()
        self.fb["asked"] = self.fb["hand"] = True
        gcode.run_script_from_command("_INDX_FEEDBACK_ASK")

    def get_status(self, eventtime):
        # Built key by key, when a key is read (STATUS_KEYS): a template that
        # tests "indx_clog" in printer or reads the mode builds and copies
        # nothing else, the INDX Suite interface's subscription builds the fields it
        # watches; everyone else gets the dict as before [EL-PY-032]
        return _Lazy(self, eventtime, STATUS_KEYS, _status_whole)

    def _status_tools(self):
        # found: the tool's findings in this print, found_prime in the print
        # start's priming; prime: the current one is a priming one; first: it
        # is the first of its count (the gate warns for it)
        return {k: {"skips": v["skips"], "highs": v["highs"], "max_g": v["max_g"],
                    "suspect": v["suspect"], "peak_g": v.get("peak_g", 0.0), "found": v.get("found", 0),
                    "found_prime": v.get("found_prime", 0), "prime": v.get("prime", 0), "first": v.get("first", 1)}
                for k, v in self.tools.items()}

    def _status_trends(self):
        return {k: dict({kk: {"n": v[kk]["n"], "base": round(v[kk]["base"], 1), "avg": round(v[kk]["avg"], 1)}
                         for kk in TREND_KEYS if kk in v}, stopper=v.get("stopper", ""))
                for k, v in self.trends.items()}

    def _status_stalls(self):
        return ({"n": self.stall.total, "max_s": round(self.stall.longest, 1),
                 "holds": self.stall.holds.status()} if getattr(self, "stall", None) is not None else {})

    def _status_hold(self):
        # the hold after a long stall, for _INDX_STALL_HOLD and the INDX Suite
        # interface. The time is taken now, not from the status: a macro may
        # read it behind the command that held Klipper up
        st = getattr(self, "stall", None)
        return st.hold_status(self.printer.get_reactor().monotonic()) if st is not None else {}

    def _cfg_status(self):
        # printer.configfile's status (its own dicts, nothing built), None when unreadable
        try:
            return self.printer.lookup_object("configfile").get_status(self.printer.get_reactor().monotonic())
        except Exception:
            return None

    def _cfg_pending(self, st=None):
        # {section: {option: value}} waiting for SAVE_CONFIG ({} when unreadable);
        # st: printer.configfile's status when the caller has it
        try:
            if st is None:
                st = self.printer.lookup_object("configfile").get_status(
                    self.printer.get_reactor().monotonic())
            return {s: dict(o or {}) for s, o in (st.get("save_config_pending_items") or {}).items()}
        except Exception:
            return {}

    def _lc_cfg(self, st=None):
        # (the load cell's settings in printer.cfg, its items waiting for
        # SAVE_CONFIG), both {} when unreadable; st: printer.configfile's
        # status when the caller has it
        try:
            if st is None:
                st = self.printer.lookup_object("configfile").get_status(
                    self.printer.get_reactor().monotonic())
        except Exception:
            return {}, {}
        name = self.lc_name.lower()
        return (st.get("settings", {}).get(name, {}) or {},
                st.get("save_config_pending_items", {}).get(name, {}) or {})

    @staticmethod
    def _as_ref(v):
        if v is None:
            return None
        if isinstance(v, (int, float)):
            return (int(v),)
        if isinstance(v, str):
            try:
                return tuple(int(float(x)) for x in v.split(",") if x.strip())
            except ValueError:
                return None
        try:
            return tuple(int(x) for x in v)
        except (TypeError, ValueError):
            return None

    def _empty_ref(self):
        # The empty-head reference tare: the one waiting for SAVE_CONFIG
        # (a calibration just made), else the one in printer.cfg
        saved, pend = self._lc_cfg()
        return (self._as_ref(pend.get("reference_tare_counts"))
                or self._as_ref(saved.get("reference_tare_counts")))

    def _cpg_only(self, st=None):
        # True while the load cell change waiting for SAVE_CONFIG is counts
        # per gram alone (INDX_LC_SET_CPG): the reference tare waiting is the
        # one already in printer.cfg
        saved, pend = self._lc_cfg(st)
        if not pend or set(pend) - {"counts_per_gram", "reference_tare_counts"}:
            return False
        p = self._as_ref(pend.get("reference_tare_counts"))
        return p is None or p == self._as_ref(saved.get("reference_tare_counts"))

    def _model(self):
        # The INDX heater's live thermal model, for macros: the filament part
        # (LOAD_FILAMENT MEASURE=1 records the measured value per tool) and the
        # heater terms INDX_CALIBRATE measures (INDX_CAL_HEATER stores them per
        # nozzle kind; a pickup reads them back after it set a kind's model)
        # [EL-PY-041]. The Kalico INDX heater has no get_status of its own yet;
        # {} when the model is not there, a heater term left out when this
        # Kalico's model has no such term.
        try:
            p = self.printer.lookup_object("indx").heater.thermal_model.params
            out = {"filament_density": p.filament_density,
                   "filament_heat_capacity": p.filament_heat_capacity,
                   "filament_diameter": p.filament_radius * 2.0}
        except Exception:
            return {}
        for k in ("max_power", "max_power_temp_coeff", "thermal_capacity", "to_ambient_r"):
            v = getattr(p, k, None)
            if isinstance(v, (int, float)):
                out[k] = float(v)
        return out

    def ack(self, tool, pt=None):
        # the finding is reported: cleared, and nothing up to the motion
        # queued now (the samples of moves still to run, or still on their
        # way from the load cell) can raise it again
        t = self._tool(tool)
        t["suspect"] = ""
        t["skip_times"] = []
        t["skip_peaks"] = []
        if pt is None:
            pt = self._print_time()
        newest = self.ring.newest() if self.ring else -1.0
        t["ack_pt"] = max(t.get("ack_pt", -1.0), newest, pt if pt is not None else -1.0)

    def cmd_INDX_CLOG(self, gcmd):
        mode = gcmd.get("MODE", None)
        if mode is not None:
            mode = mode.lower()
            if mode not in MODES:
                raise gcmd.error("INDX_CLOG: MODE=off, warn or pause")
            self.mode = mode
            if gcmd.get_int("SAVE", 0):
                self.printer.lookup_object("gcode").run_script_from_command(
                    "SAVE_VARIABLE VARIABLE=indx_clog_mode VALUE='\"%s\"'" % mode)
        if gcmd.get_int("RESET", 0):
            self._reset()
        ack = gcmd.get_int("ACK", None)
        if ack is not None and str(ack) in self.tools:
            self.ack(ack)
        lines = ["INDX clog watch: %s, %d samples in memory" % (self.mode, len(self.ring))]
        for k in sorted(self.tools):
            v = self.tools[k]
            lines.append("T%s: %d drops, %d high, peak %.0f g%s" % (
                k, v["skips"], v["highs"], v["max_g"], (", " + v["suspect"]) if v["suspect"] else ""))
        if self.etrapq is None:
            lines.append("No extruder motion history: speeds read 0")
        gcmd.respond_info("\n".join(lines))

    def cmd_INDX_CLOG_DUMP(self, gcmd):
        import tempfile
        secs = gcmd.get_float("SECONDS", self.record_s, above=0.0)
        name = "".join(c for c in gcmd.get("NAME", "dump") if c.isalnum() or c in "-_")[:40] or "dump"
        if not self.ring:
            raise gcmd.error("INDX_CLOG_DUMP: no samples yet")
        t1 = self.ring.newest()
        stamp = time.strftime("%Y%m%d_%H%M%S")
        # /dev/shm is Linux-specific (RAM-backed); fall back to the system temp
        # directory on other platforms
        shm = "/dev/shm"
        tdir = shm if os.path.isdir(shm) else tempfile.gettempdir()
        path = os.path.join(tdir, "indx_clog_%s_%s.csv" % (name, stamp))
        n, first, last = 0, None, None
        try:
            # streamed from the ring, one row at a time (no copy of the ring)
            with open(path, "w") as f:
                f.write("time,force_g,e_pos,e_speed,tool,event\n")
                for r in self.ring.rows(t1 - secs):
                    f.write("%.4f,%.1f,%.3f,%.3f,%d,%s\n" % r)
                    n += 1
                    if first is None:
                        first = r[0]
                    last = r[0]
        except OSError as e:
            raise gcmd.error("INDX_CLOG_DUMP: could not write %s: %s" % (path, e))
        gcmd.respond_info("INDX_CLOG_DUMP: %d samples (%.1f s) in %s" % (n, (last or 0.0) - (first or 0.0), path))

    def mem_status(self):
        """What this module keeps, in numbers (INDX_MEM, tools/mem_clog.py)."""
        changes = self.tele.get("_changes") if isinstance(self.tele.get("_changes"), list) else []
        bins = sum(len(t.get("force") or {}) for k, t in self.tele.items() if k != "_changes")
        # [EL-CLOG-026] the drop record's entries: rows, histogram bins, recent drops
        # and the findings' drops (bounded per tool, see DROP_KEYS)
        drops = 0
        for k, t in self.tele.items():
            d = t.get("dr") if k != "_changes" and isinstance(t, dict) else None
            if d:
                drops += (len(d["head"]) + len(d["tail"]) + len(d["pk"]) + len(d["pc"]) + len(d["v"]) + len(d["win"])
                          + sum(len(x) for x in d["fh"]) + sum(len(x) for x in d["ft"]))
        return {"drop_record": drops,"ring_samples": len(self.ring), "ring_cap": self.ring.cap, "ring_kb": self.ring.nbytes() // 1024,
                "quiet_windows": len(self.quiet), "findings": len(self.findings), "wear": len(self.wear),
                "print_changes": len(changes) + len(getattr(self, "tele_tail", ()) or ()), "force_bins": bins,
                "print_visits": len(getattr(self, "vis_head", ()) or ()) + len(getattr(self, "vis_tail", ()) or ()),
                "visit_tables": sum(len(d) for d in (getattr(self, "vis_stats", None) or {}).values())
                + len(getattr(self, "vis_hist", None) or {}) + len(getattr(self, "vis_force", None) or {})
                + len(getattr(self, "vis_pa", None) or {}) + len(getattr(self, "vpark", None) or {}),
                "events_said": len(self.event_said),
                "trend_tools": len(self.trends), "tap_ring": len(self.tap_ring),
                "stall_gaps": len(self.stall.gaps) if getattr(self, "stall", None) is not None else 0}

    # ---- host stalls: Klipper's main loop held up ----
    def _clock_wrap_s(self):
        # the shortest time in which an MCU's 32-bit clock wraps, from the
        # clock rates the MCUs report; None when none can be read
        wrap = None
        for name, mcu in self.printer.lookup_objects("mcu"):
            try:
                s = 2.0 ** 32 / float(mcu.get_constant_float("CLOCK_FREQ"))
            except Exception:
                logging.info("indx_clog: no clock rate from %s", name)
                continue
            wrap = s if wrap is None else min(wrap, s)
        return wrap

    def _stall_timer(self, eventtime):
        st = self.stall
        state = None
        if self.print_stats is not None:
            try:
                state = self.print_stats.get_status(eventtime).get("state")
            except Exception:
                state = None
        printing = state in ("printing", "paused")
        if self.restart_at is not None:
            self._restart_gap(st, eventtime, st.late_s)
        nxt, gap = st.tick(eventtime, time.time(), printing)
        if gap is not None:
            text = StallWatch.describe(gap)
            logging.warning("indx_clog: host stall: %s", text)
            self.log_event("stall", text, level="warn", force=True, late_s=gap[1], mem_mb=gap[2], swap_mb=gap[3],
                           rss_mb=gap[5])
        if printing and not st.in_print:
            st.print_reset()
            self._mem_check()
        st.in_print = printing
        return nxt

    def _hold_timer(self, eventtime):
        # the clock now, not eventtime: that is when this pass of the timers
        # began, before any callback ahead of this one held the loop
        hw = self.stall.holds
        now = self.printer.get_reactor().monotonic()
        if self.restart_at is not None:
            self._restart_gap(hw, now, None)
        nxt, late = hw.tick(now)
        if late is not None:
            st = self.stall
            what = "tool change" if self.tc is not None else ("printing" if st.in_print else "")
            hw.record(late, time.time(), what, st.in_print)
        return nxt

    def _restart_requested(self, print_time=None):
        self.restart_at = self.printer.get_reactor().monotonic()

    def _restart_gap(self, watch, now, late_s):
        """[EL-PY-037] SAVE_CONFIG holds the main loop while Kalico parses and
        writes printer.cfg (2 to 3 s with INDX's macros), then asks for the
        restart; the stall and hold timers run late only after that request.
        Within RESTART_HOLD_S of it the wait is not measured: it is the
        restart's, not the host's (no stall record, no warning). late_s: the
        stall watch's threshold, for its one klippy.log line."""
        if now - self.restart_at > RESTART_HOLD_S or watch.due is None:
            return
        late = now - watch.due
        watch.due = None
        if late_s is not None and late > late_s:
            logging.info("indx_clog: main loop held %.1f s before a requested restart (SAVE_CONFIG writing"
                         " printer.cfg, or a restart): not a host stall", late)

    def _mem_check(self, host=None):
        # at print start: a host short of memory stalls Klipper later in the
        # print (docs/machine-and-host.md, Long Prints and Small Hosts); said once per print
        h = read_meminfo() if host is None else host
        if not h:
            return None
        avail = h.get("MemAvailable")
        stot = h.get("SwapTotal") or 0
        sused = stot - h.get("SwapFree", stot)
        self.stall.print_mem = (avail, sused if stot else None)
        low = avail is not None and avail < self.stall_mem_min
        swap = stot > 0 and sused > self.stall_swap_max * stot
        if not (low or swap):
            return None
        what = []
        if low:
            what.append("%d MB available (under %d)" % (avail, self.stall_mem_min))
        if swap:
            what.append("swap %d of %d MB used" % (sused, stot))
        msg = ("The printer's host is short of memory at print start: %s. Klipper can stall later in the print and "
               "stop it. Close KlipperScreen on this host and extra webcam streams, use zram swap rather than an SD "
               "card swap file, and keep at least 200 MB available (docs/machine-and-host.md: Long Prints and Small Hosts)." % ", ".join(what))
        gcode = self.printer.lookup_object("gcode")
        gcode.respond_info("INDX ! " + msg)
        self.log_event("memory", msg, level="warn", force=True)
        self.printer.get_reactor().register_callback(reactor_safe(
            self.printer, "indx_clog: memory notice", lambda ev: gcode.run_script(
                'INDX_NOTIFY LEVEL=warn TITLE="Host memory low" MSG="%s"' % msg) if "INDX_NOTIFY" in gcode.ready_gcode_handlers else None))
        return msg

    def cmd_INDX_MEM(self, gcmd):
        proc, host = read_proc_status(), read_meminfo()
        lines = []
        if proc:
            lines.append("INDX_MEM: Klipper %d MB resident (peak %d MB), %d MB in swap" % (
                proc.get("VmRSS", 0), proc.get("VmHWM", 0), proc.get("VmSwap", 0)))
        else:
            lines.append("INDX_MEM: the process memory is not readable here (no /proc)")
        if host:
            lines.append("host: %d MB, %d MB available, swap %d of %d MB used" % (
                host.get("MemTotal", 0), host.get("MemAvailable", 0),
                host.get("SwapTotal", 0) - host.get("SwapFree", 0), host.get("SwapTotal", 0)))
        frozen = gc.get_freeze_count() if hasattr(gc, "get_freeze_count") else 0
        lines.append("garbage collector: %s, counts %s, %d start-up objects frozen%s" % (
            "automatic" if gc.isenabled() else "run by Kalico's reactor when idle", gc.get_count(), frozen,
            "" if self.gc_freeze else " (gc_freeze: False)"))
        m = self.mem_status()
        lines.append("INDX clog watch: %d of %d samples (%d kB), %d quiet windows, %d findings, %d tool changes, %d force bins and %d drop records of this print" % (
            m["ring_samples"], m["ring_cap"], m["ring_kb"], m["quiet_windows"], m["findings"],
            m["print_changes"], m["force_bins"], m["drop_record"]))
        st = self.stall
        if st.total:
            lines.append("host stalls (Klipper %.1f s or more late) since Klipper started: %d, the longest %.1f s; in this or the last print: %d (%.1f s in all). The last %d:" % (
                st.late_s, st.total, st.longest, st.print_n, st.print_s, len(st.gaps)))
            lines.extend("  " + StallWatch.describe(g) for g in st.gaps)
        else:
            lines.append("host stalls (Klipper %.1f s or more late): none since Klipper started" % st.late_s)
        lines.append("main loop holds of %.2f s or more since Klipper started: %s"
                     % (st.holds.min_s, st.holds.describe()))
        if gcmd.get_int("TYPES", 0):
            st = self._ps_now().get("state")
            if st in ("printing", "paused"):
                raise gcmd.error("INDX_MEM TYPES=1 walks every object (a pause of a second or more on a Pi): not during a print")
            objs = gc.get_objects()
            counts = collections.Counter(type(o).__name__ for o in objs)
            lines.append("%d objects tracked; most: %s" % (len(objs), ", ".join(
                "%s %d" % kv for kv in counts.most_common(15))))
            del objs
        gcmd.respond_info("\n".join(lines))


LEVEL_TRAVEL_NOTE = ("INDX > What this most likely means: the gantry is further out of level than Z can "
                     "travel below zero at that corner (an emergency stop or a power cut can leave it so), "
                     "not that position_min is wrong. Level it roughly by hand or check what moved, then home "
                     "and level again. Changing position_min is not the first thing to do.")


# printer.indx_clog, key by key, in the order the status always had: each
# value is what get_status built for it (a LazyStatus builds a key when it
# is first read) [EL-PY-032]
STATUS_KEYS = {
    "soak": lambda o, st: o._soak_status(),
    "tap": lambda o, st: o._tap_status(),
    "mode": lambda o, st: o.mode,
    "tools": lambda o, st: o._status_tools(),
    "quiet": lambda o, st: bool(o.quiet_open),
    "samples": lambda o, st: len(o.ring),
    "lc_means": lambda o, st: dict(o.lc_means),
    "tip": lambda o, st: dict(o.tip),
    "findings": lambda o, st: list(o.findings),
    "log": lambda o, st: dict(o._log_cache),
    "wear": lambda o, st: list(o.wear),
    "trends": lambda o, st: o._status_trends(),
    "stalls": lambda o, st: o._status_stalls(),
    "stall_hold": lambda o, st: o._status_hold(),
    "model": lambda o, st: o._model(),
    "feedback": lambda o, st: o._fb_status(),
    # the heater model shutdown in race mode this start follows (its text,
    # "" for none): INIT_STATE restores normal instead [EL-TC-152]
    "race_drop": lambda o, st: getattr(o, "race_drop", ""),
    "lc_cpg_only": lambda o, st: o._cpg_only(),
    # what waits for SAVE_CONFIG, as printer.configfile has it in
    # save_config_pending_items: a macro that reads it there gets a copy of
    # the whole config with it (27 ms on a Raspberry Pi 4), here only this,
    # mostly empty. INDX_STATUS reads it here. [EL-PY-025]
    "cfg_pending": lambda o, st: o._cfg_pending(),
    # the local date as YYYYMMDD, for the dates macros keep (the tool
    # library's calibration and inspection dates); changes once a day
    "day": lambda o, st: int(time.strftime("%Y%m%d")),
    # local date and time to the minute, for notes (t<n>_clean_note)
    "now": lambda o, st: time.strftime("%Y-%m-%d %H:%M"),
}


def _status_whole(o, st):
    # every key at once, as STATUS_KEYS builds them (a client subscribed to
    # the whole status pays what get_status cost before: the clock and
    # printer.configfile's status are read once for all of them);
    # tools/test_module_status.py holds the two the same
    lt = time.localtime()
    cfg = o._cfg_status()
    return {"soak": o._soak_status(), "tap": o._tap_status(), "mode": o.mode, "tools": o._status_tools(),
            "quiet": bool(o.quiet_open), "samples": len(o.ring), "lc_means": dict(o.lc_means), "tip": dict(o.tip),
            "findings": list(o.findings), "log": dict(o._log_cache), "wear": list(o.wear),
            "trends": o._status_trends(), "stalls": o._status_stalls(), "stall_hold": o._status_hold(),
            "model": o._model(), "feedback": o._fb_status(),
            "race_drop": getattr(o, "race_drop", ""),
            "lc_cpg_only": o._cpg_only(cfg) if cfg is not None else o._cpg_only(),
            "cfg_pending": o._cfg_pending(cfg) if cfg is not None else {},
            "day": int(time.strftime("%Y%m%d", lt)), "now": time.strftime("%Y-%m-%d %H:%M", lt)}


def _quiet_nested_errors(gcode):
    # Klipper prints an error once per macro level it passes through. The
    # innermost print stays; the same message from a shallower level on its
    # way out is dropped [EL-CLOG-019]
    orig = getattr(gcode, "_respond_error", None)
    if orig is None or getattr(gcode, "_indx_quiet_errors", False):
        return
    last = {"msg": None, "depth": -1}
    level = [0]
    # [EL-PY-026] Kalico main has no gcode._script_context. Every script, nested
    # ones included, goes through _process_commands, so count the calls that are
    # open at once. One increment and one decrement per script (not per
    # command), in a try/finally that returns and raises what the script does.
    process = getattr(gcode, "_process_commands", None)
    if not hasattr(gcode, "_script_context") and callable(process):
        def process_commands(*args, **kwargs):
            level[0] += 1
            try:
                return process(*args, **kwargs)
            finally:
                level[0] -= 1
                if level[0] <= 0:
                    # the outermost command is done: the next error is a new one
                    level[0] = 0
                    last["msg"] = None
        gcode._process_commands = process_commands

    def respond_error(msg):
        depth = getattr(gcode, "_script_context", None)
        if depth is None:
            depth = level[0]
        if msg == last["msg"] and depth < last["depth"]:
            last["depth"] = depth
            return
        last["msg"], last["depth"] = msg, depth
        orig(msg)
        # [EL-HOM-035] a levelling tap that ran out of Z travel: Kalico's text
        # points at position_min, in the field the gantry was out of level
        # (a Python error ends the macro, so this is where it can be added)
        if "INSUFFICIENT_Z_TRAVEL" in str(msg):
            info = getattr(gcode, "respond_info", None)
            if callable(info):
                info(LEVEL_TRAVEL_NOTE, log=False)
    gcode._respond_error = respond_error
    gcode._indx_quiet_errors = True


def zhome_verdict(moves, full, retract):
    """A Z home's approaches so far (mm travelled each), the first approach's
    full length and the retract between them. "long" or "short" when the first
    stopped on a trigger and the second ran its whole length without one (by
    how far the first had come), else None. [EL-HOM-032]"""
    if len(moves) != 2 or retract <= 0:
        return None
    first, second = moves
    # the first ended early (a trigger); the second ran all of twice the retract
    if first >= full - 1.0 or second < 2.0 * retract - 0.05:
        return None
    return "long" if first > 20.0 else "short"


def load_config(config):
    return IndxClog(config)
