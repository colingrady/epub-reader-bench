# Is it faster to look up each letter once?

25 December 2026. Based on CrossInk `c4d230cf`. **Not run on a reader yet.** The X4 Pro test firmware builds.

To lay out a letter in a built-in, TTF or OTF font, CrossInk looks up its details three times. To draw one, it does so four times. The answers are the same each time. This change looks once and passes the answer on.

| Name | Version |
|---|---|
| `old` | CrossInk as it is |
| `again` | The same code as `old`, so the gap between them is chance |
| `new` | One lookup for each letter |

## Results on a computer

A Mac, not a reader. Bitter, 14 point. Middle of 15 runs. Both versions produced identical pages and pixels.

| | `old` | `new` | Change |
|---|---|---|---|
| Lay out a page | 135.4 µs | 125.7 µs | -7% |
| Draw a page, black | 206.3 µs | 193.2 µs | -6% |
| Draw a page, gray | 230.6 µs | 217.5 µs | -6% |

With the five changes already proposed to CrossInk also in place, the same change saved 10% of layout and 8 to 10% of drawing.

The version written up for CrossInk, on the local branch `perf/one-glyph-lookup`, was tidied after this. Ordinary letters take the same path, and only missing letters are handled differently. It saved 7% of layout and 5 to 6% of drawing on the same Mac, again with identical output.

A reader may gain more or less. Its lookup tables are in PSRAM, which is much slower than a Mac's memory.

## Run it

Use a built-in font. Converted `.cpfont` fonts take a different path for most of this, and the X3 and X4 can't time layout or drawing.

```bash
python3 tools/bench.py install ~/path/to/CrossInk --experiment experiments/2026-12-25-one-glyph-lookup
```

Then follow [time a change](../../docs/time-a-change.md) from step 4. This experiment also records which code is running. To see it, use `tools/profile.py` with the results and the `firmware.elf` from the same build.

CrossPoint [pull request 4744](https://github.com/crosspoint-reader/crosspoint-reader/pull/4744) does something similar for converted fonts, and leaves outline fonts as they are.
