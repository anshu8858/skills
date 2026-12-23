---
name: repo-demo-capture
description: >-
  Captures a product's real UI as README-ready media: crisp screenshots plus a
  scripted demo reel exported as WebM and an animated GIF small enough for GitHub.
  Drives Playwright through a declarative step file, then shrinks the GIF with an
  ffmpeg palette ladder until it fits a byte budget. Use when a README needs a
  demo GIF, hero or animated screenshot, product tour or screencast, or when the
  only demo is a stale PNG or "screenshot coming soon".
compatibility: Requires node 18+, ffmpeg on PATH, and a locally runnable build of the target app. Playwright installs on demand.
metadata:
  category: documentation
  triggers: readme gif, demo gif, animated screenshot, screencast, product tour, record video, capture screenshots, demo reel
---

# Repo demo capture

Produce demo media that a stranger can understand in three seconds, from the
**real running product**. Never stage a fake UI and never ship a GIF that takes
20 seconds to load.

## The rules that decide whether this looks good

1. **Real product, seeded data.** Start the app and seed it so screens are
   populated. An empty dashboard reads as "broken", not "clean". If the project
   has a seed command, use it; never hand-edit a database to fake results.
2. **Determinism beats luck.** Every frame comes from a step file that is
   committed alongside the GIF. Anyone can re-run it after a redesign and get the
   same tour. Never capture by hand and hope.
3. **Hide the human-identifying and secret content** before recording: real
   hostnames, IPs, tokens, licence keys, email addresses. Seed fake ones instead.
4. **One idea per frame, motion between them.** A GIF is a sequence of
   *states* with short transitions. Ten deliberate states beat sixty frames of
   a mouse travelling across the screen.
5. **Budget first, media second.** Decide the byte budget and pixel width
   before recording. A README GIF gets ~1500 px wide, 8–12 fps, ≤ 2 MB
   (hard cap 5 MB). Exceed it and switch strategy — do not just re-encode.

## Workflow

### 1. Find something worth showing

Open the app. Pick the 5–8 screens that carry the product's actual value —
the thing a user cannot tell from a feature list. Prefer a screen that *proves*
something (a filled table, a live status, a diff) over a landing page.

If you are unsure what the app does, read the README's feature list and match
each claim to a screen; the claims with no screen are the ones to record.

### 2. Get the app running and know its URL

```bash
# Detect how this repo runs, in this order: docker compose, package.json dev
# script, Makefile, language-specific runner. Do not guess a port.
docker compose ps 2>/dev/null || grep -n '"dev"\|"start"' package.json
```

Confirm the URL responds before writing step files:

```bash
curl -sf -o /dev/null -w '%{http_code}\n' http://localhost:3000/
```

Record credentials in the step file's `env` block only if they are throwaway
seed credentials; never paste a real password into a committed file.

### 3. Write the step file

`screenshots/steps.json` — declarative, no code to maintain. See
`assets/steps.example.json` for a full annotated example and
[references/step-file.md](references/step-file.md) for every field.

```json
{
  "baseUrl": "http://localhost:8081",
  "viewport": { "width": 1440, "height": 900 },
  "deviceScaleFactor": 2,
  "video": { "out": "docs/screenshots/README-demo.webm", "width": 1280, "height": 800 },
  "steps": [
    { "name": "login", "goto": "/", "fill": { "#email": "admin@example.com", "#password": "seed-only" }, "press": "Enter", "settle": 800, "screenshot": false },
    { "name": "dashboard", "waitFor": "[data-testid=metrics]", "screenshot": true, "caption": "Fleet at a glance" },
    { "name": "server-detail", "click": "a[href*='/servers/']", "screenshot": true }
  ]
}
```

Key habits:

- `waitFor` a real selector on every screen change. Sleeps alone produce
  half-rendered frames.
- `screenshot: false` on intermediate steps (login, form filling). You only want
  the *result* frames in the reel.
- Prefer `[data-testid=…]` or `role=` selectors over text or nth-child; they
  survive a redesign.
