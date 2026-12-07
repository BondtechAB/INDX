# Pickup Position Check: Lost X/Y Steps at Every Pickup

Files: `klipper_extras/indx_pickup_pos.py` (history, homing sessions, limit, verdict), `klipper_extras/tmc_sg_log.py` (`SG_HOME_E ONSET_G=`: where the clamp started, and it loads `indx_pickup_pos`), `macros/indx-tc-macros.cfg` (`_PICKUP_TOOL`, `_PICKUP_GRAB`, `_INDX_PICKUP_POS_REPICK`: the confirmation pickup), `macros/homing.cfg` (`_INDX_HOME_FETCH_T0`: G28's reference tool, with its confirmation pickup), `macros/indx_suite_latch.cfg` (`_INDX_CLAMP_SENSE`: the clamp sense in the dock of the close after the peel, the only sensed pickup, `_INDX_PICKUP_POS_CHECK` and `_INDX_PICKUP_POS_ACT`). Tests: `py -3 tools/test_pickup_pos.py`, `tools/test_pickup_pos_sessions.py`, `tools/test_pickup_repick.py`, `tools/test_pickup_pos_redo.py`.

## Why

A hand or an obstacle that blocks the head makes X or Y lose steps, and without this check only the next park check might notice, by chance. The next dock move after a lost step can crash: nothing checked where the head really was.

## The Rule

Each dock keeps its last 30 onsets of good pickups in `t<n>_pos_hist` (`variables.cfg`), one list for the tool empty and one with filament. Each onset carries the homing session it came from: the pickups between two X or Y homes. Older onsets are not thrown away: each one that leaves the list is added to a short summary of its homing session (how many pickups, their mean and their spread), and the summaries of up to 8 homing sessions are kept. A new onset further from the mean of the homing sessions than the limit is off.

`limit = max(0.35, 5.2 x sqrt(s_w^2 x (1 + 1/n) + s_b^2 x (1 + 1/k)))` latch mm

- n: the onsets in the list and in the summaries, k: the homing sessions they come from. A homing session that is partly in the list and partly in its summary counts once.
- `s_w`: the spread inside the sessions (pooled, n - k degrees of freedom). On a rigid printer about 0.02 mm.
- `s_b`: the spread of the session means (k - 1 degrees of freedom). The head lands a little differently after every X/Y home: on healthy printers the session mean moved 0.13 to 0.31 mm from one home to the next, much more than the spread inside one session. A limit from one session alone (about 0.16 mm on a rigid printer) stopped healthy printers on the first pickup after a home. `s_b` also holds the session means' own noise, so it errs wide. <!-- EL-TC-128 -->
- Both spreads at their upper 95 % bound (s x sqrt(df / chi square 5 % of df)), so a short list or few sessions give a wide limit, never a false stop from thin data. With 2 sessions the bound on `s_b` is about 16 times the spread seen, with 3 about 4.4 times, with 10 about 1.6 times.
- The mean: the mean of the homing sessions' means, each session weighing the same. A long session (hundreds of pickups) would otherwise pull the mean to its own level, and a new session would be judged against that one session instead of all of them. With one session it is the mean of all its onsets.
- `(1 + 1/n)` and `(1 + 1/k)`: the mean's own uncertainty. With one session `s_b` is 0 and the rule is the one before homing sessions were counted.
- 5.2: the margin rule (99.999 % of 100-change prints).
- 0.35 mm floor (`floor_mm`): just above the largest healthy home to home shift measured, 0.31 mm. <!-- EL-DOC-211 -->

**Three phases per dock and state** (empty or loaded):

1. Fewer than 10 good pickups: it only learns.
2. Pickups from fewer than 3 homing sessions (`sessions_min`): an off pickup never stops. It warns (a console line, and a `pickup_pos` event in the support log with the reading, the limit and why it only warned) and goes on. The shift between homes is not known yet.
3. From 3 homing sessions on: an off pickup can stop.

**Long prints.** A long print with more than 30 pickups of one dock and state between two homes fills the list from one homing session. The sessions before it stay in their summaries, so the dock keeps counting them and stays in phase 3: once a dock has seen 3 homing sessions it does not fall back to warnings only, however long the print runs. Nothing grows with the print: at most 8 summaries per dock and state (`sessions_keep`), the oldest dropped first, and each summary counts at most 1000 pickups (beyond that the newest pickups weigh in and its spread is kept).

**A fixed stop above it all.** A confirmation pickup more than 1.0 mm off (`hard_mm`, latch mm like the onset) stops in phases 2 and 3. That is a bump or a slipped belt, far past any healthy home to home shift. `floor_mm` is only the smallest value of the limit that is worked out from the readings: lowering or deleting it does not move this 1.0 mm stop, which is `hard_mm` and holds whatever the limit is. <!-- EL-UI-046 -->

**What the limit is in practice.** With the session means spread 0.1 to 0.15 mm (shifts of the size measured between homes on healthy printers) and a few pickups per session, the limit lands at about 0.7 to 1.3 mm, often above the fixed 1.0 mm: on such printers the fixed stop does most of the work. It narrows only on a printer whose homes repeat closely, with pickups from many homing sessions in the list and its summaries.

**Homing sessions.** Every X or Y home starts a new one (Klipper's homing event for the `stepper_x` or `stepper_y` rail; a Z home does not). The session label is kept with each onset (`s` in `t<n>_pos_hist`), 30 at most, and with each summary (`p`: label, pickups, mean, spread as a sum of squares), and wraps at 1000. A restart unhomes X and Y, so the first pickup after it is always a new session. A history saved before homing sessions were counted (no `s`) is kept and counts as one session: such a dock warns only until it has pickups from 3 sessions. A history saved before the summaries (no `p`) is kept and has none yet: it judges as before until its first onset leaves the list.

**What is learned.** A pickup that passed or is still learning, and in phase 2 a confirmation pickup off again (the dock's level in that session). Never a first reading off, a stop or a test shift.

The list and its summaries start again by themselves when what the onset depends on changes for another reason: the dock measured again (`t<n>_dock_x/y`), the tool's seat or lock calibration (`t<n>_seat_g`, `t<n>_lock_g`: a new or repaired tool), the latch homing threshold (`latch_sg_stop`), or an ooze stopper fitted to or removed from the dock (`t<n>_ooze_stopper`: the parked nozzle sits on it). A history learned while the pickup still locked in the dock (an earlier version) starts again once: the onset now comes from the clamp sense of the close after the peel. <!-- EL-TC-085 -->

**From latch mm to mm of Y.** `INDX_CAL_DOCK_Y_FINE` grabs empty tools at known Y offsets (-0.2 to +0.4 mm, inside the tested range). With the latch sensed it is not available (it compared the lock force read in the dock, which is no longer read there), so on the full install no slope is learned and the stop gives the deviation in latch mm only. <!-- EL-TC-086 --> Those pickups are never judged or learned; their (offset, onset) pairs are kept per dock, and with three or more offsets the slope turns a deviation into "about x mm in Y" and the limit into the smallest Y shift the check sees on that dock (`INDX_PICKUP_POS STATUS=1`). The smallest mechanical loss is one motor slipping a whole electrical cycle (4 full steps): on CoreXY half of it in X and half in Y at once, 0.4 mm each with `rotation_distance` 40 and 200 steps a turn (`slip_mm` in the status). A dock whose Y limit is under that catches any single slip.

**The confirmation pickup.** The first reading off never stops by itself, wherever it happens: in a print's tool change, at the print start, in a tool change outside a print and in G28's reference tool pickup. The tool is parked and picked up once more, and only that second reading decides: off again stops (in phase 2: warns, unless it is over 1.0 mm), normal goes on with one console line (`INDX > T<n>: picked up again, the clamp started ... the head is where INDX thinks it is, the latch was off. Going on.`). A head that is off in X or Y meets the dock off again, while a latch reference that is off does not, but only when the second pickup measures from a new latch reference. So the park of this confirmation pickup homes the latch in the dock, as a park does when the latch position is unknown, instead of opening by counting from the lock it just made. That park and pickup take a few seconds; they only run after a reading was already off, so a normal pickup takes no extra time. The park of the redo after a hold homes the latch the same way. Every other park after a sensed lock still opens by counting. <!-- EL-TC-120 -->

**Where it stops.** After the seat check passed, out of the dock at the clearance line, before `_PICKUP_FINISH` applies the offsets or heats: heater off, the tool stays recorded on the head (it is seated), nothing moves. In a print's tool change the print pauses there (the head already stands at the clearance line, so the pause needs no move; the motors stay on). `RESUME` refuses until X and Y have been homed again (`G28 X Y`); then it parks the tool and runs the whole tool change again, with its own pickup position check. That redo runs while the print is still paused: a stop in it holds again the same way (and a stop that ends it with an error leaves the tool change for the next `RESUME`), so a `RESUME` never goes on with an empty head or with X and Y not homed again. Inside G28, in the print start prime and outside a print the stop goes through `_INDX_RAISE` as an error; when the print is paused there (a `T<n>` run by hand in a pause, the print start prime after a `RESUME`), `RESUME` also refuses until `G28 X Y`. The message names lost X/Y steps, both readings, the limit (or the fixed 1.0 mm), and the way on: look at the head and the belts, then `G28 X Y`, then `INDX_RESUME` in a print. The heater is off at the hold, and Mainsail's and Fluidd's `RESUME` refuse a cold nozzle before INDX can run; `INDX_RESUME` does not, and the redone tool change heats the tool at its pickup.

**Not judged:** race mode (no sensed lock), a pickup without the full install, a seat check that did not pass (its own stop or hold), a misload suspect (filament in the gears pushes before the clamp), a pickup whose lock did not report an onset. A confirmation pickup with no onset says so in the console (the head was not confirmed) and goes on.

**Settings** (`[indx_pickup_pos]`, optional): `floor_mm` (0.35), `hard_mm` (1.0), `sessions_min` (3), `n_min` (10), `keep` (30, at most 200), `sessions_keep` (8, at least `sessions_min`, at most 20), `k_sigma` (5.2), `onset_g` (50). `INDX_PICKUP_POS STATUS=1` shows per dock and state the pickups (with how many are still in the list when older sessions are summarised), the homing sessions, the mean of the sessions, the spread within and between them, the limit and the phase. `INDX_PICKUP_POS RESET=1 TOOL=<n>` clears the list and the summaries. `INDX_PICKUP_POS TEST_SHIFT=<mm> TOOL=<n>` tests the way to a stop on the printer: the next pickup of T<n> and its confirmation pickup are judged that much off, never learned.

## TMC Driver Status for X and Y

Read at no cost: Klipper's own periodic `DRV_STATUS` read is in each driver's status (`drv_status`). The flags that point at a cause (`otpw`, `ot`, `s2g*`, `ola`, `olb`, `uv_cp`, `stallguard`) are named in the stop message; `stallguard` only for an axis that homes sensorless (its `endstop_pin` a `virtual_endstop`), since on an endstop switch it says nothing about the homing. It is not a check of its own: Klipper already shuts down on the real driver faults, and a stall that has passed does not stay in `DRV_STATUS` (the stallGuard flag is live only), and the driver's microstep counter follows the step pulses, not the rotor, so a mechanical slip leaves no trace in the driver.

## Pickup Position Check (Full Install)

A head that lost steps in X or Y (blocked or bumped, a slipping belt or pulley) is not where INDX thinks, and its next dock move can crash, so every sensed pickup checks where the clamp starts. When the clamp starts too far from the dock's normal, INDX parks the tool and picks it up once more; only when the second pickup is off too does it stop, after the seat check, out of the dock at the clearance line, before anything else moves: the heater is off, the tool stays on the head, and the console says `X or Y lost steps`. A second pickup that is normal goes on with one console line.

| When | Do this |
|---|---|
| In a print (the print pauses there) | Look at the head and the belts, run `G28 X Y`, then `INDX_RESUME`. It refuses until X and Y are homed again, then parks the tool and runs the tool change again. |
| In a print, after earlier off readings at this dock that a second pickup cleared | The message names the tool and its dock first: look at them before the head and the belts. It also says that a `G28 X Y` in a print on sensorless X and Y puts the head back only as close as the stall homing repeats, so the layers after the resume can shift: if that matters, cancel the print instead. Otherwise as above; `INDX_RESUME` still refuses until X and Y are homed again. The count is kept per tool since Klipper started and decides nothing. <!-- EL-TC-145 --> |
| Outside a print | Look, then `G28` (it homes X and Y before it goes near a dock). |

- **What it measures:** where the clamp starts on the latch's way (the first 50 g on the load cell, from the homed latch stop). This shifts when the head meets the tool off its seat.
- **The limit:** each dock keeps its last 30 good pickups (empty tool and tool with filament apart, `t<n>_pos_hist`), each with the X/Y home it came after, and a short summary of each of up to 8 homes before them. The limit counts the spread inside one home and the shift from one home to the next (5.2 times their spread, at its upper bound, at least 0.35 mm). Any second pickup more than 1.0 mm off stops.
- **Learning and warnings:** a dock learns for its first 10 pickups. Until its pickups come from 3 different X/Y homes it only warns (the console and the support log) unless the second pickup is more than 1.0 mm off. A long print between two homes keeps the homes before it in their summaries, so the dock does not go back to warnings only. It starts again when it is measured again, its tool's lock or seat calibration changes, or an ooze stopper is fitted or removed.
- **Tools:** `INDX_CAL_DOCK_Y_FINE` grabs at known Y offsets and from them works out how many mm of Y a shift is. `INDX_PICKUP_POS STATUS=1` shows every dock's history, homing sessions, spreads, limit, phase and that slope.
- **Not** in race mode (no sensed lock) and not without the full install.

More detail: [docs/pickup-position.md](pickup-position.md).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
