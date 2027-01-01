#!/usr/bin/env python3
"""Put test firmware on a reader over USB, say what to do on it, and collect the results.

  device.py look                                   what is connected, without touching it
  device.py run FIRMWARE.bin [--experiment FOLDER]
  device.py resume RUN_FOLDER                      carry on with a run that stopped early
  device.py restore RUN_FOLDER                     put the normal firmware back

Lines that start with "YOUR TURN:" are for the person holding the reader.
Needs:  pip install pyserial "esptool>=5"

The test firmware goes in the reader's spare firmware slot, and the normal one
stays where it is. Putting it back only switches slots.
"""
import argparse
import contextlib
import datetime
import hashlib
import json
import pathlib
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib

import record
import summary

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUNS = ROOT / "build/device"
RESULTS = "timing-results.txt"
CHIPS = {5: "esp32c3", 9: "esp32s3"}
BOARD = re.compile(rb"CROSSPOINT-BOARD-V1:([A-Za-z0-9_-]{1,32});")
# Waking from deep sleep is a restart too, but a test may do that on purpose.
RESTART = re.compile(r"Guru Meditation|abort\(\) was called|Reset diagnostic: reset=\d+\((?!DEEPSLEEP\))\w+\)")
SECTOR = 0x1000
PIECE = 0x40000
QUIET_MINUTES = 10  # with nothing left for the person to do, this much silence means it is stuck


class Problem(Exception):
    pass


def say(text):
    print(text, flush=True)


def your_turn(text):
    say(f"\nYOUR TURN: {text}\n")


# ----- The firmware file


def check_image(data):
    """The chip and board an app-only firmware file is for."""
    if len(data) < 0x10000 or data[0] != 0xE9 or data[32:36] != b"\x32\x54\xcd\xab":
        raise Problem("That is not an app-only firmware file. Use firmware.bin, not a full-flash or factory file.")
    if data[23] != 1 or hashlib.sha256(data[:-32]).digest() != data[-32:]:
        raise Problem("The firmware file is damaged or incomplete.")
    chip = CHIPS.get(struct.unpack_from("<H", data, 12)[0])
    if not chip:
        raise Problem("The firmware file is for a chip this tool doesn't know.")
    return chip, board_of(data)


def installed_image(slot):
    """The firmware in a slot, without what an earlier, longer one left after it."""
    at = 24
    for _ in range(slot[1]):
        if at + 8 > len(slot):
            break
        at += 8 + struct.unpack_from("<I", slot, at + 4)[0]
    end = (at + 16) // 16 * 16 + (32 if slot[23] == 1 else 0)
    if slot[0] != 0xE9 or end > len(slot):
        raise Problem("The reader's current firmware can't be recognised, so nothing was written.")
    return slot[:end]


def which_reader(chip, board, answer):
    """The X3 and X4 share one firmware, so only the person can say which one this is."""
    if chip != "esp32c3":
        if answer:
            raise Problem(f"This firmware isn't for the {answer.upper()}, so leave out --reader.")
        return {"x4pro": "x4-pro", "x4c": "x4-classic"}.get(board, board or "unknown")
    if not answer and sys.stdin.isatty():
        answer = input("Is this reader an X3 or an X4? ").strip().lower()
    if answer not in ("x3", "x4"):
        raise Problem("The X3 and X4 share this firmware. Ask the person which one this is, then add --reader x3 or --reader x4.")
    return answer


def board_of(data):
    names = {name.decode() for name in BOARD.findall(data)}
    return names.pop() if len(names) == 1 else None


# ----- The reader's flash


def sequence_crc(sequence):
    return zlib.crc32(struct.pack("<I", sequence), 0xFFFFFFFF)


def read_layout(table):
    """Where the slot selector and the two firmware slots are. Refuses any other layout."""
    selector, slots, count = None, {}, 0
    for at in range(0, len(table), 32):
        magic, kind, subtype, offset, size = struct.unpack_from("<HBBII", table, at)
        if magic != 0x50AA:
            break
        if (kind, subtype) == (1, 0):
            selector = (offset, size)
        if kind == 0:
            count += 1
            slots[subtype] = (offset, size)
    if not selector or selector[1] != 2 * SECTOR or count != 2 or set(slots) != {0x10, 0x11}:
        raise Problem("This reader doesn't have the usual two firmware slots, so nothing was written.")
    return selector[0], (slots[0x10], slots[0x11])


