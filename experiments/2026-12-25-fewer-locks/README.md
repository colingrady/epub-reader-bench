# How much time goes on locks that text doesn't need?

25 December 2026. Based on CrossInk `c4d230cf`. **Not run on a reader yet.**

The [one-lookup test](../2026-12-25-one-glyph-lookup/README.md) found interrupts off for 31 to 40% of layout and 20 to 32% of drawing on an X4 Pro. That mostly means locks. This test takes them out and times what is left.

| Name | Version |
|---|---|
| `old` | CrossInk as it is |
| `again` | The same code as `old`, so the gap between them is chance |
| `font` | Without the extra font locks |
| `locks` | `font`, and reading a setting no longer takes a lock |
| `all` | `locks`, and one lookup for each letter |

## What changes

- **The font's own lock.** Every question about a letter asked who held the lock, even in the middle of a word that already held it. Now only the outermost step asks. Drawing holds it for a whole word, as measuring already did.
- **A hidden lock in `runtime()`.** It has a `static` variable inside a function, and this compiler takes a lock on every call to such a function. After the first call, the new code reads a pointer instead.
- **The same hidden lock in `SETTINGS`.** Layout and drawing hardly read settings. The reader's main loop does, all the time, and it shares the processor with the test. `locks` against `font` shows whether that matters.

The gain may be smaller than 31 to 40%. Some of that time could belong to the main loop's buttons and touch screen, which this change doesn't alter.

## Run it

Use a built-in font. The X3 and X4 don't have this font code and can't time layout or drawing.

```bash
python3 tools/bench.py install ~/path/to/CrossInk --experiment experiments/2026-12-25-fewer-locks
```

Then follow [time a change](../../docs/time-a-change.md) from step 4. With five versions, expect it to take longer than the 22 minutes that three took. This experiment also records which code is running. To see it, use `tools/profile.py` with the results and the `firmware.elf` from the same build.
