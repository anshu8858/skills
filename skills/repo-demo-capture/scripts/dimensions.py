#!/usr/bin/env python3
"""Print "WIDTH HEIGHT" for an image header, or "0 0". No image library needed.

  dimensions.py FILE
"""

import sys
from pathlib import Path


def dimensions(path: Path) -> tuple[int, int]:
    data = path.read_bytes()[:64]
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big"))
    if data[:6] in (b"GIF87a", b"GIF89a") and len(data) >= 10:
        return (int.from_bytes(data[6:8], "little"), int.from_bytes(data[8:10], "little"))
    if data[:3] == b"\xff\xd8\xff":
        idx = 2
        while idx + 9 < len(data):
            if data[idx] != 0xFF:
                idx += 1
                continue
            marker = data[idx + 1]
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                idx += 2
                continue
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                return (int.from_bytes(data[idx + 7 : idx + 9], "big"), int.from_bytes(data[idx + 5 : idx + 7], "big"))
            idx += 2 + int.from_bytes(data[idx + 2 : idx + 4], "big")
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        # VP8L (lossless) stores a 14-bit packed size right after the signature.
        chunk = data[12:30]
        if chunk[:5] == b"VP8L ":
            b0, b1, b2, b3 = chunk[5 + 5], chunk[6 + 4], chunk[7 + 3], chunk[8 + 2]
            width = 1 + (((b1 & 0x3F) << 8) | b0)
            height = 1 + (((b3 & 0x0F) << 10) | (b2 << 2) | ((b1 & 0xC0) >> 6))
            return (width, height)
    return (0, 0)


def main(argv: list[str]) -> int:
    """argv is sys.argv[1:] — one positional FILE, or -h/--help."""
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    if len(argv) != 1:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    path = Path(argv[0])
    if not path.is_file():
        print("0 0")
        return 1
    w, h = dimensions(path)
    print(f"{w} {h}")
    return 0 if w else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