def read_selector(raw):
    """(half in use, its sequence number, slot it starts). A blank selector starts slot 0."""
    live = []
    for half in (0, 1):
        sequence, state, crc = struct.unpack_from("<I20xII", raw, half * SECTOR)
        if sequence in (0, 0xFFFFFFFF) or crc != sequence_crc(sequence) or state in (3, 4):  # invalid, aborted
            continue
        live.append((sequence, half, state))
    if not live:
        return None, 0, 0
    sequence, half, state = max(live)
    if state == 1:
        raise Problem("The reader hasn't confirmed its current firmware yet. Restart it, open Home, then try again.")
    return half, sequence, (sequence - 1) % 2


def select_other(raw):
    """(half to write, its contents) to start the other slot. The same steps as the reader's own updater."""
    half, sequence, slot = read_selector(raw)
    sequence += 1
    while (sequence - 1) % 2 == slot:
        sequence += 1
    # State 0 is "new": a loader that supports it goes back by itself if the new firmware can't start.
    entry = struct.pack("<I20sII", sequence, b"\xff" * 20, 0, sequence_crc(sequence))
    return (1 if half == 0 else 0), entry.ljust(SECTOR, b"\xff")


class Loader:
    """Reads and writes flash with esptool. The reader is unusable until reset() is called."""

    def __init__(self, port, chip):
        self.port, self.chip = port, chip
        tool = shutil.which("esptool")
        self.command = [tool] if tool else [sys.executable, "-m", "esptool"]

    def run(self, *args, after="no-reset"):
        done = subprocess.run(
            [*self.command, "--chip", self.chip, "--port", self.port, "--after", after, *map(str, args)],
            capture_output=True, text=True,
        )
        if done.returncode:
            lines = [line.strip() for line in (done.stdout + done.stderr).splitlines() if line.strip()]
            errors = [line for line in lines if "error" in line.lower()] or lines[-1:]
            hint = re.sub(r"(?i)([0-9a-f]{2}:){5,}[0-9a-f]{2}", "(address hidden)", " ".join(errors))
            raise Problem(f"esptool could not {' '.join(map(str, args[:2]))}: {hint}")

    def read(self, address, size):
        """Reads in pieces, so that a dropped connection costs little."""
        return b"".join(self.read_piece(at, min(PIECE, address + size - at)) for at in range(address, address + size, PIECE))

    def read_piece(self, address, size, tries=3):
        try:
            return self.read_once(address, size)
        except Problem:
            if tries == 1:
                raise
        time.sleep(1)
        return self.read_piece(address, size, tries - 1)

    def read_once(self, address, size):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "read.bin"
            # Over USB, esptool's faster helper program stalls on some parts of an X4 Pro's flash, every time.
            self.run("--no-stub", "read-flash", hex(address), hex(size), path)
            data = path.read_bytes()
        if len(data) != size:
            raise Problem("The reader sent less than was asked for.")
        return data

    def write(self, address, data):  # esptool reads it back and compares
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "write.bin"
            path.write_bytes(data)
            self.run("write-flash", hex(address), path)

    def matches(self, address, path):
        """Whether the flash holds this file. The reader works out the checksum itself, so nothing is copied."""
        try:
            self.run("verify-flash", hex(address), path)
            return True
        except Problem:
            return False

    def reset(self):
        self.run("chip-id", after="hard-reset")


@contextlib.contextmanager
def loader(port, chip):
    tool = Loader(port, chip)
    try:
        yield tool
    except BaseException:
        with contextlib.suppress(Problem):
            tool.reset()
        raise
    tool.reset()


def copy_from_earlier(tool, address):
    """The copy an earlier run kept with --more, if the reader still has exactly that firmware."""
    start = None
    for path in sorted(RUNS.glob("*/normal-slot.bin"), reverse=True):
        if (path.parent / "saved.json").is_file():
            continue  # that run hasn't put the normal firmware back yet
        start = start or tool.read(address, SECTOR)
        with path.open("rb") as copy:
            same_start = copy.read(SECTOR) == start
        if same_start and tool.matches(address, path):
            return path
    return None


