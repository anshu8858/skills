# Badge reference

## Rules that decide everything

1. **A badge is a claim with a URL behind it.** If a badge says "CI" it must be
   green *right now* on the default branch. `audit_repo.py` `badges-failing`
   fetches each shields endpoint; a red badge is an error, not a warning.
2. **Three to six badges, in one row.** More than ~6 is noise (`badge-spam`),
   and a wall of twelve is the single most reliable "this is an AI-written
   README" tell.
3. **Order = what a stranger cares about:** build → release → license →
   support/docs → registry/dependency. Not alphabetical, not by ego.
4. **No badge for something you cannot influence.** No "100% covered" without CI
   computing it, no "sponsored by" without money moving.

## Syntax (shields.io)

Static:

```markdown
![Label](https://img.shields.io/badge/label-value-COLOR?style=flat-square&logo=slug)
```

- `COLOR`: hex without `#`, or a named shade (`blue`, `brightgreen`,
  `orange`, `9cf`). Pick *one* colour family; a rainbow badge row looks
  like a coupon clip.
- In `/badge/LABEL-VALUE` the delimiters must be escaped: `-` → `--`,
  `_` → `_-`, space → `_`. So `local s3 / ssh` becomes
  `badge/local%20s3%20%2F%20ssh-supported-blue`.
- `style=for-the-badge` is loud; `flat-square` is quiet. Match the README.

Dynamic/endpoint (GitHub-hosted, no token needed for public repos):

```markdown
![release](https://img.shields.io/github/v/release/owner/repo?style=flat-square&color=blue)
![build](https://img.shields.io/github/actions/workflow/status/owner/repo/ci.yml?branch=main&style=flat-square&label=CI)
![license](https://img.shields.io/github/license/owner/repo?style=flat-square)
![issues](https://img.shields.io/github/issues/owner/repo?style=flat-square)
![last commit](https://img.shields.io/github/last-commit/owner/repo?style=flat-square)
![downloads](https://img.shields.io/npm/dm/package?style=flat-square)
![docker pulls](https://img.shields.io/docker/pulls/user/image?style=flat-square)
![codeql](https://img.shields.io/github/actions/workflow/status/owner/repo/codeql.yml?branch=main&label=CodeQL&style=flat-square)
```

Dark-mode-friendly logos: add `logo=<slug>&logoColor=white` (simple-icons slugs).
Prefer shields' own GitHub badges over third-party mirrors — a badge whose host
dies is a broken claim you do not notice until a reader posts a screenshot.

## Endpoints that do **not** exist (checked, do not invent them)

| Wanted | Reality | Replacement |
|---|---|---|
| GHCR pull count badge | **shields.io has no GitHub Container Registry badge** | state the registry path in prose, or badge the GitHub Release download count |
| "Awesome" badge without being listed | possible to forge, is a lie | only after the PR merges |
| Star-history badge | exists but requires a third-party chart service | usually not worth the dependency |
| "AI-generated" or "GPT-written" | n/a | never needed |

Verify any endpoint you are unsure of before shipping it:

```bash
curl -sS "https://img.shields.io/github/v/release/owner/repo.json" | head -c 200
```

`{"name":"release","value":"1.8.0","color":"blue"}` means it works. HTTP 404 or
`"invalid"` means delete the badge, do not keep a grey one as a "maybe".

## Social preview (the badge that is not a badge)

Settings → General → *Social preview image*: **1280×640**, ≤1 MB. GitHub renders
this for link cards when no Open Graph image is present, so this is the image
that actually appears on Twitter/X, Slack, and Discord for a GitHub link.

Build it from the real screenshot, not a mockup:

```bash
python3 ../repo-demo-capture/scripts/optimize_images.sh docs/branding --max-width 1280 --in-place
python3 ../repo-demo-capture/scripts/dimensions.py docs/branding/social-preview.png   # 1280 640
```

Legible at 320 px wide or it is decoration: product name big, one line of text
max, no paragraph. Keep the real asset in `docs/branding/` and never reference it
from the README body (it is for GitHub's settings page only).

## Logo / wordmark in the README

`<img>` is allowed in GitHub markdown (`onclick` and friends are stripped).
`<picture>` is supported (since March 2025), which supersedes the old
`#gh-light-mode-only` / `#gh-dark-mode-only` CSS trick — see
[branding.md](branding.md).
