# Are small screen updates faster when only the changed area is sent?

**Yes, by 45 to 75 ms.** Run on an X4 Pro with a UC8279 screen on 1 January 2027.

Based on CrossInk `535127093` (development) with the FreeInk SDK change proposed in [Free-Ink/freeink-sdk PR 337](https://github.com/Free-Ink/freeink-sdk/pull/337). It is for X4 Pros with a UC8279 screen only. Other readers and screens don't use this code, and the test won't start on them.

CrossInk updates only part of the screen for things like download progress. The screen refreshes just that part, but the whole picture is still sent to it twice: once before the refresh, and once after it for the next update to compare with. The change sends only the part that changed.

| Name | Version |
|---|---|
| `old` | Sends the whole picture, twice |
| `new` | Sends only the changed area, twice |

Both are in one firmware, which switches between them from one update to the next.

## Results

Middle of 6 updates each, until the reader can carry on:

| Area | `old` | `new` | Saved |
|---|---|---|---|
| `bar` | 520.5 ms | 445.0 ms | 75.4 ms (14.5%) |
| `status` | 521.4 ms | 448.8 ms | 72.6 ms (13.9%) |
| `panel` | 544.8 ms | 499.9 ms | 44.9 ms (8.2%) |
| `whole` | 564.6 ms | 564.5 ms | 0.1 ms, the same |

- **The picture is on the screen 22 to 38 ms sooner.** That is about half of the saving. The rest is after the refresh, when the picture is sent again.
- **The refresh itself takes the same time,** within 0.6 ms.
- **The times barely vary.** For each area and version, the slowest and fastest of the six are about 1 ms apart or less.
- **It saves more than we calculated.** Sending the whole picture takes 38.9 ms, not the 30 ms the bus speed alone suggests.
- **Nothing failed.** All 48 timed updates sent the amount expected.

What the person saw, without knowing which version drew each picture:

| Picture | Version | Seen |
|---|---|---|
| 1 | `new` | No marks. About the same as picture 2 |
| 2 | `old` | No marks. About the same as picture 1 |
| 3 | `old` | The box was light gray. It should be black |
| 4 | `new` | The box was black |

**All six of the rules below are met.** We expected a white box with `old`, not a gray one. The likely cause is that this refresh gives pixels it takes to be black already a small top-up, which only darkens white a little. We haven't tested that.

One reader, one run. Full results: [this run](results/x4-pro.txt).

## What it does

The reader updates four areas by itself, 56 times. The first eight updates aren't timed. The other 48 are six of each area and version.

| Area | Size | Where CrossInk uses that size |
|---|---|---|
| `bar` | 380 x 16 | Progress of a book download |
| `status` | 480 x 32 | The chapter's page count, with text smoothing off |
| `panel` | 480 x 448 | Progress of a font or firmware download |
| `whole` | 480 x 800 | Any ordinary update. The change doesn't touch it, so this shows how much is chance |

For each one it records how much was sent, the time until the picture is on the screen, and the time until the reader can carry on. It also records the parts: sending before the refresh, the refresh, and sending after it.

Then it shows four pictures for a person to check. It doesn't say which version drew them, and the order is random. The results file has the answers.

- **Pictures 1 and 2:** nine small updates and then one of the whole screen. There should be no marks left behind.
- **Pictures 3 and 4:** a box is filled in outside the area being updated, and then the whole screen is updated. With `new` the box should turn black. With `old` it should stay white, because the old code wrongly counts it as already shown.

### Going easy on the screen

Earlier tests refreshed the screen too quickly and left strong ghosts. That is hard on the screen, and a ghost could be mistaken for a fault in the change. So this test takes its time, about six and a half minutes in all plus the time you spend looking:

- **It rests for three seconds after every timed update.** None of the rest is counted in the times.
- **It cleans the whole screen after every eight updates,** then rests for five seconds.
- **The bars move each round,** so the same spot isn't drawn over and over.
- **Each picture starts with three cleans of a blank screen,** and its updates are 1.5 seconds apart.
- **It ends with ten cleans of a blank screen.** They come after the last picture, and take about half a minute.

If you can still see a ghost afterwards, don't start another test until it has faded.

## What we expected

Written before the run, and calculated from the amount sent at 16 MHz.

| Area | Sent, `old` | Sent, `new` | On the screen sooner | Reader free sooner |
|---|---|---|---|---|
| `bar` | 120,000 bytes | 1,520 bytes | 30 ms | 59 ms |
| `status` | 120,000 bytes | 3,840 bytes | 29 ms | 58 ms |
| `panel` | 120,000 bytes | 53,760 bytes | 17 ms | 33 ms |
| `whole` | 120,000 bytes | 120,000 bytes | 0 | 0 |

An update takes a bit over half a second, so the saving is hard to see in one update. It may add up in a book download: CrossInk's download waits while the bar is being updated.

## How to decide

The change is worth proposing if all of these are true:

1. For `bar` and `status`, the reader is free at least 40 ms sooner. For `panel`, at least 20 ms.
2. The refresh itself takes the same time, within 2%.
3. `whole` takes the same time with both versions, within 2%.
4. No update is listed as failed.
5. Pictures 1 and 2 look the same, with no marks.
6. The box is black in the picture drawn by `new`.

If 5 or 6 fails, the change is wrong, however fast it is. If only 1 fails, it isn't worth the extra code.

## What it leaves out

- **Real downloads.** Wi-Fi varies by more than the change could save.
- **Page turns and menus.** They don't use small updates.
- **Dark Mode, and holding the reader sideways.**
- **Other X4 Pro screens.** Some have a UC8179 or SSD1677 controller, which this change doesn't touch.

## Before the run

- The `old` setting sends exactly what today's driver sends, and `new` exactly what the proposed change sends. This was checked on a computer with 2,000 updates of random sizes, in random order with ordinary ones.
- The whole test was run on a computer with a pretend screen. It timed all 48 updates, every picture came out right with `new`, and the box stayed white with `old`, as expected.

## Run it

Use a separate worktree of CrossInk `535127093`, with the SDK at the proposed change. The patch then adds the test and the switch between versions.

```bash
git -C ~/path/to/CrossInk submodule update --init freeink-sdk
git -C ~/path/to/CrossInk/freeink-sdk fetch https://github.com/colingrady/freeink-sdk.git perf/uc8279x4-window-uploads
git -C ~/path/to/CrossInk/freeink-sdk checkout 94053db4
```

```bash
git -C ~/path/to/CrossInk apply "$PWD/experiments/2027-01-01-small-screen-updates/change.patch"
```

Build `x4-pro`, then:

```bash
python3 tools/device.py run ~/path/to/CrossInk/.pio/build/x4-pro/firmware.bin --experiment experiments/2027-01-01-small-screen-updates
```
