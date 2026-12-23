# Branding: logo, dark mode, social preview

Keep this whole area small. A project needs three assets and no more:

| Asset | Where | Spec |
|---|---|---|
| Favicon/logo (optional in README) | `docs/branding/logo.svg` | square SVG or 512 px PNG; ≤50 KB |
| Social preview | GitHub settings (not the README) | **1280×640**, ≤1 MB |
| Hero visual | `docs/media/` | see [badges.md](badges.md) and the demo-capture skill |

## Logo in the README

`<img>` works in GitHub markdown; event handlers (`onclick`) are stripped, so
never expect interactivity. Width is set with the `width` attribute, not CSS.

```markdown
<img src="docs/branding/logo.svg" alt="ProjectName" width="72">
```

### Light/dark

`<picture>` is supported in GitHub markdown (added 2025-03), which is the clean
way and supersedes the `#gh-light-mode-only` / `#gh-dark-mode-only` `<img>` +
`<picture>`-less trick:

```markdown
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/branding/logo-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/branding/logo-light.svg">
  <img src="docs/branding/logo-light.svg" alt="ProjectName" width="72">
</picture>
```

Keep the `<img>` fallback: it is what non-GitHub renderers (npm, docs sites,
readme.com, the VS Code preview) show. Prefer a single logo with transparent
background and a colour that works on both, and only ship two variants when the
single one is genuinely unreadable on one background.

Do **not** put the logo above the hero sentence in a way that pushes the one-line
description below the fold. Logo, then badges, then the sentence the reader needs.

## Social preview

Settings → General → *Social preview image* → Edit → upload **1280×640**. GitHub
serves this as the link card for the repo when no Open Graph image exists, so it
is the image people see in Slack, X, and Discord. It is a *settings* asset: do
not reference it from the README, and verify the file is ≤1 MB before upload
(`verify_media.py` checks this).

Recipe from assets you already captured:

```bash
python3 ../../repo-demo-capture/scripts/capture.mjs docs/screenshots/steps.json --step hero
python3 ../../repo-demo-capture/scripts/optimize_images.sh docs/branding --max-width 1280 --in-place
python3 ../../repo-demo-capture/scripts/dimensions.py docs/branding/social-preview.png   # must print "1280 640"
```

Compose it as: product name (large), one clause of the hero sentence, real
screenshot occupying the right two-thirds, license/registry marks at most two.
Then check it at 320 px wide — if the name is unreadable, the design is wrong.

## What to skip

- Animated logo GIFs (they fight the hero GIF for attention).
- A `brand/` directory of 40 files nobody opens; three files, one directory.
- Font downloads vendored into the repo for a README that cannot use them.
- Colour palettes in markdown with no token file behind them — if the palette is
  real, it lives in the code, and docs/branding should link to that source.
