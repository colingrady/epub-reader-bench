# Does the page appear sooner when it is shown before the book opens?

Based on CrossInk `21d86d2d`, with the page-first change. That change hasn't been proposed to CrossInk yet, so the patch holds both the change and the test. Run on an X4 Pro (UC8279 screen) on 26 December 2026. **Not run on an X3 or X4 yet.**

On waking, CrossInk opens the book, loads its font, draws the page and then refreshes the screen. The change saves a picture of the page when the reader goes to sleep. On waking it shows that picture first, and opens the book after that.

| Name | Version |
|---|---|
| `old` | Opens the book, then shows the page |
| `new` | Shows the saved page, then opens the book |

Both are in one firmware, which switches between them from one sleep to the next.

## Results

Middle of 6 wakes each, from the firmware starting:

| | `old` | `new` |
|---|---|---|
| Until the page is on the screen | 4,935 ms | 2,309 ms |
| Until the book has drawn its own page | 5,821 ms | 5,747 ms |
| Going to sleep | 3,189 ms | 3,310 ms |

- **The page appears 2.6 s sooner.** The book isn't ready any sooner, so a page turn may still have to wait.
- **Going to sleep takes about 0.1 s longer,** because the picture is saved. One of the six took 0.9 s longer.
- **The saved picture matched the book's own page exactly** in every timed wake.
- **Waking with the power button** showed the page after 2,485 ms (one try). The page looked right, and so did the page turns after it.

Full results: [this run](results/x4-pro.txt).

## What it does

The reader goes to sleep and a timer wakes it, 14 times. The first two wakes aren't timed. The other twelve are six of each version. Then you sleep and wake it once with the power button.

Each wake records three times:

- **Until the page is on the screen.** The test watches the signal the screen gives while it refreshes, so this includes the refresh.
- **Until the book has drawn its own page.** On an X4 Pro, a refresh may still be running then.
- **How long going to sleep takes,** because the new version also saves the picture.

It also records every refresh, whether a "Loading" or "Indexing" message was shown, and how many columns of the screen differ between the saved picture and the book's own page. The clock and battery can differ.

- **Times start when the firmware starts.** They leave out the chip's own start-up before that.
- **A timer stands in for the power button.** The firmware is told to treat it as a button wake, but skips the short check that the button is really held.

## Run it

Set Sleep Screen to Dark first. Use a separate worktree of CrossInk `21d86d2d`.

```bash
git -C ~/path/to/CrossInk apply "$PWD/experiments/2026-12-26-page-first-wake/change.patch"
```

Build `x4-pro`, or `default` for an X3 or X4. For those, add `--reader x3` or `--reader x4`:

```bash
python3 tools/device.py run ~/path/to/CrossInk/.pio/build/x4-pro/firmware.bin --experiment experiments/2026-12-26-page-first-wake
```
