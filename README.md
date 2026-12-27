# EPUB reader bench

Tools for timing EPUB changes on e-readers that run [CrossInk](https://github.com/uxjulia/CrossInk) or [CrossPoint](https://github.com/crosspoint-reader/crosspoint-reader), and what we learned using them.

One test firmware holds both the old and the new code. You open one book, and the reader switches between them by itself, times each one, and saves the results to its SD card.

The times are real, measured on the reader, but most of them leave out the screen refresh. They show which code is faster, not how much sooner a page appears. [What the times leave out](docs/time-a-change.md#what-the-times-leave-out) explains the difference.

## What works today

| | CrossInk | CrossPoint |
|---|---|---|
| Test firmware builds | X4 Pro, X3/X4 | X4 Pro, X3/X4 |
| Run on a real reader | Layout and drawing on an X4 Pro. A whole first open on an X4 Pro and an X3. The separate opening test on both, with an earlier version | **Not yet** |
| Installs over USB and guides the test | Whole runs work on an X4 Pro and an X3. `resume` is not yet tried | **Not yet** |
| Times opening a book | yes | yes |
| Times layout and drawing | readers with PSRAM | readers with PSRAM |
| Times a whole first open, up to a drawn page | yes | readers with PSRAM |
| Times a small piece of code by itself | yes | yes |
| Times the wait until a page is on the screen | no | no |
| Computer benchmark: SD card work | yes | yes, opening only |
| Computer benchmark: layout and drawing | yes | no |

Checked against CrossInk `c4d230cf` and CrossPoint `bc9d22c6`, both from December 2026. To see whether it fits a newer version:

```bash
python3 tools/bench.py check ~/path/to/checkout
```

## Where to start

- **Time a change on a reader:** [docs/time-a-change.md](docs/time-a-change.md)
- **Work here with a coding agent:** [AGENTS.md](AGENTS.md)
- **Count SD card work, time code on a computer, or check a change on your own books:** [computer/README.md](computer/README.md)
- **Avoid the mistakes we made:** [docs/lessons.md](docs/lessons.md)
- **See finished examples, with results:** [five speed changes](experiments/2026-12-25-crossink-epub-speed/README.md), [regular text first in the font cache](experiments/2026-12-25-regular-text-first/README.md), [fewer locks](experiments/2026-12-25-fewer-locks-after-merge/README.md), [a whole first open](experiments/2026-12-26-first-page/README.md), [waking from deep sleep](experiments/2026-12-26-font-load-on-wake/README.md), [showing the page first on waking](experiments/2026-12-26-page-first-wake/README.md), [opening and closing the reading menus](experiments/2026-12-26-reader-menus/README.md), [closing them sooner](experiments/2026-12-26-menu-close/README.md), [showing "Indexing" at once](experiments/2026-12-26-new-book-indexing/README.md) (dropped), and two on an X3: [matching a book's text size](experiments/2026-12-26-text-size-x3/README.md) and [settings without a lock](experiments/2026-12-26-settings-lock-x3/README.md)

## What is here

| Folder | Contents |
|---|---|
| `tools/` | `bench.py` adds the test to a checkout and removes it. `summary.py` turns results into a table. `profile.py` shows which functions kept the reader busy. `compare.py` compares two computer benchmarks. `record.py` watches a run over USB. `device.py` installs the test firmware, says what to do on the reader and collects the results. |
| `firmware/` | The timing test. `common/` is shared, and the other two hold what differs in each project. |
| `books/` | The three test books and the script that makes them. |
| `computer/` | Benchmarks that run the real firmware code on a computer. |
| `experiments/` | One folder per finished comparison: the change, the results and the conclusions. |
| `tests/` | Checks for these tools: `python3 tests/test_tools.py` and `python3 tests/test_device.py` |

The test firmware is for measuring only. Never commit it to a CrossInk or CrossPoint branch.
