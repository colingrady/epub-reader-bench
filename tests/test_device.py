#!/usr/bin/env python3
"""Checks tools/device.py against a pretend reader:   python3 tests/test_device.py

The pretend reader has a flash file that a stand-in esptool reads and writes, and
answers CrossInk's USB file commands. It can't show that a real reader agrees.
"""
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import pathlib
import re
import struct
import sys
import tempfile
import threading
import unittest
import zlib
from unittest import mock

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import device  # noqa: E402
import record  # noqa: E402

SLOTS = (0x10000, 0x650000)
SLOT_SIZE = 0x640000
SELECTOR = 0xE000
ESPTOOL = '''#!%s
import os, sys
args = sys.argv[1:]
if args[args.index("--chip") + 1] != os.environ["FAKE_CHIP"]:
    sys.exit("A fatal error occurred: This chip is not " + args[args.index("--chip") + 1])
flash = os.environ["FAKE_FLASH"]
if "write-flash" in args:
    at, path = args[args.index("write-flash") + 1:]
    if os.environ.get("FAKE_FAIL") == at:
        sys.exit("A fatal error occurred: lost 11:22:33:44:55:66")
    with open(flash, "r+b") as f:
        f.seek(int(at, 16)); f.write(open(path, "rb").read())
elif "verify-flash" in args:
    at, path = args[args.index("verify-flash") + 1:]
    data = open(path, "rb").read()
    with open(flash, "rb") as f:
        f.seek(int(at, 16))
        if f.read(len(data)) != data:
            sys.exit("A fatal error occurred: Verify failed (digest mismatch).")
elif "read-flash" in args:
    drops = flash + ".drops"
    if os.path.exists(drops):
        os.remove(drops)
        sys.exit("A fatal error occurred: No more data to read from the serial port.")
    at, size, path = args[args.index("read-flash") + 1:]
    with open(flash, "rb") as f:
        f.seek(int(at, 16)); open(path, "wb").write(f.read(int(size, 16)))
''' % sys.executable


def image(board, marker=b"", chip=9):
    body = bytearray(b"\xe9\x01\x02\x4f" + bytes(28) + b"\x32\x54\xcd\xab" + bytes(0x10000))
    body[12], body[23] = chip, 1
    body += marker + (f"CROSSPOINT-BOARD-V1:{board};".encode() if board else b"")
    body += bytes(-len(body) % 4)
    struct.pack_into("<I", body, 28, len(body) - 32)  # one segment, then a checksum that ends on 16 bytes
    body += bytes(16 - len(body) % 16)
    return bytes(body) + hashlib.sha256(body).digest()


def entry(sequence, state=0xFFFFFFFF):
    raw = struct.pack("<I20sII", sequence, b"\xff" * 20, state, device.sequence_crc(sequence))
    return raw.ljust(0x1000, b"\xff")


BLANK = b"\xff" * 0x1000


