#!/usr/bin/env python3
"""Checks the kit itself. Needs only Python and git:   python3 tests/test_tools.py"""
import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parent.parent
EXPERIMENT = ROOT / "experiments/2026-12-25-crossink-epub-speed"


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bench, summary, record, books, profile, compare, library = (
    load(ROOT / name)
    for name in (
        "tools/bench.py",
        "tools/summary.py",
        "tools/record.py",
        "books/make_books.py",
        "tools/profile.py",
        "tools/compare.py",
        "tools/library.py",
    )
)


class Summary(unittest.TestCase):
    def test_recorded_results_give_the_reported_numbers(self):
        text = summary.report((EXPERIMENT / "results/x4-pro-clean-card.txt").read_text().splitlines())
        chapter = text.split("Lay out chapter 1")[1].split("Draw")[0]
        self.assertIn("output: identical", chapter)
        self.assertRegex(chapter, r"old +11829\.2 ms")
        self.assertRegex(chapter, r"pairs +9748\.0 ms +-17\.6% +faster")
        self.assertRegex(chapter, r"glyphs +11850\.7 ms +\+0\.2% +same")
        self.assertIn("The test finished.", text)

    def test_the_regular_text_results_give_the_reported_numbers(self):
        folder = ROOT / "experiments/2026-12-25-regular-text-first"
        text = summary.report((folder / "results/x4-pro-clean-card.txt").read_text().splitlines())
        ordinary = text.split("Draw text per page, chapter 3")[1]
        self.assertRegex(ordinary, r"old +253\.7 ms")
        self.assertRegex(ordinary, r"regular +209\.1 ms +-17\.6% +faster")
        self.assertNotIn("DIFFERENT", text)

    def lines(self, old, new, crc="1"):
        return [f"first_open book=400 variant=old round=0 us={t} ok=1 crc=1" for t in old] + [
            f"first_open book=400 variant=new round=0 us={t} ok=1 crc={crc}" for t in new
        ]

    def test_overlapping_runs_are_not_called_faster(self):
        self.assertIn("unclear", summary.report(self.lines([100000, 130000, 160000], [90000, 120000, 150000])))

    def test_one_long_pause_does_not_hide_a_gain(self):
        slow = [100000, 100100, 100200, 100300, 3000000]
        self.assertIn("faster", summary.report(self.lines(slow, [80000, 80100, 80200, 80300, 2900000])))

    def test_different_output_and_failures_are_reported(self):
        lines = self.lines([1000], [900], crc="2") + ["layout chapter=1 variant=new round=0 us=5 ok=0"]
        text = summary.report(lines)
        self.assertIn("DIFFERENT", text)
        self.assertIn("FAILED: layout", text)
        self.assertIn("did NOT finish", text)

    def test_a_card_font_line_gives_each_part_and_memory_is_listed(self):
        def line(variant, load):
            return (
                f"card_font text=plain families=1 variant={variant} round=0 ok=1 load_us={load} page_us=20000 "
                "styles_us=1000 unload_us=2000 crc=a-b"
            )

        memory = "open_memory book=30 variant=size round=0 extra_us=5000 result=228 lowest_free=40960"
        text = summary.report([line("old", 100000), line("new", 40000), memory])
        self.assertRegex(text, r"draw a page, plain text, 1 font families in use +output: identical\n +old +120\.0 ms")
        self.assertRegex(text, r"Only loading it.*\n +old +100\.0 ms.*\n +new +40\.0 ms")
        self.assertIn("30-chapter book, size: at least 40 KB of internal memory stayed free", text)
        self.assertIn("result 228", text)

    def test_a_first_page_line_gives_the_whole_wait_and_each_part(self):
        def line(variant, layout, crc="a"):
            return (
                f"first_page book=30 variant={variant} round=0 ok=1 open_us=400000 font_us=600000 "
                f"layout_us={layout} draw_us=100000 crc={crc}"
            )

        text = summary.report([line("old", 900000), line("new", 400000)])
        self.assertRegex(text, r"new 30-chapter book to its first page +output: identical\n +old +2000\.0 ms.*\n +new +1500\.0 ms")
        self.assertRegex(text, r"Only laying out.*\n +old +900\.0 ms.*\n +new +400\.0 ms")
        self.assertIn("DIFFERENT", summary.report([line("old", 1), line("new", 1, crc="b")]))

    def test_the_memory_left_on_the_way_to_a_first_page_is_listed(self):
        lines = [
            f"first_page_memory book=57 variant={name} round={number} result=1 lowest_free={free * 1024}"
            for name, number, free in (("old", 0, 70), ("old", 1, 60), ("new", 0, 50))
        ]
        text = summary.report(lines)
        self.assertIn(
            "From opening a new book to its first page, 57-chapter book, old: at least 60 KB of internal memory stayed "
            "free, result 1", text)
        self.assertIn("57-chapter book, new: at least 50 KB", text)
        unknown = "first_page_memory book=57 variant=old round=0 result=1 lowest_free=0"  # the reader couldn't measure it
        self.assertNotIn("internal memory", summary.report([unknown]))

    def test_waking_is_compared_and_shows_what_was_read(self):
        def line(variant, number, us, read, left, crc="a"):
            return (
                f"wake page=ordinary kind=timed variant={variant} round={number} ok=1 shown_us={us} font_us={us // 2} "
                f"files_read={read} postponed={left} read_later=0 layouts=0 at=10 crc={crc}"
            )

        lines = [line("old", i, 1500000, 4, 0) for i in range(5)] + [line("new", i, 1000000, 1, 3) for i in range(5)]
        extra = "wake_extra page=ordinary kind=new_date variant=new round=0 ok=1 shown_us=9000000 font_us=1 crc=a"
        text = summary.report([*lines, extra])
        self.assertRegex(text, r"deep sleep, ordinary page +output: identical\n +old +1500\.0 ms.*\n +new +1000\.0 ms")
        self.assertRegex(text, r"Only loading the card's font on waking.*\n +old +750\.0 ms.*\n +new +500\.0 ms")
        self.assertIn("ordinary page, new: 1 font files read, 3 left on the card, 0 of those needed by the page, "
                      "0 chapters laid out (5 wakes)", text)
        self.assertIn(extra, text)
        self.assertIn("DIFFERENT", summary.report([line("old", 0, 2000, 4, 0), line("new", 0, 2000, 1, 3, "b")]))

    def test_opening_and_closing_menus_is_compared(self):
        parts = "work_us=90000 wait_us=1000 draw_us=60000"
        lines = [
            line
            for i in range(5)
            for variant, refresh in (("old", 1720000), ("new", 556000))
            for line in (
                f"menu_open menu=pull_down when=rested variant={variant} round={i} ok=1 seen_us={refresh + 200000} {parts} refresh_us={refresh}",
                f"menu_close menu=pull_down variant={variant} round={i} ok=1 seen_us=900000 {parts} refresh_us=556000",
            )
        ]
        text = summary.report(lines)
        self.assertRegex(text, r"Open the pull_down menu, rested.*\n +old +1920\.0 ms.*\n +new +756\.0 ms.*faster")
        self.assertRegex(text, r"Only the screen refresh, pull_down menu, rested\n +old +1720\.0 ms")
        self.assertRegex(text, r"Close the pull_down menu.*\n +old +900\.0 ms.*\n +new +900\.0 ms.*same")

    def test_small_screen_updates_are_compared(self):
        lines = [
            f"window area={area} variant={variant} round={i} ok=1 bytes={size} call_us={556000 + send * 2} "
            f"seen_us={556000 + send} send_us={send} refresh_us=556000 copy_us={send}"
            for i in range(5)
            for area, variant, size, send in (
                ("bar", "old", 120000, 32000), ("bar", "new", 1520, 1000),
                ("whole", "old", 120000, 32000), ("whole", "new", 120000, 32000),
            )
        ]
        failed = "window area=bar variant=new round=5 ok=0 bytes=120000 call_us=1 seen_us=1 send_us=1 refresh_us=1 copy_us=1"
        text = summary.report([*lines, failed, "picture number=1 check=marks variant=new"])
        self.assertRegex(text, r"Update the bar area, until the reader can carry on\n +old +620\.0 ms.*\n +new +558\.0 ms.*faster")
        self.assertRegex(text, r"Only the screen refresh, bar area\n +old +556\.0 ms.*\n +new +556\.0 ms.*same")
        self.assertRegex(text, r"Update the whole area, until the reader.*\n +old +620\.0 ms.*\n +new +620\.0 ms.*same")
        self.assertIn("Updating the bar area, new: 1,520 bytes sent", text)
        self.assertIn("picture number=1 check=marks variant=new", text)
        self.assertIn(f"FAILED: {failed}", text)

    def test_page_first_waking_is_compared(self):
        lines = [
            f"{kind} page=regular variant={variant} round={i} ok=1 {times}"
            for i in range(5)
            for variant, seen in (("old", 3900000), ("new", 1300000))
            for kind, times in (("page_wake", f"shown_us=4000000 seen_us={seen}"), ("page_sleep", "sleep_us=900000 save_us=0"))
        ]
        text = summary.report(lines)
        self.assertRegex(text, r"the page being on the screen, waking from deep sleep\n +old +3900\.0 ms.*\n +new +1300\.0 ms")
        self.assertRegex(text, r"the book having drawn its own page\n +old +4000\.0 ms.*\n +new +4000\.0 ms")
        self.assertRegex(text, r"Going to sleep.*\n +old +900\.0 ms")

    def test_a_small_piece_of_code_is_compared(self):
        text = summary.report(
            [f"repeat count=10000 variant=old round={i} us=20000 ok=1" for i in range(7)]
            + [f"repeat count=10000 variant=new round={i} us=5000 ok=1" for i in range(7)]
        )
        self.assertRegex(text, r"small piece of code 10000 times\n +old +20\.0 ms.*\n +new +5\.0 ms +-75\.0% +faster")

    def test_output_is_compared_within_a_round(self):
        def line(variant, number, crc):
            return f"layout chapter=1 variant={variant} round={number} us=5000 ok=1 crc={crc}"

        alike = [line("old", 0, "a"), line("new", 0, "a"), line("old", 1, "b"), line("new", 1, "b")]
        self.assertIn("output: identical", summary.report(alike))
        self.assertIn("DIFFERENT", summary.report([*alike[:3], line("new", 1, "c")]))

    def test_versions_with_the_same_output_are_named(self):
        lines = [f"layout chapter=1 variant={name} round=0 us=5000 ok=1 crc={crc}" for name, crc in ("ax", "by", "cy")]
        text = summary.report(lines)
        self.assertIn("DIFFERENT", text)
        self.assertIn("same output: b = c", text)

    def test_a_cut_off_line_does_not_stop_the_summary(self):
        self.assertIn("FAILED: reopen", summary.report(self.lines([1000], [900]) + ["reopen book=400 vari"]))


    def test_reader_facts_are_reported(self):
        text = summary.report(
            [
                "machine cpu_mhz=240 flash_mode=dio",
                "memory from=flash variant=any round=0 us=9000",
                "misses part=draw chapter=1 variant=old round=0 code=5 flash=6 psram=7",
            ]
        )
        self.assertIn("flash_mode=dio", text)
        self.assertRegex(text, r"from flash\n +any +9\.0 ms")


