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
| `#define BENCH_FONT_LOADS 40` | 0 | How many times to unload the built-in reading font and load it again. CrossInk on an X4 Pro or other ESP32-S3 readers only |
| `#define BENCH_CARD_FONTS 12` | 0 | How many times to load the TTF or OTF reading font from the card, draw a page with it, and unload it. CrossInk on an X4 Pro or other ESP32-S3 readers only, with `timing-text.epub` |
| `#define BENCH_FIRST_PAGE 5` | 0 | How many times to go from opening a new book to drawing a page of it, with the two books for the opening tests. A TTF or OTF font from the card is unloaded first each time. On an X3 or X4 it uses a built-in font, and works in CrossInk only |
| `#define BENCH_FIRST_PAGE_BOOKS {{"a.epub", "57"}, {"b.epub", "30"}}` | the two books for the opening tests | Other books for that test, and how many chapters each has. The number only labels the results, so give each book a different one. The books go in the same folder as `BENCH_BOOK`, and the test skips any that are missing |
| `#define BENCH_FIRST_PAGE_VARIANTS PAGES` | `OPENING` | Which list of versions that test compares |
| `#define BENCH_REPEAT ...` | nothing | A small piece of code to time by itself, 7 rounds for each `OPENING` version |
| `#define BENCH_REPEAT_COUNT 100000` | 10000 | How many times to run it in each round |
| `#define BENCH_SKIP_CSS 0` | 1 | Also reads the book's styles in the opening tests |
| `#define BENCH_AFTER_OPEN(epub) ...` | nothing | Extra work to time as part of opening a book. `BENCH_OPEN_RESULT(epub)` can be a number that shows whether it worked |
| `#define BENCH_OPENING_BOOK "a.epub"` | `BENCH_BOOK` | A different first book for the opening tests. Set `BENCH_OPENING_CHAPTERS` too, and `BENCH_SECOND_BOOK` and `BENCH_SECOND_CHAPTERS` for the other one |
| `#define BENCH_PROFILE 1` | 0 | Also records which code is running, in the first round. X4 Pro and other ESP32-S3 readers only |

For a change to layout, drawing or fonts, use the first four as shown. `timing-text.epub` adds a chapter of ordinary text, and the [regular-text experiment](../experiments/2026-12-25-regular-text-first/BenchVariants.h) does this. On an X3 or X4, use `BENCH_OPENING 0` only with `BENCH_FIRST_PAGE` or `BENCH_REPEAT`. Those readers can't time the rest, so there would be nothing left.

`BENCH_REPEAT` is for code too quick to time once, such as reading a setting. Make sure the compiler can't leave it out:

```cpp
#define BENCH_REPEAT                                          \
  {                                                           \
    const auto& settings = CrossPointSettings::getInstance(); \
    asm volatile("" : : "r"(&settings) : "memory");           \
  }
```

It shows what one piece of code costs, not whether a reader would notice. Time opening or drawing too.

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

To copy a font as well, add `--fonts FOLDER`. The folder holds one family's TTF or OTF files, and its name becomes the family's name.

The X3 and X4 share one firmware, so the tool asks which one you have. It puts the answer in the run's folder name, the results' file name and the summary.

The tool first copies the reader's firmware, which takes about two minutes, and deletes the copy once your firmware is back. If you have several tests to run on one reader, add `--more` to every run but the last, so that it is copied only once.

Your normal firmware stays on the reader the whole time. The test goes in the spare slot that updates use, replacing whatever older version was there. If a run stops early, it prints the commands that carry on or switch back:

```bash
python3 tools/device.py resume build/device/RUN    # the firmware and books are on the reader: follow the test and finish the run
python3 tools/device.py restore build/device/RUN   # only put the normal firmware back
```

If the reader already says "Timing test finished", add `--collect` to `resume`.

- **The book opens as normal:** open the exact file it names, with Browse Files, from the card's main folder. The recent books on Home may include another copy. If you opened a different book, the tool says so, but not which one.
- **It says test firmware is already on the reader:** use the command it shows. If it finds no earlier run, it says whether the reader's other slot still holds normal firmware. It never switches slots without the folder of the run that installed the test, so use that run's `restore`, or install your normal firmware the way you usually do.
- **It can't connect:** some readers are sold with USB locked. Install the firmware yourself, then add `--installed`.
- **It can't copy the books:** the reader must be on its Home screen. This uses CrossInk's USB file commands, which CrossPoint doesn't have. Otherwise, choose USB Drive on an X4 Pro, or put the card in your computer. The X3 and X4 have no USB Drive.

**Tried on an X4 Pro and an X3.** Whole runs worked: installing, copying the books, following the test, collecting the results and switching back. On an X3, copying 2 MB of books over USB took about five minutes. `resume`, and the messages about a different book or the other slot, have only been tried with a pretend reader. Nothing has been tried on an X4.

### By hand

If your `BenchVariants.h` sets `BENCH_BOOK`, copy and open that book instead of these.

