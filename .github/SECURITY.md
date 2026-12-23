# Security Policy

This repository ships **executable scripts that agents run inside your
repositories**. That is the threat model, and it is worth stating plainly:
`repo-demo-capture` drives a browser against a local build and ffmpeg over your
files; `repo-launch-kit` fetches URLs to check badges and links, and copies
template files into a working tree.

## Supported versions

| Version | Supported          |
| ------- | ------------------ |
| latest  | :white_check_mark: |
| < latest| :x: (fix forward)  |

There is no release train yet: `main` is the release. Report against the commit
you ran, and say which.

## Reporting a vulnerability

**Do not open a public issue.** Skills get copied into other people's repos and
cached on their machines, so a fix needs lead time.

- GitHub private vulnerability report:
  <https://github.com/anshu8858/skills/security/advisories/new>
- Email: **kushawahaanshu8858@gmail.com** — state the file, the commit, and a
  minimal reproduction.

What happens next:

1. **Within 3 business days** — acknowledgement and a first severity read.
2. **Within 30 days** — a fix, or a candid status with a date.
3. A published advisory crediting you, unless you ask not to be named.

Good-faith research will not meet legal action or a report to your host.

## What counts (and does not)

In scope:

- A script deleting, overwriting or exfiltrating something the user did not ask
  for — including `install_templates.py` overwriting a real file.
- Path traversal: a step file, template name, or manifest entry that makes a
  script read or write outside the intended directory.
- Command injection through a filename, URL, or value interpolated into ffmpeg,
  shell, or `gh` invocations.
- A skill instructing an agent to take an irreversible action (force-push, submit
  a PR to a third party, tick a human-attestation box) without the operator's
  explicit decision.

Out of scope:

- Prompt-injection against an agent from content the *user* pointed it at.
- A curated list refusing an entry, or a list's own policy on AI-authored PRs.
- A script failing to install a missing dependency — that is a bug, and bugs are
  fine to open as ordinary issues.

## Design rules these scripts follow

- `install_templates.py` never overwrites an existing file; with `--force` it
  writes `NAME.new` so a human merges.
- `capture.mjs` reads its instructions from one committed JSON file and takes no
  arbitrary commands; `evaluate` steps exist and are visible in review.
- `make_gif.sh` writes exactly one output path; scratch files go to a `mktemp -d`
  that is removed on exit.
- Network use is limited to HTTP(S) GETs whose URL came from the document being
  checked — no credentials attached, no uploads.

If you find a case where a script breaks one of those promises, that is exactly
the report worth sending.
