# Do menus close sooner when the page is drawn while they are open?

Based on CrossInk `6a53be94`, with [this change](https://github.com/uxjulia/CrossInk/discussions/1072). Run on an X4 Pro (UC8279 screen) on 26 December 2026, with a built-in font. X4 Pro only: the X3 and X4 don't draw pages ahead of time, so the change does nothing there.

Closing a menu over a page loads and draws that page again. The change draws it while the menu is still open.

| Name | Version |
|---|---|
| `old` | Draws the page when the menu closes |
| `new` | Draws the page while the menu is open |

Both are in one firmware, which switches between them from one menu to the next.

## Results

From the reader being told to close the menu until the page is on the screen. Middle of 5 runs:

| | `old` | `new` |
|---|---|---|
| Bottom menu | 808 ms | 606 ms |
| of which before the screen refresh | 334 ms | 148 ms |
| Pull-down menu | 838 ms | 654 ms |
| of which before the screen refresh | 380 ms | 198 ms |

- **Both menus close about 0.2 s sooner.** The screen refresh, about 460 ms, stays the same.
- **Closed 0.1 s after it appeared,** a menu took 666 ms (bottom) or 709 ms (pull-down) with `new`. `old` wasn't timed that way.
- **Opening takes the same time:** 680 ms (bottom) and about 1,600 ms (pull-down).
- **Drawing the page while the menu is open takes about 0.18 s.** A tap in that moment can wait until it's done.
- **Two closings took 2.3 s,** one with each version. They fell on the regular clean refresh, which the change doesn't use.
- **The page matched the one from before the menu exactly** in all the timed closings that could be compared. The two clean refreshes couldn't be. In two untimed warm-up closings, a small area differed. We didn't look for the cause.
- **By hand, afterwards:** the page looked right after each menu, after a page turn and after changing the text size.

Full results: [this run](results/x4-pro.txt).

## What it does

The reader opens and closes the two menus by itself, 36 times. The first six aren't timed. The other thirty are five of each:

- **read:** the menu has been open for 2.5 seconds, with `old` and `new`.
- **quick:** the menu closes 0.1 seconds after it appeared, with `new` only.

- **The refresh is included.** The test watches the signal the screen gives while it refreshes.
- **The finger is not.** Times start when the reader is told to close the menu.

Then you open both menus by hand, change the text size, and go Home.

## Run it

Use a separate worktree of CrossInk `6a53be94`. The patch holds the change and the test.

```bash
git -C ~/path/to/CrossInk apply "$PWD/experiments/2026-12-26-menu-close/change.patch"
```

Build `x4-pro`, then:

```bash
python3 tools/device.py run ~/path/to/CrossInk/.pio/build/x4-pro/firmware.bin --experiment experiments/2026-12-26-menu-close
```

It shows the same page more than 30 times, which can leave a faint ghost. Refresh the whole screen about ten times afterwards.
