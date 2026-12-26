# How much sooner is a built-in font ready if the reader doesn't hash it?

25 December 2026. Based on CrossInk `c5455cda`. **About 10 ms per start or wake, on an X4 Pro.** That is nearly half of the time it takes to load the font.

CrossInk reads and hashes every byte of a built-in font when it loads it. The build has already calculated an identity for it, so the new code uses that instead.

| Name | Version |
|---|---|
| `old` | CrossInk as it is |
| `again` | The same code as `old`, so the gap between them is chance |
| `new` | Uses the identity from the build |

## Results

X4 Pro, test-only SD card, Lexend Deca, all four styles.

| | `old` | `again` | `new` |
|---|---|---|---|
| Load the font again, middle of 40 | 29.3 ms | 29.6 ms | 16.3 ms (-44%) |
| Fastest | 26.9 ms | 27.1 ms | 10.9 ms |
| Slowest | 32.9 ms | 32.8 ms | 16.6 ms |

After each load, the printable ASCII letters in all four styles had the same sizes and pixels.

**The first load is the one a person waits for.** It took 12.5 ms with `new`, in the one start this run had. Without the change it took 22.2 to 22.9 ms in the three runs earlier that day. Two of those used older code, and we didn't note which SD card was in.

**Loading again is slower than the first load,** with either version. We don't know why.

On a Mac, the change took loading Bitter from 611 to 96 µs (-84%). The reader gains less as a share, because more of its time goes on the rest of the loading.

X3 and X4 don't have this font code.

## Run it

Use a built-in font. The test takes a few minutes, and lays out and draws nothing.

```bash
python3 tools/bench.py install ~/path/to/CrossInk --experiment experiments/2026-12-25-builtin-font-hash
```

Then follow [time a change](../../docs/time-a-change.md) from step 4.
