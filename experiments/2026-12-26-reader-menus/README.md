# How long do the reading menus take to open and close?

Based on CrossInk `21d86d2d` with the `perf/pull-down-menu-refresh` change. Run on an X4 Pro with a UC8279 screen on 26 December 2026. X4 Pro only: the X3 and X4 have no touch screen, so they don't have these menus.

With text smoothing on, an X4 Pro cleans the whole screen when the first menu appears over a page. The menu that is pushed up from the bottom already avoids this. The change does the same for the menu that is pulled down from the top.

| Name | Version |
|---|---|
| `old` | The pull-down menu, with the clean |
| `new` | The pull-down menu, without it |
| `same` | The bottom menu, which the change doesn't touch |

All are in one firmware, which switches between them from one opening to the next.

## Results

From the reader acting on the swipe until the menu is on the screen. Middle of 5 runs:

| | `old` | `new` | Bottom menu |
|---|---|---|---|
| Just after a page appeared | 1,540 ms | 734 ms | 666 ms |
| After three seconds of rest | 1,626 ms | 820 ms | 700 ms |

- **The change saves about 0.8 s,** all of it in the screen refresh: 1,330 ms before, 558 ms after.
- **Getting the pull-down menu ready takes 104 ms (soon) and 191 ms (rested).** Most of that is the time until the reading position is saved. The bottom menu needs 41 and 74 ms.
- **Closing takes about 1.0 s for either menu:** 458 ms is the refresh, about 230 ms is drawing the page again, and the rest is work before the refresh starts.
- **Two openings with `old` took about 0.7 s longer,** before the menu began to get ready. The change can't affect that part, and the cause isn't known.

- **By hand, afterwards:** both menus looked as expected, with no traces that stood out.

Full results: [this run](results/x4-pro.txt).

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
