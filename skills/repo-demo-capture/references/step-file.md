# The step file

`capture.mjs` reads one JSON file. It is deliberately *not* a JavaScript file: a
data file can be validated without a browser (`--dry-run`), diffed in review,
and re-run months later by someone who was not there.

## Top level

| Key | Default | Notes |
|---|---|---|
| `baseUrl` | — | Prefix for every `goto`. Override on the CLI with `--base-url`. |
| `viewport` | `{1440,900}` | `{width, height}`. Keep the aspect ratio of the frame you want in the README. |
| `deviceScaleFactor` | `2` | 2 gives crisp text; shrink afterwards with `optimize_images.sh` rather than capturing at 1. |
| `colorScheme` | — | `light` \| `dark`. Pick the one your README's background is closest to. |
| `locale` / `timezoneId` | — | Set these or dates/currency differ between machines and the capture is not reproducible. |
| `timeout` | `15000` | Per-action default. |
| `headers` | — | Extra HTTP headers for every request (auth headers, `X-Forwarded-*`). |
| `video` | — | `{out, width, height}`. Presence of this key turns on Playwright video recording. |
| `steps` | — | Non-empty array. See below. |

Nothing else is accepted at top level; unknown keys are a hard error (`exit 2`),
because a silently-typo'd key is a screenshot you thought you had.

## Steps

Steps run in order in one browser context. Every step may carry:

- `name` — used by `--step NAME` and in `--json` output. Give the ones you care about a name.
- `comment` — documentation only, ignored at runtime. Use it to record *why* a frame exists.
- `repeat` — integer ≥1; repeats the rest of that step object that many times. Useful for "click add four times" table filling.

Navigation and input (values are Playwright selectors unless noted):

`goto` · `click` · `dblclick` · `hover` · `fill` (map of selector → text) ·
`type` (selector, text, `delay`) · `press` (keyboard combo, e.g. `Control+k`) ·
`select` (selector → option value) · `check` / `uncheck` · `scrollIntoView` ·
`scrollTo` (`"top"` | `"bottom"` | `900`) · `viewport` (`{width,height}` mid-run).

Waiting:

`waitForSelector` · `waitFor` (`"networkidle"` or milliseconds) · `waitForUrl`
(glob, e.g. `**/dashboard`) · `settle` (extra milliseconds after the wait — for
animations) · `sleep` (unconditional pause; prefer `settle`/waits, and never use
`sleep` as your only synchronisation).

Assertions — these are the difference between a demo and a lie:

- `expectSelector` — fails the run if the selector is not visible.
- `expectText` — `{"selector": ..., "text": ...}`; fails if the text is absent.

Put one after each thing the step claims to have done. Without it, a form that
silently fails validation still produces a beautiful screenshot of an empty
table, and you ship it.

Escape hatches, in order of preference:

1. `evaluate` — a JS expression evaluated in the page. Use it to click a button
   with no selector, or to trigger the app's *own* code path.
2. `screenshot` with `caption` — the caption goes into `--json` output so you can
   write the README alt text from the run log instead of from memory.
3. `annotate` — array of `{selector, text, position}`. Overlay boxes are injected
   as DOM, so they are part of the screenshot and of the video.

`screenshot` takes a filename base (extension added). Screenshots land in
`--out DIR` (default `screenshots/`).

## Patterns worth copying

**Seed through the product, not the database.** If the app has an "add" button,
click it `repeat: 6` times. Database seeding hides bugs and produces data the
product could never have produced.

**One frame per idea, in reading order.** Number the files `01-`, `02-` so the
directory listing *is* the README order.

**End on the wide shot.** A `viewport` change plus `scrollTo: "top"` plus
`screenshot` at the end gives you the image for the top of the README; everything
before it is a detail shot.

**Video is the byproduct.** With `video` set, the run produces `demo-raw.webm`
which `make_gif.sh` turns into the GIF. Never hand-animate a GIF.

## Failure behaviour

When a step throws, the driver writes `DEBUG-failure.png` and `DEBUG-failure.txt`
(page URL, console errors, the failed step) before exiting `1`. Read those before
touching the step file — 90% of the time the selector moved or the app did not
get seeded.

```bash
node scripts/capture.mjs screenshots/steps.json --dry-run   # no browser, checks shape + reachability of files
node scripts/capture.mjs screenshots/steps.json --step 03   # iterate on one step
node scripts/capture.mjs screenshots/steps.json --headed    # watch it happen
node scripts/capture.mjs screenshots/steps.json --json      # machine-readable for CI
```

`exit 3` means Playwright is not installed: `npm i -D playwright && npx playwright install chromium`.
