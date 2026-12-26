# How much time goes on locks that text doesn't need?

25 December 2026. Based on CrossInk `c4d230cf`. **A lot, on an X4 Pro.** Without them, layout takes 30 to 43% less time and drawing 24 to 44% less.

The [one-lookup test](../2026-12-25-one-glyph-lookup/README.md) found interrupts off for much of layout and drawing, which mostly means locks. This test takes the locks out.

| Name | Version |
|---|---|
| `old` | CrossInk as it is |
| `again` | The same code as `old`, so the gap between them is chance |
| `font` | Without the extra font locks |
| `locks` | `font`, and reading a setting no longer takes a lock |
| `all` | `locks`, and one lookup for each letter |

## Results

X4 Pro, Lexend Deca. Middle of five runs. We didn't note which SD card was in it. The run took 31 minutes. Every version saved and drew identical pages.

| | `old` | `again` | `font` | `locks` | `all` |
|---|---|---|---|---|---|
| Lay out, no bold or italic | 11.89 s | 12.44 s | 8.25 s (-31%) | 6.80 s (-43%) | 6.46 s (-46%) |
| Lay out, ordinary | 13.56 s | 14.67 s | 9.90 s (-27%) | 8.19 s (-40%) | 7.85 s (-42%) |
| Lay out, constantly mixed | 24.07 s | 26.52 s | 20.15 s (-16%) | 16.87 s (-30%) | 16.52 s (-31%) |
| Draw a page, no bold or italic | 204.6 ms | 203.0 ms | 141.3 ms (-31%) | 114.5 ms (-44%) | 105.9 ms (-48%) |
| Draw a page, ordinary | 263.5 ms | 263.3 ms | 199.7 ms (-24%) | 164.5 ms (-38%) | 154.7 ms (-41%) |
| Draw a page, constantly mixed | 829.2 ms | 828.1 ms | 750.3 ms (-10%) | 631.1 ms (-24%) | 616.2 ms (-26%) |

Each chapter is about 60,000 characters and 100 pages. Drawing leaves out the screen refresh. X3 and X4 were not tested.

**Layout times were uneven, but not by enough to matter.** `old` and `again` are the same code, and their middle layout times differ by 5 to 10%. Some runs took up to 3 seconds longer than others. The fastest runs of each agree within 0.2%, and comparing fastest with fastest gives `locks` the same gains. `locks` and `all` never had a slow run: theirs stayed within 1%. Drawing was steady throughout.

### What it shows

- **Settings cost far more than expected.** Taking the lock off `SETTINGS` saved another 16 to 19% of layout and drawing, on top of `font`. Text hardly reads settings. The main loop does, about 100 times a second, and it shares a processor core with text.
- **The slow runs may be the two getting in each other's way.** They only happened in versions where settings still took a lock. We haven't tested why.
- **One lookup for each letter now saves much less.** It took off 6 to 21% [on its own](../2026-12-25-one-glyph-lookup/README.md), but only 2 to 8% after the locks were gone. Most of its gain came from taking fewer locks.
- **Few locks are left in drawing.** Interrupts were off for 1 to 2% of it with `locks`, down from 20 to 32% with `old`. In layout it is still 13 to 17%, down from 30 to 40%. We don't know what that is.

## What changes

- **The font's own lock.** Every question about a letter asked who held the lock, even in the middle of a word that already held it. Now only the outermost step asks. Drawing holds it for a whole word, as measuring already did.
- **A hidden lock in `runtime()`.** It has a `static` variable inside a function, and this compiler takes a lock on every call to such a function. After the first call, the new code reads a pointer instead.
- **The same hidden lock in `SETTINGS`.**

The version written up for CrossInk is on the local branch `perf/fewer-font-locks`, with settings in a commit of its own. It passes a test with several threads and a race checker.

## Run it

Use a built-in font. The X3 and X4 don't have this font code and can't time layout or drawing.

```bash
python3 tools/bench.py install ~/path/to/CrossInk --experiment experiments/2026-12-25-fewer-locks
```

Then follow [time a change](../../docs/time-a-change.md) from step 4. This experiment also records which code is running. To see it, use `tools/profile.py` with the results and the `firmware.elf` from the same build.
