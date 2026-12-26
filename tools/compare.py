#!/usr/bin/env python3
"""Compare two builds of reader_benchmark on this computer.

  compare.py OLD NEW [--rounds 25] [--repeat 5]

Runs them in turn, and runs OLD twice each time. The difference between OLD and
itself is chance, so a gain no bigger than that means nothing.
"""
import argparse
import collections
import pathlib
import re
import statistics
import subprocess
import sys


def read(text):
    times = collections.OrderedDict((m[1].strip(), float(m[2])) for m in re.finditer(r"^([a-z ]+?) +([\d.]+) us", text, re.M))
    digest = re.search(r"^digest .*$", text, re.M)
    return times, digest[0] if digest else ""


def report(runs):
    """runs: {"old": [text, ...], "again": [...], "new": [...]}"""
    parsed = {name: [read(text) for text in texts] for name, texts in runs.items()}
    digests = {digest for results in parsed.values() for _, digest in results}
    out = [f"{'':<12}{'old':>10}{'old again':>12}{'new':>10}{'chance':>9}{'change':>9}"]
    for label in parsed["old"][0][0]:
        old, again, new = (statistics.median(times[label] for times, _ in parsed[name]) for name in ("old", "again", "new"))
        chance, change = (100 * (value / old - 1) if old else 0 for value in (again, new))
        note = "" if abs(change) > max(2, 2 * abs(chance)) else "   too small to trust"
        out.append(f"{label:<12}{old:>10.1f}{again:>12.1f}{new:>10.1f}{chance:>+8.1f}%{change:>+8.1f}%{note}")
    same = len(digests) == 1 and "" not in digests
    out.append("\nOutput: identical" if same else "\nOutput: DIFFERENT, so do not compare the times")
    out.append("Times are in microseconds, on this computer. They are not a reader's times.")
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("old", type=pathlib.Path)
    parser.add_argument("new", type=pathlib.Path)
    parser.add_argument("--rounds", type=int, default=25)
    parser.add_argument("--repeat", type=int, default=5)
    options = parser.parse_args()
    order = [("old", options.old), ("again", options.old), ("new", options.new)]
    runs = {name: [] for name, _ in order}
    for turn in range(max(1, options.repeat)):
        for name, program in order[turn % 3:] + order[: turn % 3]:
            done = subprocess.run([program.resolve(), str(options.rounds)], capture_output=True, text=True)
            if done.returncode:
                sys.exit(f"{program} failed\n{done.stderr.strip()}")
            runs[name].append(done.stdout)
    print(report(runs))


if __name__ == "__main__":
    main()
