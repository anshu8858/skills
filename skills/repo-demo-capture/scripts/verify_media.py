#!/usr/bin/env python3
"""Verify captured media is actually usable in a README.

Encodes succeeding is not the same as the media being viewable, so check the
artifacts themselves: is it really a GIF, does it animate, what will a reader on
mobile see, does the README reference files that exist.

  verify_media.py [DIR] [--readme PATH] [--json] [--strict] [--budget BYTES]

Exit codes: 0 clean · 1 problems found · 2 bad path/usage
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _media_common import (  # noqa: E402
    IMAGE_KINDS,
    VIDEO_KINDS,
    dimensions,
    gif_frame_count,
    human_bytes,
    iter_media,
    sniff,
)

DEFAULT_BUDGET = 5_000_000
MIN_GIF_HEIGHT = 240      # below this GitHub's mobile layout is unreadable
MAX_IMAGE_BYTES = 10_000_000  # GitHub hard cap for images in markdown


def check_media(root: Path, budget: int) -> list[dict]:
    findings: list[dict] = []

    def add(level: str, code: str, message: str, target: str) -> None:
        findings.append({"level": level, "code": code, "message": message, "target": target})

    gifs = 0
    for path, expected in iter_media(root):
        rel = str(path.relative_to(root))
        size = path.stat().st_size
        real = sniff(path)

        if real == "html":
            add("error", "html_masquerading_as_media", f"{rel} is an HTML page saved as {path.suffix} — a download or "
                f"redirect was captured instead of media", rel)
            continue
        if real is None:
            add("error", "unrecognised_media", f"{rel} ({human_bytes(size)}) has no readable {expected} header", rel)
            continue
        if real != expected and not (expected in VIDEO_KINDS and real in VIDEO_KINDS):
            add("error", "extension_mismatch", f"{rel} claims {expected} but is really {real}", rel)
            continue
        if size == 0:
            add("error", "empty_file", f"{rel} is 0 bytes", rel)
            continue
        if size < 600:
            add("error", "trivially_small", f"{rel} is only {human_bytes(size)} — nothing usable survived encoding", rel)
            continue
        if size > MAX_IMAGE_BYTES and expected in IMAGE_KINDS:
            add("error", "github_size_cap", f"{rel} is {human_bytes(size)}; GitHub refuses markdown images over 10MB", rel)

        # Dimensions are parsed from image headers only; for video we
        # deliberately do not slurp the whole container.
        dims = dimensions(path) if expected in IMAGE_KINDS else None
        if expected == "gif":
            gifs += 1
            frames = gif_frame_count(path)
            if frames <= 1:
                add("error", "single_frame_gif", f"{rel} has {frames} frame(s); it will not animate", rel)
            if dims:
                w, h = dims
                if h < MIN_GIF_HEIGHT:
                    add("error", "gif_too_short", f"{rel} is {w}x{h}; text is unreadable under {MIN_GIF_HEIGHT}px tall", rel)
                elif w < 640:
                    add("warning", "gif_narrow", f"{rel} is only {w}px wide; a reader cannot see the UI", rel)
            if size > budget:
                add("warning", "gif_over_budget",
                    f"{rel} is {human_bytes(size)}, over the {human_bytes(budget)} README budget — it will dominate "
                    f"page load; re-run make_gif.sh with a smaller --max-bytes or cut steps", rel)
            elif size > 2_000_000:
                add("note", "gif_heavy", f"{rel} is {human_bytes(size)} — acceptable, but consider trimming steps", rel)
        elif dims and dims[1] < MIN_GIF_HEIGHT:
            add("warning", "image_too_short", f"{rel} is {dims[0]}x{dims[1]}; consider a larger --viewport", rel)
        elif dims and dims[0] > 3200:
            add("warning", "image_oversized", f"{rel} is {dims[0]}px wide; README width is ~1280, run optimize_images.sh", rel)

    return findings


def check_readme(readme: Path, root: Path) -> list[dict]:
    findings: list[dict] = []
    text = readme.read_text(encoding="utf-8", errors="replace")
    try:
        target = str(readme.relative_to(root))
    except ValueError:
        target = str(readme)

    def add(level: str, code: str, message: str) -> None:
        findings.append({"level": level, "code": code, "message": message, "target": target})

    refs = re.findall(r"!\[[^\]]*\]\(([^)\s]+)", text) + re.findall(r"\[[^\]]*\]\(([^)\s]+\.(?:gif|webm|mp4|png|jpe?g|webp))\)", text)
    media_refs = [r for r in refs if re.search(r"\.(gif|webm|mp4|png|jpe?g|webp)$", r, re.I) and not r.startswith(("http://", "https://", "data:"))]
    for ref in dict.fromkeys(media_refs):
        target = (readme.parent / ref).resolve()
        if not target.exists():
            add("error", "missing_media_ref", f"README embeds {ref}, which does not exist relative to the README")
    if not media_refs:
        add("warning", "no_media_in_readme", "README embeds no local media at all — a demo reel or hero screenshot earns trust")

    # alt text is what a screen reader and a slow connection get.
    for alt, target in re.findall(r"!\[([^\]]*)\]\(([^)\s]+)", text):
        if not alt.strip():
            add("warning", "empty_alt_text", f"image {target} has empty alt text")
        elif len(alt.split()) < 3:
            add("note", "thin_alt_text", f"image {target} alt text is {alt!r}; describe what the frame proves")

    # A gif wired to a link that goes nowhere loses the lossless version.
    for linked_target in re.findall(r"\[!\[[^\]]*\]\([^)]+\)\]\(([^)\s]+)\)", text):
        if re.search(r"\.(webm|mp4)$", linked_target, re.I) and not (readme.parent / linked_target).exists():
            add("error", "missing_video_link", f"README links the GIF to {linked_target}, which does not exist")

    if re.search(r"screenshot coming soon|no screenshots yet|TODO: screenshot", text, re.I):
        add("warning", "placeholder_demo", 'README still says the demo is "coming soon"')
    return findings


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="verify_media.py", description=__doc__.splitlines()[0])
    ap.add_argument("root", nargs="?", default=".", help="directory of media files (default: cwd)")
    ap.add_argument("--readme", action="append", default=[], help="also lint this README (repeatable)")
    ap.add_argument("--budget", type=int, default=DEFAULT_BUDGET, help=f"per-GIF byte budget (default {DEFAULT_BUDGET})")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="warnings fail the run")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2

    findings = check_media(root, args.budget)
    readmes = [Path(p).resolve() for p in args.readme]
    if not readmes:
        readmes = [root / "README.md", Path.cwd() / "README.md"]
    seen_readmes: list[Path] = []
    for readme in readmes:
        if readme.is_file() and readme not in seen_readmes:
            seen_readmes.append(readme)
            findings += check_readme(readme, root)

    counts = {level: sum(1 for f in findings if f["level"] == level) for level in ("error", "warning", "note")}
    media = [p for p, _ in iter_media(root)]
    failed = counts["error"] > 0 or (args.strict and counts["warning"] > 0)

    if args.json:
        print(
            json.dumps(
                {
                    "root": str(root),
                    "mediaFiles": len(media),
                    "readmes": [str(r) for r in seen_readmes],
                    "errors": counts["error"],
                    "warnings": counts["warning"],
                    "notes": counts["note"],
                    "ok": not failed,
                    "findings": findings,
                },
                indent=2,
            )
        )
    else:
        for finding in findings:
            flag = {"error": "x", "warning": "~", "note": "-"}[finding["level"]]
            print(f"  {flag} {finding['code']}: {finding['message']}")
        print(f"\n{len(media)} media file(s), {len(seen_readmes)} README(s): "
              f"{counts['error']} error(s), {counts['warning']} warning(s), {counts['note']} note(s)")
        if not media:
            print(f"  (no media found under {root})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