class Reader:
    """Flash, plus the USB file commands, on a pseudo-terminal."""

    def __init__(self, folder, installed, chip, selector=entry(1) + BLANK):
        self.path = pathlib.Path(folder) / "flash.bin"
        table = b"".join(
            struct.pack("<HBBII16sI", 0x50AA, kind, subtype, at, size, b"", 0)
            for kind, subtype, at, size in (
                (1, 2, 0x9000, 0x5000), (1, 0, SELECTOR, 0x2000), (0, 0x10, SLOTS[0], SLOT_SIZE), (0, 0x11, SLOTS[1], SLOT_SIZE),
            )
        )
        with self.path.open("wb") as flash:
            for at, data in ((0x8000, table.ljust(0xC00, b"\xff")), (SELECTOR, selector), (SLOTS[0], installed)):
                flash.seek(at)
                flash.write(data)
            flash.truncate(0x1000000)
        tool = pathlib.Path(folder) / "esptool"
        tool.write_text(ESPTOOL)
        tool.chmod(0o755)
        self.environment = {"PATH": f"{folder}:{os.environ['PATH']}", "FAKE_FLASH": str(self.path), "FAKE_CHIP": chip}
        self.card = {"/timing-results.txt": b"earlier\n"}
        self.home = False

    def flash(self, at, size):
        with self.path.open("rb") as flash:
            flash.seek(at)
            return flash.read(size)

    def running(self):
        """What a loader would start."""
        return device.read_selector(self.flash(SELECTOR, 0x2000))[2]

    def answer(self, main):
        def exactly(size):
            data = b""
            while len(data) < size:
                data += os.read(main, size - len(data))
            return data

        def number():
            return struct.unpack("<I", exactly(4))[0]

        while True:
            while exactly(1) != b"C":
                pass
            if exactly(3) != b"MND":
                continue
            command = exactly(1)
            path = exactly(struct.unpack("<H", exactly(2))[0]).decode()
            size = number() if command == b"W" else 0
            os.write(main, b"[12] [INF] [MEM] a log line\n")
            if not self.home:
                self.home = True  # the person goes to Home after the first try
                os.write(main, b"ERR:not_on_home\n")
            elif command == b"T" and path not in self.card:
                os.write(main, b"ERR:fopen\n")
            elif command == b"T":
                data = self.card[path]
                os.write(main, b"READY\n" + struct.pack("<I", len(data)) + data + struct.pack("<I", zlib.crc32(data)))
            elif command == b"R":
                del self.card[path]
                os.write(main, b"OK\n")
            elif command == b"W":
                os.write(main, b"READY\n")
                data = b""
                while len(data) < size:
                    data += exactly(min(256, size - len(data)))
                    os.write(main, b"BUSY:write:%d\n\x06" % len(data))
                good = number() == zlib.crc32(data)
                self.card[path] = data
                os.write(main, b"OK\n" if good else b"ERR:crc:\n")


