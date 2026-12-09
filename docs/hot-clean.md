# Hot Cleaning: Taps in Other Steps and Tuning

The tap count in the dialogs that wait for you at the printer, and the settings that decide what counts as a tap. How to clean and tap is in the [README](../README.md#hot-cleaning-and-nozzle-taps).

## Taps in Other Hand Steps

**Nozzle taps are an experimental feature.** They do not work reliably yet. Everything a tap does also has a button or a command: use those when a tap does not register, or instead of tapping.

Some dialogs wait for you to do something at the printer. There 3 taps on the nozzle do what the dialog's main button does, and the dialog says so:

| Dialog | 3 taps |
|---|---|
| Putting the reference tool on the head by hand before the first homing | lock it |
| "Is T*n* locked on the head?" | record it |
| Measuring a dock: the head held on the tool in its dock | switch on |
| Loading filament from the INDX Suite interface: the filament is pushed in to the gears | start |

The buttons keep working. The tap watch ends when the dialog closes, another one opens, any button is pressed, the head moves, or after 10 minutes.

## Tuning

`INDX_TAP_WATCH` shows the settings and the last contacts the load cell saw (kind, peak force, width, quiet time before): `tap` (counted), `small` (under the threshold, ignored), `long` (brushing or pressing, resets the count) and `stray` (a tap out of rhythm). `INDX_TAP_SET` changes the settings until the next restart; to keep them, set them in `[indx_clog]`:

| `INDX_TAP_SET` | `[indx_clog]` | Default | Meaning |
|---|---|---|---|
| `THRESHOLD=` | `tap_threshold_g` | 150 | a tap peaks over this many grams |
| `NOISE=` | `tap_noise_g` | 50 | inside this band the nozzle counts as untouched (must stay under the threshold) |
| `WIDTH=` | `tap_width_ms` | 350 | a contact longer than this is not a tap |
| `GAP_MIN=`, `GAP_MAX=` | `tap_gap_min_ms`, `tap_gap_max_ms` | 120, 900 | time from one tap's start to the next |
| `QUIET=` | `tap_quiet_s` | 0.8 | untouched before the first tap |
| `AFTER=` | `tap_after_s` | 1.0 | untouched after the last tap, then the count decides |
| | `tap_base_s` | 1.5 | the baseline is the median force over this time, so the slow drift of a heating nozzle does not count |

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
