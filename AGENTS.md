# Guide for agents

This repo times EPUB changes on real e-readers that run CrossInk or CrossPoint. It holds tools, test firmware source and results. The firmware projects live in their own checkouts, usually next to this one (`../CrossInk`, `../CrossInk-fork`).

## Read first

| To do this | Read |
|---|---|
| Time a change on a reader | [docs/time-a-change.md](docs/time-a-change.md) |
| Avoid mistakes already made | [docs/lessons.md](docs/lessons.md) |
| Count storage calls or time code on this computer | [computer/README.md](computer/README.md) |
| See how an experiment is written up | [experiments/2026-12-25-crossink-epub-speed](experiments/2026-12-25-crossink-epub-speed/README.md) |
| Work in a firmware checkout | that checkout's own `AGENTS.md` |

## How the parts fit

1. `tools/bench.py install CHECKOUT [--experiment FOLDER]` adds the timing test to a firmware checkout, and `remove` takes it out. Its edits match exact lines of firmware source, so `check` first. If it doesn't fit a newer version, update `EDITS`.
2. PlatformIO builds the checkout. The output is `.pio/build/ENV/firmware.bin`.
3. `tools/device.py run firmware.bin` installs it over USB, copies the books, tells the person what to do, collects the results and puts the normal firmware back.
4. `tools/summary.py` turns `timing-results.txt` into a table. `device.py` runs it for you.

`firmware/common/BenchTest.cpp` writes each result to the card and to the USB log as a `[TEST]` line. `device.py`, `record.py` and `summary.py` all depend on that format: `kind key=value ...`, beginning with `start` and ending with `finished`.

## Running a test with a person

The person sees your messages, not your terminal. You run the tool and pass on what it asks.

1. Run `python3 tools/device.py look`. It lists what is connected without opening it.
2. **Ask whether the reader is free, every time.** Installing restarts it, and only opening its USB port can disturb a test. Another session or the person may be using it.
3. Once they agree, start this in the background. It can run for half an hour or more:

   ```bash
   python3 tools/device.py run path/to/firmware.bin --experiment experiments/NAME --yes
   ```

   The X3 and X4 share one firmware. For either, ask which one it is and add `--reader x3` or `--reader x4`. Results from the reader say only `x3-x4`, so keep the name `device.py` gives the file.

   If another test follows on the same reader, add `--more` to every run but the last. The reader's firmware is then copied once, not before each test. The copy is deleted when the last run puts the normal firmware back.

4. Watch its output. Pass on every `YOUR TURN:` line at once and in full, because the tool waits for it to be done. Don't ask the person to confirm a step: the tool sees it in the reader's log.
5. When it ends, read `summary.txt` in the run's folder under `build/device/` and report what it says, including "unclear" and "same".
6. If it stops early, tell the person which firmware is on the reader. Then run the `resume` command it printed to carry on with the same test, or `restore` to put the normal firmware back. Ask first whether the reader is free, as for a new run. If the reader already says "Timing test finished", add `--collect` to `resume`.

If you write the instruction yourself, name the exact file, and say to open it with Browse Files from the card's main folder, not from the recent books. The screen should say "Timing test" and "Please wait."

If the book opens as normal, the tool says why: a different book was opened, or `timing-results.txt` is still on the card. If it says nothing, the test firmware may have failed to start, and the reader went back to the normal one.

`build/` is not committed. Copy results worth keeping to `experiments/NAME/results/`.

## Rules

- **Never commit the test to a CrossInk or CrossPoint branch.** Build in a separate worktree, so the person's checkout stays as it was:

  ```bash
  git -C ../CrossInk worktree add --detach /path/to/scratch COMMIT
  git -C /path/to/scratch submodule update --init freeink-sdk
  ```

- **Never write to a reader except through `device.py`.** It leaves the bootloader, partition table and normal firmware alone. Don't use `pio run -t upload`, `erase-flash` or a full-flash file.
- **Go easy on the screen.** A test that shows the same page many times can leave a ghost of it behind. Vary the pages, rest a few seconds between refreshes, and end with full refreshes ([how](docs/lessons.md#while-measuring)). Tell the person beforehand if a test refreshes the screen a lot, and don't start another one while a ghost is still visible.
- **Look for work in progress.** Run `git status` first. Changes you didn't make may belong to another session, so leave them out of your commits.
- **Don't save or show reader logs.** They hold book titles and file names. Keep only `[TEST]` lines.
- **Don't change the test books or a finished experiment's results.** Old and new numbers would no longer compare.
- **Say what was measured and what wasn't.** Most times leave out the screen refresh, so never report one as the wait a person would notice ([why](docs/time-a-change.md#what-the-times-leave-out)). Give times as well as percentages, name the reader and the card, and never present a computer benchmark as a reader result.
- **Ask before pushing, or posting to either project.** [How each one takes proposals](docs/lessons.md#proposing-a-change).

## Checks

```bash
python3 tests/test_tools.py
python3 tests/test_device.py
```

They need Python and git, and use pyserial if it is installed. They use pretend checkouts and a pretend reader, once as an X4 Pro and once as an X3. Changes to `firmware/` also need a real build for `x4-pro` and `default`, because the second has no PSRAM and compiles different code.

Write for someone who has not seen this project: short sentences, plain words, and only what the reader needs.