1. Copy `books/timing-auto.epub` and `books/timing-small.epub` to the SD card's main folder.
2. Delete `timing-results.txt` from the card if it is there. The test won't start while it exists.
3. Install the firmware the way you normally do.
4. Plug in the charger. On Home, choose **Browse Files** and open the file `timing-auto.epub` from the main folder. Don't use the recent books on Home, because one of them may be another copy.
5. Check that the screen says **Timing test** and **Please wait**. If the book opens as normal, it was a different file, or `timing-results.txt` is still on the card.
6. Leave the reader alone until it says **Timing test finished**. Until then it shows only "Please wait". The pages it draws go to memory, not to the screen.

The results are in `timing-results.txt` on the card. To watch from a computer as well, run `python3 tools/record.py`, which needs `pip install pyserial`.

## 6. Read the results

```bash
python3 tools/summary.py timing-results.txt
```

Look in this order:

1. **Did it finish?** The last line says so.
2. **Is the output identical?** If not, the versions did different work, so don't compare the times. If a change is meant to alter the output, compare only the versions listed after "same output".
3. **What does each line say?** "Same" means under 2% apart. "Unclear" means the runs overlap too much to tell.

| Measurement | What it covers |
|---|---|
| Start the SD card | CrossInk only. One sample, from when the reader last started |
| Load the built-in font | CrossInk only. One sample, from when the reader first needed it |
| Load the built-in font again | Only if `BENCH_FONT_LOADS` is set. `identical` means the letters have the same sizes and pixels |
| Read 256 KB | How quickly flash and PSRAM give up data that is not cached |
| Look for a missing file | One failed file lookup, in the main folder and in the folder that holds book caches |
| First open | Reading the book's structure with no cache |
| Reopen | The same, with a cache |
| First open: internal memory | The least that was free at any moment during a first open |
| Run the small piece of code | Only if `BENCH_REPEAT` is set. The time for all the repeats together, including the loop |
| Load the card's font and draw a page | Only if `BENCH_CARD_FONTS` is set. What a wake into a saved page has to do, without the screen refresh. The rows below it are its parts |
| From opening a new book to its first page | Only if `BENCH_FIRST_PAGE` is set. Opening it, loading the card's font, laying out two pages from the middle of the book, and drawing one. The rows below it are its parts. It leaves out the screen refresh and the reader's menus |
| From opening a new book to its first page: internal memory | The least that was free at any moment on the way to that page. `result` is the number from `BENCH_OPEN_RESULT` |
| Unpack a new chapter | Finding and unpacking one chapter |
| Lay out chapter 1 / 2 / 3 | About 60,000 characters each. Chapter 1 has no bold or italic, chapter 2 changes style every four words, and chapter 3 is ordinary text with a few italic words. Only `timing-text.epub` has chapter 3 as real text |
| Draw text per page | Preparing letters and drawing the text into memory, without the screen refresh |

### What the times leave out

The test runs the firmware's own code on the reader and times it with the reader's clock. Nothing is estimated. But most times leave out the screen refresh, so don't report them as the wait a person would notice. Three tests watch the screen itself and include the whole refresh: [page first on waking](../experiments/2026-12-26-page-first-wake/README.md), [the reading menus](../experiments/2026-12-26-reader-menus/README.md) and [small screen updates](../experiments/2027-01-01-small-screen-updates/README.md). [The earlier wake test](../experiments/2026-12-26-font-load-on-wake/README.md) includes part of it.

| Measurement | In normal reading, in CrossInk |
|---|---|
| Opening | The person waits for this, then for the first page to be laid out, drawn and shown |
| Layout | The test lays out a whole chapter. With Incremental indexing, the default on an X4 Pro, a page is shown as soon as it is ready and the rest is laid out later. With Full Section, the default on an X3 or X4, the person waits for the whole chapter |
| Drawing | On an X4 Pro, the next page is normally drawn while the screen is still refreshing. A faster drawing time often won't make a page turn faster |

Faster drawing can still help when the next page isn't ready: the first page after opening, a jump, or a change of direction. We haven't timed how much it helps with the screen included.

The only real page turns we have timed are in [a log from an early try](../experiments/2026-12-25-crossink-epub-speed/results/x4-pro-first-try-by-hand.log). A normal turn on an X4 Pro took about 710 ms, and only about 25 ms of that came before the screen began to change. That reader used a converted font, and some steps were out of order, so use it only for the rough size of the screen's share.

We haven't checked how CrossPoint orders this work.

### Where the time goes

On an ESP32-S3 reader, the results file also has `misses` lines: how often the processor had to wait for code, flash data or PSRAM data. Many `code` misses mean the busy code doesn't fit in the 16 KB code cache. The `machine` line gives the flash mode, which decides how long each of those waits is.

If you set `BENCH_PROFILE` to 1, this lists the busiest functions:

```bash
python3 tools/profile.py path/to/checkout/.pio/build/x4-pro/firmware.elf timing-results.txt
```

Use the `firmware.elf` from the same build. The profile covers only the processor core that runs the test.

**Tried on an X4 Pro only.** The code and PSRAM counts look right. The flash data count stayed at 0, so don't use it.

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
    {"do": "Choose Browse Files and open the file \"timing-auto.epub\" from the card's main folder, not from the recent books. The screen should say \"Timing test\" and \"Please wait.\" Then leave the reader alone.", "until": "start"},
    {"until": "finished"}
  ]
}
```

A step ends when the reader logs a `[TEST]` line that begins with its `until`. For a test of your own, add `LOG_INF("TEST", "...")` to the firmware where each step is done.