class X4Pro(unittest.TestCase):
    board, chip, number, answer, name = "x4pro", "esp32s3", 9, None, "x4-pro"

    def setUp(self):
        self.test = image(self.board, b"/timing-results.txt timing-auto.epub timing-small.epub", self.number)
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = pathlib.Path(scratch.name)
        # A real reader may be connected to this computer. Never look for one.
        for patch in (
            mock.patch.object(record, "find_port", lambda: None),
            mock.patch.multiple(device, RUNS=self.folder / "runs", find_cards=lambda: []),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def reader(self, board="", **more):
        return Reader(self.folder, image(self.board if board == "" else board, chip=self.number), self.chip, **more)

    def use(self, reader, **more):
        patch = mock.patch.dict(os.environ, reader.environment | more)
        patch.start()
        self.addCleanup(patch.stop)

    def quietly(self, function, *args, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            function(*args, **kwargs)
        return said.getvalue()

    def test_selector_matches_the_bytes_espressif_writes(self):
        self.assertEqual(device.sequence_crc(1), 0x4743989A)

    def test_the_other_slot_is_always_chosen(self):
        for raw in (BLANK * 2, entry(1) + BLANK, entry(1) + entry(2), entry(7) + entry(6), entry(5) + entry(6, 4)):
            with self.subTest(raw=raw[:4]):
                before = device.read_selector(raw)
                half, new = device.select_other(raw)
                after = raw[: half * 0x1000] + new + raw[(half + 1) * 0x1000 :]
                self.assertEqual(device.read_selector(after)[2], 1 - before[2])
                self.assertNotEqual(half, before[0], "the entry in use must survive")

    def test_install_and_restore(self):
        for selector, slot in ((entry(1) + BLANK, 0), (BLANK * 2, 0)):
            with self.subTest(slot=slot):
                reader = self.reader(selector=selector)
                self.use(reader)
                before = reader.flash(0, 0x1000000)
                self.quietly(device.install, "port", self.test, self.folder)
                self.assertEqual(reader.running(), 1)
                self.assertEqual(reader.flash(SLOTS[1], len(self.test)), self.test)
                self.assertEqual(reader.flash(0, SELECTOR), before[:SELECTOR])
                self.assertEqual(reader.flash(SLOTS[0], SLOT_SIZE), before[SLOTS[0] : SLOTS[1]])
                self.quietly(device.restore, "port", self.folder)
                self.assertEqual(reader.running(), 0)
                self.assertEqual(reader.flash(SELECTOR, 0x2000), selector)
                self.assertFalse((self.folder / "normal-slot.bin").exists(), "not needed any more")
                with self.assertRaisesRegex(device.Problem, "already back"):
                    self.quietly(device.restore, "port", self.folder)

    def test_one_copy_serves_several_tests(self):
        reader = self.reader()
        self.use(reader)
        first, second, third = (device.RUNS / name for name in ("1", "2", "3"))
        for folder in (first, second, third):
            folder.mkdir(parents=True)
        self.assertIn("two minutes", self.quietly(device.install, "port", self.test, first))
        self.quietly(device.restore, "port", first, more=True)
        with mock.patch.object(device, "PIECE", 0x2000), mock.patch.object(
            device.Loader, "read_piece", autospec=True, side_effect=device.Loader.read_piece
        ) as reads:
            self.assertNotIn("two minutes", self.quietly(device.install, "port", self.test, second))
            self.assertLess(reads.call_count, 5, "the firmware isn't read again")
        self.assertEqual([p.parent.name for p in device.RUNS.glob("*/normal-slot.bin")], ["2"])
        self.assertEqual((second / "normal-slot.bin").read_bytes(), reader.flash(SLOTS[0], SLOT_SIZE))
        self.quietly(device.restore, "port", second, more=True)
        self.assertEqual(reader.running(), 0)

        with reader.path.open("r+b") as flash:  # the person updates the reader between the tests
            flash.seek(SLOTS[0] + SLOT_SIZE - 5)
            flash.write(b"other")
        self.assertIn("two minutes", self.quietly(device.install, "port", self.test, third))
        self.assertEqual((third / "normal-slot.bin").read_bytes(), reader.flash(SLOTS[0], SLOT_SIZE))

    def test_nothing_is_written_for_the_wrong_or_unknown_reader(self):
        for board in ("sticky", None):
            reader = self.reader(board)
            self.use(reader)
            before = reader.flash(0, 0x1000000)
            with self.assertRaisesRegex(device.Problem, "(N|n)othing was written"):
                self.quietly(device.install, "port", self.test, self.folder)
            self.assertEqual(reader.flash(0, 0x1000000), before)

    def test_test_firmware_is_not_taken_for_normal_firmware(self):
        other = image(self.board, b"/timing-results.txt another build", self.number)
        for running in (self.test, other):
            reader = Reader(self.folder, running, self.chip)
            self.use(reader)
            before = reader.flash(0, 0x1000000)
            with self.assertRaisesRegex(device.Problem, "already on the reader"):
                self.quietly(device.install, "port", self.test, self.folder)
            self.assertEqual(reader.flash(0, 0x1000000), before)
            self.assertFalse((self.folder / "saved.json").exists(), "nothing to restore")

    def test_a_reader_with_test_firmware_gets_a_way_on(self):
        def blocked():
            before = reader.flash(0, 0x1000000)
            with self.assertRaises(device.Problem) as caught:
                self.quietly(device.install, "port", self.test, self.folder / "new")
            self.assertEqual(reader.flash(0, 0x1000000), before)
            return str(caught.exception)

        faster = mock.patch.object(device, "PIECE", SLOT_SIZE)
        faster.start()
        self.addCleanup(faster.stop)
        earlier = device.RUNS / "earlier run"
        earlier.mkdir(parents=True)
        reader = self.reader()
        self.use(reader)
        self.quietly(device.install, "port", self.test, earlier)
        self.assertIn(f"device.py restore '{earlier}'", blocked())
        self.assertNotIn("resume", blocked())
        (earlier / "run.json").write_text("{}")
        self.assertIn(f"device.py resume '{earlier}'", blocked())

        (earlier / "normal-slot.bin").write_bytes(bytes(0x1000))  # a run on another reader
        self.assertIn("other slot still holds normal firmware", blocked())
        self.assertNotIn("earlier run'", blocked())
        for other in (self.test, image("sticky", chip=self.number), b"\xff" * 0x20000):
            with reader.path.open("r+b") as flash:
                flash.seek(SLOTS[0])
                flash.write(other)
            self.assertIn("other slot has no normal firmware", blocked())

    def test_leftovers_of_longer_test_firmware_do_not_matter(self):
        reader = Reader(self.folder, image(self.board, chip=self.number) + b"/timing-results.txt", self.chip)
        self.use(reader)
        self.quietly(device.install, "port", self.test, self.folder)
        self.assertEqual(reader.running(), 1)

    def test_a_dropped_read_is_tried_again(self):
        reader = self.reader()
        self.use(reader)
        reader.path.with_name("flash.bin.drops").touch()
        with mock.patch.object(device.time, "sleep", lambda _: None):
            self.quietly(device.install, "port", self.test, self.folder)
        self.assertEqual((self.folder / "normal-slot.bin").read_bytes(), reader.flash(SLOTS[0], SLOT_SIZE))

    def test_a_failed_write_leaves_the_normal_firmware_selected(self):
        reader = self.reader()
        self.use(reader, FAKE_FAIL=hex(SLOTS[1]))
        with self.assertRaises(device.Problem) as caught:
            self.quietly(device.install, "port", self.test, self.folder)
        self.assertNotIn("11:22", str(caught.exception), "hides the reader's address")
        self.assertEqual(reader.running(), 0)

    def test_restore_stops_if_the_normal_firmware_was_replaced(self):
        reader = self.reader()
        self.use(reader)
        self.quietly(device.install, "port", self.test, self.folder)
        with reader.path.open("r+b") as flash:
            flash.seek(SLOTS[0] + 100)
            flash.write(b"other")
        with self.assertRaisesRegex(device.Problem, "Nothing was written"):
            self.quietly(device.restore, "port", self.folder)
        self.assertEqual(reader.running(), 1)

    def test_damaged_firmware_is_refused(self):
        for data in (self.test[:-1], b"\xe9" + bytes(100), self.test[:5000] + b"x" + self.test[5001:]):
            with self.assertRaises(device.Problem):
                device.check_image(data)

    def test_steps_come_from_the_experiment(self):
        plan = {"before": ["Choose a built-in font."], "steps": [{"do": "Open it.", "until": "ready"}, {"until": "end"}]}
        (self.folder / "test.json").write_text(json.dumps(plan))
        _, before, steps = device.read_plan(self.test, self.folder)
        saved = io.StringIO()
        log = iter([None, "[1] [INF] [TEST] ready", "[2] [INF] [OPEN] Private title", "[3] [INF] [TEST] end"])
        said = self.quietly(device.follow, steps, before, saved, log)
        self.assertIn("YOUR TURN: Choose a built-in font. Open it.", said)
        self.assertEqual(saved.getvalue(), "ready\nend\n")
        self.assertNotIn("Private", said)

    def test_each_experiment_has_a_book_to_open(self):
        folders = [path.parent for path in ROOT.glob("experiments/*/BenchVariants.h")]
        self.assertTrue(folders)
        for folder in folders:
            named = re.search(r'BENCH_BOOK "(.+)"', (folder / "BenchVariants.h").read_text())
            book = named[1] if named else "timing-auto.epub"
            with self.subTest(folder.name):
                books, _, steps = device.read_plan(book.encode(), folder)
                self.assertIn(book, books)
                self.assertIn(f'"{book}"', steps[0]["do"])
                self.assertIn("Browse Files", steps[0]["do"])
                self.assertIn("Don't use the recent books", steps[0]["do"])
                self.assertIn('"Please wait."', steps[0]["do"])

    def test_a_font_folder_becomes_a_family_on_the_card(self):
        with tempfile.TemporaryDirectory() as place:
            family = pathlib.Path(place) / "Example"
            family.mkdir()
            (family / "Example-Bold.ttf").write_bytes(b"bold")
            (family / "OFL.txt").write_bytes(b"licence")
            fonts = device.read_fonts(family)
            self.assertEqual(fonts, {"fonts/Example/Example-Bold.ttf": b"bold"})
            card = pathlib.Path(place) / "card"
            card.mkdir()
            device.MountedFiles(card).write("fonts/Example/Example-Bold.ttf", b"bold")
            self.assertEqual((card / "fonts/Example/Example-Bold.ttf").read_bytes(), b"bold")
            with self.assertRaises(device.Problem):
                device.read_fonts(card)

    def test_a_crash_stops_the_test(self):
        log = iter(["[1] [INF] [TEST] start", "[2] [INF] [BOOT] Reset diagnostic: reset=4(PANIC) sleepWake=0"])
        with self.assertRaisesRegex(device.Problem, "PANIC"):
            self.quietly(device.follow, [{"do": "x", "until": "start"}, {"until": "finished"}], [], io.StringIO(), log)

    def test_a_test_may_sleep_and_wake_the_reader(self):
        waking = "[2] [INF] [BOOT] Reset diagnostic: reset=8(DEEPSLEEP) sleepWake=1"
        log = iter(["[1] [INF] [TEST] start", waking, None, "[3] [INF] [TEST] finished"])
        saved = io.StringIO()
        self.quietly(device.follow, [{"do": "x", "until": "start"}, {"until": "finished"}], [], saved, log)
        self.assertEqual(saved.getvalue(), "start\nfinished\n")

    def test_a_book_that_does_not_start_the_test_is_explained(self):
        _, before, steps = device.read_plan(self.test, None)
        saved = io.StringIO()
        wrong = "[2] [INF] [TEST] not_started reason=other_book"
        listing = "[1] [ERR] [HOME] Cannot create cover grid thumbnail: /Private title.epub"
        log = iter([listing, wrong, "[3] [INF] [TEST] start", wrong, "[4] [INF] [TEST] finished"])
        said = self.quietly(device.follow, steps, before, saved, log)
        self.assertEqual(said.count("That was a different book"), 1, "only while waiting for the test to start")
        self.assertEqual(said.count('open the file "timing-auto.epub"'), 2, "says again what to open")
        self.assertNotIn("Private", said)
        self.assertEqual(saved.getvalue(), "start\nfinished\n")
        with self.assertRaisesRegex(device.Problem, "already on the card"):
            self.quietly(device.follow, steps, before, saved, iter(["[2] [INF] [TEST] not_started reason=results_on_card"]))

    def test_settings_and_screens_that_stop_the_test_are_explained(self):
        _, before, steps = device.read_plan(self.test, None)
        log = iter(["[2] [INF] [TEST] not_started reason=dark_mode", "[3] [INF] [TEST] start", "[4] [INF] [TEST] finished"])
        said = self.quietly(device.follow, steps, before, io.StringIO(), log)
        self.assertIn("Dark Mode is on", said)
        self.assertNotIn("different book", said)
        with self.assertRaisesRegex(device.Problem, "this reader's screen"):
            self.quietly(device.follow, steps, before, io.StringIO(), iter(["[2] [INF] [TEST] not_started reason=screen"]))

    def test_a_missed_start_does_not_hide_the_end(self):
        _, before, steps = device.read_plan(self.test, None)
        log = iter(["[1] [INF] [TEST] opening_done", "[2] [INF] [TEST] finished", "[3] [INF] [TEST] too far"])
        self.quietly(device.follow, steps, before, io.StringIO(), log)
        self.assertIn("too far", next(log))

    LOG = b"[1] [INF] [TEST] start device=x4-pro\n[2] [INF] [TEST] finished x\n"
    ENDED = b"start device=x4-pro\nfinished uptime_ms=9\n"

    def plug_in(self, reader):
        """The end of the pretend cable the reader writes to, and the options for a run."""
        import pty

        self.use(reader)
        main, other = pty.openpty()
        threading.Thread(target=reader.answer, args=(main,), daemon=True).start()
        (self.folder / "test.bin").write_bytes(self.test)
        return main, argparse.Namespace(
            firmware=self.folder / "test.bin", experiment=None, fonts=None, yes=True, installed=False, keep=False,
            any_board=False, more=False, port=os.ttyname(other), reader=self.answer,
        )

    @unittest.skipUnless(importlib.util.find_spec("serial") and os.name == "posix", "needs pyserial")
    def test_a_stopped_run_can_be_resumed(self):
        real_say, books = device.say, {"timing-auto.epub": b"a" * 700}
        plan = device.read_plan(self.test, None)
        for collect in (False, True):
            with self.subTest(collect=collect):
                reader = self.reader()
                main, options = self.plug_in(reader)
                asked = []

                def person(text):
                    real_say(text)
                    if "Browse Files" not in text:
                        return
                    asked.append(text)
                    if len(asked) == 1:
                        threading.Timer(1, os.write, (main, b"[1] [INF] [TEST] not_started reason=other_book\n")).start()
                    elif len(asked) == 2:
                        raise KeyboardInterrupt
                    else:
                        reader.card["/timing-results.txt"] = self.ENDED
                        threading.Timer(1, os.write, (main, self.LOG)).start()

                with mock.patch.multiple(device, say=person, PIECE=SLOT_SIZE, read_plan=lambda *_: (books, *plan[1:])), mock.patch.object(
                    device.time, "sleep", lambda _: None
                ), contextlib.redirect_stdout(io.StringIO()) as said:
                    with self.assertRaises(KeyboardInterrupt):
                        device.run(options)
                    run = max(device.RUNS.iterdir())
                    self.assertIn(f"device.py resume {run}", said.getvalue())
                    self.assertEqual(reader.running(), 1)
                    if collect:
                        reader.card["/timing-results.txt"] = self.ENDED
                    again = argparse.Namespace(folder=run, yes=False, port=options.port, collect=collect)
                    with mock.patch.object(sys.stdin, "isatty", lambda: False, create=True):
                        with self.assertRaisesRegex(device.Problem, "add --yes"):
                            device.resume(again)
                    again.yes = True
                    device.resume(again)
                    self.assertEqual(len(asked), 2 if collect else 3)
                    self.assertIn("The test finished.", (run / "summary.txt").read_text())
                    self.assertEqual(reader.running(), 0, "the normal firmware is back")
                    with self.assertRaisesRegex(device.Problem, "no test to resume"):
                        device.resume(again)

    @unittest.skipUnless(importlib.util.find_spec("serial") and os.name == "posix", "needs pyserial")
    def test_a_whole_run(self):
        reader = self.reader()
        main, options = self.plug_in(reader)
        real_say = device.say
        ran = []

        def person(text):
            real_say(text)
            if "Home screen" in text:
                self.assertEqual("USB Drive" in text, self.board == "x4pro")
            if "Browse Files" in text:
                ran.append((reader.running(), set(reader.card)))
                reader.card["/timing-results.txt"] = self.ENDED
                threading.Timer(1, os.write, (main, self.LOG)).start()

        small = {"timing-auto.epub": b"a" * 700, "timing-small.epub": b"b" * 512}
        plan = device.read_plan(self.test, None)
        opened = []
        real_connect = record.connect

        def connect(device_name):
            opened.append(device_name)
            return real_connect(device_name)

        with mock.patch.object(record, "connect", connect), mock.patch.multiple(
            device, say=person, read_plan=lambda *_: (small, *plan[1:])
        ), mock.patch.object(device.time, "sleep", lambda _: None):
            said = self.quietly(device.run, options)
        run = next((self.folder / "runs").iterdir())
        self.assertEqual(ran, [(1, {"/timing-auto.epub", "/timing-small.epub"})])
        self.assertEqual({reader.card[f"/{name}"] for name in small}, set(small.values()))
        self.assertEqual((run / "earlier-timing-results.txt").read_bytes(), b"earlier\n")
        self.assertEqual((run / f"timing-results-{self.name}.txt").read_bytes(), self.ENDED)
        self.assertIn("The test finished.", (run / "summary.txt").read_text())
        self.assertIn(f"Reader: {self.name}\n", (run / "summary.txt").read_text())
        self.assertIn('"timing-auto.epub"', said)
        self.assertEqual(reader.running(), 0, "the normal firmware is back")
        self.assertEqual(len(opened), 3, "copy, watch, collect: never opened again just to retry")

    @unittest.skipUnless(importlib.util.find_spec("serial"), "needs pyserial")
    def test_a_lost_connection_is_opened_again(self):
        import serial

        ports, tries = [], []

        def action(files):
            tries.append(files.port)
            if len(tries) == 1:
                raise device.NotReady("not on Home")  # keep the port
            if len(tries) == 2:
                raise serial.SerialException("unplugged")  # open it again
            return "done"

        def connect(_):
            ports.append(mock.Mock())
            return ports[-1]

        with mock.patch.object(record, "connect", connect), mock.patch.object(
            device, "find_port", lambda _: "port"
        ), mock.patch.object(device.time, "sleep", lambda _: None), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(device.with_card(action, None, self.name), "done")
        self.assertEqual(tries, [ports[0], ports[0], ports[1]])
        for port in ports:
            port.close.assert_called()

    @unittest.skipUnless(importlib.util.find_spec("serial") and os.name == "posix", "needs pyserial")
    def test_connecting_does_not_restart_the_reader(self):
        """The chip restarts when RTS is on and DTR is off, so follow both lines while connecting."""
        import fcntl
        import pty
        import termios

        _, other = pty.openpty()
        lines, states, real = {"dtr": True, "rts": True}, [], fcntl.ioctl  # opening turns both on

        def ioctl(fd, request, *more):
            if request not in (termios.TIOCMBIS, termios.TIOCMBIC):
                return real(fd, request, *more)
            bits = struct.unpack("I", more[0])[0]
            for name, bit in (("dtr", termios.TIOCM_DTR), ("rts", termios.TIOCM_RTS)):
                if bits & bit:
                    lines[name] = request == termios.TIOCMBIS
            states.append((lines["dtr"], lines["rts"]))

        with mock.patch.object(fcntl, "ioctl", ioctl):
            record.connect(os.ttyname(other)).close()
        self.assertNotIn((False, True), states)
        self.assertEqual(states[-1], (False, False))


class X3(X4Pro):
    """The X3 and X4 share one firmware, chip and slot layout."""

    board, chip, number, answer, name = "x4", "esp32c3", 5, "x3", "x3"

    def test_the_person_must_say_which_reader_it_is(self):
        with mock.patch.object(sys.stdin, "isatty", lambda: False, create=True):
            with self.assertRaisesRegex(device.Problem, "--reader x3"):
                device.which_reader("esp32c3", "x4", None)
        self.assertEqual(device.which_reader("esp32c3", "x4", "x4"), "x4")
        with self.assertRaises(device.Problem):
            device.which_reader("esp32s3", "x4pro", "x3")


if __name__ == "__main__":
    unittest.main()