class Library(unittest.TestCase):
    def result(self, digest, size, words=1000):
        return library.read(
            f"work lookups=90 calls=1000 commands=200 written=5\nsizes {size}:{words} 14:20\nlayout pages=9 digest={digest}\n"
        )

    def test_books_are_counted_by_what_changed(self):
        text = library.report(
            {
                "aaaa": (self.result("1", 10), self.result("1", 10)),
                "bbbb": (self.result("2", 9), self.result("3", 10)),
                "cccc": (self.result("4", 9, 50), self.result("4", 9, 50)),
                "dddd": (self.result("5", 10), None),
                "eeee": (None, None),
            },
            10,
        )
        self.assertIn("5 books, 3 laid out by both builds", text)
        self.assertIn("Only the new build failed on 1: dddd", text)
        self.assertIn("Same pages: 2   Different: 1 ", text)
        self.assertIn("in the 2 books with enough text", text)
        self.assertRegex(text, r"\n +9 pt +1 +0\n +10 pt +1 +2\n")

    def test_a_failed_book_is_not_a_result(self):
        self.assertIsNone(library.read("unreadable\n"))

    def test_no_book_name_is_printed(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder)
            (folder / "A private title.epub").write_bytes(b"book")
            program = folder / "layout_check"
            program.write_text('#!/bin/sh\necho "$1"\necho "sizes 10:900"\necho "layout pages=1 digest=ab"\n')
            program.chmod(0o755)
            done = subprocess.run(
                [sys.executable, ROOT / "tools/library.py", program, program, folder], capture_output=True, text=True
            )
            self.assertIn("Same pages: 1 ", done.stdout, done.stderr)
            self.assertNotIn("private", done.stdout + done.stderr)


