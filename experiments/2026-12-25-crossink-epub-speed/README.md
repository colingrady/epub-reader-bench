# Five changes to EPUB speed in CrossInk

25 December 2026. Based on CrossInk `c4d230cf`.

| Name | Change | Branch in `colingrady/CrossInk` |
|---|---|---|
| `pairs` | Remember the spacing of more letter pairs | `perf/letter-pair-cache` |
| `glyphs` | Stop bold and italic letters from pushing each other out of the font cache | `perf/glyph-cache-spread` |
| `reuse` | Read the book's file list once per open | `perf/reuse-zip-directory` |
| `sectors` | Read the file list in whole card sectors | `perf/zip-scan-sectors` |
| `buffer` | Group small reads and writes on the first open | `perf/buffer-first-open` |

`change.patch` holds all five, with a switch for each.

## Results

Middle values. Every version produced identical output.

**These times leave out the screen refresh.** They show which code is faster, not how much sooner a page appears. [What the times leave out](../../docs/time-a-change.md#what-the-times-leave-out) has more.

**X4 Pro, clean card, built-in Lexend Deca**

| | Old | Best single change | All |
|---|---|---|---|
| Lay out a chapter, no bold or italic | 11.8 s | 9.7 s (`pairs`) | 9.7 s |
| Lay out a chapter, constantly mixed | 26.6 s | 18.3 s (`glyphs`) | 15.9 s |
| Draw a page, no bold or italic | 199 ms | 150 ms (`pairs`) | 150 ms |
| Draw a page, constantly mixed | 816 ms | 273 ms (`glyphs`) | 199 ms |
| First open, 400 chapters | 1,573 ms | 1,161 ms (`buffer`) | 1,018 ms |
| Reopen, 400 chapters | 170 ms | 48 ms (`reuse`) | 48 ms |

**X4 Pro, everyday card, converted `.cpfont` font:** the font changes did nothing, because that font doesn't use the code they change. First open of the 400-chapter book went from 1,862 to 1,289 ms, and reopening from 182 to 67 ms.

**X3:** first open of the 400-chapter book went from 2,032 to 1,479 ms, and reopening from 216 to 165 ms. `reuse` needs PSRAM, so it was not tested there. Neither were the font changes, which X3 firmware doesn't include.

For every number, run `python3 tools/summary.py` on a file in `results/`.

## Good to know

- **These results came from an earlier version of the test.** It ran the same work in the same order, with the same books. The current version adds file lookup times and labels each run with its firmware. Its layout and drawing part has since [run on an X4 Pro](../2026-12-25-regular-text-first/README.md). Its opening part hasn't been run on a reader yet.
- **The "old" side of `buffer` is slightly too fast.** It makes 13,875 storage calls on a first open of the 400-chapter book, where untouched code makes 16,676. The real saving is probably a little larger than shown.
- **One result is unexplained.** On the everyday card, all five changes together laid out chapter 1 more slowly (7.9 s against 6.0 s, in all three rounds). None of the changes showed this alone, chapter 2 didn't show it, and the clean card didn't either. We think it was the pauses described in the [lessons](../../docs/lessons.md), but haven't checked. Look for it in the next run.
- **The X3 run skipped the 40-chapter book,** because the file wasn't next to the other one.
- **`x4-pro-first-try-by-hand.log`** is from the first attempt, before the test was automatic. Its steps were partly done out of order. Don't draw conclusions from it.

## Run it again

```bash
python3 tools/bench.py install ~/path/to/CrossInk --experiment experiments/2026-12-25-crossink-epub-speed
```

Then follow [time a change](../../docs/time-a-change.md) from step 4.
