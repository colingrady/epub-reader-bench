# Does an X4 Pro wake faster when it leaves bold and italic on the card?

Based on CrossInk `a18f74ec`. Run on an X4 Pro on 26 December 2026, with Merriweather at size 10. **Yes, by 0.2 to 0.3 s, unless the page uses every style.**

Deep sleep clears the memory that holds a reading font from the SD card, so waking loads it again. [This change](https://github.com/colingrady/CrossInk/pull/9) remembers a little about the bold and italic files, and reads each one only when a page needs it. Earlier tests unloaded and loaded the font without sleeping. This one really sleeps.

| Name | Version |
|---|---|
| `old` | Reads every font file on waking |
| `new` | Reads the regular file, and the others when a page needs them |

Both are in one firmware, which switches between them from one sleep to the next.

## Results

Middle of 5 wakes, from the firmware starting to the page being shown:

| Page | `old` | `new` |
|---|---|---|
| No bold or italic | 4,264 ms | 3,972 ms (-7%) |
| A few italic words | 4,419 ms | 4,203 ms (-5%) |
| A new style every four words | 5,823 ms | 5,871 ms (same) |

- **Loading the font took 124 ms instead of about 420 ms** on every page.
- **It read one file on waking, not four.** Then the page with a few italic words read one more, and the page with every style read the other three. That is why the last page gains nothing.
- **The pages were identical,** and no timed wake laid the chapter out again.
- **A font file with a new date was read in full.** On the next wake it was left on the card again.
- **Waking with the power button worked too,** and the page looked right.

These times include showing the page, unlike most in this repo. Part of the screen refresh may still be running when they end. Full results: [this run](results/x4-pro.txt).

## Not measured

- Other readers, fonts and sizes.
- A font file whose text changed. Only its date did.
- The SD card's model wasn't noted.

## What it does

The reader goes to sleep and a timer wakes it, 38 times:

- 10 timed wakes on each of three pages: no bold or italic, a few italic words, and a new style every four words. Each page has two more wakes first that aren't timed.
- One wake after the italic font file was written again with the same bytes and a new date. The reader should read that file in full.
- One more after that, when it should leave the file on the card again.

Then you sleep and wake it once with the power button.

Each wake records the time until the page was shown, how many font files were read, whether the chapter was laid out again, and a checksum of the page's text.

- **Times start when the firmware starts.** They leave out the chip's own start-up before that.
- **A timer stands in for the power button.** The firmware is told to treat it as a button wake, but skips the short check that the button is really held.

## Run it

This needs a folder of TTF files with regular, bold, italic and bold italic. Use a separate worktree of CrossInk with the change (`a18f74ec`).

```bash
git -C ~/path/to/CrossInk apply "$PWD/experiments/2026-12-26-font-load-on-wake/change.patch"
```

Don't run `bench.py install`: the patch has its own test. Build `x4-pro`, then:

```bash
python3 tools/device.py run ~/path/to/CrossInk/.pio/build/x4-pro/firmware.bin --experiment experiments/2026-12-26-font-load-on-wake --fonts ~/path/to/font-folder
```
