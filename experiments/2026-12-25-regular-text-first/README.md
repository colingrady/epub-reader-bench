# Does regular text come first in the letter cache?

25 December 2026. Based on CrossInk `c4d230cf`.

The first version of `perf/glyph-cache-spread` stopped bold and italic letters from crowding the font cache, but gave regular text no priority. This compares three versions:

| Name | Version |
|---|---|
| `old` | CrossInk as it is |
| `posted` | The first version: a new formula spreads letters across the cache |
| `regular` | The same, with eight possible slots instead of four, and bold or italic letters always replaced first |

`timing-text.epub` has three chapters of the same text: no bold or italic, constantly mixed, and ordinary text with a few italic words.

## Results

X4 Pro, clean card, Lexend Deca. Middle of five runs. Every version drew identical pages. The run took 20 minutes.

**These times leave out the screen refresh.** On an X4 Pro, CrossInk normally draws the next page during the refresh, so most page turns probably won't get faster. We haven't timed that. [What the times leave out](../../docs/time-a-change.md#what-the-times-leave-out) has more.

| | `old` | `posted` | `regular` |
|---|---|---|---|
| Lay out, no bold or italic | 11.91 s | 11.90 s | 11.91 s |
| Lay out, ordinary | 13.59 s | 12.86 s | 12.87 s |
| Lay out, constantly mixed | 24.64 s | 18.36 s | 18.32 s |
| Draw a page, no bold or italic | 193.6 ms | 194.7 ms | 195.5 ms |
| Draw a page, ordinary | 253.7 ms | 208.5 ms | 209.1 ms |
| Draw a page, constantly mixed | 817.1 ms | 267.3 ms | 268.6 ms |

- **A few italic words are enough to matter.** Drawing ordinary text took 18% less time, more than we expected.
- **The regular-first rule adds a guarantee, not speed, in English.** Three styles of English fit in the cache either way. In a simulation it helped languages with more letters, such as Vietnamese and Chinese.
- **Pages with no bold or italic draw about 2 ms slower** than `old`. The runs did not overlap, so it is probably real, but it is only 1%.

## Run it again

Use a built-in font. Converted `.cpfont` fonts don't use this cache, and neither do the X3 and X4.

```bash
python3 tools/bench.py install ~/path/to/CrossInk --experiment experiments/2026-12-25-regular-text-first
```

Then follow [time a change](../../docs/time-a-change.md) from step 4. Add the same `--experiment` to `device.py`, which reminds you about the font. By hand, copy and open the file `timing-text.epub` instead.
