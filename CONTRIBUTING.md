# Contributing

Short version: change the smallest thing, prove it with a command, and cite a
source for anything this repo asserts about a third party.

These skills are instructions an agent follows *inside other people's
repositories*. That raises the bar in one specific way: a wrong rule here is not a
wrong opinion, it is a wrong action taken on someone's project at full speed.
Everything below exists to make that hard to do by accident.

## What is worth a PR

- **A false positive from a checker** — the highest-value report. The template asks
  for a ~5 line fixture so it can become a regression test. A checker that cries
  wolf gets muted, and a muted checker is worse than no checker.
- **A verified fact** replacing something vague or quietly wrong. GitHub limits,
  shields endpoints, funding keys and list rules are all checkable, and several
  have already been corrected here: the topics cap is 20, `community_bridge` is
  retired, and shields.io has no GHCR badge.
- **A failure mode you actually hit**, with the fix as a script rather than prose.
- **A new skill** — read [docs/authoring.md](docs/authoring.md), then open a
  Discussion. A skill nobody invokes is a cost on every session's prompt.
- Docs, typos and clarity: straight to a PR, no issue needed.

Generally refused: formatting churn, dependency bumps that satisfy nothing, and
anything that automates a *claim* — stars you do not have, entries submitted to
lists that ban AI-authored PRs, or "coming soon" sections with no issue behind
them.

## Run the checks locally

Exactly what CI runs, in order:

```bash
git clone https://github.com/anshu8858/skills && cd skills
python3 --version          # 3.9+; nothing else is needed for validation

python3 scripts/validate_skills.py --strict
python3 skills/repo-launch-kit/scripts/check_readme.py README.md docs/*.md
python3 skills/repo-launch-kit/scripts/audit_repo.py . --json | tail -20
```

`validate_skills.py` also runs `--help` on every script from a temp directory, so
a script that only works from the repo root fails there. To exercise the
demo-capture scripts end to end you additionally need `ffmpeg`, and `node` 18+
with `npm i -D playwright && npx playwright install chromium` in whatever project
you are capturing.

## Workflow

1. Fork, branch from `main`, one logical change per branch.
2. For a checker change, write the failing fixture first and paste the before and
   after output in the PR.
3. Keep `SKILL.md` edits and `scripts/` edits in separate commits — a body rewrite
   that also changes a flag hides the part that breaks people.
4. Commit messages: imperative, and they say why.
   `fix(audit): treat pipes inside code spans as cell content`, not `update check`.
5. Open the PR and tick the checkboxes honestly. CI checks the same boxes.

## Ground rules the code follows

- **Never overwrite user data.** `install_templates.py` writes `NAME.new` rather
  than clobbering. Keep it that way.
- **Exit codes are an API.** `2` usage, `3` dependency missing, `4` goal
  unreachable. Do not overload `1` with two meanings.
- **A missing tool means a loud failure, not partial output:** exit 3 with the
  install command. A half-made GIF is worse than no GIF.
- **No Python image libraries.** Media parsing reads file headers, so all of this
  runs in a bare CI image.
- **Dependencies resolve from the target repo**, not globally.
- **Cite primary sources.** `docs/` names the page and the date it was checked.
  "Other READMEs do it" is not a source; a lot of them are wrong.

## Style, briefly

About 100 columns for Python and for prose in markdown. A comment states the
constraint that forced a choice (`# dither=none: error diffusion smears small
text`), never what the next line does. In markdown tables, `|` inside a cell must
be escaped as `\|` even inside a code span — `check_readme.py` will tell you.

## Reviews

A human responds within about a week, usually sooner on small verified PRs. Merge
is squash, so the PR title becomes the commit message; write it as the commit you
want in history. Contributor Covenant 2.1 applies — see
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
