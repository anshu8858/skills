#!/usr/bin/env python3
"""Shared helpers for media checks: signature sniffing and byte formatting.

Deliberately dependency-free — these scripts run on CI boxes and on-machine
without an install step.
"""

from __future__ import annotations

from pathlib import Path

# Sniffed because a README commonly ships an HTML error page renamed .gif or a
# truncated download renamed .mp4. Extension alone lies; the header does not.
SIGNATURES: dict[str, list[tuple[bytes, int]]] = {
    "gif": [(b"GIF87a", 0), (b"GIF89a", 0)],
    "png": [(b"\x89PNG\r\n\x1a\n", 0)],
    "jpeg": [(b"\xff\xd8\xff", 0)],
    "webp": [(b"RIFF", 0), (b"WEBP", 8)],
    "mp4": [(b"ftyp", 4), (b"moov", 4), (b"mdat", 4), (b"\x00\x00\x00\x18", 0), (b"\x00\x00\x00 \x66\x74", 0)],
    "webm": [(b"\x1a\x45\xdf\xa3", 0)],
    "mkv": [(b"\x1a\x45\xdf\xa3", 0)],
}

VIDEO_KINDS = {"mp4", "webm", "mkv"}
IMAGE_KINDS = {"gif", "png", "jpeg", "webp"}


def sniff(path: Path) -> str | None:
    """Return the real container/image kind, or None. Reads only the header."""
    try:
        head = path.read_bytes()[:64]
    except OSError:
        return None
    if len(head) < 12:
        return None
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    for kind in ("gif", "png", "jpeg", "webm", "mp4"):
        for magic, offset in SIGNATURES[kind]:
            if head[offset : offset + len(magic)] == magic:
                return kind
    if head[:5].lower() in (b"<?xml", b"<!doc", b"<html") or head[:15].lstrip().lower().startswith(b"<!doctype"):
        return "html"
    return None


def human_bytes(count: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if abs(count) < 1024 or unit == "GB":
            return f"{count:.1f}{unit}" if unit != "B" else f"{int(count)}B"
        count /= 1024
    return f"{count:.1f}GB"


def dimensions(path: Path) -> tuple[int, int] | None:
    """Width/height without PIL: parse the header of each supported format."""
    data = path.read_bytes()
    if data[:6] in (b"GIF87a", b"GIF89a") and len(data) >= 10:
        return (int.from_bytes(data[6:8], "little"), int.from_bytes(data[8:10], "little"))
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big"))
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
            size = int.from_bytes(data[idx + 2 : idx + 4], "big")
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                return (int.from_bytes(data[idx + 7 : idx + 9], "big"), int.from_bytes(data[idx + 5 : idx + 7], "big"))
            idx += 2 + size
    return None


def gif_frame_count(path: Path) -> int:
    """Count image descriptors by walking GIF blocks, not by scanning bytes.

    Scanning for 0x2C anywhere counts colour-table and compressed-pixel bytes as
    descriptors and overcounts; walking the block structure does not.
    """
    data = path.read_bytes()
    n = len(data)
    if n < 13 or data[:6] not in (b"GIF87a", b"GIF89a"):
        return 0
    # 6-byte header + 7-byte logical screen descriptor; the packed field — and
    # therefore whether a global colour table follows — is the 4th LSD byte.
    i = 13
    packed = data[10]
    if packed & 0x80:
        i += 3 * (1 << ((packed & 0x07) + 1))
    frames = 0
    while i < n:
        introducer = data[i]
        if introducer == 0x3B:  # trailer
            break
        if introducer == 0x2C:  # image descriptor
            if i + 10 > n:
                break
            local = data[i + 9]
            i += 10
            if local & 0x80:
                i += 3 * (1 << ((local & 0x07) + 1))
            i += 1  # LZW minimum code size
            frames += 1
            i = _skip_sub_blocks(data, i)
            continue
        if introducer == 0x21:  # extension
            i = _skip_sub_blocks(data, i + 2)
            continue
        i += 1  # unlabelled byte (should not happen in a valid file)
    return frames


def _skip_sub_blocks(data: bytes, i: int) -> int:
    """Consume a run of length-prefixed sub-blocks ending at a zero byte."""
    n = len(data)
    while i < n:
        size = data[i]
        if size == 0:
            return i + 1
        i += 1 + size
    return i


def iter_media(root: Path, include: set[str] | None = None):
    ext_map = {
        ".gif": "gif",
        ".png": "png",
        ".jpg": "jpeg",
        ".jpeg": "jpeg",
        ".webp": "webp",
        ".mp4": "mp4",
        ".m4v": "mp4",
        ".webm": "webm",
        ".mkv": "mkv",
    }
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        parts = set(path.parts)
        if {"node_modules", ".git", "dist", "build", ".next", "out"} & parts:
            continue
        kind = ext_map.get(path.suffix.lower())
        if not kind:
            continue
        if include and kind not in include:
            continue
        yield path, kind
