#!/usr/bin/env python3
"""Make the two test books, or any book of the same shape.

  make_books.py FOLDER                        write timing-auto.epub and timing-small.epub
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


def prose(mixed):
    """About 60,000 characters of real English; mixed changes style every four words."""
    paragraphs = []
    for line in (HERE / "text.txt").read_text(encoding="utf-8").splitlines():
        if not mixed:
            paragraphs.append(html.escape(line))
            continue
        words, parts = line.split(), []
        for i in range(0, len(words), 4):
            text = html.escape(" ".join(words[i : i + 4]))
            parts.append([text, f"<b>{text}</b>", f"<i>{text}</i>", f"<b><i>{text}</i></b>"][(i // 4) % 4])
        paragraphs.append(" ".join(parts))
    return "\n".join(f"<p>{p}</p>" for p in paragraphs)


def write(path, title, chapters, images, real_text=False):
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
        add("OEBPS/styles/book.css", "p{text-indent:1em;margin:0}h1{text-align:center}\n" * 20)
        for i, name in enumerate(names):
            body = "".join(f"<p>{' '.join(rng.choices(WORDS, k=60))}.</p>\n" for _ in range(40))
            page = PAGE.format(labels[i], body)
            if real_text and i < 2:
                page = PAGE.format(("Plain text", "Bold and italic")[i], prose(mixed=i == 1))
                labels[i] = ("1 Plain text", "2 Bold and italic")[i]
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
        write(folder / "timing-auto.epub", "Timing auto", 400, 800, real_text=True)
        write(folder / "timing-small.epub", "Timing small", 40, 60)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
