# Taking a Tool Off by Hand and Setting the Latch Record

How to take a tool off the head by hand, and how to tell INDX where the latch is when it is not where INDX says. The commands are listed in [commands.md](commands.md#by-hand-and-recovery).

## Taking a Tool Off by Hand

The latch only homes and opens with a magnet on the head's activation button, the spot where a dock's magnet touches the head. In a dock the dock's magnet is that magnet. Away from a dock, hold a magnet there while the latch moves: any magnet in the right orientation, or another tool, whose two magnets are in the right orientation.

<!-- illustration: the button's position is inferred, to be confirmed -->
![Front view of the head with a tool seated in it, seen from the dock side. A small red mark on the left side of the head's front shows where the activation button is.](img/activation-button.svg)

*The head seen from the dock side. The red mark is the activation button, where a magnet has to be.*

The question `INDX_RELEASE_TOOL_BY_HAND` asks (Take the Tool Off by Hand) lists the steps with the magnet first. In the INDX Suite interface, the Tools tab's card Head: by hand starts it, and the other cases below, from what you see:

![The Head: by hand card on the Tools tab of the INDX Suite interface, with T0 on the head: the line "T0 on the head, latch locked. Homed: XYZ.", the load cell's verdict, and four choices: A tool is on the head and I want it off; I put a tool on the head by hand, with a Which tool choice; The head is empty, but INDX says a tool is on it; The latch is not where INDX says it is.](img/page-head-by-hand.png)

*Head: by hand with T0 on the head. Each choice walks you through it. Example values.*

After [the latch at rest](tool-change-checks.md#the-latch-at-rest-full-install) has closed the empty latch, `INDX_RELEASE_TOOL_BY_HAND CONFIRM=1` does not move it: it asks (Open the Latch by Hand) with the magnet step, and its button runs `INDX_RELEASE_TOOL_BY_HAND CONFIRM=1 MAGNET=1`. That opens the latch and homes it. Only when the homing finds the stop is the latch recorded open; otherwise it stays recorded closed and the question comes again (`INDX > The latch did not open ...`): keep the magnet on the button through the open and the homing. Measuring a dock, the load cell calibration and the latch homing calibration, which open the latch first, ask the same.

The stop must also come where a full open from a closed latch leaves it: at least 1.20 mm into the search (half of what the open leaves from a latch past the release). The console gives the distance either way. <!-- EL-TC-144 EL-TC-172 -->

Any stop is enough in two cases, as long as the extruder has not moved since:

- The latch was held in mesh: after a pickup that stopped out of the dock with no load cell reading, or when the check after a park clamped the tool again.
- A park stopped and showed that the latch opened: the load cell saw the clamp let go or, with no load cell verdict, its first homing found its stop within 2.0 mm.

In every other case the tool may still be locked on, and the 1.20 mm holds: the load cell saw no release at the park, or there was no reading and the first homing found no stop (also when a second try found one) or one past 2.0 mm. It also holds after a restart, and after a press that found no stop on a tool held in mesh.

A shorter stop proves nothing (the latch may not have followed the open), and the latch record stays as it was. With the head empty INDX says `The open was not proven ...` and that the next pickup opens the latch itself at the dock. With a tool recorded on the head the question comes again. It never stops anything.

**The tool is already in its dock, but INDX still has it on the head.** After a park that stopped, the tool can be in its dock while the release by hand cannot prove the open. Look first: the head is empty, and the tool sits in its dock. Only then run `INDX_FORGET_TOOL` (Head: by hand, The head is empty, but INDX says a tool is on it). It moves nothing and goes by what you say, so with the tool still on the head the next tool change drives it into a dock. It asks before it records anything and shows the load cell reading. Answer **Head is empty, latch closed** when you are not sure that the latch is open: the next pickup then opens it at the dock first. Then `G28 X Y`.

**Nothing moves while your hands are at the head.** When a routine opened the latch to go on (measuring a dock, the load cell calibration, the latch homing calibration), it does not go on by itself once the latch is open: the Hands Away From the Head dialog says to take the tool (or the magnet) off and to keep your hands away from the head, and only its Go on button goes on. Close stops there; the console shows the command that goes on. <!-- EL-SET-066 -->

**A hot tool is never released into a hand.** `INDX_RELEASE_TOOL_BY_HAND` (every dialog's Open latch button goes through it) first cools a nozzle over 72 °C, or one with the heater on, to 70 °C (heater off, part fan on, or by itself without one), then asks again; the latch never opens by itself after the wait. The question then says the nozzle is still warm: hold the tool by its body, not the nozzle. Parking a hot tool in its dock is a normal tool change and does not wait.

## A Tool on the Head, Not Confirmed

<!-- EL-TC-156 -->
After a race mode pickup, or a stop that kept a tool recorded on the head without proof, INDX holds that tool as not confirmed. `G28`, and a tool change or park before homing, stop on it until it is proven ([A Tool on the Head Is Not Confirmed](troubleshooting.md#a-tool-on-the-head-is-not-confirmed)). The INDX Suite interface says so first: the status line reads `T<n> on the head, not confirmed.`, the card's line says it too, and Head: by hand shows one more choice at the top, **Confirm the tool on the head**. It asks first (Confirm T<n> on the Head?): confirm only after you have looked and the tool sits fully and firmly on the head and does not move when you touch it. It runs `INDX_CONFIRM_TOOL TOOL=<n>`: nothing moves, and the next G28 or tool change trusts the tool once. A tool that hangs or moves comes off instead (A tool is on the head and I want it off). The choice shows only while a tool is held as not confirmed.

## The Head Is Empty but INDX Sees a Tool

<!-- [EL-HOM-049] -->
With no tool recorded, `G28` (or a tool change before homing) can stop with `the load cell reads <g> g in the seated direction against the load cell calibration ... like a tool held on the head`: the load cell's zero has drifted with temperature ([G28 Sees a Tool on an Empty Head](troubleshooting.md#g28-sees-a-tool-on-an-empty-head)). Head: by hand shows **The head is empty but INDX sees a tool** while no tool is recorded. It asks first (Is the Head Empty?): confirm only after you have looked and nothing is on the head. It runs `INDX_CONFIRM_EMPTY`: nothing moves, nothing is stored, and the next seat check, within 10 minutes, trusts the empty head once. A restart, a pickup, a record of the head or a stop cancels it first. A tool on the head: I put a tool on the head by hand instead.

## When the Latch Is Not Where INDX Says It Is

The next pickup goes by INDX's record of the latch, locked or open. After a tool change that was cut off, with the head empty and the latch closed, set it before the next `G28` or tool change: `INDX_LATCH_BY_HAND` (the INDX Suite interface: Head: by hand, The latch is not where INDX says it is) sets the record when the head is empty, and moves nothing.

| Answer | What the next pickup does |
|---|---|
| `STATE=locked`, whenever you are not sure | Opens the latch at the dock first, where the dock's magnet sits on the activation button, before the head goes in; with the full install it then homes the latch there. That costs an open move, nothing else. |
| `STATE=open` (asks first and says what a wrong answer does) | INDX Macros: no latch sensing, the next pickup drives straight in. Full install: the latch is recorded open but not homed, so the next pickup homes it in the dock, as after a restart, without opening it first. |

A wrong record is only dangerous one way: open when the latch is closed, as the next pickup then drives a closed latch into the dock. Both are refused while a print is running or paused, while a tool change or a homing runs, and with a tool recorded on the head. A tool with its latch open is not held, so the dialog then offers the commands that record or lock it (`INDX_SEAT_TOOL_BY_HAND`), take it off (`INDX_RELEASE_TOOL_BY_HAND`) or record the head empty (`INDX_FORGET_TOOL`, which asks about the latch too).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
