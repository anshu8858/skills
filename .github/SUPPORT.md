# Support

There is no support contract on a free, community-maintained project — but there
is a path to an answer, and knowing which door to knock on saves everyone time.

| Situation | Where to go |
| --- | --- |
| A script errors, or a check flags something clearly fine | [Bug report](https://github.com/anshu8858/skills/issues/new?template=bug.yml) |
| A capability these skills should have | [Discussion](https://github.com/anshu8858/skills/discussions) first, then a [feature request](https://github.com/anshu8858/skills/issues/new?template=feature.yml) |
| "How do I use this on my repo?" | [Discussions → Q&A](https://github.com/anshu8858/skills/discussions/categories/q-a) |
| A script that could delete, overwrite or leak something | [SECURITY.md](SECURITY.md) — private, never a public issue |

## What makes an issue answerable

- The commit you ran: `git rev-parse --short HEAD`.
- The **exact command** typed out, with its full output, not the last line.
- Your OS and the version of anything a script shells out to:
  `python3 -V && node -v && ffmpeg -version 2>&1 | head -1`.
- A minimised reproduction. For a false positive from a checker, paste the ~10
  lines of markdown that trigger it — a two-line fixture is enough, and it becomes
  the regression test.

`--json` exists on every script here so output can be pasted without reformatting.

## Responsiveness

Maintained in spare time; issues are usually triaged within a week. A PR with a
passing `--strict` run and one line on *why* does materially better than one
without. If you depend on these in CI, pin the commit rather than following `main`.
