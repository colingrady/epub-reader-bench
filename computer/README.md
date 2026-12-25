# Computer benchmarks

These run a checkout's real code on your computer, with the SD card and the screen replaced by memory.

| Program | Project | What it does |
|---|---|---|
| `open_benchmark` | both | Counts the SD card work needed to open a book |
| `reader_benchmark` | CrossInk | Times layout, loading saved pages, and drawing |

## Build

You need CMake, a C++20 compiler, and a checkout with its `freeink-sdk` submodule. For CrossInk, build the X4 Pro firmware in that checkout once first, because that creates its built-in fonts.

```bash
cmake -S computer/crossink -B build/crossink -DREPO_ROOT=$HOME/path/to/CrossInk
```

```bash
cmake --build build/crossink -j 4
```

For CrossPoint, use `computer/crosspoint` and a CrossPoint checkout.

CrossInk's `open_benchmark` also needs ArduinoJson, which that firmware build downloads. If yours is elsewhere, add `-DARDUINO_JSON=/path/to/ArduinoJson/src`. Without it, only `reader_benchmark` is built.

## Run

```bash
build/crossink/open_benchmark books/timing-auto.epub psram
```

```bash
build/crossink/reader_benchmark 15
```

- **`psram` or `internal`:** `internal` behaves like an X3 or X4, which have no PSRAM.
- **`trace`:** add it as a third word to list every file.
- **`15`:** how many rounds to time. The middle one is printed.

If the timing test is installed in the checkout, `BENCH` chooses the code: `BENCH=0` runs the old code, and leaving it out runs the new code.

To compare two builds, keep a copy of each `reader_benchmark` and let `compare.py` take turns running them:

```bash
python3 tools/compare.py path/to/old/reader_benchmark path/to/new/reader_benchmark
```

It also runs the old one against itself, which shows how much the times move by chance. Don't build anything else at the same time: that made these times swing by 50%.

## Read the results

Compare the `digest` first. If two builds give different digests, they produced different output.

| Column | Meaning |
|---|---|
| lookups | Paths searched for on the card |
| calls | File operations. Each one takes a lock on a reader |
| commands | Estimated card reads. Writes and folder searches are not included |

The times from `reader_benchmark` are your computer's, not a reader's. Use them to compare two builds, then measure on a reader.

## Results from 25 December 2026

Loading `timing-auto.epub` (400 chapters) with PSRAM:

| | Lookups | Calls | Commands |
|---|---|---|---|
| CrossInk `c4d230cf`, first open | 31 | 15,533 | 515 |
| CrossPoint `bc9d22c6`, first open | 21 | 50,275 | 1,097 |
| CrossPoint `bc9d22c6`, reopen | 2 | 4,434 | 220 |