def install(port, image, folder, any_board=False):
    chip, board = check_image(image)
    with loader(port, chip) as tool:
        selector_at, slots = read_layout(tool.read(0x8000, 0xC00))
        selector = tool.read(selector_at, 2 * SECTOR)
        current = read_selector(selector)[2]
        normal, spare = slots[current], slots[1 - current]
        if len(image) > spare[1]:
            raise Problem("The test firmware is too big for this reader.")
        earlier = copy_from_earlier(tool, normal[0])
        if earlier:
            say("The reader still has the firmware an earlier run copied, so that copy is used again.")
            copy = earlier.read_bytes()
        else:
            say("Reading the reader's firmware, to keep a copy. This takes about two minutes.")
            copy = tool.read(*normal)
        running = installed_image(copy)
        if running == image or RESULTS.encode() in running:
            say("Test firmware is already on the reader. Reading its other slot too, which takes as long again.")
            advice = what_next(selector, spare[0], tool.read(*spare), board_of(running))
            raise Problem(f"Test firmware is already on the reader. Nothing was written.\n{advice}")
        installed = board_of(running)
        if board and installed and board != installed:
            raise Problem(f"This firmware is for {board}, but the reader is {installed}. Nothing was written.")
        if not (board and installed) and not any_board:
            raise Problem(
                "Can't tell whether this firmware is for this reader, so nothing was written. "
                "If you are sure it is, add --any-board."
            )
        half, entry = select_other(selector)
        if earlier:
            earlier.replace(folder / "normal-slot.bin")  # so there is only ever one
        else:
            (folder / "normal-slot.bin").write_bytes(copy)
        saved = {"chip": chip, "selector_at": selector_at, "selector": selector.hex(), "half": half, "normal_at": normal[0]}
        (folder / "saved.json").write_text(json.dumps(saved, indent=1) + "\n")
        say("Writing the test firmware. Don't unplug the reader.")
        tool.write(spare[0], image)
        tool.write(selector_at + half * SECTOR, entry)
    say("The test firmware is installed, and the reader is restarting.")


def is_normal(slot, board):
    """Whether a slot holds undamaged firmware for this board that isn't the test."""
    try:
        image = installed_image(slot)
        return board is not None and check_image(image)[1] == board and RESULTS.encode() not in image
    except Problem:
        return False


def still_there(saved, folder, selector, normal):
    """Whether the reader still has the normal firmware that run left on it, and would go back to it."""
    before, kept = bytes.fromhex(saved["selector"]), slice((1 - saved["half"]) * SECTOR, (2 - saved["half"]) * SECTOR)
    with (folder / "normal-slot.bin").open("rb") as copy:
        return normal[:SECTOR] == copy.read(SECTOR) and selector[kept] == before[kept]


def ways_on(folder):
    """The commands that carry on from a run that stopped early."""
    name, ways = shlex.quote(str(folder)), []
    if (folder / "run.json").is_file():
        ways.append(f"To carry on with its test:\n  python3 tools/device.py resume {name}")
    if (folder / "saved.json").is_file():
        ways.append(f"To put the normal firmware back:\n  python3 tools/device.py restore {name}")
    return "\n".join(ways)


def what_next(selector, other_at, other, board):
    """What the person can do when the reader already runs test firmware."""
    for path in sorted(RUNS.glob("*/saved.json"), reverse=True):
        saved = json.loads(path.read_text())
        if saved["normal_at"] == other_at and still_there(saved, path.parent, selector, other):
            return f"An earlier run installed it.\n{ways_on(path.parent)}"
    found = "still holds normal firmware" if is_normal(other, board) else "has no normal firmware that this tool recognises"
    return (
        f"The reader's other slot {found}, but no run in {RUNS} matches this reader. If another copy of this kit "
        "installed the test, use the restore command from that run. Otherwise install your normal firmware the way you "
        "usually do. Then start again."
    )


