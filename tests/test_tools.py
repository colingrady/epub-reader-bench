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


bench, summary, record, books = (
    load(ROOT / name) for name in ("tools/bench.py", "tools/summary.py", "tools/record.py", "books/make_books.py")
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

    def test_a_cut_off_line_does_not_stop_the_summary(self):
        self.assertIn("FAILED: reopen", summary.report(self.lines([1000], [900]) + ["reopen book=400 vari"]))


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
