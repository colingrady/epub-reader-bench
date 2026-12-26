# Is it faster to look up each letter once?

25 December 2026. Based on CrossInk `c4d230cf`. **Yes, on an X4 Pro.** Layout takes 9 to 16% less time and drawing 6 to 21% less.

To lay out a letter in a built-in, TTF or OTF font, CrossInk looks up its details three times. To draw one, it does so four times. The answers are the same each time. This change looks once and passes the answer on.

| Name | Version |
|---|---|
| `old` | CrossInk as it is |
| `again` | The same code as `old`, so the gap between them is chance |
| `new` | One lookup for each letter |

## Results on a reader

X4 Pro, Lexend Deca. Middle of five runs. We didn't note which SD card was in it. The run took 22 minutes. Every version saved and drew identical pages.

| | `old` | `again` | `new` | Change |
|---|---|---|---|---|
| Lay out, no bold or italic | 11.47 s | 11.47 s | 9.60 s | -16% |
| Lay out, ordinary | 13.12 s | 13.18 s | 11.21 s | -15% |
| Lay out, constantly mixed | 23.82 s | 23.73 s | 21.76 s | -9% |
| Draw a page, no bold or italic | 198.0 ms | 197.4 ms | 156.9 ms | -21% |
| Draw a page, ordinary | 257.6 ms | 256.1 ms | 215.8 ms | -16% |
| Draw a page, constantly mixed | 822.7 ms | 822.2 ms | 773.3 ms | -6% |

`old` and `again` differ by under 1%, so chance doesn't explain the gains. Each chapter is about 60,000 characters and 100 pages. Drawing leaves out the screen refresh. X3 and X4 were not tested.

### What else it showed

- **Locks cost more than the lookups.** With `old`, interrupts were off for 31 to 40% of layout and 20 to 32% of drawing. That mostly means taking and giving locks. Each letter lookup takes two: the font code's own lock, and one hidden in `runtime()` in `HalScalableFont.cpp`. It has a `static` variable inside a function, and this compiler takes a lock every time such a function is called, not only the first time. `SETTINGS` does the same. The [next test](../2026-12-25-fewer-locks/README.md) measured a fix.
- **Code has to be fetched from flash often.** Layout waited for code about 2.8 million times in 11.5 seconds. If each wait costs what reading flash does (1.2 µs for 32 bytes), that is about 3 seconds. This is an estimate, not a measurement.
- **Flash already runs in its fastest mode here,** QIO at 80 MHz, so changing the build's flash mode would not help this reader.
- **Starting the SD card took 271 ms.** 200 ms of that is fixed waits in the SDK. One sample.
- **Loading the built-in font took 22 ms.** One sample. The part spent on the hash was not timed separately.
- **Don't use the count of flash data misses.** It stayed at 0 throughout, which can't be right. We don't know why.

## Results on a computer

A Mac, not a reader. Bitter, 14 point. Middle of 15 runs. Both versions produced identical pages and pixels.

| | `old` | `new` | Change |
|---|---|---|---|
| Lay out a page | 135.4 µs | 125.7 µs | -7% |
| Draw a page, black | 206.3 µs | 193.2 µs | -6% |
| Draw a page, gray | 230.6 µs | 217.5 µs | -6% |

With the five changes already proposed to CrossInk also in place, the same change saved 10% of layout and 8 to 10% of drawing.

The version written up for CrossInk, on the local branch `perf/one-glyph-lookup`, was tidied after this. Ordinary letters take the same path, and only missing letters are handled differently. It saved 7% of layout and 5 to 6% of drawing on the same Mac, again with identical output.

The reader gained about twice as much. On a Mac, the locks cost almost nothing.

## Run it

Use a built-in font. Converted `.cpfont` fonts take a different path for most of this, and the X3 and X4 can't time layout or drawing.

```bash
python3 tools/bench.py install ~/path/to/CrossInk --experiment experiments/2026-12-25-one-glyph-lookup
```

Then follow [time a change](../../docs/time-a-change.md) from step 4. This experiment also records which code is running. To see it, use `tools/profile.py` with the results and the `firmware.elf` from the same build.

CrossPoint [pull request 4744](https://github.com/crosspoint-reader/crosspoint-reader/pull/4744) does something similar for converted fonts, and leaves outline fonts as they are.
