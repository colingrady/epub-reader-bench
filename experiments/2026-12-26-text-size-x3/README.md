# What does matching a book's text size cost on an X3?

Based on CrossInk `21d86d2d`. Run on an X3 on 26 December 2026, with a built-in font at size 10 and Embedded Style on. **A first open takes 0.1 to 0.2 s longer. Free memory is unchanged.**

CrossInk can measure the size of a book's main text on the first open, so that it is drawn at the size chosen in the settings. An X3 has no PSRAM, so it can't keep the styles it loads for measuring. The [X4 Pro test](../2026-12-26-first-page/README.md) covers that reader.

| Name | Version |
|---|---|
| `old` | CrossInk as it is |
| `again` | The same code as `old`, so the gap between them is chance |
| `card` | Measures the text size, and keeps text samples on the SD card |
| `size` | The same, with the samples in memory |

## Results

From opening a new book to a drawn page of text. Middle of 5 runs, without the screen refresh:

| | `old` | `again` | `card` | `size` |
|---|---|---|---|---|
| A novel, 57 chapters | 1,969 ms | 1,975 ms | 2,336 ms | 2,192 ms |
| "Timing size", 30 chapters | 1,564 ms | 1,560 ms | 1,830 ms | 1,686 ms |
| "Timing auto", normal text | 2,759 ms | 2,753 ms | 2,938 ms | 2,868 ms |

- **Keeping samples in memory helps.** It saves 70 to 144 ms over `card`.
- **Memory:** at least 62 KB stayed free with the novel and 76 KB with the others, in every version.
- **The pages were identical.** Built-in fonts on an X3 have no size below 10, so small text was already drawn at 10. At larger sizes the change should show, but we didn't test that.
- **Some opens took up to 2 s longer,** in every version. We don't know why.

Full results: [this run](results/x3.txt).

## Not measured

- An X4, and sizes other than 10.
- The screen refresh, and the time the reader's menus take.
- The SD card's model wasn't noted.

## Run it

The novel isn't in this repo. Copy a book of your own to the card as `my-book.epub`, next to the test books, or the test skips it.

```bash
python3 tools/bench.py install ~/path/to/CrossInk --experiment experiments/2026-12-26-text-size-x3
```

Then follow [time a change](../../docs/time-a-change.md) from step 4.
