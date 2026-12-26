# Time a change on a reader

You need a CrossInk or CrossPoint checkout that already builds, and a reader with an SD card. Comparing five versions took 13 minutes on an X4 Pro. Comparing two takes less.

## 1. Add the test to your checkout

```bash
python3 tools/bench.py install ~/path/to/checkout
```

This adds a few files and lines. It works out which project it is, and changes nothing if any part doesn't fit.

## 2. Run it once with no change

Build, run and summarise it before you wrap any code (steps 4 to 6). "Old" and "new" are then the same code, so any difference is chance. This tells you how small a gain you can trust.

## 3. Wrap your change

Keep the old code next to the new code and choose between them:

```cpp
#include <BenchSwitch.h>

if (bench::on(bench::New)) {
  // new code
} else {
  // old code
}
```

To compare several changes, give each its own bit in `lib/Memory/BenchVariants.h`. The first variant listed is the one the others are compared with. The [example](../experiments/2026-12-25-crossink-epub-speed/BenchVariants.h) has five.

To time only part of the test, add any of these to the same file:

| Setting | Normally | What it does |
|---|---|---|
| `#define BENCH_BOOK "timing-text.epub"` | `timing-auto.epub` | The book that starts the test |
| `#define BENCH_OPENING 0` | 1 | Leaves out file lookups and opening books |
| `#define BENCH_CHAPTERS 3` | 2 | How many chapters to lay out and draw. `timing-text.epub` has three |
| `#define BENCH_PAGE_ROUNDS 5` | 3 | How many times to lay out and draw each one |

For a change to layout, drawing or fonts, use all four as shown. `timing-text.epub` adds a chapter of ordinary text, and the [regular-text experiment](../experiments/2026-12-25-regular-text-first/BenchVariants.h) does this. Don't use `BENCH_OPENING 0` on an X3 or X4, because opening is all they can time.

Then check that the "old" choice really behaves like untouched code. The [computer benchmark](../computer/README.md) is the quickest way: `BENCH=0` picks the old code.

## 4. Build it

| Reader | CrossInk | CrossPoint |
|---|---|---|
| X4 Pro | `pio run -e x4-pro` | `pio run -e x4pro` |
| X3 or X4 | `pio run -e default` | `pio run -e default` |

## 5. Run it

### With the reader plugged in

```bash
pip install pyserial "esptool>=5"
python3 tools/device.py run path/to/firmware.bin
```

It installs the test firmware, copies the right books, tells you what to do on the reader, collects the results, and puts your normal firmware back. Add `--experiment FOLDER` if you have one.

The X3 and X4 share one firmware, so the tool asks which one you have. It puts the answer in the run's folder name, the results' file name and the summary.

Your normal firmware stays on the reader the whole time. The test goes in the spare slot that updates use, replacing whatever older version was there. If a run stops early, it prints the command that switches back.

- **It says test firmware is already installed:** put your normal firmware back first. Otherwise the tool would have nothing to go back to.
- **It can't connect:** some readers are sold with USB locked. Install the firmware yourself, then add `--installed`.
- **It can't copy the books:** the reader must be on its Home screen. This uses CrossInk's USB file commands, which CrossPoint doesn't have. Otherwise, choose USB Drive on an X4 Pro, or put the card in your computer. The X3 and X4 have no USB Drive.

**Partly tried on a real reader.** Installing the test firmware and switching back worked on an X4 Pro, and took about three minutes. Copying books, following the test and collecting results have only passed checks against a pretend reader. Nothing has been tried on an X3 or X4.

### By hand

If your `BenchVariants.h` sets `BENCH_BOOK`, copy and open that book instead of these.

1. Copy `books/timing-auto.epub` and `books/timing-small.epub` to the SD card, **in the same folder**.
2. Delete `timing-results.txt` from the card if it is there. The test won't start while it exists.
3. Install the firmware the way you normally do.
4. Plug in the charger and open **Timing auto**.
5. Leave the reader alone until it says **Timing test finished**. Until then it shows only "Please wait". The pages it draws go to memory, not to the screen.

The results are in `timing-results.txt` on the card. To watch from a computer as well, run `python3 tools/record.py`, which needs `pip install pyserial`.

## 6. Read the results

```bash
python3 tools/summary.py timing-results.txt
```

Look in this order:

1. **Did it finish?** The last line says so.
2. **Is the output identical?** If not, the two versions did different work, so don't compare the times.
3. **What does each line say?** "Same" means under 2% apart. "Unclear" means the runs overlap too much to tell.

| Measurement | What it covers |
|---|---|
| Look for a missing file | One failed file lookup, in the main folder and in the folder that holds book caches |
| First open | Reading the book's structure with no cache |
| Reopen | The same, with a cache |
| Unpack a new chapter | Finding and unpacking one chapter |
| Lay out chapter 1 / 2 / 3 | About 60,000 characters each. Chapter 1 has no bold or italic, chapter 2 changes style every four words, and chapter 3 is ordinary text with a few italic words. Only `timing-text.epub` has chapter 3 as real text |
| Draw text per page | Preparing letters and drawing the text into memory, without the screen refresh |

### What the times leave out

The test runs the firmware's own code on the reader and times it with the reader's clock. Nothing is estimated. But no time includes the screen refresh, so don't report one as the wait a person would notice.

| Measurement | In normal reading, in CrossInk |
|---|---|
| Opening | The person waits for this, then for the first page to be laid out, drawn and shown |
| Layout | The test lays out a whole chapter. With Incremental indexing, the default on an X4 Pro, a page is shown as soon as it is ready and the rest is laid out later. With Full Section, the default on an X3 or X4, the person waits for the whole chapter |
| Drawing | On an X4 Pro, the next page is normally drawn while the screen is still refreshing. A faster drawing time often won't make a page turn faster |

Faster drawing can still help when the next page isn't ready: the first page after opening, a jump, or a change of direction. We haven't timed how much it helps with the screen included.

The only real page turns we have timed are in [a log from an early try](../experiments/2026-12-25-crossink-epub-speed/results/x4-pro-first-try-by-hand.log). A normal turn on an X4 Pro took about 710 ms, and only about 25 ms of that came before the screen began to change. That reader used a converted font, and some steps were out of order, so use it only for the rough size of the screen's share.

We haven't checked how CrossPoint orders this work.

## 7. Take the test out again

```bash
python3 tools/bench.py remove ~/path/to/checkout
```

It keeps `BenchVariants.h` if you edited it, and lists files that still use `bench::on`.

## If you have a finished experiment

An experiment folder can hold `change.patch` and `BenchVariants.h`. Add `--experiment FOLDER` to `check`, `install` and `remove` to use them.

It can also hold `test.json`, which changes what `device.py` asks the person to do. Every part is optional:

```json
{
  "books": ["timing-auto.epub", "timing-small.epub"],
  "before": ["In the reader's settings, choose a built-in font."],
  "steps": [
    {"do": "Open the book \"Timing auto\", then leave the reader alone.", "until": "start"},
    {"until": "finished"}
  ]
}
```

A step ends when the reader logs a `[TEST]` line that begins with its `until`. For a test of your own, add `LOG_INF("TEST", "...")` to the firmware where each step is done.
