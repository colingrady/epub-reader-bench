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

Then check that the "old" choice really behaves like untouched code. The [computer benchmark](../computer/README.md) is the quickest way: `BENCH=0` picks the old code.

## 4. Build it

| Reader | CrossInk | CrossPoint |
|---|---|---|
| X4 Pro | `pio run -e x4-pro` | `pio run -e x4pro` |
| X3 or X4 | `pio run -e default` | `pio run -e default` |

## 5. Run it

1. Copy `books/timing-auto.epub` and `books/timing-small.epub` to the SD card, **in the same folder**.
2. Delete `timing-results.txt` from the card if it is there. The test won't start while it exists.
3. Install the firmware the way you normally do.
4. Plug in the charger and open **Timing auto**.
5. Leave the reader alone until it says **Timing test finished**.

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
| Lay out chapter 1 / 2 | About 60,000 characters each. Chapter 1 has no bold or italic, and chapter 2 changes style every four words |
| Draw text per page | Preparing letters and drawing the text, without the screen refresh |

## 7. Take the test out again

```bash
python3 tools/bench.py remove ~/path/to/checkout
```

It keeps `BenchVariants.h` if you edited it, and lists files that still use `bench::on`.

## If you have a finished experiment

An experiment folder can hold `change.patch` and `BenchVariants.h`. Add `--experiment FOLDER` to `check`, `install` and `remove` to use them.
