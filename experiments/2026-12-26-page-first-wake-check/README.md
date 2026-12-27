# Is an old picture of the page kept off the screen on waking?

Based on CrossInk `6a53be94`, with the page-first change and its position check ([proposal](https://github.com/uxjulia/CrossInk/discussions/1071)). Run on an X4 Pro (UC8279 screen) on 26 December 2026, with a built-in font and the Dark sleep screen. X4 Pro only: the change is now left out on the X3 and X4.

[The page-first change](../2026-12-26-page-first-wake/README.md) saves a picture of the page when the reader goes to sleep, and shows it first on waking. If the reading position has changed since, that picture is wrong. So the reader now also stores a fingerprint of the book and position, and shows the picture only if it still matches.

| Name | Version |
|---|---|
| `old` | Opens the book, then shows the page |
| `new` | Checks the fingerprint, shows the saved page, then opens the book |

## Results

Middle of 6 wakes each, from the firmware starting:

| | `old` | `new` |
|---|---|---|
| Until the page is on the screen | 3,297 ms | 2,294 ms |
| Until the book has drawn its own page | 4,080 ms | 4,036 ms |
| Going to sleep | 3,180 ms | 3,308 ms |

- **The check takes about 9 ms** of each wake, so the page still appears 1.0 s sooner.
- **With a fingerprint that didn't match,** the picture wasn't shown. The book's own page appeared after 3,298 ms, as with `old` (one wake).
- **Going to sleep takes about 0.13 s longer,** because the picture and the fingerprint are saved.
- **The saved picture matched the book's own page** in 5 of the 6 timed wakes. In the other, two columns differed. The clock and battery can differ, but we didn't check that this was the cause.
- **Waking with the power button** showed the page after 2,490 ms (one try). The page looked right, and so did the page turns after it.

Full results: [this run](results/x4-pro.txt).

## What it does

It works like [the page-first test](../2026-12-26-page-first-wake/README.md#what-it-does), with one more wake at the end. Before that one, the test changes the stored fingerprint, so it can't match. It doesn't change the reading position itself.

## Run it

Set Sleep Screen to Dark and the font to Lexend Deca first, because opening the book starts the test. Use a separate worktree of CrossInk `6a53be94`. The patch holds the change and the test.

```bash
git -C ~/path/to/CrossInk apply "$PWD/experiments/2026-12-26-page-first-wake-check/change.patch"
```

Build `x4-pro`, then:

```bash
python3 tools/device.py run ~/path/to/CrossInk/.pio/build/x4-pro/firmware.bin --experiment experiments/2026-12-26-page-first-wake-check
```

It shows the same page about 30 times, which can leave a faint ghost. Refresh the whole screen about ten times afterwards.