def restore(port, folder, more=False):
    if not (folder / "saved.json").is_file():
        raise Problem(f"{folder} has no saved.json. That run installed nothing, or the normal firmware is already back.")
    saved = json.loads((folder / "saved.json").read_text())
    before, half = bytes.fromhex(saved["selector"]), saved["half"]
    ours = slice(half * SECTOR, (half + 1) * SECTOR)
    with loader(port, saved["chip"]) as tool:
        now = tool.read(saved["selector_at"], 2 * SECTOR)
        if not still_there(saved, folder, now, tool.read(saved["normal_at"], SECTOR)):
            raise Problem(
                "This isn't the same reader, or other firmware was installed since. Nothing was written. "
                "Install your normal firmware the way you usually do."
            )
        if now != before:
            tool.write(saved["selector_at"] + half * SECTOR, before[ours])
    (folder / "run.json").unlink(missing_ok=True)  # there is no test left to resume
    (folder / "saved.json").unlink()
    if not more:
        (folder / "normal-slot.bin").unlink()
    say("The normal firmware is back, and the reader is restarting.")
    say("Its copy is kept for the next test." if more else "Its copy on this computer is deleted.")


def find_port(wanted=None):
    if wanted:
        return wanted
    from serial.tools import list_ports

    ports = [p.device for p in list_ports.comports() if p.vid == record.ESPRESSIF]
    if len(ports) > 1:
        raise Problem(f"More than one reader is connected ({', '.join(ports)}). Unplug one, or add --port.")
    return ports[0] if ports else None


def wait_for_port(wanted=None):
    port = find_port(wanted)
    if not port:
        your_turn("Connect the reader to this computer with a USB cable, and wake it up.")
        while not port:
            time.sleep(1)
            port = find_port(wanted)
        time.sleep(3)  # let it finish starting
    return port


# ----- The SD card, over USB or mounted on this computer


class NotReady(Exception):
    """The reader isn't answering file commands at the moment."""


class ReaderFiles:
    """CrossInk's USB file commands (UsbSerialFileTransfer.cpp). It answers only on its Home screen."""

    CHUNK = 256
    ACK = b"\x06"

    def __init__(self, port):
        self.port = port
        port.timeout = 10

    def ask(self, command, name, extra=b""):
        path = f"/{name}".encode()
        self.port.reset_input_buffer()
        self.port.write(b"CMND" + command + struct.pack("<H", len(path)) + path + extra)

    def reply(self):
        while True:
            line = self.port.readline()
            if not line.endswith(b"\n"):
                raise NotReady("no answer")
            line = line.strip(b"\x06\r\n")
            self.refused(line)
            if line in (b"OK", b"READY"):  # anything else is the reader's log
                return

    @staticmethod
    def refused(line):
        if line.startswith((b"ERR:not_on_home", b"ERR:crc", b"ERR:timeout", b"ERR:rx_overflow")):
            raise NotReady("not on Home, or data was lost on the way")
        if line.startswith(b"ERR:"):
            raise Problem(f"The reader refused a file command: {line[4:].decode('utf-8', 'replace')}")

    def exactly(self, size):
        data = self.port.read(size)
        if len(data) != size:
            raise NotReady("no answer")
        return data

    def read(self, name):
        """None if the file isn't there."""
        self.ask(b"T", name)
        try:
            self.reply()
        except Problem as problem:
            if str(problem).endswith(": fopen"):
                return None
            raise
        data = self.exactly(struct.unpack("<I", self.exactly(4))[0])
        if struct.unpack("<I", self.exactly(4))[0] != zlib.crc32(data):
            raise NotReady("damaged on the way")
        return data

    def write(self, name, data):
        self.ask(b"W", name, struct.pack("<I", len(data)))
        self.reply()
        for at in range(0, len(data), self.CHUNK):
            self.port.write(data[at : at + self.CHUNK])
            seen = self.port.read_until(self.ACK)
            if not seen.endswith(self.ACK):
                for line in seen.splitlines():
                    self.refused(line)
                raise NotReady("no answer")
        self.port.write(struct.pack("<I", zlib.crc32(data)))
        self.reply()

    def remove(self, name):
        self.ask(b"R", name)
        self.reply()


class MountedFiles:
    def __init__(self, folder):
        self.folder = folder

    def read(self, name):
        path = self.folder / name
        return path.read_bytes() if path.is_file() else None

    def write(self, name, data):
        (self.folder / name).parent.mkdir(parents=True, exist_ok=True)
        (self.folder / name).write_bytes(data)
        if (self.folder / name).read_bytes() != data:
            raise Problem(f"{name} was not copied correctly.")

    def remove(self, name):
        (self.folder / name).unlink()


