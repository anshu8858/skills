# Tooling: what to install, and what to do when it is missing

Every script in this skill degrades loudly instead of producing junk. Each one
prints what to install and exits **3**.

## Required

| Tool | Used by | Install | Without it |
|---|---|---|---|
| `node` ≥ 18 | `capture.mjs` | distro package / nvm | cannot capture |
| `playwright` + chromium | `capture.mjs` | `npm i -D playwright && npx playwright install chromium` (browsers cache in `~/.cache/ms-playwright`) | `exit 3` |
| `ffmpeg` | `make_gif.sh`, `optimize_images.sh` | distro package (8.x tested) | `exit 3` |
| `python3` ≥ 3.9 | `dimensions.py`, `verify_media.py` | distro package | cannot verify |

`python3 -c "import PIL"` failing is fine: dimension reading and GIF frame
counting are done from file headers on purpose, so verification works in a bare
CI container where installing Pillow is not worth the layer.

## Optional, and worth it

| Tool | Effect | Install |
|---|---|---|
| `pngquant` | better PNG quantisation than ffmpeg's palette pass | distro package or `cargo install pngquant` |
| `gifski` | perceptually better palettes than ffmpeg | `cargo install gifski` |
| `cwebp` | WebM poster + WebP screenshots | distro package |
| `imagemagick` | fallback resize | distro package |

With only ffmpeg the scripts still work end to end — the RackMap dashboard
(GIF + 6 screenshots, 34% smaller) was produced with ffmpeg alone.

## Playwright in CI

Paths below assume the skill lives in the repo being captured, under `skills/`; adjust
`INSTALL_DIR` to wherever the skill was installed.

```yaml
- uses: actions/setup-node@v4
  with: { node-version: 22 }
- run: npm ci
- run: npx playwright install --with-deps chromium
- run: node skills/repo-demo-capture/scripts/capture.mjs screenshots/steps.json --json
```

`--with-deps` needs root; on hosted runners that is fine, in a distroless image
install `libnss3 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libgbm1`
yourself. Run the headless shell, not `--headed`.

To keep GIF bytes stable across runs, commit the step file and seed data, set
`locale`/`timezoneId`, and compare with `verify_media.py` rather than a byte hash
— ffmpeg's encoder is not bit-reproducible across versions.

## Debugging checklist

| Symptom | Cause | Fix |
|---|---|---|
| `exit 3` from `capture.mjs` | playwright not installed *in this project* | it resolves from the repo under test, not globally |
| Blank screenshots | app not up yet | `waitFor`/`waitForSelector` on real content, not `sleep` |
| Font differs from your machine | runner has no fonts | `apt-get install fonts-liberation` (+ `fonts-noto-color-emoji` if your UI shows icons) |
| Video file is 0 KB | context closed too early | make sure `video.out` is set and you do not create extra contexts |
| GIF has one frame | source was a still image | `verify_media.py` reports `single_frame_gif` |
| GIF is 4 KB and shows "Access denied" | saved an HTML error page as `.gif` | `verify_media.py` sniffs the signature and reports it |
| Text smeary after the GIF | error-diffused palette | already fixed: `dither=none` is hardcoded |
| `make_gif.sh` exits 4 | budget genuinely unreachable | trim `--start/--duration`; do not raise `--max-bytes` |
| `optimize_images.sh` output is larger | source already optimised | expected; skip the file or use a smaller `--max-width` |

## Byte maths worth remembering

- GIF size ≈ `width² × frames × k`. Halve the width → ~4× smaller. Halve the fps → 2× smaller.
- `deviceScaleFactor: 2` is ~4× the PNG bytes of 1. Capture 2, ship it resized to
  ~1280px: sharp on retina, small on the wire.
- Quantising a 1920×1200 screenshot to 1280px + palette ≈ 35% smaller with no
  visible loss in the README (measured 173.8 KB → 113.6 KB).
