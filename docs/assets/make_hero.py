#!/usr/bin/env python3
"""Regenerate docs/assets/hero.png, the README's workflow diagram.

This repository has no UI to screenshot, so the honest visual is the pipeline
itself. Committed binaries need a provenance story, which is this file:

    python3 docs/assets/make_hero.py && python3 docs/assets/make_hero.py --check

Pillow is the only dependency; DejaVuSans is bundled with it on most systems.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    sys.exit("Pillow is required: python3 -m pip install --break-system-packages pillow")

W, H = 1536, 620
PAD = 40

CARD = "#0f172a"
CARD_EDGE = "#1e293b"
INK = "#e2e8f0"
MUTED = "#94a3b8"
ACCENT = "#22d3ee"      # repo-launch-kit
ACCENT_2 = "#a78bfa"    # repo-demo-capture
BOX = "#111c33"
ARROW = "#475569"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
MONO_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SANS_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

ROWS = [
    {
        "label": "repo-launch-kit",
        "accent": ACCENT,
        "steps": [
            ("audit_repo.py", "score 0-100, who fixes it"),
            ("install_templates.py", "FUNDING, SECURITY, forms"),
            ("check_readme.py", "dead links, badges, alt"),
            ("README + .github/", "what a stranger reads"),
        ],
    },
    {
        "label": "repo-demo-capture",
        "accent": ACCENT_2,
        "steps": [
            ("capture.mjs", "Playwright, declarative steps"),
            ("optimize_images.sh", "width + lossless pass"),
            ("make_gif.sh", "palette ladder to budget"),
            ("verify_media.py", "would GitHub render it"),
        ],
    },
]


def font(path: str, size: int):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def measure(draw, text: str, f) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=f)
    return box[2] - box[0], box[3] - box[1]


def wrap(draw, text: str, f, max_w: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if measure(draw, trial, f)[0] <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw(draw, xy, text, f, fill):
    x, y = xy
    draw.text((x, y), text, font=f, fill=fill)
    box = draw.textbbox((x, y), text, font=f)
    return box[3]


def render() -> Image.Image:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, W - 1, H - 1], radius=22, fill=CARD, outline=CARD_EDGE, width=2)

    title = font(SANS_B, 34)
    kicker = font(MONO_B, 22)
    label = font(MONO_B, 21)
    mono = font(MONO, 21)
    caption = font(SANS, 19)
    foot = font(SANS, 20)

    y = PAD
    draw(d, (PAD, y), "anshu/skills", title, INK)
    tw, _ = measure(d, "anshu/skills", title)
    draw(d, (PAD + tw + 18, y + 10), "two skills, four questions", kicker, ACCENT)
    y += 56
    draw(d, (PAD, y), "an agent reads SKILL.md; the scripts do the mechanical part", caption, MUTED)
    y += 52

    cols = 4
    gap = 26
    col_w = (W - PAD * 2 - gap * (cols - 1)) // cols
    box_h = 118
    for row in ROWS:
        accent = row["accent"]
        lw, lh = measure(d, row["label"], label)
        d.rounded_rectangle([PAD, y, PAD + lw + 22, y + lh + 14], radius=9,
                            outline=accent, width=2)
        draw(d, (PAD + 11, y + 7), row["label"], label, accent)
        y += lh + 30

        top = y
        for i, (name, why) in enumerate(row["steps"]):
            x0 = PAD + i * (col_w + gap)
            x1 = x0 + col_w
            d.rounded_rectangle([x0, top, x1, top + box_h], radius=14, fill=BOX,
                                outline=accent if i == 0 else CARD_EDGE, width=2)
            ny = top + 20
            for line_no, line in enumerate(wrap(d, name, mono, col_w - 34)):
                draw(d, (x0 + 17, ny), line, mono, INK)
                ny += 29
            ny += 4
            for line in wrap(d, why, caption, col_w - 34):
                draw(d, (x0 + 17, ny), line, caption, MUTED)
                ny += 26
            if i < cols - 1:
                ay = top + box_h // 2
                ax = x1 + 6
                d.line([ax, ay, ax + gap - 14, ay], fill=ARROW, width=3)
                d.polygon([(ax + gap - 6, ay), (ax + gap - 16, ay - 6), (ax + gap - 16, ay + 6)], fill=ARROW)
        y = top + box_h + 40

    line_y = H - PAD - 34
    d.line([PAD, line_y, W - PAD, line_y], fill=CARD_EDGE, width=2)
    draw(d, (PAD, line_y + 14),
         "every script: --help, and exit 0 pass / 1 fail / 2 usage — so CI can gate on them",
         foot, MUTED)
    tw2, _ = measure(d, "MIT · spec-conformant", foot)
    right = W - PAD - tw2
    draw(d, (right, line_y + 14), "MIT · spec-conformant", foot, MUTED)
    return img


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "hero.png"))
    ap.add_argument("--check", action="store_true", help="fail if the committed PNG differs")
    args = ap.parse_args(argv)

    img = render()
    out = Path(args.out)
    if args.check:
        if not out.is_file():
            print(f"missing {out}", file=sys.stderr)
            return 1
        current = Image.open(out).convert("RGBA")
        if current.size != img.size:
            print(f"{out}: size {current.size} != rendered {img.size}", file=sys.stderr)
            return 1
        if current.tobytes() != img.tobytes():
            print(f"{out} is stale; run: python3 docs/assets/make_hero.py", file=sys.stderr)
            return 1
        print(f"up to date: {out}")
        return 0
    img.save(out, optimize=True)
    print(f"wrote {out} ({img.size[0]}x{img.size[1]}, {out.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
