# What we learned

From speeding up EPUB reading in CrossInk in December 2026, on an X4 Pro and an X3.

## Before measuring

1. **Ask how the reader is set up.** Our first run on a real reader seemed to show 11 to 13% faster drawing. It couldn't have come from our font changes: that reader used a converted `.cpfont` font, so they never ran. The font, the indexing method and the SD card all decide which code runs.
2. **Count before you time.** Running the real code on a computer and counting file lookups and storage calls finds waste in seconds. It gives the same answer every time. But a lower count is only a reason to test. One change cut card reads on a first open by about 45% and saved only 4% of the time on an X4 Pro.
3. **Check that the old code is really old.** When one build holds both versions, the "old" side can quietly pick up part of the new code. Ours made 13,875 storage calls where untouched code makes 16,676, so the savings we reported are slightly too low, not too high.
4. **Run it once with no change.** The difference you see is chance. We didn't do this in December, and should have.

## While measuring

5. **Let the reader do the test.** The first try needed a person to swap firmware three times and turn pages by hand. Steps were done in the wrong order, and some measurements had only one or two samples.
6. **Put both versions in one firmware and alternate them.** Then the battery, the card and background work affect both equally.
7. **Expect long pauses.** Both cards and both readers sometimes paused for up to 3 seconds, with old and new code alike. We don't know why. Use the middle value of several runs, never one run or the average.
8. **Time each change alone, then all together.** It shows which change does the work, and whether they get in each other's way.
9. **Compare the output, not only the time.** The test checks that saved chapters and drawn pages are identical. A faster version that draws something different hasn't won.
10. **Use a clean card and an everyday card.** On the everyday card, the same 40-chapter book took 565 ms to open for the first time, against 325 ms on the clean one.
11. **Keep both test books in one folder.** Our X3 run skipped the small book because it couldn't find it.
12. **Save only timings.** A reader's normal log includes book titles and file names. `record.py` keeps only the test's own lines.
13. **Connecting over USB can restart the reader.** The chip restarts while RTS is on and DTR is off. Opening the port turns both on, and pyserial then turns DTR off first. Use `record.py`'s `connect`, which turns RTS off first, and don't reopen the port to try again. On an X4 Pro, a tool that reopened it every few seconds looked like firmware stuck in a restart loop.

- **A saved chapter also records how much memory was free.** So the same pages can give a different checksum when something else uses memory, such as the profile. `summary.py` compares versions within a round for this reason.
- **A computer hides the cost of locks.** One change saved 7% of layout on a Mac and 16% on an X4 Pro.
- **A `static` variable inside a function takes a lock on every call,** with the compiler used for the X4 Pro. In code that runs often, keep a pointer to it. [Fixing three such habits](../experiments/2026-12-25-fewer-locks-after-merge/README.md) cut layout by 35 to 44%. On an X3, [reading a setting got ten times faster](../experiments/2026-12-26-settings-lock-x3/README.md) and opening a book didn't change, so time what a person waits for as well.
- **Read flash with esptool's `--no-stub`.** On an X4 Pro, esptool 5.3.1's faster way stalled on some parts of the flash every time. `--no-stub` read the same parts correctly.

- **Name the exact file to open.** We asked for "Timing auto", the book opened as normal and the test never started. It starts only for one file name. We think another copy was opened from the recent books on Home, but haven't confirmed it.
- **Look at the page you are timing.** We timed a novel's divider page with two words on it, and a font change that saves 0.4 s on a full page seemed to save almost nothing.
- **Don't show the same page over and over.** On an X4 Pro, three tests in a row showed the same two pages for about 25 minutes. Both pages could then be seen as a faint ghost on the white parts of Home, even after a clean refresh. It started to fade after about ten full refreshes. A test that really uses the screen should:
  - move to another page each round, and time both versions on each page
  - show each page only as often as the result needs
  - end with ten full refreshes, after the last timing
- **Let the screen rest between refreshes.** Tests that refreshed it in quick succession left strong ghosts on an X4 Pro. Wait a few seconds after each refresh, outside the timed part, and clean the whole screen every few updates. [Small screen updates](../experiments/2027-01-01-small-screen-updates/README.md#going-easy-on-the-screen) does this.
- **Check real books as well.** A change to how a book's text size is chosen passed on 47 mostly small test books. Running 1,025 real ones showed how often it matters: 198 of the 981 with enough text gained the chosen size. It also ruled out a shortcut, because 1,020 of them set an unusual size somewhere.

## When reporting

14. **Give times, not only percentages,** and say what they leave out. Ours leave out the screen refresh, and on an X4 Pro CrossInk normally draws the next page during it. So an 18% faster drawing time doesn't mean 18% faster page turns. See [what the times leave out](time-a-change.md#what-the-times-leave-out).
15. **Say whether anyone would notice.** Saving 120 ms on a 400-chapter book is real, but few people read one.
16. **Label worst cases.** A chapter that changes style every four words showed a 66% drawing gain. The same text with a few italic words showed 18%. `timing-text.epub` has both, so time both.
17. **Say what wasn't tested.**

## An open question: slow file lookups

On the everyday card, each file lookup seemed to cost 7 to 8 ms more than on the clean one. The likely cause is that the SD library reads a folder from the start each time, and `.crosspoint` gains a folder for every book opened. This is **not proven**.

The test now times failed lookups and counts what is in each folder, so the next run on both cards should settle it.

## How CrossInk and CrossPoint differ

| | CrossInk | CrossPoint |
|---|---|---|
| Outline fonts (built-in, TTF, OTF) | `HalScalableFont` | `TtfEpdFont`, for TTF and OTF |
| Converted `.cpfont` fonts | skip the outline font caches | skip the outline font caches |
| Letter-pair cache | 512 slots shared by all styles | 512 pairs per style, emptied when full |
| Indexing setting | Incremental or Full Section | none |
| File list of the EPUB | can be kept in PSRAM | read from the card for each lookup |
| Storage calls to load a new 400-chapter book | about 15,500 | about 50,300 |
| X4 Pro build name | `x4-pro` | `x4pro` |

A fix for one project may not apply to the other. Look at the code before assuming a sync will carry it over.

## Proposing a change

- **CrossInk** doesn't take pull requests, and its issue form is for bugs. Post improvements in [Discussions, under Ideas](https://github.com/uxjulia/CrossInk/discussions/categories/ideas), with a link to a branch.
- **Search both projects first,** including open pull requests and the next release branch.
- **Propose one change at a time,** with the cause, the times, the risks and who it affects.

## Not measured yet

- Anything on a real reader running CrossPoint.
- Layout and drawing of whole chapters on readers without PSRAM. On an X3 we timed only a first page.
- CrossInk's Incremental indexing, the default on an X4 Pro. The test always lays out a whole chapter.
- OTF fonts, and TTF fonts other than Merriweather.
- The full wait from tapping a book to seeing its first page. `BENCH_FIRST_PAGE` times most of it, but not the screen refresh or the reader's menus.
- Sleeping and waking on an X3 or X4, or with other fonts and sizes.
- Whether faster drawing makes page turns faster, with the screen included.