def find_cards():
    user = pathlib.Path.home().name
    places = (pathlib.Path("/Volumes"), pathlib.Path("/media") / user, pathlib.Path("/run/media") / user)
    return [card for place in places if place.is_dir() for card in place.iterdir() if (card / ".crosspoint").is_dir()]


def eject(card):
    if sys.platform == "darwin" and not subprocess.run(["diskutil", "eject", card], capture_output=True).returncode:
        say("Ejected the card.")
    else:
        your_turn("Eject the card on this computer.")
    while card.is_dir():
        time.sleep(1)


@contextlib.contextmanager
def usb_files(wanted):
    """Gives a function that runs action(files) on the reader.

    It keeps the port open between tries, unless the connection is lost. Opening it can restart the reader, so
    opening it for every try could keep the reader from ever reaching Home.
    """
    connection = None

    def attempt(action):
        nonlocal connection
        if not connection:
            port = find_port(wanted)
            if not port:
                raise NotReady("not connected")
            connection = record.connect(port)
        try:
            return action(ReaderFiles(connection))
        except OSError:  # includes pyserial's own errors
            connection.close()
            connection = None
            raise NotReady("the connection was lost") from None

    try:
        yield attempt
    finally:
        if connection:
            connection.close()


def with_card(action, wanted, reader, minutes=None):
    """Run action(files) over USB or on a mounted card, asking the person for help until it works."""
    import serial

    started, asked = time.monotonic(), False
    with usb_files(wanted) as attempt:
        while True:
            cards = find_cards()
            if len(cards) > 1:
                raise Problem(f"More than one reader card is mounted: {', '.join(map(str, cards))}")
            if cards:
                result = action(MountedFiles(cards[0]))
                eject(cards[0])
                your_turn("If you took the card out of the reader, put it back in now. Otherwise there is nothing to do.")
                return result
            with contextlib.suppress(NotReady, serial.SerialException, OSError):
                return attempt(action)
            if not asked:
                asked = True
                drive = "" if reader in ("x3", "x4") else "choose File Transfer > USB Drive, or "  # they don't have it
                your_turn(
                    "Go to the reader's Home screen and leave it there, still plugged in. If nothing happens within a "
                    f"minute, {drive}put its SD card in this computer."
                )
            if minutes and time.monotonic() - started > minutes * 60:
                return None
            time.sleep(2)


# ----- The test


def open_book(name):
    return (
        f'On the reader, go to Home, choose Browse Files, and open the file "{name}" from the card\'s main folder. '
        "Don't use the recent books on Home, because one of them may be another copy. The screen should say \"Timing "
        'test" and "Please wait." Then leave the reader alone, and plugged in, until I say it is done.'
    )


def read_plan(image, experiment):
    """The books to copy and what to tell the person. test.json in the experiment folder can change either."""
    plan = {}
    if experiment and (experiment / "test.json").is_file():
        plan = json.loads((experiment / "test.json").read_text(encoding="utf-8"))
        unknown = set(plan) - {"books", "before", "steps"}
        if unknown:
            raise Problem(f"test.json has keys this tool doesn't know: {', '.join(sorted(unknown))}")
    names = plan.get("books") or [p.name for p in sorted((ROOT / "books").glob("*.epub")) if p.name.encode() in image]
    books = {}
    for name in names:
        places = [folder / name for folder in (experiment, ROOT / "books") if folder and (folder / name).is_file()]
        if not places:
            raise Problem(f"The test book {name} is missing.")
        books[name] = places[0].read_bytes()
    steps = plan.get("steps")
    if not steps:
        starts = [name for name in names if name != "timing-small.epub"]
        if len(starts) != 1:
            raise Problem("This firmware doesn't name one test book. Build it with bench.py, or add steps to test.json.")
        steps = [{"do": open_book(starts[0]), "until": "start"}, {"until": "finished"}]
    if any(not step.get("until") for step in steps):
        raise Problem('Every step in test.json needs "until": how the [TEST] line that ends it begins.')
    return books, plan.get("before", []), steps


def read_fonts(folder):
    """A font family to copy: every TTF or OTF file in a folder, which gives the family its name on the reader."""
    files = [p for p in sorted(folder.glob("*")) if p.suffix.lower() in (".ttf", ".otf")] if folder.is_dir() else []
    if not files:
        raise Problem(f"{folder} has no TTF or OTF files.")
    return {f"fonts/{folder.resolve().name}/{p.name}": p.read_bytes() for p in files}


