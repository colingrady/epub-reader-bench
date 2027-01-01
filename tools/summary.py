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
    "repeat": ("Run the small piece of code {count} times", ("us",)),
    "first_open": ("First open, {book}-chapter book", ("us",)),
    "reopen": ("Reopen, {book}-chapter book", ("us",)),
    "unpack": ("Unpack a new chapter, {book}-chapter book", ("unpack_us",)),
    "card_wake": ("Load the card's font and draw a page, {text} text, {families} font families in use", ("load_us", "page_us")),
    "card_load": ("Only loading it, {text} text, {families} font families", ("load_us",)),
    "card_page": ("Only drawing the page, {text} text, {families} font families", ("page_us",)),
    "card_styles": ("After that, the first bold and italic letters, {text} text, {families} font families", ("styles_us",)),
    "card_unload": ("Unload the card's font, {text} text, {families} font families", ("unload_us",)),
    "first_page": ("From opening a new {book}-chapter book to its first page", ("open_us", "font_us", "layout_us", "draw_us")),
    "first_page_open": ("Only opening it, {book}-chapter book", ("open_us",)),
    "first_page_font": ("Only loading the card's font, {book}-chapter book", ("font_us",)),
    "first_page_layout": ("Only laying out the first pages, {book}-chapter book", ("layout_us",)),
    "first_page_draw": ("Only drawing the page, {book}-chapter book", ("draw_us",)),
    "wake": ("From the firmware starting to a page of the book, waking from deep sleep, {page} page", ("shown_us",)),
    "wake_font": ("Only loading the card's font on waking, {page} page", ("font_us",)),
    "menu_open_seen": ("Open the {menu} menu, {when}, until it is on the screen", ("seen_us",)),
    "menu_open_work": ("Only getting it ready, {menu} menu, {when}", ("work_us",)),
    "menu_open_wait": ("Only waiting for the screen and other work, {menu} menu, {when}", ("wait_us",)),
    "menu_open_draw": ("Only drawing it, {menu} menu, {when}", ("draw_us",)),
    "menu_open_refresh": ("Only the screen refresh, {menu} menu, {when}", ("refresh_us",)),
    "menu_close_seen": ("Close the {menu} menu, until the page is back on the screen", ("seen_us",)),
    "menu_close_wait": ("Only the work before drawing the page, closing the {menu} menu", ("wait_us",)),
    "menu_close_draw": ("Only drawing the page, closing the {menu} menu", ("draw_us",)),
    "menu_close_refresh": ("Only the screen refresh, closing the {menu} menu", ("refresh_us",)),
    "page_wake_seen": ("From the firmware starting to the page being on the screen, waking from deep sleep", ("seen_us",)),
    "page_wake_ready": ("From the firmware starting to the book having drawn its own page", ("shown_us",)),
    "page_sleep": ("Going to sleep, until the reader has closed", ("sleep_us",)),
    "window_call": ("Update the {area} area, until the reader can carry on", ("call_us",)),
    "window_seen": ("Update the {area} area, until it is on the screen", ("seen_us",)),
    "window_send": ("Only sending the picture before the refresh, {area} area", ("send_us",)),
    "window_refresh": ("Only the screen refresh, {area} area", ("refresh_us",)),
    "window_copy": ("Only sending it again after the refresh, {area} area", ("copy_us",)),
    "layout": ("Lay out chapter {chapter}", ("us",)),
    "draw": ("Draw text per page, chapter {chapter}", ("prepare_us", "bw_us", "gray_us")),
}
# One recorded line that holds several measurements.
PARTS = {
    "reopen": ("reopen", "unpack"),
    "card_font": ("card_wake", "card_load", "card_page", "card_styles", "card_unload"),
    "wake": ("wake", "wake_font"),
    "menu_open": ("menu_open_seen", "menu_open_work", "menu_open_wait", "menu_open_draw", "menu_open_refresh"),
    "menu_close": ("menu_close_seen", "menu_close_wait", "menu_close_draw", "menu_close_refresh"),
    "page_wake": ("page_wake_seen", "page_wake_ready"),
    "window": ("window_call", "window_seen", "window_send", "window_refresh", "window_copy"),
    "first_page": ("first_page", "first_page_open", "first_page_font", "first_page_layout", "first_page_draw"),
}
MEMORY = {"open_memory": "First open", "first_page_memory": "From opening a new book to its first page"}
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
    """Times in ms by label and variant, output checksums by label and round, the same for each version, notes, failures, whether it finished."""
    times, digests = collections.OrderedDict(), collections.defaultdict(lambda: collections.defaultdict(set))
    made = collections.defaultdict(dict)  # the checksum of each version in each round
    notes, failures, finished, memory = [], [], False, collections.defaultdict(list)
    wakes, sent = collections.OrderedDict(), collections.OrderedDict()
    for line in lines:
        line = re.sub(r"^.*\[TEST\] ", "", line.strip())  # also accepts a serial log
        kind = line.split(" ", 1)[0]
        values = dict(re.findall(r"(\w+)=(\S+)", line))
        finished |= kind == "finished"
        if kind in MEMORY and values.get("lowest_free", "0") != "0":
            memory[f"{MEMORY[kind]}, {values.get('book')}-chapter book, {values.get('variant')}"].append(values)
        if kind == "wake" and {"page", "variant", "files_read", "postponed", "read_later", "layouts"} <= values.keys():
            wakes.setdefault((values["page"], values["variant"]), collections.Counter())[
                f"{values['files_read']} font files read, {values['postponed']} left on the card, "
                f"{values['read_later']} of those needed by the page, {values['layouts']} chapters laid out"
            ] += 1
        if kind in ("start", "machine", "pages", "skipped", "wake_extra", "menu_extra", "new_font_date", "window_extra", "picture"):
            notes.append(line)
        if values.get("ok") == "0":
            failures.append(line)
            continue
        if kind == "window" and {"area", "variant", "bytes"} <= values.keys():
            sent.setdefault((values["area"], values["variant"]), set()).add(int(values["bytes"]))
        for name in PARTS.get(kind, (kind,)):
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
                made[label][values.get("round"), variant] = values["crc"]
    for name, runs in memory.items():
        extra = [int(run["extra_us"]) / 1000 for run in runs if "extra_us" in run]
        notes.append(
            f"{name}: at least {min(int(run['lowest_free']) for run in runs) // 1024} KB of internal memory stayed free, "
            + (f"extra work {statistics.median(extra):.1f} ms, " if extra else "")
            + f"result {', '.join(sorted({run['result'] for run in runs}))}"
        )
    for (page, variant), found in wakes.items():
        notes += [f"Waking to the {page} page, {variant}: {what} ({count} wakes)" for what, count in found.items()]
    for (area, variant), found in sent.items():
        notes.append(f"Updating the {area} area, {variant}: {' or '.join(f'{count:,}' for count in sorted(found))} bytes sent")
    return times, digests, made, notes, failures, finished


def report(lines):
    times, digests, made, notes, failures, finished = read(lines)
    width = max([9, *(len(name) + 1 for variants in times.values() for name in variants)])
    out = list(notes)
    for label, variants in times.items():
        # Compare versions within a round. A saved chapter also records how much memory was free,
        # which changes for every version alike in the round that records the profile.
        rounds = digests[label].values()
        same = "" if not rounds else "   output: identical"
        if any(len(found) > 1 for found in rounds):
            same = "   output: DIFFERENT, so do not compare the times"
            # A change may be meant to alter the output. Versions that agree in every round can still be compared.
            alike = collections.OrderedDict()
            for name in variants:
                alike.setdefault(tuple(made[label].get((number, name)) for number in digests[label]), []).append(name)
            if len(alike) < len(variants):
                same += "\n  same output: " + "; ".join(" = ".join(names) for names in alike.values() if len(names) > 1)
        out.append(f"\n{label}{same}")
        base = next(iter(variants.values()))  # the first variant is the baseline
        for name, samples in variants.items():
            text = f"  {name:<{width}}{statistics.median(samples):>10.1f} ms"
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
