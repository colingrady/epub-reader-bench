# Do fewer locks still help after CrossInk's font fixes?

25 December 2026. Based on CrossInk `c5455cda`. **Yes, on an X4 Pro.** Layout takes 35 to 44% less time and drawing 41 to 48% less.

The [first lock test](../2026-12-25-fewer-locks/README.md) used older code. Since then CrossInk has merged two changes that speed up the same work: a better [letter cache](../2026-12-25-regular-text-first/README.md) and a bigger cache for letter pairs. This repeats the test on the new code. The versions are the same five.

| Name | Version |
|---|---|
| `old` | CrossInk as it is |
| `again` | The same code as `old`, so the gap between them is chance |
| `font` | Without the extra font locks |
| `locks` | `font`, and reading a setting no longer takes a lock |
| `all` | `locks`, and one lookup for each letter |

## Results

X4 Pro, Lexend Deca. Middle of five runs. We didn't note which SD card was in it. The run took 20 minutes. Every version saved and drew identical pages.

| | `old` | `again` | `font` | `locks` | `all` |
|---|---|---|---|---|---|
| Lay out, no bold or italic | 10.02 s | 10.04 s | 6.77 s (-32%) | 5.63 s (-44%) | 6.30 s (-37%) |
| Lay out, ordinary | 11.01 s | 11.02 s | 7.71 s (-30%) | 6.44 s (-42%) | 6.90 s (-37%) |
| Lay out, constantly mixed | 15.73 s | 15.72 s | 12.36 s (-21%) | 10.26 s (-35%) | 10.04 s (-36%) |
| Draw a page, no bold or italic | 156.3 ms | 156.2 ms | 99.1 ms (-37%) | 80.6 ms (-48%) | 71.7 ms (-54%) |
| Draw a page, ordinary | 170.5 ms | 170.6 ms | 111.4 ms (-35%) | 91.4 ms (-46%) | 82.3 ms (-52%) |
| Draw a page, constantly mixed | 206.7 ms | 208.1 ms | 147.6 ms (-29%) | 121.1 ms (-41%) | 111.3 ms (-46%) |

Each chapter is about 60,000 characters and 100 pages. Drawing leaves out the screen refresh. X3 and X4 were not tested.

**Some layout runs were 0.5 to 3 seconds slower than the rest,** and 7 of the 15 `all` runs were. That is why `all` looks slower than `locks` in two rows. Drawing was steady.

The fastest layout runs, which leave those out:

| | `old` | `font` | `locks` | `all` |
|---|---|---|---|---|
| No bold or italic | 10.00 s | 6.74 s (-33%) | 5.62 s (-44%) | 5.31 s (-47%) |
| Ordinary | 10.99 s | 7.71 s (-30%) | 6.42 s (-42%) | 6.12 s (-44%) |
| Constantly mixed | 15.69 s | 12.33 s (-21%) | 10.25 s (-35%) | 9.95 s (-37%) |

### What it shows

- **The lock changes help at least as much as before.** The font fixes made everything else faster, so locks were a bigger share of what was left.
- **The slow runs look like the SD card.** One of them was profiled, and code that waits for the card stood out in it. It doesn't in the normal runs. The first lock test guessed that settings and text were getting in each other's way. This fits the evidence better, but it is only one run.
- **One lookup for each letter saves a little more.** Drawing takes another 8 to 11% off `locks`, or 9 to 10 ms a page. Layout takes another 3 to 5% off, going by the fastest runs. The middle times can't show it, because of the slow runs.
- **Loading the built-in font took 23 ms.** One sample.

## Run it

Use a built-in font. The X3 and X4 don't have this font code and can't time layout or drawing.

```bash
python3 tools/bench.py install ~/path/to/CrossInk --experiment experiments/2026-12-25-fewer-locks-after-merge
```

Then follow [time a change](../../docs/time-a-change.md) from step 4.
