# Does the page appear sooner when it is shown before the book opens?

Based on CrossInk `53cb8fbe`, a local commit on `21d86d2d`. **Not run on a reader yet.**

On waking, CrossInk opens the book, loads its font, draws the page and then refreshes the screen. The change saves a picture of the page when the reader goes to sleep. On waking it shows that picture first, and opens the book after that.

| Name | Version |
|---|---|
| `old` | Opens the book, then shows the page |
| `new` | Shows the saved page, then opens the book |

Both are in one firmware, which switches between them from one sleep to the next.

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

Set Sleep Screen to Dark first. Use a separate worktree of CrossInk with the change.

```bash
git -C ~/path/to/CrossInk apply "$PWD/experiments/2026-12-26-page-first-wake/change.patch"
```

Build `x4-pro`, or `default` for an X3 or X4. For those, add `--reader x3` or `--reader x4`:

```bash
python3 tools/device.py run ~/path/to/CrossInk/.pio/build/x4-pro/firmware.bin --experiment experiments/2026-12-26-page-first-wake
```