class Profile(unittest.TestCase):
    NM = (
        "42000000 00000020 T draw(int, int)\n"
        "42000020 00000004 t tiny()\n"
        "42000024 00000040 W (anonymous namespace)::Cache::find(int)\n"
        "3c000000 00000040 r table\n"
    )

    def test_samples_are_given_to_the_right_function(self):
        lines = [
            "[9] [INF] [TEST] profile part=draw chapter=1 variant=old samples=100 lost=0",
            "hot part=draw chapter=1 variant=old at=42000010:50,42000020:20,42000030:10",
            "hot part=draw chapter=1 variant=old at=50000000:5",
            "hot part=draw chapter=1 vari",
        ]
        text = profile.report(lines, self.NM, 10)
        self.assertRegex(text, r"50\.0% +draw\n")
        self.assertRegex(text, r"30\.0% +Cache::find\n")  # it covers most of the 16 bytes that begin in tiny()
        self.assertRegex(text, r"5\.0% +unknown\n")
        self.assertRegex(text, r"15\.0% +in places too rarely seen")

    def test_time_with_interrupts_off_is_named(self):
        lines = ["profile part=layout chapter=1 variant=old samples=10 lost=0", "hot part=layout chapter=1 variant=old at=400559e0:4"]
        self.assertIn("40.0%  interrupts off", profile.report(lines, self.NM, 10))

    def test_results_without_a_profile_say_so(self):
        self.assertIn("No profile", profile.report(["finished uptime_ms=1"], self.NM, 10))


