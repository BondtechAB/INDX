# Accessibility Checklist

Target: WCAG 2.2 level AA for the INDX Suite interface (`web/`). The other surfaces (console, dialogs in Mainsail, Fluidd and KlipperScreen, the printer display) are styled by other software or hardware, so INDX cannot guarantee AA there; what INDX does for them is listed at the end.

Status: checked against this list at a 320 px width. Not yet tested with screen readers on phones or audited by a third party. The Settings, Machine layout (folding groups, group list, find) is described from its code; how a screen reader reads it has not been tested.

## Web Page

| Criterion | How it is met |
|---|---|
| 1.1.1 Non-text content | The logo has alt text. The camera canvas has `role="img"` and a label that says live or paused, where the crosshair is and how far the found nozzle is from it, updated on every change. |
| 1.3.1 Info and relationships | Real headings, lists, `fieldset` and `legend` for control groups, `label` on every input, tabs with `tablist`, `tab` and `tabpanel`. In Settings, Machine, each group is a `fieldset` named by its own heading: the legend holds an `h3` with a button that folds the group (`aria-expanded`, `aria-controls` pointing at the group's body), and the list of groups at the top is a `nav` with the label "Settings groups". A row that is dimmed because another setting is off says so in a line of text, which the control points to with `aria-describedby`. |
| 1.3.2 Meaningful sequence | The reading order is the visual order; the camera controls follow the view. |
| 1.3.4 Orientation | Works in portrait and landscape. |
| 1.3.5 Identify input purpose | No personal data is asked for. |
| 1.4.1 Use of color | Every state is a word and a symbol: "✓ Done", "! Stop", "› To do", "↻ Redo", "● New". Destructive dialog buttons start with the word "Careful:". The alert region starts with "!". In Settings, Machine, a group with saved or unsaved changes says "N changed" and "N not saved" in words, an Expert group carries the word "Expert", and a dimmed row gives its reason as text ("Used when ... is on"). |
| 1.4.3 Contrast (text) | All text pairs at least 4.5:1 in both themes. `node web/test/contrast.test.js` checks every pair from the CSS. Bondtech red is darkened to `#b5151b` for white text in the light theme. The orange accent is decoration only, never text. |
| 1.4.4 Resize text | Sizes in rem; works at 200 % text. |
| 1.4.10 Reflow | One column at 320 px wide, no horizontal scrolling (checked: page width 320 at a 320 px viewport). The camera controls move under the view below 60 rem. |
| 1.4.11 Non-text contrast | Control borders, focus outline and primary button edges at least 3:1 against their background (checked by the test). The crosshair is white with a black outline, at least 4.6:1 against any gray (checked by the test). |
| 1.4.12 Text spacing | No fixed heights on text containers; text wraps. |
| 1.4.13 Content on hover or focus | Nothing appears on hover. |
| 2.1.1 Keyboard | Everything works by keyboard: tabs with arrow keys, all buttons, the camera view (arrow keys move the crosshair, + and - zoom, 0 resets). Every drag and pinch has buttons too. In Settings, Machine, the group links, the group buttons, the "Find a setting" box and "Show only changed" are native links, buttons and inputs, so Tab, Enter and Space work; Escape in the find box clears it. |
| 2.1.2 No keyboard trap | The dialog closes with Escape; focus returns to where it was. |
| 2.1.4 Character key shortcuts | The single keys (+, -, 0, arrows) work only while the camera view has focus. |
| 2.2.1 Timing adjustable | No time limits. Dialogs never close by themselves. |
| 2.2.2 Pause, stop, hide | The live camera view has Live / Paused; with "reduce motion" it starts paused. |
| 2.3.1 Three flashes | Nothing flashes. |
| 2.4.1 Bypass blocks | "Skip to content" link. |
| 2.4.2 Page titled | "INDX Setup". |
| 2.4.3 Focus order | Follows the layout. Opening a dialog focuses its first button; status updates do not move focus (lists are rebuilt only when their content changes, and the focused button is restored). In Settings, Machine, a group link moves focus to that group (opening it if folded); typing in "Find a setting" or ticking "Show only changed" hides rows with a class and never rebuilds them, so focus stays where it was. |
| 2.4.3 Focus order, More information dialog | Opening it moves focus to its heading, and closing it returns focus to the button that opened it. It has a Close button, and Escape or a click outside closes it. |
| 2.4.6 Headings and labels | Labels say what happens: "Open latch: tool will drop", "Start: Dock T2", "T1 X +0.01 mm". |
| 2.4.7 Focus visible | 2 px outline, 2 px offset, on a halo ring of the background color, so it shows on any control. |
| 2.4.11 Focus not obscured | The dialog is modal. Two bars stay on screen: the offline banner is sticky at the top, and the save bar is fixed at the bottom while a card has unsaved changes and its own Save button is out of view (the page gets extra bottom padding then). The group list in Settings, Machine is not sticky, and a group jumped to keeps a margin above it (`scroll-margin-top`). Not tested that a focused field never sits under the save bar. |
| 2.5.1 Pointer gestures | Pinch zoom and drag have buttons. |
| 2.5.2 Pointer cancellation | Buttons act on click (release). |
| 2.5.3 Label in name | Accessible names contain the visible label. |
| 2.5.7 Dragging movements | Crosshair: arrow keys and +/-1, +/-10 buttons. Crop: zoom buttons and keys. |
| 2.5.8 Target size | Controls are at least 2.75 rem (44 px) high; button groups have 0.4 rem gaps. |
| 3.1.1 Language of page | `lang="en"`. |
| 3.2.1, 3.2.2 On focus, on input | Focus never starts anything. Changing a select only changes the view; anything that moves the printer is a button. |
| 3.3.1, 3.3.2 Error identification, labels | Errors from Klipper and INDX show in a `role="alert"` region in words ("! ..."), and in the console. |
| 4.1.2 Name, role, value | Native elements; tabs, dialog and toggles (`aria-pressed`) use the standard patterns. |
| 4.1.3 Status messages | `role="status"` for the connection, the running command, the camera state and the nozzle result; `role="alert"` for errors; `role="log"` for the console (not announced line by line). The line under "Find a setting" (how many settings show) is a `role="status"` region. |
| Light and dark | Follows the device, or set in Settings. Both themes pass the same checks. |
| Reduced motion | `prefers-reduced-motion`: no transitions, camera starts paused. |
| Forced colors | System colors are kept; primary buttons get a system border. |

## Dialogs (action:prompt)

Mainsail, Fluidd and KlipperScreen draw the dialogs, so their contrast and keyboard handling are theirs. INDX makes them usable anyway:

- every button label says the outcome in words ("Open latch: tool will drop", "Cancel, keep the tool"),
- one decision per dialog, nothing closes by itself, no time limits,
- every dialog is also printed in the console with each choice as a command, so it works without the dialog,
- anything destructive asks first, or needs `CONFIRM=1` from the console.

## Console

INDX lines start with `INDX ok`, `INDX >` (you need to act) or `INDX !` (warning), so the meaning does not depend on color. Symbols never stand alone.

## Printer Display

Contrast and size are the display's. INDX alerts start with `!` (warning) or `>` (action needed), stay short and name what to do. Every alert is also in the console and in the interface. Destructive menu items sit one level down behind a "Yes, ..." confirmation.

---

*This documentation can contain errors and may not match your machine: see [About This Documentation](../README.md#about-this-documentation). Found an error? Open an issue on [github.com/BondtechAB/INDX](https://github.com/BondtechAB/INDX) or tell us on [Discord](https://discord.gg/XDX9jDXN6e).*
