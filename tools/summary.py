#!/usr/bin/env python3
"""Summarise one or more timing-results.txt files.   summary.py FILE..."""
import collections
import re
import statistics
import sys

KINDS = {
    "card_start": ("Start the SD card when the reader starts", ("us",)),
    "font_load": ("Load the built-in font", ("us",)),
    "font_reload": ("Load the built-in font again", ("us",)),
    "memory": ("Read 256 KB, one word in every 32 bytes, from {from}", ("us",)),
    "lookup": ("Look for a missing file, {folder} folder ({entries} entries)", ("us",)),
    "first_open": ("First open, {book}-chapter book", ("us",)),
    "reopen": ("Reopen, {book}-chapter book", ("us",)),
    "unpack": ("Unpack a new chapter, {book}-chapter book", ("unpack_us",)),
    "layout": ("Lay out chapter {chapter}", ("us",)),
    "draw": ("Draw text per page, chapter {chapter}", ("prepare_us", "bw_us", "gray_us")),
}
SMALL = 2.0  # percent; a smaller difference is not worth acting on


def middle_half(samples):
    if len(samples) < 2:
        return samples[0], samples[0]
    low, _, high = statistics.quantiles(samples, n=4, method="inclusive")
    return low, high


def verdict(base, samples):
    change = 100 * (statistics.median(samples) / statistics.median(base) - 1)
    (low, high), (base_low, base_high) = middle_half(samples), middle_half(base)
    if abs(change) < SMALL:
        return change, "same"
    if low <= base_high and base_low <= high:
        return change, "unclear: the runs overlap"
    return change, "faster" if change < 0 else "SLOWER"


def read(lines):
    """Times in ms by label and variant, output checksums by label and round, notes, failures, whether it finished."""
    times, digests = collections.OrderedDict(), collections.defaultdict(lambda: collections.defaultdict(set))
    notes, failures, finished = [], [], False
    for line in lines:
        line = re.sub(r"^.*\[TEST\] ", "", line.strip())  # also accepts a serial log
        kind = line.split(" ", 1)[0]
        values = dict(re.findall(r"(\w+)=(\S+)", line))
        finished |= kind == "finished"
        if kind in ("start", "machine", "pages", "skipped"):
            notes.append(line)
        if values.get("ok") == "0":
            failures.append(line)
            continue
        for name in ("reopen", "unpack") if kind == "reopen" else (kind,):
            if name not in KINDS:
                continue
            label, keys = KINDS[name]
            try:
                label = label.format_map(values)
                total = sum(int(values[key]) for key in keys) / 1000
                if name == "draw":
                    total /= max(int(values["pages"]), 1)
                variant = values["variant"]
            except (KeyError, ValueError):  # the reader lost power while writing this line
                failures.append(line)
                continue
            times.setdefault(label, collections.OrderedDict()).setdefault(variant, []).append(total)
            if "crc" in values:
                digests[label][values.get("round")].add(values["crc"])
    return times, digests, notes, failures, finished


def report(lines):
    times, digests, notes, failures, finished = read(lines)
    out = list(notes)
    for label, variants in times.items():
        # Compare versions within a round. A saved chapter also records how much memory was free,
        # which changes for every version alike in the round that records the profile.
        rounds = digests[label].values()
        same = "" if not rounds else "   output: identical"
        if any(len(found) > 1 for found in rounds):
            same = "   output: DIFFERENT, so do not compare the times"
        out.append(f"\n{label}{same}")
        base = next(iter(variants.values()))  # the first variant is the baseline
        for name, samples in variants.items():
            text = f"  {name:<9}{statistics.median(samples):>10.1f} ms"
            if samples is not base:
                change, word = verdict(base, samples)
                text += f"  {change:+6.1f}%  {word:<26}"
            else:
                text += " " * 37
            out.append(f"{text}  range {min(samples):.1f}-{max(samples):.1f}  ({len(samples)} runs)")
    out.append("\nThe test finished." if finished else "\nThe test did NOT finish.")
    out += [f"FAILED: {line}" for line in failures]
    return "\n".join(out)


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    for name in sys.argv[1:]:
        if len(sys.argv) > 2:
            print(f"\n===== {name}")
        with open(name, encoding="utf-8", errors="replace") as lines:
            print(report(lines))


if __name__ == "__main__":
    main()
