# How soon does the screen react when a new book is opened?

Based on CrossInk `6a53be94`, with a change that was tried and dropped, so the patch holds both the change and the test. Run on an X4 Pro (UC8279 screen) on 26 December 2026, with a built-in font. X4 Pro only: the change needs PSRAM, which the X3 and X4 don't have.

When a new book is opened, nothing changes on the screen until its first page is nearly ready. The change shows "Indexing" as soon as the book is tapped, and opens the book during that refresh.

| Name | Version |
|---|---|
| `old` | Shows the message only when opening takes long |
| `new` | Shows the message at once |

Both are in one firmware, which switches between them from one opening to the next.

## Results

Middle of 5 openings each, from the reader being told to open the book:

| | Version | `timing-text.epub` (73 KB) | `timing-size.epub` (700 KB) |
|---|---|---|---|
| Until the screen starts to change | `old` | 1,574 ms | 1,984 ms |
| | `new` | 64 ms | 66 ms |
| Until the first page is on the screen | `old` | 2,030 ms | 2,442 ms |
| | `new` | 2,208 ms | 2,912 ms |

- **The screen reacts at once** instead of after 1.6 to 2.0 s. The message can be read after about 0.55 s.
- **The first page of the small book came 0.1 to 0.2 s later,** and once 1.1 s later.
- **For the larger book, five openings weren't enough to tell.** The times ran from 2,370 to 6,600 ms with `old` and from 2,444 to 4,230 ms with `new`. We didn't run a longer test.
- **By hand, afterwards:** the page looked right.

**The change was dropped.** An earlier message isn't worth a later first page. It hasn't been proposed to CrossInk.

Full results: [this run](results/x4-pro.txt).

## What it does

The reader goes Home, clears what it saved about the book, and opens it as a new book, 24 times. The first four aren't timed. The other twenty are five of each version for each book.

- **The refresh is included.** The test watches the signal the screen gives while it refreshes.
- **The finger is not.** Times start when the reader is told to open the book.

## Run it

Use a separate worktree of CrossInk `6a53be94`.

```bash
git -C ~/path/to/CrossInk apply "$PWD/experiments/2026-12-26-new-book-indexing/change.patch"
```

Build `x4-pro`, then:

```bash
python3 tools/device.py run ~/path/to/CrossInk/.pio/build/x4-pro/firmware.bin --experiment experiments/2026-12-26-new-book-indexing
```

It shows the same first page more than 20 times, which can leave a faint ghost. Refresh the whole screen about ten times afterwards.
