# Does the page appear sooner when it is shown before the book opens?

Based on CrossInk `21d86d2d`, with the page-first change. The patch holds both the change and the test. Run on an X4 Pro (UC8279 screen) and an X3 on 26 December 2026. The X4 Pro run with a built-in font used the same change on newer CrossInk code (`6a53be94`). **Not run on an X4 yet.**

On waking, CrossInk opens the book, loads its font, draws the page and then refreshes the screen. The change saves a picture of the page when the reader goes to sleep. On waking it shows that picture first, and opens the book after that.

| Name | Version |
|---|---|
| `old` | Opens the book, then shows the page |
| `new` | Shows the saved page, then opens the book |

Both are in one firmware, which switches between them from one sleep to the next.

## Results

Middle of 6 wakes each, from the firmware starting:

| | Version | X4 Pro, card font | X4 Pro, built-in font | X3, built-in font |
|---|---|---|---|---|
| Until the page is on the screen | `old` | 4,935 ms | 3,329 ms | 1,993 ms |
| | `new` | 2,309 ms | 2,309 ms | 1,655 ms |
| Until the book has drawn its own page | `old` | 5,821 ms | 4,113 ms | 4,522 ms |
| | `new` | 5,747 ms | 4,055 ms | 4,584 ms |
| Going to sleep | `old` | 3,189 ms | 3,230 ms | 3,134 ms |
| | `new` | 3,310 ms | 3,240 ms | 3,163 ms |

- **The page appears 2.6 s sooner on the X4 Pro with a font from the SD card, 1.0 s sooner with a built-in font, and 0.3 s sooner on the X3.** The longer a book takes to open, the more this hides. An X3 with a font from the card hasn't been timed.
- **The book isn't ready any sooner,** so a page turn may still have to wait.
- **Going to sleep takes slightly longer,** because the picture is saved: between 0.01 and 0.12 s. One of the six on the X4 Pro with the card font took 0.9 s longer.
- **The saved picture matched the book's own page** in 17 of the 18 timed wakes. In the other, on the X3, two columns differed.
- **Slow wakes:** one of the six `new` wakes took 3.3 s on the X4 Pro with the card font, and one took 2.7 s on the X3.
- **Waking with the power button** showed the page after about 2,490 ms on the X4 Pro, with either font, and 2,031 ms on the X3 (one try each time). The page looked right, and so did the page turns after it.

CrossInk's [proposal](https://github.com/uxjulia/CrossInk/discussions/1071) has since gained a check that the reading position hasn't changed, and leaves out the X3 and X4. [That version was timed separately](../2026-12-26-page-first-wake-check/README.md).

Full results: [X4 Pro with a card font](results/x4-pro.txt), [X4 Pro with a built-in font](results/x4-pro-built-in-font.txt), [X3](results/x3.txt).

On an X3, the first refresh already shows the page. The four after it settle the screen and add the grey edges of the letters.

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

Set Sleep Screen to Dark first, and choose the font in Settings, because opening the book starts the test. Use a separate worktree of CrossInk `21d86d2d`.

```bash
git -C ~/path/to/CrossInk apply "$PWD/experiments/2026-12-26-page-first-wake/change.patch"
```

Build `x4-pro`, or `default` for an X3 or X4. For those, add `--reader x3` or `--reader x4`:

```bash
python3 tools/device.py run ~/path/to/CrossInk/.pio/build/x4-pro/firmware.bin --experiment experiments/2026-12-26-page-first-wake
```