- Add `"annotate": { "box": "…", "label": "…" }` only when a callout genuinely
  helps; three callouts in a 6-frame reel is enough.

### 4. Capture

```bash
node scripts/capture.mjs screenshots/steps.json --out docs/screenshots
```

The script prints one line per step plus a summary. It is idempotent: rerun
after any change to the step file. If a selector fails, it names the failing
step and saves a debug frame so you can see what the page actually looked like.

### 5. Cut the GIF to a budget

```bash
bash scripts/make_gif.sh docs/screenshots/README-demo.webm \
  docs/screenshots/README-demo.gif --width 1200 --fps 10 --max-bytes 2000000
```

`make_gif.sh` walks a quality ladder (fps → width → colour count) until the
output fits the budget and reports the ladder it took. If it cannot fit, it
exits 4 and tells you to shorten the reel — that is a signal to cut steps, not
to raise the cap.

Useful flags: `--start/--duration` to trim, `--palette fixed|dynamic`
(use `dynamic` for UI with large flat backgrounds — it beats a fixed palette on
text antialiasing), `--crop` to drop browser chrome or dead margins,
`--only-changed` to skip static sections.

For the sharpness ladder and the exact ffmpeg filters that keep text readable,
read [references/gif-quality.md](references/gif-quality.md).

### 6. Optimise the stills

```bash
bash scripts/optimize_images.sh docs/screenshots
```

Retina `deviceScaleFactor: 2` output is 2× oversized on disk. This halves the
pixel dimensions to a README-appropriate width, runs `pngquant` (or a documented
fallback) and reports before/after bytes. Screenshots live at ≤ 2× displayed
width; anything bigger is wasted bandwidth.

### 7. Verify like a reader

Do not trust the encoder's exit code.

```bash
node scripts/verify_media.py docs/screenshots
```

It checks every referenced media file exists, is non-trivial in size, is a real
GIF/MP4/WebM/PNG by magic bytes (not an HTML error page saved with the wrong
extension), reports GIF frame count, dimensions and load weight, and flags the
two classic silent failures: **single-frame GIFs** (nothing animates) and
**sub-240 px-high frames** (unreadable on GitHub's mobile layout).

Then actually look at the output — open the GIF and the first screenshot. A
GIF can pass every check and still be boring or show the wrong screen.

### 8. Wire it into the README

Poster-then-link pattern, so the README stays fast but the lossless version is
one click away:

```markdown
[![Product 60-second demo — dashboard, inventory, live file browser](docs/screenshots/README-demo.gif)](docs/screenshots/README-demo.webm)
```

Also add the reel as an asset on the GitHub release, where file limits are
lenient and the WebM plays inline.

## Failure modes and what they mean

| Symptom | Cause | Fix |
| --- | --- | --- |
| Blank or white frames | App not yet rendered / wrong port | Add `waitFor`, verify with curl first |
| GIF is one frame | Source had no motion, or `--only-changed` with a static UI | Remove `--only-changed`; ensure each navigation changes pixels |
| Text smears when animating | Palette quantisation on antialiasing | `--palette dynamic`, raise width before raising fps |
| GIF > 10 MB | Too many frames × too large | Cut steps, not quality; keep 6–10 states |
| Frames show `localhost` | Cookie/CSRF lost between contexts | Keep one `browserContext` for the whole reel (default) |
| Everything shifted right/left | Viewport vs device-scale confusion | Set both explicitly; do not mix `deviceScaleFactor` with `--scale` filters |
| Captured machine has no ffmpeg | Headless CI image | `--json` still emits frames; encode in CI or run `apt-get install ffmpeg` |

## Reference files

- [references/gif-quality.md](references/gif-quality.md) — ffmpeg palette
  pipeline, fps/width/colour trade-offs, the byte-budget math, when to give up
  on GIF and use `poster → link`.
- [references/step-file.md](references/step-file.md) — every step-file field,
  selector strategy, wait/settle semantics, secrets policy, auth patterns.
- [references/tooling.md](references/tooling.md) — install matrix for
  playwright/ffmpeg/pngquant on Debian, macOS, Windows; offline and CI notes.
