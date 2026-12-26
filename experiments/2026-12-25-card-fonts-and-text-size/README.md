# Do three changes for TTF fonts and book text size help on a reader?

Based on CrossInk `21d86d2d`. Run on an X4 Pro on 25 December 2026. The text size change was [timed on an X3](../2026-12-26-text-size-x3/README.md) a day later.

| Name | Version |
|---|---|
| `old` | CrossInk as it is |
| `again` | The same code as `old`, so the gap between them is chance |
| `glyphs` | Font memory keeps a list of its free blocks, so it no longer walks every block for each letter |
| `load` | Bold and italic font files stay on the card until a page needs them |
| `size` | Measures the size of a book's main text the first time the book is opened |

`size` is only in the opening tests. An X3 or X4 runs only those, because it has no TTF fonts.

## Results on the X4 Pro

Times are the middle run, without the screen refresh. Every version drew identical pages.

**Fonts** (Merriweather at size 10, 12 runs, ordinary text with a few italic words):

| | `old` | `glyphs` | `load` |
|---|---|---|---|
| Load the font and draw a page | 1,475 ms | 1,044 ms | 1,131 ms |
| Then one letter in each other style | 1,217 ms | 27 ms | 1,519 ms |
| Unload the font | 1,583 ms | 18 ms | 1,595 ms |
| Load the font and draw a page, Bitter also in use | 2,341 ms | 1,042 ms | 2,020 ms |

`load` moves work to the first bold or italic letter, so it helps most on pages with neither. Chapter layout didn't change. The two were never timed together.

**Opening a book for the first time** (5 runs):

| | `old` | `size` |
|---|---|---|
| "Timing auto", normal text | 1,196 ms | 1,567 ms |
| "Timing size", small text | 415 ms | 1,057 ms |

Opening it again takes about 5 to 6 ms more. At least 147 KB of internal memory stayed free.

The opening times come from an earlier run that was stopped before its font tests, because a built-in font was selected. The font run then left the opening tests out. The kit now asks for a TTF font before it starts.

Full results: [fonts](results/x4-pro-fonts.txt), [opening](results/x4-pro-opening.txt).

## What to look for

- **`glyphs` and `load`:** the time to load the font and draw a page. Test pages are plain text, and ordinary text with a few italic words. They are timed with one font family in use, and again after built-in Bitter has been used too.
- **`size`:** this adds work, so it can only be slower. "Timing auto" has normal text, so one chapter is measured. "Timing size" has small text, so two are. Its result should be 228, and 256 means it wasn't measured.
- **Memory:** how much stayed free during a first open. This matters most on an X3.

## Run it

Copy a folder with Merriweather's four TTF files for the X4 Pro. The font isn't in this repo.

```bash
python3 tools/bench.py install ~/path/to/CrossInk --experiment experiments/2026-12-25-card-fonts-and-text-size
```

Then follow [time a change](../../docs/time-a-change.md) from step 4. On the X4 Pro, add `--fonts path/to/Merriweather`.
