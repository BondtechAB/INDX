# Beta Data: Print Summary, Support Bundle, Feedback and Little Extras

In this beta nothing leaves the printer by itself. INDX keeps its data in its own log on the printer, and it goes out only in a file you make and send (the support log download, or the support bundle below). Everything here needs the full install (`[indx_clog]`, which loads the two modules `indx_data` and `indx_fun`; an update that has not linked them yet starts without them).

## The Print Summary

One compact JSON line per print in INDX's own log, `~/printer_data/logs/indx_log.jsonl`, with `"type": "summary"`. It is written when the print ends (finished, cancelled, error, or a Klipper shutdown during the print) through the same writer thread as the rest of the log, so it never blocks Klipper's main loop.

It holds what the existing `print` line does not, and nothing twice. The `print` line keeps the extrusion force tables, the clog watch's drops by size (`drops`, `drop_hist`, `steady_s` per tool) and the drops it held back as no sign of skipping (`held_back` per tool: below the resting force, in the first 6 s of extrusion after a pickup in a print (in older logs: the first 3 s after a pickup whose lock stopped short of the release), and the highest peak of those), the filament heat capacity and density the heater's model ran with for each tool (`fil_hc`, `fil_density`, read once per visit at its first extrusion, not in the tool change; `fil_saved` 1 when the tool has measured values of its own, 0 when the model ran with what it had; `fil_varied` 1 when a visit of that print read other values) and its drop record (below), the seat readings and the changes' timing (below). The summary, the `print` line and the feedback answer for the print all carry the same `ref` (`print_ref` in the feedback line), so they join.

The `print` line's changes, from this beta on (`"v": 4`; a line of version 3 has one object per change, at most 2000):

| Field | What |
|---|---|
| `change_keys` | the order of a row: from, to, total_s, park_s, pick_s (seconds), lock_force, lock_g, seat_g, seat_ok, short |
| `changes` | rows as lists: the first 200 changes of the print, then its last 100 |
| `changes_head` | how many of the rows are the first changes (row `i` at or past it is change `changes_n - len(changes) + i + 1`) |
| `changes_n`, `changes_cut` | every change of the print, and the rows between the first and the last ones not kept |
| `change_stats` | over every change: `total_s`, `park_s`, `pick_s`, `lock_g`, `seat_g` as `[n, mean, sd, min, max]`, and `seat_fail`, `short` counts |
| `log_cut` | only after a rotation in the print (below): the log lines it dropped, `lines`, `bytes` and `by` (event lines by kind, the others by type) |

The line is written by the log's writer thread, never by Klipper's main loop. Its size grows with the number of tools the print uses, not with the length of the print: about 5 kB a tool (about 4 kB of it the seat rows, about 1 kB the visit fields), up to about 5 kB more a tool with drops (the drop record, below), and about 32 kB for the visit and change rows, which are capped. Measured over 3,000 tool changes: 44 kB with 4 tools, 62 kB with 8, 93 kB with 16. A print with all 64 docks would come to about 360 kB.

**Visits.** A visit is one stay of a tool on the head in a print: from the end of the change that picked it up (or the print's start, for the tool already on the head) to the start of the change that parks it (or the print's end). The `print` line has a row per visit and the per tool fields below. They are logged only: nothing in a tool change, a warning or a stop reads them. Times are the printer's motion clock in seconds; the pickup's end is where the change's moves end, the park where the parking moves end. The temperature and the forces come from what the clog watch already reads (the heater once per load cell batch, the force and extruder speed per sample); nothing is added to a tool change. These fields are new in this beta and leave `"v": 4` as it was: a reader that does not know them skips them.

| Field | What |
|---|---|
| `visit_keys` | the order of a row (below) |
| `visits` | rows as lists: the first 100 visits of the print, then its last 50 |
| `visits_head` | how many of the rows are the first visits |
| `visits_n`, `visits_cut` | every visit of the print, and the rows between the first and the last ones not kept |
| `extrude_factor` | Klipper's extrusion factor (`M221`) at the print's start |

Visit rows:

| Key | What |
|---|---|
| `tool` | the tool |
| `n` | the change that started the visit (its number in the print, as in `changes_n`); 0 for the tool on the head at the print's start |
| `pick_c` | the nozzle temperature at the pickup: the first reading with the tool on the head, before the pickup heats it; empty for the print's first visit |
| `dock_s` | seconds in its dock, from its park to this pickup; empty at the tool's first pickup of the print |
| `heat_s` | seconds from the pickup's end until the heater was within 1 °C of its target (negative: already there before the pickup ended), read once per load cell batch |
| `ext_s` | seconds from the pickup's end to the visit's first extrusion the clog watch sees (a purge station's push and the latch moves are not counted) |
| `len_s`, `mm` | the visit's length in seconds, and the filament it moved forward in mm from its first sample the clog watch sees after the pickup's end (deretractions included; the change's own moves and a purge station's push before that sample are not) |
| `drops`, `drop1_s`, `drops30` | the clog watch's force drops in the visit, seconds from its first extrusion to its first drop (empty with none), and the drops in its first 30 s of extrusion (the rest: `drops` minus `drops30`) |
| `early_n`, `early_g`, `early_flow` | the samples of steady speed in the first 20 s from the first extrusion (the same samples as the force tables): their count, mean force in grams and mean flow in mm³/s |
| `late_n`, `late_g`, `late_flow` | the same after the first 20 s |
| `min_g`, `min_at` | the lowest force under 0 g (a pull on the filament) and what the extruder did then: 1 extruding, -1 retracting, 2 deretracting, 0 not moving (a travel and a standstill are not told apart); empty when the force never went under 0 |
| `base_g` | the resting force the clog watch measured the visit's forces against, at its first extrusion (the watch does not zero at a pickup: it follows the force at rest, so a shift between visits shows here) |
| `ef` | Klipper's extrusion factor at the visit's start, only when it changed since the last one written |
| `stopped` | empty for a whole visit. `pause`: the print was paused in it (a held pickup and the visit its redo begins included); `cancelled`, `error` or `shutdown`: the print ended in it. Its times are not a stay's: leave the row out. A tool that came onto the head with no INDX tool change (a tool manager that does not send INDX's change events, a tool swapped by hand) gives no row |

Per tool, in `tools`:

| Field | What |
|---|---|
| `flow` | the slicer's flow ratio for the tool (`FLOWS=` of `INDX_PRINT_START`); empty without it |
| `pa` | the pressure advance and its smooth time wanted for the tool when its first visit that was not stopped ended |
| `visit_stats` | over every visit of the tool that was not stopped: `pick_c`, `dock_s`, `heat_s`, `ext_s`, `len_s`, `mm`, `drops`, `drops30`, `drop1_s`, `early_g`, `late_g`, `min_g`, `base_g` as `[n, mean, sd, min, max]` |
| `drop_t_hist` | the tool's drops by seconds from their visit's first extrusion: under 10, 10 to 30, 30 to 60, 60 to 120, 120 to 300, over 300 |
| `early`, `late` | the early and late samples of every visit that was not stopped, together: `[n, mean force g, mean flow mm³/s]` |

