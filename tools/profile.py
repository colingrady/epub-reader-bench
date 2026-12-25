#!/usr/bin/env python3
"""Show which functions a test kept the reader busy with.

  profile.py firmware.elf timing-results.txt [--nm PATH] [--top 25]

Needs results from test firmware built with BENCH_PROFILE 1, and the .elf file
from that same build: .pio/build/ENV/firmware.elf.
"""
import argparse
import bisect
import collections
import pathlib
import re
import shutil
import subprocess
import sys

NM = "xtensa-esp32s3-elf-nm"
# In the chip's own ROM, so not in the .elf file. A sample due while interrupts were off is
# taken here, as they come back on. So this is the time spent with interrupts off.
ROM = (0x400559CC, 0x400559E8 - 0x400559CC, "interrupts off, mostly for locks")


def find_nm(given):
    if given:
        return given
    if shutil.which(NM):
        return shutil.which(NM)
    folders = [pathlib.Path.home() / ".platformio", *(pathlib.Path.home() / ".cache").glob("*/*")]
    for folder in folders:
        for name in ("toolchain-xtensa-esp-elf", "toolchain-xtensa-esp32s3"):
            path = folder / "packages" / name / "bin" / NM
            if path.is_file():
                return str(path)
    sys.exit(f"Could not find {NM}. Give its path with --nm.")


def symbols(text):
    """Sorted (start, size, name) of every function in the output of nm -C -S."""
    found = {}
    for line in text.splitlines():
        match = re.match(r"([0-9a-f]+) ([0-9a-f]+) [tTwW] (.+)", line)
        if match:
            found[int(match[1], 16)] = (int(match[2], 16), match[3])
    return [(start, *found[start]) for start in sorted(found)]


def name_at(table, starts, address):
    """The function that covers most of the 16 bytes counted together at this address."""
    best, covered = "unknown", 0
    index = bisect.bisect_right(starts, address + 15) - 1
    while index >= 0 and index > bisect.bisect_right(starts, address) - 2:
        start, size, name = table[index]
        shared = min(start + size, address + 16) - max(start, address)
        if shared > covered:
            best, covered = name, shared
        index -= 1
    return best


def short(name):
    """Drops the argument list, so that a line fits."""
    name = name.replace("(anonymous namespace)::", "").replace("operator()", "operator")
    return name.split("(", 1)[0]


def read(lines):
    """Samples taken, samples lost and counts by address, for each part of the test."""
    parts = collections.OrderedDict()
    for line in lines:
        line = re.sub(r"^.*\[TEST\] ", "", line.strip())
        kind = line.split(" ", 1)[0]
        values = dict(re.findall(r"(\w+)=(\S+)", line))
        if kind not in ("profile", "hot"):
            continue
        try:
            key = (values["part"], values["chapter"], values["variant"])
            part = parts.setdefault(key, {"samples": 0, "lost": 0, "at": collections.Counter()})
            if kind == "profile":
                part["samples"] += int(values["samples"])
                part["lost"] += int(values["lost"])
            else:
                for item in values["at"].split(","):
                    address, count = item.split(":")
                    part["at"][int(address, 16)] += int(count)
        except (KeyError, ValueError):  # the reader lost power while writing this line
            continue
    return parts


def report(lines, nm_text, top):
    table = sorted([*symbols(nm_text), ROM])
    starts = [start for start, _, _ in table]
    out = []
    for (part, chapter, variant), found in read(lines).items():
        total = found["samples"]
        if not total:
            continue
        functions = collections.Counter()
        for address, count in found["at"].items():
            functions[short(name_at(table, starts, address))] += count
        listed = sum(found["at"].values())
        out.append(f"\n{part}, chapter {chapter}, {variant}: {total} samples, about 1 ms apart")
        for name, count in functions.most_common(top):
            out.append(f"  {100 * count / total:5.1f}%  {name}")
        out.append(f"  {100 * (total - listed) / total:5.1f}%  in places too rarely seen to be saved")
    return "\n".join(out) if out else "No profile in these results. Build the test with BENCH_PROFILE 1."


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("elf")
    parser.add_argument("results")
    parser.add_argument("--nm")
    parser.add_argument("--top", type=int, default=25)
    options = parser.parse_args()
    done = subprocess.run([find_nm(options.nm), "-C", "-S", options.elf], capture_output=True, text=True)
    if done.returncode:
        sys.exit(done.stderr.strip())
    with open(options.results, encoding="utf-8", errors="replace") as lines:
        print(report(lines, done.stdout, options.top))


if __name__ == "__main__":
    main()
