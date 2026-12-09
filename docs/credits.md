# Credits

The same credits are in the INDX Suite interface under Settings, Credits.

## Contents

- [Built On](#built-on)
- [Purge Station](#purge-station)
- [Prime Line Tune](#prime-line-tune)
- [Special Thanks](#special-thanks)
- [Contributors](#contributors)
- [Closed Beta Testers](#closed-beta-testers)
- [Code Notices](#code-notices)

## Built On

- [Klipper](https://github.com/Klipper3d/klipper): Kevin O'Connor and contributors. The firmware INDX runs in, its load cell probe included.
- [Kalico](https://github.com/KalicoCrew/kalico): the Klipper fork INDX also runs on.
- [Moonraker](https://github.com/Arksine/moonraker): Eric Callahan (Arksine). The API the INDX Suite interface talks to, and the update manager behind INDX updates.
- [KlipperScreen](https://github.com/KlipperScreen/KlipperScreen): the touch screen interface the INDX menu sits in.
- [Mainsail](https://github.com/mainsail-crew/mainsail) and [Fluidd](https://github.com/fluidd-core/fluidd): the web interfaces the INDX Suite interface is served next to.

Klipper, Kalico, Moonraker, Mainsail and Fluidd are GPLv3, KlipperScreen is AGPLv3. The INDX modules that run inside Klipper and Moonraker are GPLv3 as well.

## Purge Station

The prime bucket follows Prusa Research's CORE One INDX nozzle cleaner: its silicone parts, and its sequences from [Prusa-Firmware-Buddy](https://github.com/prusa3d/Prusa-Firmware-Buddy) (`nozzle_cleaner.cpp` and the INDX auto retract ramming sequence, GPLv3), used with Prusa's agreement. The wiper base and the bucket body (the STEP and STL files of the extension) are derived from Prusa Research's geometry of the CORE One INDX nozzle cleaner, with Prusa's permission. The silicone V groove and bristles, and how they are used, are patented by Prusa Research. INDX uses them with Prusa's permission, and the parts can only be obtained from Prusa. Attribution only: no endorsement by Prusa Research is implied.

## Prime Line Tune

melody: Du gamla, du fria (traditional)

Dated tunes (traditional, public domain melodies; notes made by `tools/tune_tables.py` from these sources):

- Du gamla, du fria (traditional, words Richard Dybeck): the score on [Swedish Wikipedia](https://sv.wikipedia.org/wiki/Du_gamla,_du_fria).
- Små grodorna (traditional): [John Chambers' ABC collection](https://trillian.mit.edu/~jc/music/abc/Sweden/barn/Sma_grodorna_C.abc).
- Sankta Lucia (Teodoro Cottrau, "Santa Lucia", 1849): [John Chambers' ABC collection](https://trillian.mit.edu/~jc/music/abc/Sweden/xmas/SantaLucia_G.abc).
- Nu är det jul igen (folk melody): Stephen Merrony's arrangement in [John Chambers' collection](https://trillian.mit.edu/~jc/music/abc/mirror/www.stephenmerrony.co.uk/nu_er_det_jul_igen.abc).

## Special Thanks

**Dalegaard**, for a great deal of work on this in his own time, and for always being fast.

## Contributors

- **3DPrintDemon** ([DEMON_INDX](https://github.com/3DPrintDemon/DEMON_INDX)): the dock sensor design and its data.
- **thunderkeys** ([AFC](https://github.com/AFCProject/AFC-Klipper-Add-On), Armored Turtle): input on the extension API.
- **Mistermaker** (Discord): the report on the load cell seat reading.
- **steviemcwonder** (Discord): the heater soft stop, a pause before Klipper's heater check shuts Klipper down.
- **HVFDesigns** (Discord): the camera XY hand-off, tools the camera cannot read left for the person.

## Closed Beta Testers

The testers of the closed beta, by their Discord names: **Brian Ehlers**, **Codur**, **fawwood**, **Gepstra**, **hartk**, **HVFDesigns**, **Ivo97**, **jos**, **kevinwhitcom**, **Mistermaker**, **Nero3D**, **onewordFOURWORDS**, **steviemcwonder**, **sympathikus**, **thunderkeys**, **Xeroxd**, **YourBuddyDinec**.

## Code Notices

- `klipper_extras/temperature_probe.py`: from mainline Klipper, Copyright (C) 2024 Eric Callahan, GPLv3, ported to Kalico.
- `moonraker_extras/indx.py`: the toolboard firmware update follows [a procedure by wouldja](https://gist.github.com/wouldja/cdded5c8384a68f8835b0e6c56b84a9c).

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