class Compare(unittest.TestCase):
    def runs(self, old, again, new, digest="1"):
        def text(value, tail="1"):
            return f"pages=2\ndraw bw  {value:8.1f} us/page\nload  4.0 us/page  7 storage calls/page\ndigest pages={tail}\n"

        return {"old": [text(old)], "again": [text(again)], "new": [text(new, digest)]}

    def test_a_gain_is_shown_and_chance_is_not_called_a_gain(self):
        text = compare.report(self.runs(100, 100.5, 90))
        self.assertRegex(text, r"draw bw .*-10\.0%\n")
        self.assertIn("Output: identical", text)
        self.assertRegex(compare.report(self.runs(100, 94, 92)), r"draw bw .*too small to trust")

    def test_different_output_is_reported(self):
        self.assertIn("DIFFERENT", compare.report(self.runs(100, 100, 50, digest="2")))


class Books(unittest.TestCase):
    def test_books_can_be_made_again(self):
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run([sys.executable, ROOT / "books/make_books.py", folder], check=True)
            for name in ("timing-auto.epub", "timing-small.epub", "timing-text.epub"):
                made, kept = zipfile.ZipFile(f"{folder}/{name}"), zipfile.ZipFile(ROOT / "books" / name)
                self.assertEqual(made.namelist(), kept.namelist())
                for entry in kept.namelist():
                    self.assertEqual(made.read(entry), kept.read(entry), entry)


