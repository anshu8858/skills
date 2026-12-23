# Making a README GIF that is both readable and under budget

## The numbers that matter (GitHub, verified 2026-02)

| Limit | Value |
|---|---|
| Image / GIF upload in markdown | **10 MB** hard limit |
| Video upload (free plan) | 10 MB |
| Video upload (paid plans) | 100 MB |
| Repo file hard limit | 100 MB (git warns at 50 MB) |
| Release asset | 9.3 GB, inline playback up to ~2 GB |
| README rendered | first **500 KiB** of the markdown only |

`make_gif.sh` defaults `--max-bytes` to 5 000 000 (5 MB), not 10 MB. Two reasons:
GitHub's own limit is a rejection, not a recommendation, and a 9 MB GIF makes a
slow-connection reader bounce before they read a word. Aim under 2 MB if you can.

GIFs autoplay everywhere in the README **except Safari**, where they show frame 1.
So frame 1 must be a complete, meaningful image on its own — start the reel on
the finished state, not on a blank page.

## Ladder, in the order it costs least

The script walks **width outer, fps inner**, because a reader forgives 6 fps far
more readily than 600px-wide text. Default ladders:

- widths: `1200 1000 860 720`
- fps: `12 10 8 6`

It calibrates after the first encode: bytes ≈ k · width² · frames. With that
model it jumps near the answer instead of binary-searching, so a typical 90 s
recording lands under budget in 5–8 encodes.

If the ladder runs out, it exits **4**. That is not a bug and the answer is not
`--max-bytes 20000000`. Cut frames:

```bash
# 1. Find the boring 6 seconds
ffprobe -v error -show_entries format=duration -of csv=p=0 demo-raw.webm
# 2. Trim to the part that shows the idea
bash make_gif.sh demo-raw.webm demo.gif --start 4 --duration 11 --max-bytes 2000000
```

A 25-second reel that ends with "it worked" beats a 90-second tour nobody finishes.

## Palette

```
--palette dynamic --colors 256     # default; per-frame palette, best for colour-rich UI
--palette fixed                    # one palette for the whole GIF, smallest + no colour flicker
```

For flat, mostly-monochrome admin UIs, `fixed` is smaller and stops the greys
shifting between frames. `dither=none` is hardcoded in the `paletteuse` call:
for screenshots with small text, error-diffusion turns crisp glyph edges into
sand. Verified on a real dashboard: 116 KB with `dither=none`, 142 KB with bayer —
sharper *and* smaller.

`--only-changed` adds `-gifflags +transdiff`, which only redraws changed regions.
Typically 30–60% smaller on a static-chrome UI. Do not combine it with a
`--crop` that includes an animated spinner, or the spinner leaves trails.

## Readability check before you commit

1. Open the GIF at 100% zoom, no browser chrome. Can you read every label?
2. `python3 scripts/dimensions.py demo.gif` — width below ~700 and body text is
   decoration. Prefer fewer, wider frames.
3. `python3 scripts/verify_media.py docs/media --readme README.md` — checks the
   file is really a GIF (not HTML from a failed download), has >1 frame, is
   referenced by the README, and has non-empty alt text.

## When GIF is the wrong answer

- **Input is keyboard-heavy.** GIFs have no audio and no cursor; a terminal
  session is better as a plain fenced code block with real commands and output.
- **The demo needs >30 seconds.** Put a WebM in a GitHub Release (9.3 GB budget,
  inline player) and link it from the README behind a poster image:

  ```markdown
  <a href="https://github.com/owner/repo/releases/download/v1.2.0/demo.webm">
    <img src="docs/media/demo-poster.png" alt="Alt text describing the demo" width="800">
  </a>
  ```

  `<video>` tags are **not** rendered in GitHub markdown — the poster-image-links-
  to-asset pattern is the supported way.
- **Nothing moves.** Then it is a screenshot; run `optimize_images.sh` instead.

## What never works

Do not screen-record your screen with a phone, do not upscale a 400px GIF, and do
not "optimise" by re-encoding a GIF that was already palette-reduced — each pass
adds ringing around text. Always regenerate from the source WebM.
