# How long until a new book's first page, with the text size and TTF changes?

Based on CrossInk `21d86d2d`. Run on an X4 Pro on 26 December 2026, with Merriweather from the card at size 10.

| Name | Version |
|---|---|
| `old` | CrossInk as it is |
| `glyphs` | Font memory keeps a list of its free blocks |
| `size` | Measures the size of a book's main text on the first open, and draws it at the chosen size |
| `size+glyphs` | Both |
| `size+glyphs+load` | Both, and bold and italic font files stay on the card until needed |

`size` includes its last speed-ups: text samples stay in memory, and the first chapter reuses the styles loaded for measuring.

## Results

From opening a new book to a drawn page of text. Middle of 7 runs, without the screen refresh:

| | `old` | `glyphs` | `size` | `size+glyphs` | `size+glyphs+load` |
|---|---|---|---|---|---|
| A novel, 57 chapters | 4,445 ms | 3,975 ms | 4,279 ms | 3,863 ms | 3,857 ms |
| "Timing size", 30 chapters | 3,765 ms | 3,284 ms | 3,729 ms | 3,244 ms | 3,253 ms |

- **`glyphs` saves 0.4 to 0.5 s** on both books, with the same pages.
- **`size` is not a speed-up.** Both books have small text, so it draws larger letters and fewer of them on a page. Its times can't be compared fairly with `old`. They do show that a first open doesn't get slower on these books.
- **`load` makes no difference here,** because layout reads all four font files. It is meant for waking the reader.

Full results: [this run](results/x4-pro.txt).

## The first try

An [earlier run](results/x4-pro-first-try.txt) that morning used other test code, so `summary.py` can't read all of it. It has two uses:

- **What `size` costs on its own,** up to the first page being laid out (middle of 5 runs). `size` there is before its last speed-ups, and `fast` is with them:

| | `old` | `size` | `fast` |
|---|---|---|---|
| The novel | 1,716 ms | 2,184 ms | 1,816 ms |
| "Timing size" | 1,957 ms | 2,010 ms | 1,811 ms |
| "Timing auto", normal text | 2,547 ms | 2,593 ms | 2,513 ms |

- **A mistake to avoid.** It timed a divider page of the novel, with two words on it. Drawing took 1.4 ms, and `glyphs` seemed to save almost nothing. The test now looks for a chapter with real text.

## Not measured

- An X3 or X4. This test needs PSRAM.
- The screen refresh, and the time the reader's menus take.

## Run it

The novel isn't in this repo. Copy a book of your own to the card as `my-book.epub`, next to the test books, or the test skips it.

```bash
python3 tools/bench.py install ~/path/to/CrossInk --experiment experiments/2026-12-26-first-page
```

Then follow [time a change](../../docs/time-a-change.md) from step 4, with `--fonts path/to/Merriweather`.