class Install(unittest.TestCase):
    """Uses a stand-in checkout that holds only the lines bench.py looks for."""

    def checkout(self, folder, project):
        root = pathlib.Path(folder)
        texts = {"platformio.ini": "-DCROSSINK_X=1\n" if project == "crossink" else "[env:default]\n"}
        for name, before, _ in bench.EDITS[project]:
            texts[name] = texts.get(name, "") + before
        (root / "lib/Memory").mkdir(parents=True)
        for name, text in texts.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        subprocess.run(["git", "init", "-q", folder], check=True)
        return root, texts

    def files(self, root):
        return {str(p.relative_to(root)): p.read_text() for p in root.rglob("*") if p.is_file() and ".git" not in p.parts}

    def run_tool(self, *args):
        return subprocess.run([sys.executable, ROOT / "tools/bench.py", *map(str, args)], capture_output=True, text=True)

    def test_remove_undoes_install(self):
        for project in bench.EDITS:
            with self.subTest(project), tempfile.TemporaryDirectory() as folder:
                root, _ = self.checkout(folder, project)
                before = self.files(root)
                done = self.run_tool("install", root)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn(f'"{project}"', (root / "src/bench/BenchBuild.h").read_text())
                self.assertNotEqual(self.run_tool("install", root).returncode, 0, "installed twice")
                self.assertEqual(self.run_tool("remove", root).returncode, 0)
                self.assertEqual(self.files(root), before)

    def test_nothing_is_written_when_the_firmware_has_changed(self):
        with tempfile.TemporaryDirectory() as folder:
            root, _ = self.checkout(folder, "crosspoint")
            (root / "lib/Epub/Epub/Section.h").write_text("class Section {};\n")
            before = self.files(root)
            done = self.run_tool("install", root)
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("Nothing was changed", done.stderr)
            self.assertEqual(self.files(root), before)

    def test_remove_keeps_edited_variants(self):
        with tempfile.TemporaryDirectory() as folder:
            root, _ = self.checkout(folder, "crosspoint")
            self.run_tool("install", root)
            (root / "lib/Memory/BenchVariants.h").write_text("// mine\n")
            self.assertIn("Kept lib/Memory/BenchVariants.h", self.run_tool("remove", root).stdout)
            self.assertEqual((root / "lib/Memory/BenchVariants.h").read_text(), "// mine\n")


@unittest.skipUnless(importlib.util.find_spec("serial") and os.name == "posix", "needs pyserial")
class Record(unittest.TestCase):
    def test_saves_only_results_and_survives_a_disconnect(self):
        import pty

        ends = []

        def plug_in():
            ends.append(pty.openpty())

        plug_in()
        record.find_port = lambda: os.ttyname(ends[-1][1])
        saved = []

        class Output:
            write = staticmethod(saved.append)
            flush = staticmethod(lambda: None)

        worker = threading.Thread(target=record.record, args=(Output,), daemon=True)
        worker.start()
        threading.Event().wait(1)
        os.write(ends[0][0], b"[1] [DBG] [OPEN] Opening /private title.epub\n[2] [INF] [TEST] start dev")
        threading.Event().wait(0.3)
        os.write(ends[0][0], b"ice=x4-pro\n")
        threading.Event().wait(0.7)
        plug_in()
        for end in ends[0]:
            os.close(end)
        threading.Event().wait(1.5)
        os.write(ends[1][0], b"[9] [INF] [TEST] finished uptime_ms=9\r\n")
        worker.join(5)
        self.assertFalse(worker.is_alive())
        self.assertEqual("".join(saved), "start device=x4-pro\nfinished uptime_ms=9\n")


if __name__ == "__main__":
    unittest.main()
