# Commands: By Hand, Recovery and Renamed

The commands for working by hand and for recovering, and the old command names that still work. Commands for one feature are listed with that feature (see the list at the end).

## By Hand and Recovery

| Command | What it does |
|---|---|
| `INDX_SEAT_TOOL_BY_HAND TOOL=n` | Lock the latch on a tool you put on the head and record it. `LOCKED=1` records a tool that is already locked on, if the load cell agrees. |
| `INDX_RELEASE_TOOL_BY_HAND` | Open the latch (the tool drops) and record the head as empty. Asks first, showing the load cell; `CONFIRM=1` skips the question. After the latch at rest closed the empty latch, `CONFIRM=1` still asks for the magnet first; `MAGNET=1` says one is held on the activation button. |
| `INDX_FORGET_TOOL` | Record the head as empty without moving. Asks first, and asks whether the latch is open or closed (`LATCH=locked` records it closed). It changes nothing the load cell reads: when G28 sees a tool on an empty head, see [G28 Sees a Tool on an Empty Head](troubleshooting.md#g28-sees-a-tool-on-an-empty-head). |
| `INDX_LATCH_BY_HAND STATE=locked` or `STATE=open` | Record the latch as you see it, with the head empty, without moving. Asks first; `CONFIRM=1` skips the question. With a tool recorded on the head it offers the commands above instead. See [When the Latch Is Not Where INDX Says It Is](by-hand.md#when-the-latch-is-not-where-indx-says-it-is). |
| `INDX_CONFIRM_TOOL TOOL=n` | After a refusal of G28, or of a tool change with Z not homed: you have looked, and the recorded tool sits fully and firmly on the head. The very next G28, tool change or park trusts it. |
| `INDX_CONFIRM_EMPTY` | After G28, or a tool change with Z not homed, refused because the load cell reads like a tool held while INDX has no tool on the head: you have looked, and the head is empty. The very next seat check trusts that once, within 10 minutes; a restart, a pickup, a record of the head or a stop cancels it first. It stores nothing (no zero, no calibration). Refused while a tool is recorded: use `INDX_CONFIRM_TOOL`, `INDX_RELEASE_TOOL_BY_HAND` or `INDX_FORGET_TOOL`. |
| `INDX_HOME_X_FIRST CONFIRM=1` | Only with X homing first (`_INDX_HOME_AXIS` order `xy`), after G28 refused because INDX cannot know where the head is: you have moved the head clear of the docks, toward the bed, and it homes once with X first. `X=1 Y=1 Z=1` pick the axes (none: all). Not while a print runs. See [Homing Order](printer-cfg.md#homing). |
| `INDX_REF_CLEAN` | Clean the reference tool on the bed and home Z again: `PRIME_CLEAN` in its purge lane slot at its print temperature, a cooldown, then the load cell homes Z with the clean tip (`G28` when X or Y is not homed). A G28 you type only homes and names this command when the reference tool has filament and is not flagged clean. Says why and moves nothing when the tool is empty, flagged clean, cannot heat, the purge lane is off or the clean is off (`_INDX_REF_CLEAN`). Not in a print. See [G28 with a Loaded Reference Tool](tool-change-checks.md#g28-with-a-loaded-reference-tool). |
| `INDX_SINGLE_TOOL` | For a printer with one tool and no dock: asks, then turns single tool on or off (`ON=1` or `ON=0` without the question). The tool then goes on and off by hand with the two commands at the top of this table. See [A Single Tool, No Dock](../README.md#a-single-tool-no-dock). |
| `INDX_TIP_SHAPE TOOL=n` | Unfreeze a tool short of the release and shape its tip, so its next cold pickup is not frozen. See [Frozen filament and probing](../README.md#frozen-filament-and-probing). |
| `INDX_CAL_TOOL_EXPANSION TOOL=n` (or `TOOL=all`) | Optional: measure how far each empty tool's nozzle grows from cold up to 250 °C, saved per tool. See [Tool expansion profile](z-reference.md#tool-expansion-profile). |
| `INDX_CAL_HEATER TOOL=n` | Measure the heater model on tool n (empty) for its nozzle kind (CHT or Standard, as `INDX_SET_NOZZLE` recorded it). The setup runs it once; on a printer with both kinds, run it once more on one tool of the other kind, so each kind has a model of its own. Tools of a kind that already has its own model keep it, and a kind without one keeps the model it ran on. Asks first; needs the printer homed; not while a print runs. `SAVE_CONFIG` writes the last result into `[indx]`. See [One Heater Model per Nozzle Kind](first-startup.md#one-heater-model-per-nozzle-kind). |
| `INDX_CAM_START` | The first camera step, with the camera off the bed: homes and levels the gantry, raises Z and asks you to put the camera on the bed. Homed and level already: it only asks. With the camera noted on the bed it moves nothing when all is ready, and stops first when the camera is taller than the travel. Before it homes or levels it asks you to look that the camera is off the bed. `PROMPT=0`: no dialogs, and `OFF=1` then says that the camera is off. |
| `INDX_CAM_ON_BED` | The nozzle camera is on the bed now (the button of that dialog runs this). `INDX_CAM_GOTO TOOL=n` then takes one tool after the other to it. Moves nothing. |
| `INDX_CAM_GOTO TOOL=n HIGH=1` | Takes tool n over the saved camera position and stops above the camera, at the height every camera route travels at. Without `HIGH=1` it goes down to the saved focus height. **Only for the same camera:** the height comes from the saved one, and a taller camera would be hit on its side. For another camera run `INDX_XY_LOCATE WHAT=cam`. |
| `INDX_CAM_Z DZ=<mm>` | Lowers or raises the tool over the camera, at most 1 mm per command (minus is down). **INDX cannot feel the camera: watch the gap.** Never below the bed + 0.2 mm. More than 1 mm below the saved focus height it refuses until you add `DEEP=1`. |
| `INDX_CAM_SHIFT DX=<mm> DY=<mm>` | For a camera that was moved: takes the reference tool sideways at the camera, up to 12 mm from the saved camera position. It goes up first and stays up; `BACK=1` brings it slowly down to the height it came from, and when that is more than 1 mm below the saved focus height it refuses until you add `DEEP=1`. |
| `INDX_CAM_SET_REF` | Saves where the reference tool stands over the camera as the camera position. More than 3 mm from the saved one it refuses; `MOVED=1` says that the camera was moved and saves the new spot. The tool offsets stay as they are. |
| `INDX_CAM_OFF_BED` | The nozzle camera is off the bed. Until this runs, every command that works low over the bed (cleans, primes, loads, unloads, Z taps and the setup steps that do them) stops first with a dialog (its button runs this), and so does a G28 Z near where it stood, and a gantry level, a Z home or a print start the camera is too tall for. Moves nothing. |
| `INDX_TOOL_EXPANSION TOOL=n FROM=<C> TO=<C>` | How much longer tool n's nozzle is at TO than at FROM, from its expansion profile (`now` and `cold` work too). Nothing outside the measured range. |
| `INDX_RESUME` | Resume a print INDX holds, whatever your RESUME macro does. |
| `INDX_SETUP_PLAN` | The setup's plan, in one dialog after the last dock: the part cooling, the ooze stoppers, how the XY offsets are measured and the filament per tool. Each choice is saved at once; its Start says every tool is empty and the bed is clear, and the setup then runs by itself up to the filament. Not while a print runs. |
| `INDX_SETUP_MARK_DONE STEP=xy`, `STEP=z` or `STEP=clean` | Mark a setup step done by hand, never while a setup step runs. `xy` or `z`: you set the offsets yourself and checked them, for example with a camera you adjust by hand; only when every tool but the reference tool has them saved, otherwise it says which tool lacks what, and it clears the step's redo marks. `clean`: the tools are clean already (new tools that never had filament in them); nothing is heated, and the trigger offset is still measured again after it before the Z offsets. Each mark is kept with its date (full install) and the tool change count; `INDX_STATUS` and the INDX Suite interface show the step as marked done by hand, never as measured, `INDX_STATUS DETAIL=1` lists the marks and the support log records them. A mark turns no check off: print starts still clean and check the tips. Asks first; `CONFIRM=1` skips the question. The load cell, the docks, the lock force and the heater model can never be marked. <!-- EL-SET-067 --> <!-- EL-SET-074 --> |
| `INDX_RESET_OFFSETS` | Zero every tool offset. Asks first. |
| `INDX_STOP` | Stop a running calibration loop (CAL_Z, soak curve), heater off. With the full install it also ends a filament load that is running, in its pickup, heat-up or feed ([Loading Filament](using-indx.md#loading-filament)). Not for prints: use Cancel. |

After a restart in the middle of a step, `INDX_SETUP` does not continue by itself. It shows where it stopped and the load cell reading and asks what is on the head before anything moves.

## Renamed Commands

The old names still work. Most say what the command is called now and run it. The four that scripts and KlipperScreen buttons of INDX main use (`MANUAL_TOOL_REMOVE`, `MANUAL_TOOLHEAD_RESET`, `RESET_TOOL_OFFSETS`, `CALIBRATE_LOAD_CELL`) run straight away without the question, as in INDX main.

| Old | New |
|---|---|
| `TOOL_STATUS`, `INDX`, `CAL_CHECK_OFFSETS` | `INDX_STATUS` (`DETAIL=1` for the offsets) |
| `CALIBRATE_LOAD_CELL`, `CALIBRATE_LOAD_CELL_APPLY` | `INDX_CAL_LOADCELL`, `INDX_CAL_LOADCELL_FINISH` |
| `MANUAL_TOOL_SEAT` | `INDX_SEAT_TOOL_BY_HAND` |
| `MANUAL_TOOL_REMOVE` | `INDX_RELEASE_TOOL_BY_HAND` (asks first under its new name) |
| `MANUAL_TOOLHEAD_RESET` | `INDX_FORGET_TOOL` (asks first under its new name) |
| `RESET_TOOL_OFFSETS` | `INDX_RESET_OFFSETS` (asks first under its new name) |
| `TC_CYCLE_ALL` | `INDX_TEST_ALL_TOOLS` |
| `CAL_SET_DOCK_Y`, `READ_DOCK_POSITION` | `INDX_CAL_DOCK_Y_HERE`, `INDX_CAL_DOCK_X_HERE` (save instead of paste) |
| `CAL_ONE_SET_CAMERA_REF`, `CAL_TWO_PREP_TOOL_CAL`, `CAL_THREE_SAVE_XY_OFFSET` | `INDX_CAM_SET_REF`, `INDX_CAM_GOTO`, `INDX_CAM_SAVE_TOOL` |

`INDX_HELP` lists the commands by task.

## Commands Elsewhere

- Setup: [The Steps, in Order](../README.md#the-steps-in-order) and [Where You Can Do It](../README.md#where-you-can-do-it) in the [README](../README.md#setup-and-calibration).
- Docks: [Docks](../README.md#docks) and [docs/docks.md](docks.md).
- First layer: [First Layer: One Knob](../README.md#first-layer-one-knob).
- Print start: [Setting Up the Print Start for Your Printer](../README.md#setting-up-the-print-start-for-your-printer) and [Per-Print Options](../README.md#per-print-options).
- Loading filament: [Loading Filament](../README.md#loading-filament).
- Hot cleaning: [Hot Cleaning and Nozzle Taps](../README.md#hot-cleaning-and-nozzle-taps) and [Tuning](hot-clean.md#tuning).
- `PRIME_CLEAN`: [PRIME_CLEAN](../README.md#prime_clean).
- The latch: [MCU Latch Stop (Optional, Full Install)](tool-change-checks.md#mcu-latch-stop-optional-full-install) and [The Latch at Rest (Full Install)](tool-change-checks.md#the-latch-at-rest-full-install).
- Refused during a print: [What Is Locked During a Print](troubleshooting.md#what-is-locked-during-a-print).
- Saved values: [docs/saved-variables.md](saved-variables.md).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
