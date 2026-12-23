# Contributing to your-project

Thanks for reading this far. Short version: small PRs, a failing test first, and
run the same commands CI runs.

<!--
  Fill every `your-*`/example.com placeholder, then delete every HTML comment.
  The only section readers actually use is "Run the checks locally" — it must
  contain the exact commands CI runs, or local-green means nothing.
-->

## What we accept

- **Bug fixes** — open an issue first if it is not obvious what the right fix is.
- **Features** — open an issue and get a "yes, and here's how it would fit" before
  writing code. A PR is a review request, not a proposal.
- **Docs** — typos, broken links and unclear passages go straight to a PR; no
  issue needed.
- Currently refused: dependency upgrades that only satisfy a linter preference,
  and reformatting unrelated files in a functional PR (send it separately).

## Get oriented

- `README.md` — what it is and how to run it
- `docs/` — architecture, configuration, internals
- `SECURITY.md` — **not** the issue tracker for vulnerabilities

## Run the checks locally

```bash
# 1. install (paste the real commands)
cp .env.example .env
npm ci                       # or: pip install -e ".[dev]"

# 2. run it
npm run dev

# 3. the exact commands CI runs, in the same order
npm run lint
npm test
npm run build
```

If a step here is missing or wrong, that is a bug: open an issue or fix it in your
first PR.

## Workflow

1. Fork, then branch from `main`.
2. Add a test that fails for the right reason before the fix.
3. One logical change per PR. If the description needs an "and", split it.
4. Commit messages: imperative, says why (`fix: keep S3 multipart uploads under 5 GB`, not `update code`).
5. Push, open the PR, tick the checkboxes honestly — CI checks the same boxes.

<!-- Add a DCO/CLA line here *only* if you actually enforce one, and put it in the
     first five lines; buried legal requirements are the most common reviewer
     complaint about contributor guides. -->

## How a PR gets reviewed

An automated check runs within minutes. A human responds within ~3 working days.
If nobody replies after a week, comment once — silence is usually a notification
miss, not a rejection.

We merge with squash, so your commit messages become one message; write the PR
title as the commit you want in history.

## Style, in one paragraph

Follow the linter; where it is silent, match the surrounding file. New code needs
a reason to exist that is not "we might need it". Comments explain constraints
and surprises, never the syntax.
