#!/usr/bin/env python3
"""Watch the timing test over USB and save its results.   record.py [OUTPUT]

Optional: the reader writes the same lines to its SD card. Needs pyserial.
Only result lines are saved, never book titles, paths or network names.
"""
import datetime
import pathlib
import re
import sys
import time

LINE = re.compile(r"\[INF\] \[TEST\] (.*)")
ESPRESSIF = 0x303A


def find_port():
    from serial.tools import list_ports

    return next((p.device for p in list_ports.comports() if p.vid == ESPRESSIF), None)


def connect(device):
    import serial

    # Clear both lines before opening, or connecting restarts the reader.
    port = serial.Serial(None, 115200, timeout=0.3)
    port.dtr = port.rts = False
    port.port = device
    port.open()
    return port


def record(output):
    import serial

    print("Waiting for the reader. Press Ctrl+C to stop.")
    port, tail, complained = None, b"", False
    while True:
        if port is None:
            device = find_port()
            if device is None:
                time.sleep(0.3)
                continue
            try:
                port, tail, complained = connect(device), b"", False
                print(f"Connected to {device}.")
            except (serial.SerialException, OSError) as error:
                if not complained:
                    print(f"Can't open {device} yet ({error}). Close any other program using it.")
                    complained = True
                time.sleep(1)
                continue
        try:
            tail += port.read(4096)
        except (serial.SerialException, OSError):
            print("Reader disconnected. That is normal while it sleeps or restarts.")
            port.close()
            port = None
            continue
        *lines, tail = tail.split(b"\n")
        for raw in lines:
            match = LINE.search(raw.decode("utf-8", "replace").rstrip("\r"))
            if not match:
                continue
            output.write(match[1] + "\n")
            output.flush()
            print("  " + match[1])
            if match[1].startswith("finished"):
                port.close()
                return


def main():
    if sys.argv[1:2] in (["-h"], ["--help"]):
        sys.exit(__doc__)
    path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else f"timing-{datetime.datetime.now():%Y%m%d-%H%M%S}.txt")
    with path.open("x", encoding="utf-8") as output:
        try:
            record(output)
        except KeyboardInterrupt:
            print("\nStopped before the test finished.")
    print(f"Saved to {path}")


if __name__ == "__main__":
    main()
