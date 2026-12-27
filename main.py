#!/usr/bin/env python3
"""Hamster vs. Croissant: The Wordless Rescue, version 2.

One square, wordless picture: a tiny hamster in a flowing red
scarf leans back with its whole round body, brows down and teeth
gritted, hauling one thick rope tied to a croissant many times
its size. Its heels have dug two skid furrows through spilled
flour; the giant pastry tips toward it, nose plowing crumbs,
away from the empty plate at the right. A clean deep-teal wall
keeps the duel readable at a glance, with no text anywhere.

The gate wants /output/entry.png to be a whole PNG or JPEG, at
most 1 MiB, exactly 1024x1024. The shipped picture is
JPEG-encoded, which the gate allows, so the flaky detail stays
far under the size cap.
"""
import os
import struct
from pathlib import Path

MAX_BYTES = 1_048_576
EDGE = 1024


def png_dimensions(data):
    """(width, height) from IHDR if data is a whole PNG, else None.

    Whole means the IEND chunk ends the file exactly: a PNG cut
    short or padded with trailing bytes is rejected.
    """
    if len(data) < 45 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    if data[12:16] != b"IHDR":
        return None
    if data[-12:] != b"\x00\x00\x00\x00IEND\xaeB`\x82":
        return None
    return struct.unpack(">II", data[16:24])


def jpeg_dimensions(data):
    """(width, height) for a whole JPEG, else None.

    Demands start/end-of-image markers at the very ends, header
    segment lengths landing inside the file, a start-of-frame
    segment carrying the size, and a start-of-scan after it, so a
    truncated or padded file returns None.
    """
    if len(data) < 4 or data[:2] != b"\xff\xd8" or data[-2:] != b"\xff\xd9":
        return None
    dims = None
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            return None
        while pos + 1 < len(data) and data[pos + 1] == 0xFF:
            pos += 1  # fill bytes pad a marker, carry no segment
        if pos + 4 > len(data):
            return None
        marker = data[pos + 1]
        if marker == 0xDA:  # start of scan: entropy runs to EOI
            # A scan header with no entropy bytes before the EOI is
            # a header-only file, not a picture: demand real scan
            # data between the SOS segment and the final marker.
            if pos + 4 > len(data):
                return None
            scan_len = struct.unpack(">H", data[pos + 2:pos + 4])[0]
            if scan_len < 2 or pos + 2 + scan_len >= len(data) - 2:
                return None
            return dims
        if marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD9:
            pos += 2  # standalone markers carry no length field
            continue
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        if length < 2 or pos + 2 + length > len(data):
            return None
        if marker in (0xC0, 0xC1, 0xC2):  # start of frame: the size
            if length < 7:
                return None
            height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
            dims = (width, height)
        pos += 2 + length
    return None


def check_picture(data, label):
    """Raise SystemExit unless data passes the gate exactly.

    Plain raises, not asserts, so optimised runs still validate.
    """
    if not data:
        raise SystemExit(f"{label}: empty file")
    if len(data) > MAX_BYTES:
        raise SystemExit(f"{label}: {len(data)} bytes over the 1 MiB cap")
    dims = png_dimensions(data) or jpeg_dimensions(data)
    if dims is None:
        raise SystemExit(f"{label}: not a whole PNG or JPEG")
    if dims != (EDGE, EDGE):
        raise SystemExit(f"{label}: {dims[0]}x{dims[1]}, expected 1024x1024")
    return dims


def main():
    here = Path(__file__).resolve().parent
    picture = (here / "entry.png").read_bytes()
    check_picture(picture, "shipped entry.png")

    out_dir = Path(os.environ.get("OUTPUT_DIR", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "entry.png"
    target.write_bytes(picture)

    written = target.read_bytes()
    if written != picture:
        raise SystemExit("written bytes differ from the shipped picture")
    check_picture(written, "/output/entry.png")
    print(f"OK {target} {len(written)} bytes 1024x1024")


if __name__ == "__main__":
    main()