def fill_card(books, folder):
    def action(files):
        earlier = files.read(RESULTS)
        if earlier is not None:
            (folder / f"earlier-{RESULTS}").write_bytes(earlier)
            files.remove(RESULTS)
            say(f"Moved the card's earlier {RESULTS} to {folder}.")
        for name, data in books.items():
            say(f"Copying {name} to the reader ({len(data) // 1024} KB).")
            files.write(name, data)
        return True

    return action


def not_started(line, step):
    """The test firmware says why a book opened as normal. It never says which book."""
    if "results_on_card" in line:
        raise Problem(
            f"The test book was opened, but {RESULTS} is already on the card, so the test won't start. It has already "
            "run, or was cut short. To collect what is there, add --collect to the resume command."
        )
    if "dark_mode" in line:
        your_turn(f"Dark Mode is on, so the test hasn't started. Turn it off in the reader's settings. {step.get('do', '')}")
        return
    if "reason=screen" in line:
        raise Problem("This test doesn't work with this reader's screen, or Sunlight Fading Fix is on. Nothing was timed.")
    your_turn(f"That was a different book, so the test hasn't started. {step.get('do', '')}")


def follow(steps, before, output, source):
    """Give each instruction, then wait for the reader's own log to show it was done."""
    started = False
    for number, step in enumerate(steps):
        if "do" in step:
            your_turn(" ".join([*(before if number == 0 else []), step["do"]]))
        heard = time.monotonic()
        for line in source:
            found = record.LINE.search(line or "")
            if found and found[1].startswith("not_started"):
                if not started:
                    not_started(found[1], step)
            elif found:
                started, heard = True, time.monotonic()
                output.write(found[1] + "\n")
                output.flush()
                say("  " + found[1])
                if found[1].startswith(step["until"]):
                    break
                if found[1].startswith(steps[-1]["until"]):  # an earlier line was missed
                    return
            elif line and started and RESTART.search(line):
                raise Problem(f"The reader crashed or restarted during the test: {RESTART.search(line)[0]}")
            elif "do" not in step and time.monotonic() - heard > QUIET_MINUTES * 60:
                raise Problem(f"The reader has said nothing for {QUIET_MINUTES} minutes. The test is probably stuck.")


def collect(folder, wanted, reader):
    say("The test is done. Fetching the results from the card.")
    data = with_card(lambda files: files.read(RESULTS), wanted, reader, minutes=10)
    if data:
        path = folder / f"timing-results-{reader}.txt"
        path.write_bytes(data)
        return path
    say("Couldn't fetch the card's copy, so these results are the lines seen over USB. Some may be missing.")
    return folder / "usb.txt"


def look():
    ports, cards = [], find_cards()
    with contextlib.suppress(ImportError):
        from serial.tools import list_ports

        ports = [p.device for p in list_ports.comports() if p.vid == record.ESPRESSIF]
    say("Readers on USB: " + (", ".join(ports) or "none"))
    say("Reader cards on this computer: " + (", ".join(map(str, cards)) or "none"))


def ask_first(options, question):
    if options.yes:
        return
    if not sys.stdin.isatty():
        raise Problem("Ask the person whether the reader is free to use, then add --yes.")
    if input(f"{question} Continue? [y/N] ").strip().lower() != "y":
        raise Problem("Nothing was done.")


@contextlib.contextmanager
def explain_a_stop(folder):
    try:
        yield
    except BaseException:
        if ways_on(folder):
            say(f"\nThe test firmware may still be on the reader.\n{ways_on(folder)}")
        raise


def finish(folder, plan, port, ended=False):
    """Follow the test, collect its results and put the normal firmware back."""
    if port:
        record.find_port = lambda: port
    with (folder / "usb.txt").open("a", encoding="utf-8") as output:
        if not ended:
            with contextlib.closing(record.lines()) as source:
                follow(plan["steps"], plan["before"], output, source)
    if plan["collect"]:
        reader = plan["reader"]
        results = collect(folder, port, reader)
        text = f"Reader: {reader}\n" + summary.report(results.read_text(encoding="utf-8", errors="replace").splitlines())
        (folder / "summary.txt").write_text(text + "\n", encoding="utf-8")
        say(f"\n{text}\n")
    (folder / "run.json").unlink()
    if (folder / "saved.json").is_file():
        if plan["keep"]:
            say(f"Kept the test firmware. {ways_on(folder)}")
        else:
            restore(wait_for_port(port), folder, plan.get("more", False))
    say(f"Done. Everything is in {folder}")


