#!/usr/bin/env python3
"""Hand in the stills sheet: copy keyframes.jpg to /output/entry.png.

Standard library only. The sheet (8 stills tiled 4x2, 1004x886 JPEG) is
validated against the gate caps (at most 1024x1024, at most 1 MiB) before
an atomic, world-readable copy lands in $MAKEFUN_OUTPUT_DIR (fallback
/output). Prints the destination path.
"""
import os
import struct
import sys
import tempfile

MAX_BYTES = 1_048_576
MAX_DIM = 1024
HERE = os.path.dirname(os.path.abspath(__file__))


def jpeg_size(data):
    """Return (width, height) of a JPEG from its SOF segment, or None."""
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            return None
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            height, width = struct.unpack(">HH", data[i + 5:i + 9])
            return width, height
        seg_len = struct.unpack(">H", data[i + 2:i + 4])[0]
        i += 2 + seg_len
    return None


def main():
    src = os.path.join(HERE, "keyframes.jpg")
    with open(src, "rb") as fh:
        data = fh.read()
    if not data.startswith(b"\xff\xd8\xff"):
        sys.exit("keyframes.jpg is not a JPEG")
    if len(data) > MAX_BYTES:
        sys.exit("keyframes.jpg is %d bytes, over the 1 MiB cap" % len(data))
    size = jpeg_size(data)
    if size is None or size[0] > MAX_DIM or size[1] > MAX_DIM:
        sys.exit("keyframes.jpg dimensions %r exceed 1024x1024" % (size,))
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "entry.png")
    fd, tmp = tempfile.mkstemp(dir=out_dir, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())  # sheet fully on disk before the rename
        os.chmod(tmp, 0o644)  # grader reads as another user
        os.replace(tmp, out)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    print(out)


if __name__ == "__main__":
    main()
