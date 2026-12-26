# Do settings without a lock help an X3?

Based on CrossInk `21d86d2d`. Run on an X3 on 26 December 2026, with a built-in font at size 10. **Reading a setting is ten times faster. Opening a book isn't.**

CrossInk took a hidden lock every time it read a setting. [Removing it, and similar locks in the font code](../2026-12-25-fewer-locks-after-merge/README.md), made layout and drawing much faster on an X4 Pro. An X3 doesn't have that font code, so only the settings part applies.

| Name | Version |
|---|---|
| `old` | CrossInk as it is |
| `again` | The same code as `old`, so the gap between them is chance |
| `settings` | Reading a setting no longer takes a lock |

## Results

Middle of 7 runs:

| | `old` | `again` | `settings` |
|---|---|---|---|
| Read a setting 100,000 times | 324.6 ms | 324.5 ms | 31.2 ms (-90%) |
| New novel to a drawn page | 1,805 ms | 1,803 ms | 1,806 ms |
| New "Timing size" to a drawn page | 1,425 ms | 1,420 ms | 1,421 ms |

- **One read takes 0.3 µs instead of 3.2 µs.** That includes the loop around it.
- **A first open doesn't change.** The differences are no bigger than chance.
- **The pages were identical.**
- **A few opens took up to 2.5 s longer,** with and without the change. We don't know why.

Book opens leave out the screen refresh. Full results: [this run](results/x3.txt).

## Not measured

- An X4, and anything other than reading a setting and opening a book.
- The SD card's model wasn't noted.

## Run it

The novel isn't in this repo. Copy a book of your own to the card as `my-book.epub`, next to the test books, or the test skips it.

```bash
python3 tools/bench.py install ~/path/to/CrossInk --experiment experiments/2026-12-26-settings-lock-x3
```

Then follow [time a change](../../docs/time-a-change.md) from step 4.
