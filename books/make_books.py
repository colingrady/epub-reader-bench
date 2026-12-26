#!/usr/bin/env python3
"""Make the test books, or any book of the same shape.

  make_books.py FOLDER                        write the four timing books
  make_books.py OUT.epub CHAPTERS IMAGES      write one plain book, for the computer benchmark

The ready-made books in this folder were made this way. Use those for timing, so
that everyone reads the same bytes: the compression may differ between computers.
"""
import html
import pathlib
import random
import sys
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
DATE = (2026, 12, 24, 22, 34, 22)  # fixed, so the same input gives the same file
PAGE = (
    '<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml"><head><title>t</title>'
    '<link rel="stylesheet" type="text/css" href="../styles/book.css"/></head><body><h1>{}</h1>{}</body></html>'
)
WORDS = (
    "the and of to a in that he was it his her with as had for she not at but morning evening window garden".split()
)


def prose(style):
    """About 60,000 characters of real English.

    plain: no bold or italic. mixed: changes style every four words, a worst case.
    ordinary: two italic words in every 80, and a bold start to every 16th paragraph.
    """
    paragraphs, count = [], 0
    for number, line in enumerate((HERE / "text.txt").read_text(encoding="utf-8").splitlines()):
        if style == "plain":
            paragraphs.append(html.escape(line))
            continue
        words, parts = line.split(), []
        if style == "ordinary":
            for i, word in enumerate(words):
                tag = "b" if number % 16 == 0 and i < 3 else "i" if count % 80 in (40, 41) else ""
                parts.append(f"<{tag}>{html.escape(word)}</{tag}>" if tag else html.escape(word))
                count += 1
            paragraphs.append(" ".join(parts))
            continue
        for i in range(0, len(words), 4):
            text = html.escape(" ".join(words[i : i + 4]))
            parts.append([text, f"<b>{text}</b>", f"<i>{text}</i>", f"<b><i>{text}</i></b>"][(i // 4) % 4])
        paragraphs.append(" ".join(parts))
    return "\n".join(f"<p>{p}</p>" for p in paragraphs)


REAL = {"plain": "Plain text", "mixed": "Bold and italic", "ordinary": "Ordinary text"}


def write(path, title, chapters, images, real_text=(), css=""):
    rng = random.Random(7)
    names = [f"text/chapter-{i:04}.xhtml" for i in range(chapters)]
    labels = [f"Chapter {i + 1}" for i in range(chapters)]
    with zipfile.ZipFile(path, "w") as book:

        def add(name, data, kind=zipfile.ZIP_DEFLATED):
            book.writestr(zipfile.ZipInfo(name, DATE), data, compress_type=kind)

        add("mimetype", "application/epub+zip", zipfile.ZIP_STORED)
        add(
            "META-INF/container.xml",
            '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
            '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>'
            "</rootfiles></container>",
        )
        for i in range(images):  # not real pictures: they only make the file list longer
            add(f"OEBPS/images/illustration-{i:04}.jpg", rng.randbytes(64), zipfile.ZIP_STORED)
        add("OEBPS/styles/book.css", "p{text-indent:1em;margin:0}h1{text-align:center}\n" * 20 + css)
        for i, name in enumerate(names):
            body = "".join(f"<p>{' '.join(rng.choices(WORDS, k=60))}.</p>\n" for _ in range(40))
            page = PAGE.format(labels[i], body)
            if i < len(real_text):
                page = PAGE.format(REAL[real_text[i]], prose(real_text[i]))
                labels[i] = f"{i + 1} {REAL[real_text[i]]}"
            add(f"OEBPS/{name}", page)
        items = "".join(
            f'<item id="i{i}" href="images/illustration-{i:04}.jpg" media-type="image/jpeg"/>' for i in range(images)
        )
        items += "".join(
            f'<item id="c{i}" href="{name}" media-type="application/xhtml+xml"/>' for i, name in enumerate(names)
        )
        refs = "".join(f'<itemref idref="c{i}"/>' for i in range(chapters))
        add(
            "OEBPS/content.opf",
            '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="2.0"><metadata '
            f'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>{title}</dc:title><dc:creator>Nobody</dc:creator>'
            '<dc:language>en</dc:language></metadata><manifest><item id="ncx" href="toc.ncx" '
            'media-type="application/x-dtbncx+xml"/><item id="css" href="styles/book.css" media-type="text/css"/>'
            f'{items}</manifest><spine toc="ncx">{refs}</spine></package>',
        )
        points = "".join(
            f'<navPoint id="n{i}" playOrder="{i + 1}"><navLabel><text>{labels[i]}</text></navLabel>'
            f'<content src="{name}"/></navPoint>'
            for i, name in enumerate(names)
        )
        add(
            "OEBPS/toc.ncx",
            '<?xml version="1.0"?><ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1"><head/><docTitle>'
            f"<text>Benchmark book</text></docTitle><navMap>{points}</navMap></ncx>",
        )


def main():
    if len(sys.argv) == 4:
        write(sys.argv[1], "Benchmark book", int(sys.argv[2]), int(sys.argv[3]))
    elif len(sys.argv) == 2 and not sys.argv[1].startswith("-"):
        folder = pathlib.Path(sys.argv[1])
        folder.mkdir(parents=True, exist_ok=True)
        write(folder / "timing-auto.epub", "Timing auto", 400, 800, ("plain", "mixed"))
        write(folder / "timing-small.epub", "Timing small", 40, 60)
        write(folder / "timing-text.epub", "Timing text", 3, 0, ("plain", "mixed", "ordinary"))
        write(folder / "timing-size.epub", "Timing size", 30, 0, ("ordinary",) * 30, "p{font-size:small}\n")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