def run(options):
    image = options.firmware.read_bytes()
    chip, board = check_image(image)
    if options.experiment and not options.experiment.is_dir():
        raise Problem(f"{options.experiment} is not a folder")
    books, before, steps = read_plan(image, options.experiment)
    if options.fonts:
        books.update(read_fonts(options.fonts))
    ask_first(options, "This restarts the reader and installs test firmware on it.")
    reader = which_reader(chip, board, options.reader)
    folder = RUNS / f"{datetime.datetime.now():%Y%m%d-%H%M%S}-{reader}-{options.firmware.stem}"
    folder.mkdir(parents=True)
    say(f"Saving everything from this run in {folder}")
    with explain_a_stop(folder):
        # A mounted card means the reader is in USB Drive mode, where it can't be written to.
        filled = bool(find_cards()) and with_card(fill_card(books, folder), options.port, reader)
        if not options.installed:
            install(wait_for_port(options.port), image, folder, options.any_board)
            time.sleep(5)
        if not filled:
            with_card(fill_card(books, folder), options.port, reader)
        # From here on, resume can take over.
        plan = {"reader": reader, "before": before, "steps": steps, "collect": RESULTS.encode() in image, "keep": options.keep}
        plan["more"] = options.more
        (folder / "run.json").write_text(json.dumps(plan, indent=1) + "\n", encoding="utf-8")
        finish(folder, plan, options.port)


def resume(options):
    folder = options.folder
    if not (folder / "run.json").is_file():
        raise Problem(
            f"There is no test to resume in {folder}. That run stopped before the firmware and books were on the reader, "
            f"or it is already over.\n{ways_on(folder)}"
        )
    ask_first(options, "This follows the test on the reader, then restarts it.")
    plan = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    if not options.collect:
        say('If the reader already says "Timing test finished", stop this and add --collect.')
        plan["before"].insert(0, 'If the reader says "Timing test" and "Please wait", leave it alone. Otherwise:')
    with explain_a_stop(folder):
        finish(folder, plan, options.port, ended=options.collect)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("look", help="what is connected, without touching it")
    test = actions.add_parser("run", help="install test firmware, guide the test and collect the results")
    test.add_argument("firmware", type=pathlib.Path)
    test.add_argument("--experiment", type=pathlib.Path, help="a folder that may hold test.json")
    test.add_argument("--fonts", type=pathlib.Path, help="a folder of TTF or OTF files to copy to the card as one family")
    test.add_argument("--reader", choices=("x3", "x4"), help="which one it is, for firmware the X3 and X4 share")
    test.add_argument("--yes", action="store_true", help="the person has agreed; don't ask")
    test.add_argument("--installed", action="store_true", help="the test firmware is already on the reader")
    test.add_argument("--keep", action="store_true", help="leave the test firmware on the reader afterwards")
    test.add_argument("--more", action="store_true", help="another test follows on this reader; keep its firmware's copy")
    test.add_argument("--any-board", action="store_true", help="install even if the reader's model can't be checked")
    again = actions.add_parser("resume", help="carry on when the test firmware and books are already on the reader")
    again.add_argument("folder", type=pathlib.Path, help="the folder of the run that stopped")
    again.add_argument("--yes", action="store_true", help="the person has agreed; don't ask")
    again.add_argument("--collect", action="store_true", help="the test is over; only collect the results")
    back = actions.add_parser("restore", help="put the normal firmware back")
    back.add_argument("folder", type=pathlib.Path)
    for command in (test, again, back):
        command.add_argument("--port", help="which USB port, if several readers are connected")
    options = parser.parse_args()
    try:
        if options.action == "look":
            look()
        elif options.action == "run":
            run(options)
        elif options.action == "resume":
            resume(options)
        else:
            restore(wait_for_port(options.port), options.folder)
    except (Problem, OSError, ImportError) as problem:
        sys.exit(f"\nStopped: {problem}")
    except KeyboardInterrupt:
        sys.exit("\nStopped.")


if __name__ == "__main__":
    main()