`FLOWS=` is a comma list per tool like `TEMPS=` (the Print tab's start G-code has it). With a remap it is in docks. A value that is not such a list (a word, 0, 10 or more) is left out without an error, and an older start G-code without it prints as before. INDX Macros accepts it and does nothing with it. Size: about 110 bytes a row, at most 150 rows (some 17 kB), the per tool fields about 1 kB a tool. The condensing of older prints keeps `early`, `late`, `drop_t_hist`, `flow` and `pa` and drops the rows and `visit_stats`.

**Drop record.** What the clog watch's limits for skipping (`drop_g`, `drop_ms`, `skip_count`, `skip_window`) are set from: at what force, speed and moment the drops it counts come. It is logged only: nothing that is flagged, warned or paused reads it. It is built when a drop counts, never per load cell sample, from values already at hand (the heater is read once per load cell batch as before; Z is one read of the motion history per drop). A tool with no drop in the print has none of these fields, and a print with no drop has no `drop_keys`. These fields are new in this beta and leave `"v": 4` as it was.

| Field | What |
|---|---|
| `drop_keys` | the order of a drop row (below) |

Per tool, in `tools`, only for a tool with drops:

| Field | What |
|---|---|
| `drop_rows` | rows as lists: the tool's first 20 drops of the print, then its last 10 (`drops` counts them all) |
| `drop_head` | how many of the rows are the first drops |
| `drop_peak_hist` | every drop of the tool by its peak force, 500 g bins (the key is the bin's start; `10000` is 10000 g and over) |
| `drop_pct_hist` | every drop by its size as a share of its peak, 10 % bins (`100`: the whole peak or more) |
| `drop_v_hist` | every drop by the commanded filament speed, in the force table's 0.5 mm/s bins (`50.0` is 50 mm/s and over) |
| `drop_prime` | the drops in the print start's priming (counted in the histograms and rows too) |
| `drop_finds` | per skipping finding of the tool, its drops as `[gap s, peak g, drop g]` in print time order, the gap from the drop before it (empty for the first); the first 3 findings, then the last 3, at most 10 drops each |
| `drop_finds_n` | every skipping finding the drops made (a finding only counts while none is open: a reported one, or the first of the print) |

Drop rows:

| Key | What |
|---|---|
| `s` | seconds from the first extrusion of the tool's visit (as `ext_s`); empty when the visit is not known |
| `peak_g` | the force at the climb's peak before the drop, g |
| `drop_g` | the fall from the peak to the sample that counted it, g |
| `fall_ms` | the time from the peak to that sample, ms (at most `drop_ms`) |
| `v` | the commanded filament speed, mm/s |
| `temp` | the nozzle temperature of the load cell batch, °C |
| `steady_ms` | how long the commanded speed had held steady before the drop, ms (a drop counts after `steady_ms`, 150) |
| `z` | the head's Z at the drop from the motion history; empty when not at hand |
| `find` | 1: this drop made a finding of skipping (the `skip_count`-th in `skip_window`), else 0 |

Size: about 45 bytes a row, at most 30 rows a tool; the histograms at most 21, 11 and 101 bins; the findings at most 6 of up to 10 drops. With the widest values and every bin and row full that is at most about 5 kB a tool, 40 kB for an 8 tool print, whatever the print's length or its tool changes; a measured 4 tool print of 2,700 changes with drops on every tool grew by 7 kB. The condensing of older prints keeps the histograms, `drop_prime` and `drop_finds_n` and drops `drop_keys`, `drop_rows`, `drop_head` and `drop_finds`.

A print that runs for days never waits for the log to be condensed: each time the live log passes twice its size limit (`log_max_kb`) it is rotated. The first part stays as `indx_log.0.jsonl` (the log before the print and the print's start), the newest as `indx_log.1.jsonl`, and the parts between them go: their lines are counted in the print line's `log_cut`, and when the newest settings line went with them the print end writes it again, so the `print` line's `settings` hash always has its line. Kept: the head, the newest lines (at least twice `log_max_kb`), the print and summary lines. Lost: the lines in between (the per-change pickup, park cooling, re-zero and position lines of the middle of the print, and any other line written then), counted by kind. The lines that matter most are not lost: see the kept copies below. Once the printer is idle the parts are condensed into one log again. `indx_log.state.json` beside it keeps each part's size and line counts, so a start reads only the end of the log.

**A shutdown.** Klipper says only "MCU shutdown" when a board (MCU) shuts down, and the reason a moment later. The log's `shutdown` event waits for it and has both, for example "MCU 'mcu' shutdown: Timer too close", with the time, the print state and the tool of the shutdown. When no reason comes the event is written without one after 0.2 s, or at once when Klipper restarts. The board's name is the one in your config and stays, as it does in `klippy.log`. Every other shutdown is written when it happens, in Klipper's own words.

**Kept copies.** The writer thread also copies, at the moment it appends them, the lines a long print must not lose into a small file of its own, `indx_log_kept.jsonl` (with `indx_log_kept.0.jsonl` as its older part). Each copy has its original time and fields and `"kept":1`. What is copied: every event of level `error`, `stop`, `warn` or `warning` (a failed pickup or park, `hold_stop`, a shutdown, a Klipper error message, a heater watch stop, a retract hold, INDX notifications), the clog watch's findings (event kind `clog_finding`), a Klipper start, feedback and troubleshooting lines, each print's start marker and each settings line. What is not: the per-change lines of a good print, setup steps, and the host stall and memory warnings (they can come at every tick; the print line's `host` counts them). The start marker is the event `print_start`, written once per print when the print begins, with the same `ref` as the print's `summary` and `print` lines. The file is bounded on its own: an eighth of `log_max_kb` (at least 64 kB) in two parts, the live file at most half of it. When the live part is full it becomes the older part and the part before it goes (a hard link, then a new empty file, the way the log rotates, so a crash at any step leaves a readable file and the next start finishes it). It is never read or parsed while it grows, and it is not condensed: the compaction leaves it to its own cap, so a kept line that is no longer in the log is still there. `INDX_SUPPORT_LOG CLEAR=1` removes it with the log.

| Field | What |
|---|---|
| `ref`, `start`, `end`, `result` | the print, and how it ended |
| `secs`, `filament_mm` | print time and filament (print_stats) |
| `tool0` | the tool on the head at the start |
| `keys`, `changes` | one row per tool change, in the order of `keys` (below) |
| `changes_cut` | rows beyond 200 (`max_changes`), counted, not kept |
| `spot_why` | why the infill spot return was not used, counted |
| `homes` | the Z home touches the print added (`z_touch_hist`: mm, bed °C, kind 1 scanner seek / 2 load cell / 0 other): the first homes by bed temperature |
| `scanner` | the print's scanner mesh: bed temperature, `twist` (1 with the scanner's twist map, 0 without), points, range, drift, the quality numbers (worst outlier, spread, direction difference) |
| `host` | Klipper's resident memory (highest seen), its peak, swap, the host's lowest available memory (sampled every 30 s) and total |
| `stall` | the stall watch's stalls in this print: `n`, `max_s` (the longest), `s` (all together); without the per-print numbers the session's `session_n` and `session_max_s`; left out when there were none |
| `pellets` | purge station pellets made in the print (a station that counts them) |
| `refill_loss_mm3`, `park_cool_mode` | the settings these ran with (the refill loss in force at the end of the print, a live `INDX_REFILL_TUNE` value included) |

Change rows:

| Key | What |
|---|---|
| `from`, `to` | the tools |
| `bucket_s` | the purge station visit after the change, from its first to its last mark (a station that marks its visits); empty without a visit |
| `drag_g`, `flow_g`, `purges` | the station's eject drag, the purge's flow reading, the purges it took |
| `frozen`, `short_mm` | the lock met frozen filament (`_INDX_LOCK_PAST.frozen`), and how far short of its target the latch stayed |
| `cool_from_c`, `cool_c`, `cool_s` | the park cooling of the parked tool (`_INDX_PARK_COOL.last`): from, reached, seconds |
| `refill_mm` | the refill pushed back at the end of the change after a purge station visit (or INDX's own retraction), the refill loss and the tool's adjustment included (`_TC_INFILL.last_refill`); empty when there was none |
| `spot` | the return over the infill: 1 when the incoming tool's infill line was used, 0 when not |

How it is gathered: a reactor timer reads print_stats, macro variables and module status once a second during a print (every 5 s otherwise). A change is the time `_TOOLCHANGE_VARS.change_busy` is set; its pickup and park cooling are read when it clears, its station visit and infill return when the next change starts or the print ends (they run after `CHANGE_TOOL`). No gcode, no move, no wait and nothing in the tool change macros. Size: about 60 bytes a change, at most 200 rows (some 13 kB), the rest under 1 kB. The log's own condensing keeps summary lines like other lines.

`INDX_PRINT_SUMMARY` shows the last one in short.

## Tool Change Events in the Support Log

Every event line carries `ver`, the INDX version (read once at the start, then kept), and `ld`, whether its tool had filament recorded (1) or not (0); a line without a tool has no `ld`. A start line from an earlier beta also carries the version as `indx`; new start lines carry `ver` only. Each field below is written only where it applies; a field that does not apply is left out, never written as 0. The last column says where a force was read: in the dock (the ooze stopper and the dock magnets act on the tool there) or out of it. A value read in the dock is never compared with one read out of it.

The `pickup` event (one per seat check):

| Field | What | Read |
|---|---|---|
| `seat_g` | the seat weight against the empty head | out of the dock |
| `lock_g`, `lock_pos`, `lock_force` | the lock's force (an empty tool: its clamp peak while closing), where the latch ended, and whether the lock reached its target (1), did not (0) or was not a force lock (-1) | out of the dock |
| `ok`, `short`, `ambiguous` | the verdict, a lock at its travel limit, a weight that says a tool is there although the check failed | |
| `floor_g`, `p_g` | what the seat check went by: its one floor (`seat_floor_g`) and P, the larger of the seat after the lock and the hold after the peel, both against the empty head. Under the floor it stops; the levels below are logged, they decide nothing | out of the dock |
| `pass_g`, `conf_g` | the tool's own seat levels, for comparison only since this update (before it they decided): the strict pass level (a lock at its travel limit) and the confirm level (a lock that reached its target) | levels for a reading out of the dock |
| `loose_g`, `loose_t`, `loose_hit` | the loose tool level, which under the floor decides whether the tool stays recorded on the head, whether it was the tool's own (1, from its seat) or `retry_empty_max_g` (0), and on a failed check which side of it the weight was (1 at or over: a tool on the head, 0 under: an empty head) | level for a reading out of the dock |
| `over_g` | an empty tool: the over-force limit in force (`latch_over_force_mult` times its clamp) | level for a reading out of the dock |
| `peak_g`, `peak_need_g` | an empty tool's close: its clamp peak while closing and what it had to reach (`close_peak_frac` of its calibrated peak; none while it has none or during a calibration) | out of the dock |
| `hold_g`, `hold_need_g`, `hold_pos`, `loading` | the close after the peel: the hold standing still after the peel, what it had to hold, the latch position it was read at, a loading pickup | out of the dock |
| `hold_shift_g` | only when the hold's need came down for it: how far the park before left the load cell shifted (the empty head the hold is read against) | out of the dock |
| `dock_built_g`, `dock_push_g` | the close after the peel's clamp sense: the force already built where the sensed move started and the largest push before the clamp (the misload sign) | in the dock |
| `lock_built_g`, `lock_push_g` | only when the close out of the dock was the sensed lock (a tool with filament, a misload suspect, a loading pickup): the force built where it started and the push during it | out of the dock |
| `latch_stop` | this pickup's own latch homing, mm into its search (only when it homed) | no force |
| `onset_mm` | where this pickup's clamp started, mm of latch travel from its stop (only when its clamp sense read one); logged only | in the dock |
| `empty_g`, `empty_park`, `relax_g`, `relax_s` | the empty head the check weighed against (from the park check: `empty_park` 1) and its shift from the last park's | out of the dock |
| `dock_skew_g` | a dock check's pickup only (`INDX_DOCK_CHECK`): its in-dock reading against the hold | the dock check's own comparison |
| `sensed`, `lc_mcu` | every sensed latch move since the last pickup line (the first of a close after the peel is the clamp sense in the dock) | as each move |
| `fast`, `tool_changes_total` | `[indx_tc_fast]` on, the change counter | |

Before this beta the pickup line had `built_g` and `push_g`: on an empty tool they were the clamp sense's, read in the dock, on a tool with filament the lock's, read out of the dock. They are now `dock_built_g`, `dock_push_g`, `lock_built_g` and `lock_push_g`.

The `park` event (one per park check, out of the dock): `change_g` (the load cell change at the park), `limit_g`, `stopper`, `ok`, `own_n` (logs from before this update only: parks in an ooze stopper dock's own normal, no longer kept), `empty_g`, `stick_g`, `stick_s`, `latch_stop` (this park's latch homing in the dock, mm, no force), `drv_c` (the latch driver's temperature in C, as Klipper's driver check read it in the last second; a TMC2240 only, and absent while the latch motor is off), and what the check worked out: `under` (1: the change was under the usual limit `min_change_g`), `blind` (1: a weak tool whose release the load cell cannot tell, left to the hanging tool check), `med_g` (the median of the ooze stopper dock's own normal it compared with, once it has one), `oob` (1: this park's latch homing was out of its window, the hanging tool check follows).

The park record also has these fields, each only when it applies: `head_s` (seconds the tool had been on the head, from its lock; absent after a restart and for a tool recorded by hand as locked; `stick_s` is counted from the pickup's seat check and kept as it was), `late` (1: the latch stop was late for the one band every dock shares, from 1.2 mm into its search or no stop on the first try; 0: not; only for a park the band fits), `mark` (1: a stop of 1.8 to 2.7 mm, as if the first moves of the park turned nothing, not a diagnosis), `again` (1: the park homed twice), `hard` (1: the latch was opened from a hard lock's known spot, the band does not fit), `race` (1: a race mode park, which has no check; 0: a park run with its check off) and `sg`, the latch homing's StallGuard values as a list of seven: lowest, highest and mean at speed, the reading at the stop, the readings under speed, in the start-up window, and single ones under the stop level (null: not known; the first homing's when it homed twice). `odd` marks a park that passed the check but looks as if the tool stayed on the head or the load cell shifted: `way` (the reading changed toward a seated tool, not away from it), `empty` (the head now reads `min_change_g` or more to the seated side of the empty head before, and the change was less than half of that) or `way,empty`. `odd_g` is that shift of the empty head in grams, when an empty head from before is known: the one this tool's pickup weighed against, else the last passed park's, at most an hour old and with the same load cell calibration. A normal park has neither. The mark is for the log only and changes nothing at the park. <!-- EL-TC-178 --> A park without a verdict (no load cell reading, race mode or the check off) is logged as `park, not checked`, with no `change_g`, `limit_g`, `stopper`, `ok` or `own_n`, so a missing verdict is not read as 0 g or as released.

A park that the check after it stopped is an event of its own, `park_stop`, next to the park's: `why` is `hang` (the tool may hang on the head) or `probe` (the latch clamped a tool after it).

Lines of their own:

| Event | Fields | Read |
|---|---|---|
| `hold_stop` | logs from before this update only (the hold after the peel no longer stops a pickup): the hold stopped a pickup: `hold_g`, `need_g`, `ref_g` (the seat it came from), `cal` (0: the default `seat_ref_min_g`), `hold_pos`, and `shift_g` when the need had come down for the park's load cell shift; `empty_g` (the empty head before the pickup), `empty_park` (1: that reading came from the park), `empty_shift_g` (the park's shift), `hold2_g` (a second reading 0.3 s later, only between the loose level and the need) and `held` (1: the print was paused, not stopped) | out of the dock |
| `latch_nostop` | a park's latch homing in the dock that found no stop: `again` (1: the second try after the back-off), `moved_mm`, `thresh` (the StallGuard threshold), the StallGuard values it ran in (`band_min`, `band_max`, `band_mean`, `band_n`) and how many samples it did not judge (`slow_n`, `early_n`, `low_n`) | no force |
| `latch_again` | a park's second latch homing in the dock (after one with no stop) that found a stop: `stop_mm` (mm into its search), `first_mm` (the first search's travel), `total_mm` (the latch travel both made up: the first less the back-off, plus the stop), `short_mm` (what the unlock ran short by when the stop was further in than the back-off and used, else 0), `used` (1: the latch taken as open and homed, the head probed after the exit; 0: not trusted, the stop) | no force |
| `rezero` | the pickup's load cell re-zero before a probe: `rz_g` (its move), `limit_g` (the jump that counts as a lost tool), `base` (1: against the last seated zero, 0: against the calibration), `weak` | out of the dock |
| `home_seat` | every seat read of G28, and of a tool change or park with Z not homed, that had a reading (before this update: only the reads that passed, and a refused read with no tool recorded was named "passed"): `seat_g`, `min_g`, `ok` (1: seated against every zero used; with no tool recorded that is the read that refuses, 0 an empty head), and the text says which. With a park's empty head from the last 10 minutes as a zero, `cal_g` (the reading against the load cell calibration), `zero_g` (the park's empty head) and `zero_s` (its age, s); `strict` 1 when a tool was recorded, so that zero could only make the check stricter, and `forced` 1 when it did: seated against the calibration, not against the park's empty head, so the push test decided. The lock mark as it stood: `lock_short` (the saved variable), `mark_short` and `mark_cleared` (the last lock's mark in memory), `lock_pos` (the latch position of the last lock, -1 none). The temperatures and the stall reading below | out of the dock |
| `confirm_empty` | `INDX_CONFIRM_EMPTY` used by a seat check: `seat_g` (what the load cell read against the calibration) and `age_s` (how long before the confirm was given). A person's word stood in for the weight once; nothing was stored | out of the dock |
| `pickup_pos` | logs from before this update only: the pickup position check, now gone, that passed, was still learning, read off once or only warned: `on_mm` (the clamp onset), `dev_mm`, `lim_mm`, `n`, `v`. The pickup line's `onset_mm` has the onset now | |
| `wear` | a tool's baseline that starts over because the load cell calibration changed: `cpg_old`, `cpg_new`, `ref_old`, `ref_new` | |
| `setup_mark` | a setup step marked done by hand (`INDX_SETUP_MARK_DONE`): `step` (xy, z or clean), `src` (hand; none when a hot clean that ran takes the mark back), `tool_changes_total`. The mark itself, with its date, is in `indx_cal` `marks` in the bundle's settings | no force |
| `lc_weight` | the known-weight calibration's result: `ok`, judged against `used_min` (cycles), `spread_max` (%), `flip_max_g` and `chg_max` (the largest change of counts per gram, 0.3 = 30 %) | head empty and loaded by the weight |
| `lc_plausible` | a new load cell calibration judged against the one in use: `route` (hand, hand_keep, dock, slide: the latch spring; refine, lock: every tool's seat; weight), `cpg_old`, `cpg_new`, `ratio`, `verdict` (ok; far: beyond `limit`, a ratio of 1.5 either way for the spring, a change of 0.3 for the seats; range: a first calibration outside `lo` to `hi`; inuse: the value in use outside `lo` to `hi`, so the new one is asked about whatever it is; weak: the lock hardly moved the load cell and nothing was calibrated, with `pct`, the change in % of the sensor's range; cold: a refinement on a cold printer that changes more than 5 %), the refinement's temperatures where the printer has them (`bed_c`, `chamber_c` from the park cooling's sensor, `drv_c` the latch driver) and `cold` 1 when the bed was under 30 °C, `choice` (auto, ask, keep, again, weight, none), `est` (1: the new value read against the calibration in use before it was applied) | the seat out of the dock |
| `cam_xy` | an automatic camera XY run in the INDX Suite interface, one line per run: `res` (per tool `pass`, `check` when its own check failed, `aside` when no nozzle was found and it was left for you), `ref` (the reference tool), `drift_mm` (its move between its first and last visit), `runfail` (the run-level checks that failed: nothing was saved), `saved` (1: the run's results were saved), `one` (1: a one-tool run) | the camera |

The `park`, `pickup`, `home_seat`, `confirm_empty`, `lc_plausible` and `lc_weight` lines also carry, where the printer has them, the temperatures it already reads: `bed_c` (the bed), `chamber_c` (the sensor park cooling names, else one named for the chamber), `coil_c` (the scanner coil), `board_c` (the INDX tool board), each left out when the printer has no such sensor or it reads nothing. And the last stall reading of a latch move that stopped on StallGuard: `sg` (the reading at the stop), `sg_mean` (the mean at speed before it) and `sg_s` (seconds since that move). Nothing is read for them: they are the values the printer holds at that moment, so a park or pickup takes no longer. They are for finding out which temperature, if any, follows the load cell's zero on a given printer. <!-- EL-DATA-018 -->

Saved with the lock values of each tool: `t<n>_cal_out`, 1 when `INDX_CAL_LOCK` measured them out of the dock as it does now (after the peel), 0 or missing for an older or unknown way. It follows the tool through the library and shows in the support bundle's settings; no check reads it yet.

## Hot Clean, Filament and Heater Events in the Support Log

What the hot clean's target, the heater model's limits and the filament presets are set from. They are logged only: nothing that passes, warns or stops reads them, and nothing is added to a tool change. Each line carries `ver` and `ld` like every event line, and each field is written only where it applies.

The `hot_clean` event: one per tool and hot clean run (`INDX_HOT_CLEAN`, and `INDX_CAL_CLEAN` in the setup), written with the verdict whether it passed or not. Every value in mm is against the tool's expected contact, the frame of the run's own console lines.

| Field | What |
|---|---|
| `done` | the verdict: 1 clean (within `target_mm`), 2 settled (two checks in a row within 0.015 mm, or three within 0.025 mm), 0 neither |
| `judged` | 0 when its taps still read the bed lower than Z0 after Z homed again: not judged and not marked clean; then also `low_bed_mm`, how much lower |
| `first_mm` | the first tap: the cold Z check before any pass (within `target_mm` there, the tool is clean with no pass) |
| `checks_mm` | every pass's cold Z check, in order: one per pass, so never more than the run's pass limit (`hot_clean_passes`, or `PASSES=`), and at most 20 |
| `hot_mm` | the first pass's hot tap; left out when no pass tapped hot |
| `growth_mm`, `growth_raw_mm` | how much longer the nozzle is hot than cold as the run used it (held to 0 .. `hot_growth_max_mm`, or the tool's expansion profile) and before holding; left out when it was not measured |
| `low_mm` | the lowest cold check of the run |
| `target_mm` | `hot_clean_target_mm` in force |
| `relative` | 1: the setup (before the Z offsets exist), where agreement counts from the first tap and a settled tool counts as clean |
| `passes`, `pass_max` | the passes it ran and its limit |
| `rehomed` | 1: a tap read the bed lower than Z0, so Z homed again and the tool was cleaned once more; the line is that second round's |

The `fil_measure` event: one per filament measurement (`LOAD_FILAMENT MEASURE=1`).

| Field | What |
|---|---|
| `material`, `mat_src` | the material measured: `type` when `TYPE=` named it, `recorded` when it is the one recorded for the tool, `none` (CUSTOM) when neither |
| `fil_hc`, `fil_density`, `fil_dhc` | the heat capacity (J/g/K) and density (g/cm³) as applied, read back from the live heater model, and their product (the heater model uses only the product) |
| `temp_c` | the load temperature |
| `applied` | 1: read back and recorded for the tool; 0: the measurement could not be read back (no values then) |

The `prime_flow` event: one per `PRIME_CLEAN` flow check (full install), written whether it passed or not, so the pass level (52 g) can be set from real primes. The values are read where the check reads anyway: no wait or move is added.

| Field | What |
|---|---|
| `ok` | 1 the tool extruded, 0 it did not (the pause) |
| `peaks_g` | the peak extrusion force of every try, in order, in g (at most 12) |
| `idle_g` | the idle noise: the same reading with the extruder still, before the first try (the load cell's mean over its last 0.5 s less its lowest) |
| `rest_g`, `fed_mm` | the resting force before the first try, and the filament fed between tries |
| `material`, `nozzle`, `cht` | as saved for the tool |

The `prime_low` event: one per extra tap beside the Z homing spot (full install), which a print start makes when the purge lane reads more than 0.5 mm lower than Z0 says (see [A Purge Lane That Sits Lower](prime-clean.md#a-purge-lane-that-sits-lower)). Written whatever was decided, so the limits can be set from real ones. All taps in mm against the expected contact.

| Field | What |
|---|---|
| `coast_mm`, `second_mm` | the coast tap, and the wipe tap (a tool that is only primed: the tap at the line's start); `second_mm` is left out when the coast tap alone was lower than `max_mm` |
| `home_mm`, `good` | the tap beside the Z homing spot, and 1 when the load cell rated it good |
| `verdict` | `follow` the lane is low and was followed; `zero` Z was homed wrong; `lane` the lane is lower than `max_mm`; `high` it read high there; `unusable` the tap could not be used. All but `follow` stopped the prime |
| `one` | 1 for a tool that is only primed |
| `mesh_mm` | the bed mesh's Z at the extra tap |
| `ok_mm`, `max_mm` | the limits in force (`home_ok_mm`, `lane_low_max_mm`) |

The `heat_watch` event (the heater soft stop's stops, its model gap warning, its heater off guard and the largest deviations of a print, `rule` A, B, M, M-warn or off, none for the print's line) also carries what the heater model's fan and filament terms worked with at that moment:

| Field | What |
|---|---|
| `fan` | the part fan's speed, 0 to 1 (the part fan chosen in the hardware checks, else `[fan]`); left out on a machine without part cooling |
| `material` | the material recorded for the tool on the head (`t<n>_material`; empty for an empty tool); left out with no tool on the head |
| `fil_density`, `fil_hc`, `fil_dhc` | the filament density and heat capacity in use and their product |
| `fil_src` | where those came from: `live`, the heater model itself (what it runs with now, the source of truth); `saved`, the tool's `t<n>_fil_density` and `t<n>_fil_hc` (restored at every pickup) when the live model cannot be read |

## The Support Bundle

`INDX_SUPPORT_BUNDLE`, or Make a support bundle in the INDX Suite interface (the box button in the header or Support bundle in the footer, on every tab; also Help, Still Stuck?, and Settings, Support log), writes one zip in `~/printer_data/logs/` (`indx_support_<date>-<time>.zip`). The interface offers it for download through Moonraker's logs folder. Nothing is uploaded.

| File | What |
|---|---|
| `README.txt` | what is in it, what was taken out, the Klipper and INDX versions, the random install id, the printer's clock as its offset from UTC |
| `REPORT.md` | one page of what the files below say, counted and sorted by fixed rules: [The Support Report](#the-support-report) |
| `indx_log.jsonl` | the support log, a long print's parts joined oldest first (at most 4 MB: then the first part's end and the newest lines, with a `{"type":"cut","bytes":...}` line where lines were left out) |
| `indx_log_kept.jsonl` | the kept copies (above), redacted like the log; only when there are any. A line can be in both files |
| `indx_trends.json` | the wear trends, tool names replaced by T numbers |
| `settings.json` | indx_clog's settings snapshot: the printer.cfg sections INDX reads, the INDX macro variables and interface overrides, the saved INDX variables and calibration, the load cell. Archived tools and docks are listed by usage counts and dock place only, without names or notes |
| `klippy.log` | Klipper's log from its start, the whole current file, with the bulk thinned: one `Stats` line in ten is kept (and every one in the minute before an error, a shutdown or a `Timer too close`), the `toolhead: max_velocity:` lines are left out, and a line in the log says how many were left out and where. Tracebacks and error messages are whole. The newest config dump is kept in full (Kalico writes the whole config into the log at every start, about 1 MB) and each earlier one is one line that says how long it was and whether it was the same. A log of more than 24 MB after thinning is cut at its oldest end, with a line that says so and its tracebacks at the end; the newest config dump stays. A log that was rotated while the bundle read it is read as it was when the bundle started. When the log has less than 2 MB of lines (`klippy_kb`, or `KLIPPY_KB=`; it is new, or Klipper was restarted often), the logs before it (`klippy.log.<date>` or `klippy.log.1`, packed `.gz` copies too) are added, thinned the same way, newest first and the oldest on top, each under a line with its name, until the 2 MB are used |
| `moonraker.log` | its last 1 MB (`moonraker_kb`, or `MOONRAKER_KB=`) |

Taken out of every file, line by line: IPv4 and IPv6 addresses, MAC addresses, URLs, host names (this host's own name and names under common network domains), passwords, tokens and API keys (`key=value`, `"key": "value"`, Bearer headers, 32 hex digit keys, UUIDs), Wi-Fi names and keys (ssid, psk), e-mail addresses, serial device ids, CAN uuids, user names (`/home/<user>` becomes `~`, the login name is replaced), tool names (next paragraph) and print file names (`.gcode`, `.bgcode`, `.3mf`, `.stl` and similar, which become a code that is the same for the same file; a name in quotes goes whole, apostrophes inside it included, and so does one after `file`, `printing`, `print`, `opened`, `selected`, `uploaded`, `loading` or `loaded`; an unquoted name with spaces and none of those before it goes from its last space only). Times, versions, git hashes and file names such as printer.cfg stay. Not included: print files, the console history (ask for a console copy), camera images, moonraker.conf.

**After a power cut.** A power cut can leave runs of empty (NUL) bytes in a log. The bundle writes `[<n> NUL bytes removed]` in place of each run, so the file opens as text.

**Tool names.** A tool's name becomes its T number (`<lib:n>` for a tool in the library). In `klippy.log` and `moonraker.log` it goes from every line. In the INDX log, the trends and the settings it goes from every text, note, list and field that can hold a name, the filament presets' names included, and INDX's own keys, numbers and fixed values (a material, a kind of event, a result) stay as they are. So a tool named "PLA" or "0.4" leaves `"material":"PLA"` and `"nozzle":0.4` whole, and every line stays valid JSON. A name that is a common word or a number (`print`, `PLA`, `225`) goes as a whole word only, not from inside `print_stats` or `1225.3`. Any other name also goes from inside longer words. Not replaced: a name of one or two characters, a name in small letters that stands alone in a field only INDX writes (the speed mode, for example), a name like "T10" (INDX's own word for a dock), a name written with other capitals than you gave the tool, and the names of tools you have since renamed, removed or archived.

For a Pi 3B: the files are streamed a line at a time into the zip (no log is held in memory, however long klippy.log is), in a background thread, refused during a print (no heavy IO while printing) and stopped if a print starts or the printer begins to move while it is made (a move, a home or an extrusion counts, a heater, fan or light being set does not; the partial zip is removed and an `INDX >` line says to make it again after the print), and only the newest 3 bundles are kept (`keep`). The support log download is separate; the bundle extends it with the logs support needs alongside it.

Options, in an `[indx_data]` section (not needed): `max_changes` (200), `klippy_kb` (2048), `moonraker_kb` (1024), `keep` (3).

## The Support Report

`REPORT.md` in the bundle is the page to start from, for whoever is asked for help: another user, support, or a program. It says what the bundle's logs say, in counts and short lists, so a reader does not start from megabytes of log. It is plain text under a few headings and reads the same in a text editor, on GitHub and pasted into a chat.

It is made by fixed rules that count, group and sort. It gives no cause and no advice, and it can miss what its rules do not look for: the files next to it are the source, and every number in it can be checked against them. The same bundle always gives the same report.

Every report says so under its first lines: it is made automatically, its counting rules rest on assumptions about how the logs are written, so it can be wrong or incomplete, and it is not a diagnosis and not a statement, advice or a support answer from Bondtech.

| Section | What |
|---|---|
| At a Glance | the INDX and Klipper versions, the install id, the tool count and tool change mode, the tool changes so far, setup progress, the time the INDX log covers, how many park and pickup records it holds, the INDX versions in the log, the least free memory in a print |
| What Stands Out | a numbered list from a fixed set, each only when the log has it: the last print's end when it did not complete, with the last stop inside it or, without one, the last error line; a stop that came more than once; parks whose latch homing found no stop, on either side of 30 minutes on the head (a fixed line to count by, not a finding); parks not confirmed released; parks the check after them stopped; docks with many late latch stops in their last parks (from the saved `t<n>_latch_late`); pickups not seated; Klipper shutdowns; setup steps to do again; a change of INDX version inside the log; Klipper stalls. Nothing else is looked for |
| Stops | the stop notifications, grouped by message (the same message with other numbers is one), newest first, each with its count, its newest and first time, and the tools its lines name, a slicer's own tool number left out (where they name none, the tool that was on the head when the line was written) |
| Around the Last Stop | the log's lines from 120 s before the last stop notification to 30 s after it, as they were written, at most 30 lines before and 15 after. The same around the newest error line, when there is no stop or that line is more than 30 s newer than the last stop |
| Error Lines | every error line of the console, Klipper's and INDX's, and the error events INDX logs itself, grouped the same way |
| Warnings | the warning notifications, grouped the same way |
| Parks by Time on the Head | one row per span of time the tool had been on the head before its park: the parks, how many had a latch homing that found no stop, how many the park check could not confirm released, how many found the latch stop late, and where the homing found its stop (median and range). The time on the head is `head_s`, from the tool's lock (`stick_s` in older logs) |
| Tools | per tool: the material and nozzle saved for it, its parks and pickups, the same counts as the table above (late stops included), pickups not seated and locks that stopped short |
| Prints | how the prints in the log ended, and the newest 10 with their length and tool changes; under each, the last stop notification the log has between the print's start and 5 s after its end, or else the last error line there |
| Setup | setup progress, the checks behind the steps by their state, and the newest setup steps that ended with an error |
| Settings Changed on the INDX Suite Interface | each setting saved from the interface next to the value the config files give it |
| Klipper | the shutdowns in the INDX log with the print state, and from `klippy.log` as the bundle has it (the earlier logs it put in front of a short one included, and said): starts, shutdown reasons, tracebacks by the error they end with, the Klipper version, each MCU's firmware version, Python and the CPU |
| How This Report Is Made | the rules below, in the report itself |

The rules a count depends on:

- **Where the counting starts.** The log keeps failures longer than the ordinary records of their days. Parks and pickups are counted from the oldest ordinary park or pickup record on, so a failure has ordinary records to be held against; older failures are counted apart, under the table.
- **A count is the least it can be.** The log writes the same message at most once in 10 minutes. Park and pickup records are always written.
- **Kept copies.** Stops, error lines, warnings and shutdowns also count the lines of `indx_log_kept.jsonl` that the log no longer has; a line in both files counts once, and At a Glance says how many the kept copies added.
- **A park with no latch stop.** A park counts as no stop when the log has a `latch_nostop` event, or the console line `INDX: latch homing found no stop`, at most 20 s before the park record of the same tool. The console line can also come from a homing that was no park's: without a park record it is listed apart. INDX versions from before the `latch_nostop` event leave only the console line, which the log writes at most once in 10 minutes: for such a log the report says that No stop is the least it can be.
- **Caps.** The report keeps 300 different messages apart per list, 20,000 park and 20,000 pickup records, and the newest 4,000 stop and error lines to find a print's last one among; a log the bundle can hold stays under all three. Past a cap the further lines are still counted, and the list says how many it did not keep apart. A section that cannot be made says so in its place, and the rest of the report stands.
- **Times** are the printer's clock, which `README.txt` names. A bundle from before the report existed has no such line: the report then takes the clock from a start line of `klippy.log`, and says UTC when there is none.

What is not in it: it is made from each file's lines as they go into the zip, after the redaction above, so it holds no file name, tool name or address that the bundle's files do not. It reads no feedback note. Of an MCU's firmware it shows only the version, without the build's date and the name of the computer it was built on. A message is cut at 300 characters, as the log cuts it. Every message taken from a log line stands in a code block, so a page that renders the report shows a `<file:...>` or `<ip>` code as the file has it.

It costs the bundle nothing to speak of: each line is read once as it is packed, in the same background thread (some 1.5 microseconds a line of klippy.log on a desktop computer, under 1 MB of memory for the largest bundles of the closed beta), and what the report keeps is capped, however long the logs are. A fault in the report never costs the bundle: the zip is then made without it, and `README.txt` names `REPORT.md` among the files not found. `REPORT.md` in a zip is, line for line, what `indx_report.py` gives for that zip.

**Off the printer.** For a bundle from before the report existed, or to make it again: `python3 klipper_extras/indx_report.py indx_support_<date>-<time>.zip` prints the report, an unpacked bundle folder works the same, and `-o REPORT.md` writes it to a file. It needs Python 3 and nothing else, on any computer: no Klipper, nothing to install, nothing sent anywhere. It reads the bundle's files by their names and runs nothing from the bundle.

**Asking for help with it.** Post `REPORT.md` or the whole zip, and say what you saw at the printer: the logs do not know what the tool or the print looked like. The report is as safe to post as the bundle is, since it holds nothing the bundle's files do not.

### What the Log Shows, on the INDX Suite Interface

The Help tab of the INDX Suite interface shows the report's stops where the troubleshooter is: the card What the Log Shows lists each different stop message in the INDX log, newest first, with how often it came, when (the newest, and the first) and the tools it names. Where a message points to one of the Help tab's problems, its row has a button that opens that problem with the tool picked. With no stop in the log it says so and shows the newest error lines instead. It is a count: no cause and no advice, and the stop that came most often is not by that what is wrong.

![The What the Log Shows card on the Help tab with two stops: once, a message that T3 is not extruding, marked "names T3", with the button Open: Little or nothing comes out of the nozzle; twice, Lost communication with MCU, marked "on the head: T1", with the newest and the first time and the button Open: The toolboard disconnects, or Klipper loses a board; below, Count again and the time span of the log that was counted.](img/page-log-shows.png)

*What the Log Shows with two different stops. Example values, not from a printer.*

The counting is the report's own, on the printer. `INDX_SUPPORT_REPORT` reads the INDX log and its kept copies, takes out the same values a bundle takes out, counts with `indx_report.py` and writes the result to `~/printer_data/logs/indx_report.json`: one file of at most some 16 kB, replaced each time. The interface reads that file and draws it; it counts nothing itself. So the card and a bundle's `REPORT.md` of the same log say the same, with the times in the printer's clock in both. `klippy.log` is not read for it, which is what keeps it short (the bundle's report has Klipper's part).

- **When it is made.** Each time the Help tab is opened with the printer idle, at most once in 10 minutes for a page, and from Count again on the card. Never during a print: the command refuses in a running or paused print, and one that is being made stops when a print starts or the printer begins to move (a heater, fan or light being set is no move), as a bundle does; the interface then asks again once the printer is idle. Make a support bundle takes over from a count that is being made. It runs in the background and adds nothing to a tool change.
- **Copy the report** (Help, Still Stuck?) puts the report in short on the clipboard, to paste where you ask for help: the newest stops and error lines with their counts, the tools whose park or pickup records count a failure, and the steps you have tried on the Help tab in this session. Under 2000 characters, so it fits one Discord message: when both do not fit, the count gives up its last lines and the steps you tried stay. Say what you saw at the printer with it.
- **INDX Macros** has no module that counts: the card says what to send instead (`klippy.log`, and what you have tried).

Nothing is uploaded: the file stays in the printer's logs folder, and the copied text goes where you paste it.

## Feedback per Print

The existing feedback questions (indx_clog, `_INDX_FEEDBACK_ASK`) are the per print prompt: they come only once the printer is idle, never during a print and never over another dialog, so they never block anything. A finished print asks "How did it print?" with Good, Blobs, Starving and Other. Blobs and Starving are the whole answer; Good and Other go on to "Could anything have been better?". Skip and Do not ask again stay, and the setting is the existing one (`_INDX_FEEDBACK.enabled`, Settings, Machine, Console and extras, or `INDX_SETTING MACRO=_INDX_FEEDBACK VAR=enabled VALUE=0`). A cancelled or failed print keeps Good, Had issues, Failed.

The answer is the feedback line in the support log (`kind: feedback`, `sign: blobs|starving|other`), carrying `print_ref`, the `ref` of that print's summary line. By hand: `INDX_FEEDBACK OUTCOME=issues SIGN=blobs`.

## Little Extras

All of them are plain console lines (`INDX > ...`), never part of an error or a warning, and never after a cancelled or failed print. One setting turns them off: Settings, Machine, Console and extras, Easter eggs (`_INDX_FUN.enabled`, `INDX_SETTING MACRO=_INDX_FUN VAR=enabled VALUE=0`).

- At the end of a finished print: the filament it used in grams and in fika units, one kanelbulle being about 65 g (`bun_g`): "about 2 kanelbullar". Grams from print_stats' filament length, 1.75 mm filament and the density of the print's tools (their recorded density, else a table by material).
- After a print over 3 hours (`fika_h`): "Dags för fika?"
- At a print's start on 4 October: "Glad kanelbullens dag!"; on Shrove Tuesday (47 days before Easter Sunday): a semla line.

The dates come from the printer's local date; `printer["indx_fun"].occasion` names the day (`national_day`, `midsummer`, `lucia`, `christmas`, `kanelbulle`, `semla` or empty).

## Dated Prime Line Tunes

With the prime line tune on (`_PRIME_SETTINGS.prime_tune`), some days play the day's tune instead of the usual phrase (`_PRIME_TUNES` in `macros/indx_suite_clog.cfg`), with its own setting `_PRIME_SETTINGS.dated_tunes` (Settings, Machine, Console and extras, Dated tunes; on by default):

| When | Tune |
|---|---|
| 6 June | Du gamla, du fria: the whole first verse when the line is long enough, else its first line |
| the week of Midsummer Eve (the Friday from 19 to 25 June), Monday to Sunday | Små grodorna |
| 13 December | Sankta Lucia |
| the rest of December | Nu är det jul igen |

Each tune has its whole first verse and its first line. The verse plays when it fits the line at `tune_tempo_max` (4 times the score's tempo) at most; otherwise the first line, which on a short line is cut at its end like the usual phrase. On the 12 mm prime line Små grodorna fits whole; the others play their first line. Everything else of the tune stays: the octave choice, the flow limit, axis aligned lines only, the same start, end and filament. The usual phrase is the closing line of Du gamla, du fria ("Din sol, din himmel...").

The notes are made by `tools/tune_tables.py` from published notation of traditional, public domain melodies; `tools/tune_tables.py --check` compares the table with them. Each tune's own tempo (Du gamla 69, Små grodorna 100, Sankta Lucia 96, Nu är det jul igen 100 quarter notes a minute) is folded into its beats, rests are held by the note before them (the line extrudes all along), grace notes are left out, and each tune is moved by whole octaves into the usual phrase's register.

Sources:

- Du gamla, du fria (melody traditional, Västmanland; words Richard Dybeck 1844): the LilyPond score on Swedish Wikipedia, https://sv.wikipedia.org/wiki/Du_gamla,_du_fria (G major); the B flat score on https://en.wikipedia.org/wiki/Du_gamla,_du_fria has the same intervals and rhythm. Its closing line matches the usual phrase note for note.
- Små grodorna (traditional, after the French "La Chanson de l'Oignon"): John Chambers' ABC collection, https://trillian.mit.edu/~jc/music/abc/Sweden/barn/Sma_grodorna_C.abc
- Sankta Lucia (Teodoro Cottrau's Neapolitan "Santa Lucia", 1849): John Chambers' ABC collection, https://trillian.mit.edu/~jc/music/abc/Sweden/xmas/SantaLucia_G.abc (SantaLucia_Gw.abc has the Scandinavian words, one note per syllable).
- Nu är det jul igen (Danish and Swedish folk melody): Stephen Merrony's arrangement in John Chambers' collection, the melody voice, https://trillian.mit.edu/~jc/music/abc/mirror/www.stephenmerrony.co.uk/nu_er_det_jul_igen.abc ; Swedish Wikipedia names it a folk melody (Julens önskesångbok, 1997).

## Support Log, Print Summary, Bundle and Feedback Overview

### The Support Log

With the full install the printer keeps a support log in `~/printer_data/logs/indx_log.jsonl`.

| Item | Detail |
|---|---|
| What is in it | A summary of every print, the setup steps that ran, tool changes and load cell readings, Klipper starts and shutdowns, errors, INDX notifications and a snapshot of the INDX settings and calibration |
| What is left out | Network values (addresses, host names, passwords, keys), serial numbers, file names and tool names. Home folder paths are cut to `~` |
| Size | Under 2 MB, by condensing older prints once the printer is idle |
| Download | The Help tab (Still Stuck?, Download the support log; the note next to the button says what is in it) or Settings, Support log |
| Sharing | INDX sends it nowhere; there is no upload. Share the file however you like, for example on the Bondtech Discord or with a support ticket. Prepare a support ticket, on the same card, writes a summary of what you tried to go with it |
| Commands | `INDX_SUPPORT_LOG` shows its size, `INDX_SUPPORT_LOG CLEAR=1` empties it |

A print of many days is never held up by the condensing: its log is split into parts on the way (the first part and the newest stay, a count of the lines between them goes into the print's line) and joined again after the print.

### Print Summary and Support Bundle

Nothing leaves the printer by itself: the data stays in the support log, and goes out only in a file you make and send.

**Print summary.** Each print adds one compact `summary` line (at most 200 change rows, some 13 kB) to the support log when it ends; `INDX_PRINT_SUMMARY` shows the last one. Per tool change: the purge station visit (time, drag, flow, purges, from a station that reports them), whether the lock met frozen filament and how far short it stayed, the park cooling temperatures and the return over the infill. Per print: its Z home touches with the bed temperature, the scanner mesh's quality numbers, the host's memory and, when Klipper stalled, how often and the longest stall. It joins the print's own line and your feedback answer through the same `ref`.

**Support bundle.** Make a support bundle (the box button in the header, Support bundle in the footer, Help, Still Stuck?, or Settings, Support log), or `INDX_SUPPORT_BUNDLE`, writes one zip in the printer's logs folder for download; it is not uploaded. It is made in the background, a line at a time (fine on a Raspberry Pi 3B), not during a print, and the newest 3 are kept. Details: `docs/beta-data.md`.

- **Contents:** the support log, the wear trends, the INDX settings and calibration with the printer.cfg sections INDX reads, klippy.log from its start and 1 MB of moonraker.log.
- **REPORT.md:** one page of what those files say, counted and sorted by fixed rules: the stops and errors and how often each came, the lines around the last stop, parks by time on the head, a row per tool, the prints, setup, the settings changed in the INDX Suite interface, Klipper's shutdowns and tracebacks. No cause and no advice. Start from it when you ask for help or help someone else. See [The Support Report](#the-support-report).
- **In the INDX Suite interface (full install):** the Help tab's card What the Log Shows lists the report's stops from the INDX log, newest first, each with a button to the problem it points to, and Copy the report (Still Stuck?) puts them in short on the clipboard with what you have tried. `INDX_SUPPORT_REPORT` makes the count, never during a print. See [What the Log Shows, on the INDX Suite Interface](#what-the-log-shows-on-the-indx-suite-interface).
- **klippy.log:** the `Stats` lines thinned to one in ten, the toolhead limit lines left out, tracebacks whole, repeated config dumps cut to a line, and the logs before it when this one is short, newest first.
- **Taken out of every file:** IP and MAC addresses, URLs, host and user names, passwords, tokens and keys, Wi-Fi names and keys, e-mail addresses, serial ids and tool names.

### Little Extras

Friendly console lines, never in an error or a warning and never after a cancelled or failed print:

- at the end of a finished print, the filament it used in fika units (about 65 g to a kanelbulle),
- "Dags för fika?" after a print over 3 hours,
- "Glad kanelbullens dag!" at a print's start on 4 October,
- a semla on Shrove Tuesday.

One setting turns them off: Settings, Machine, Console and extras, Easter eggs (`INDX_SETTING MACRO=_INDX_FUN VAR=enabled VALUE=0`).

### Feedback After Prints (Beta)

With the full install, INDX asks a few questions so beta testers' experience reaches Bondtech.

**After a print** that finished, was cancelled or stopped with an error, and at the first start after Klipper shut down (not after an emergency stop):

| After | Question and answers |
|---|---|
| A finished print | "How did it print?" Good, Blobs, Starving or Other. Blobs and Starving are the whole answer |
| A cancelled or failed print | Good, Had issues or Failed |
| A shutdown | No problem, or a real problem |

Then "Could anything have been better?": tool change, prime and purge, first layer and Z, print quality, filament and loading, something else, or nothing. A pause during the print is noted and asked about at its end.

**In context**, after an INDX stop outside a print, a setup step that ended with an error, or a troubleshooting session in the INDX Suite interface: was the message clear, and did the suggested fix work (it worked, it did not, not tried yet). Each kind of event asks once until Klipper restarts (a stop is the same kind whatever its numbers, so a failed and redone calibration asks once), at most every 15 minutes, and a print question goes first.

**When they appear.** In Mainsail, Fluidd, KlipperScreen and the INDX Suite interface, once the printer has been idle 10 s (30 s after a start) with no other dialog open. Never during a print, once per print or event, and they never move or heat anything. Skip closes them; Do not ask again turns off the questions that come by themselves.

**What is recorded.** Each answer is one `feedback` line in the support log, with what INDX already knows: how it ended, the print time, tool changes, pauses, errors and the last error message (or the stop, setup step or troubleshooting problem), the tool change mode and how far setup has come. A skipped question is recorded as skipped. The dialog shows the file name; the log keeps only a hash of it salted with the printer's random install code (`file_hash`), so answers about one print match and the name cannot be read back.

**Commands and settings**

- `INDX_FEEDBACK` opens the questions at any time (not during a print).
- `INDX_FEEDBACK NOTE="T2 oozed onto the print"` adds a note, also during a print, at most 300 characters, cleaned like the rest of the log (tool names, file names, network addresses, home paths, e-mail addresses).
- `INDX_FEEDBACK OUTCOME=good|issues|failed [SIGN=blobs|starving|other] [AREA=tool_change|prime|first_layer|quality|filament|other|none]`, `CLEAR=yes|no` and `FIX=worked|failed|untried` record an answer without the dialog.
- INDX Suite interface, Settings, About, Feedback: open the questions, send a note, see what is recorded. The questions that come by themselves are on by default for the beta; turn them off there, in Settings, Machine, Console and extras, or with `INDX_SETTING MACRO=_INDX_FEEDBACK VAR=enabled VALUE=0`.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
