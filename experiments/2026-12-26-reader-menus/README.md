# How long do the reading menus take to open and close?

Based on CrossInk `21d86d2d` with the `perf/pull-down-menu-refresh` change. **Not run on a reader yet.** X4 Pro only: the X3 and X4 have no touch screen, so they don't have these menus.

With text smoothing on, an X4 Pro cleans the whole screen when the first menu appears over a page. The menu that is pushed up from the bottom already avoids this. The change does the same for the menu that is pulled down from the top.

| Name | Version |
|---|---|
| `old` | The pull-down menu, with the clean |
| `new` | The pull-down menu, without it |
| `same` | The bottom menu, which the change doesn't touch |

All are in one firmware, which switches between them from one opening to the next.

## What it does

The reader opens and closes the two menus by itself, 36 times. The first six openings aren't timed. The other thirty are five of each:

- **rested:** the page has been still for three seconds.
- **soon:** the page appeared 0.4 seconds ago, and the reader may still be busy with it.

For each one it records the whole time until the menu is on the screen, and four parts of it: getting the menu ready, waiting for the screen and other work, drawing it, and the screen refresh. Closing is timed the same way, up to the page being back.

- **The refresh is included.** The test watches the signal the screen gives while it refreshes.
- **The finger is not.** Times start when the reader acts on a swipe. A real swipe counts only once the finger lifts.
- **"Waiting" can overlap other times.** With `soon`, the last refresh may still be running.
- **Closing is timed only before a rested opening,** because a soon one interrupts it.

Then you open both menus by hand, look for traces of the page under them, and go Home.

## Run it

Use a separate worktree of CrossInk `21d86d2d`. The patch holds the change and the test.

```bash
git -C ~/path/to/CrossInk apply "$PWD/experiments/2026-12-26-reader-menus/change.patch"
```

Build `x4-pro`, then:

```bash
python3 tools/device.py run ~/path/to/CrossInk/.pio/build/x4-pro/firmware.bin --experiment experiments/2026-12-26-reader-menus
```
