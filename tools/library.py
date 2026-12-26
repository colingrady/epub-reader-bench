#!/usr/bin/env python3
"""Compare how two builds of layout_check lay out a folder of your own EPUBs.

  library.py OLD NEW FOLDER [--size 10] [--internal] [--limit 200] [--jobs 4]

Test books only have the problems someone thought of. This runs both builds on real ones and says how many come out
the same, how much text has the size the reader chose, and how much SD card work a first open takes.

It only reads the books, and prints and saves no titles, file names or text. Books that differ get a number, which
--name turns into a file name on your own screen.
"""
import argparse
import collections
import concurrent.futures
import hashlib
import pathlib
import re
import statistics
import subprocess
import sys

ENOUGH = 300  # words. With fewer, one caption could decide a book's most common size
WORK = ("lookups", "calls", "commands", "written")


def number(path):
    return hashlib.sha256(str(path).encode()).hexdigest()[:8]


def read(text):
    """What layout_check printed, or None if it failed."""
    layout = re.search(r"^layout pages=(\d+) digest=(\w+)$", text, re.M)
    if not layout:
        return None
    work = re.search(r"^work (.*)$", text, re.M)
    sizes = re.search(r"^sizes(.*)$", text, re.M)
    return {
        "pages": int(layout[1]),
        "digest": layout[2],
        "work": {key: int(value) for key, value in re.findall(r"(\w+)=(\d+)", work[1])} if work else {},
        "sizes": {int(size): int(words) for size, words in re.findall(r"(\d+):(\d+)", sizes[1])} if sizes else {},
    }


def main_size(result):
    sizes = result["sizes"]
    return max(sizes, key=sizes.get) if sum(sizes.values()) >= ENOUGH else None


def report(results, size):
    """results: {book number: (old, new)}, where each is what read() gives."""
    both = {book: pair for book, pair in results.items() if pair[0] and pair[1]}
    out = [f"{len(results)} books, {len(both)} laid out by both builds"]
    for name, which in (("old", 0), ("new", 1)):
        broken = [book for book, pair in results.items() if not pair[which] and pair[1 - which]]
        if broken:
            out.append(f"Only the {name} build failed on {len(broken)}: {' '.join(sorted(broken)[:20])}")
    if not both:
        return "\n".join(out)
    empty = sum(not old["pages"] and not new["pages"] for old, new in both.values())
    changed = sorted(book for book, (old, new) in both.items() if old["digest"] != new["digest"])
    out.append(f"Same pages: {len(both) - len(changed) - empty}   Different: {len(changed)}   No pages to compare: {empty}")
    if changed:
        out.append(f"Different: {' '.join(changed[:20])}{' ...' if len(changed) > 20 else ''}")

    judged = [pair for pair in both.values() if main_size(pair[0]) and main_size(pair[1])]
    if judged:
        out.append(f"\nMost common text size, with {size} pt chosen, in the {len(judged)} books with enough text")
        found = [collections.Counter(main_size(pair[which]) for pair in judged) for which in (0, 1)]
        out.append(f"{'':<8}{'old':>8}{'new':>8}")
        for points in sorted(found[0] | found[1]):
            out.append(f"{points:>5} pt{found[0][points]:>8}{found[1][points]:>8}")

    out.append("\nSD card work from opening a new book to laying out one chapter, middle book")
    out.append(f"{'':<10}{'old':>10}{'new':>10}{'change':>9}")
    for key in WORK:
        old, new = (statistics.median(pair[which]["work"].get(key, 0) for pair in both.values()) for which in (0, 1))
        out.append(f"{key:<10}{old:>10.0f}{new:>10.0f}{100 * (new / old - 1) if old else 0:>+8.1f}%")
    out.append("These are counts on this computer, not times on a reader.")
    return "\n".join(out)


def run(program, book, size, memory):
    try:
        done = subprocess.run([program, str(book), str(size), memory], capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return None
    return read(done.stdout) if done.returncode == 0 else None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("old", type=pathlib.Path)
    parser.add_argument("new", type=pathlib.Path)
    parser.add_argument("folder", type=pathlib.Path)
    parser.add_argument("--size", type=int, default=10, help="the font size to choose")
    parser.add_argument("--internal", action="store_true", help="behave like an X3 or X4, which have no PSRAM")
    parser.add_argument("--limit", type=int, help="use only this many books, spread evenly over the folder")
    parser.add_argument("--jobs", type=int, default=4, help="how many books to do at once")
    parser.add_argument("--name", metavar="NUMBER", help="only show which file a number stands for")
    options = parser.parse_args()
    books = sorted(path for path in options.folder.rglob("*") if path.suffix.lower() == ".epub" and path.is_file())
    if options.name:
        sys.exit("\n".join(str(book) for book in books if number(book) == options.name) or "No such book.")
    if options.limit and len(books) > options.limit:
        books = [books[i * len(books) // options.limit] for i in range(options.limit)]
    if not books:
        sys.exit(f"{options.folder} has no EPUB files.")
    old, new = (str(program.resolve(strict=True)) for program in (options.old, options.new))
    memory = "internal" if options.internal else "psram"

    def compare(book):
        return number(book), tuple(run(program, book, options.size, memory) for program in (old, new))

    with concurrent.futures.ThreadPoolExecutor(max(1, options.jobs)) as pool:
        print(report(dict(pool.map(compare, books)), options.size))


if __name__ == "__main__":
    main()
