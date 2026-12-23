<!--
README TEMPLATE — an annotated skeleton, not a form to complete.

Delete every section your project does not need. Deleting sections is the
normal outcome: a README that fills all eleven boxes reads like a brochure.
Keep: hero + demo + quick start + licence note. Everything else must earn its
place. HTML comments must not survive into the committed file.

Ordering principle: the reader has 20 seconds and is deciding whether to run
this on their machine. Answer that first, then justify, then explain.
-->

<!-- Line 1: wordmark optional, ≤72px tall, alt text required. If a logo pushes
     the hero sentence below the fold, drop the logo. -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/branding/logo-dark.svg">
  <img src="docs/branding/logo-light.svg" alt="ProjectName" width="72">
</picture>

<!-- Badges: 3–6 max, all verified live before commit. Order = build, release,
     licence, registry, support. See references/badges.md for the recipes and for
     endpoints that do NOT exist (there is no GHCR pull-count badge). -->
[![CI](https://img.shields.io/github/actions/workflow/status/OWNER/REPO/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/OWNER/REPO/actions/workflows/ci.yml)
[![release](https://img.shields.io/github/v/release/OWNER/REPO?style=flat-square)](https://github.com/OWNER/REPO/releases/latest)
[![license](https://img.shields.io/github/license/OWNER/REPO?style=flat-square)](LICENSE)

<!-- HERO SENTENCE. One sentence, ≤160 characters, states what the software does
     for whom. Test: if it could sit on a competitor's README, rewrite it.
     "Self-hosted DCIM for homelabs and small server rooms" — good.
     "A powerful, modern, scalable solution for infrastructure" — delete. -->

**ProjectName** does X for people who need Y, without Z.

<!-- DEMO. One animated GIF under 5 MB OR one screenshot under ~150 KB.
     Alt text describes the frame, not the word "screenshot". Frame 1 must make
     sense alone (Safari shows only frame 1). If you need >30 s of demo, use a
     release-hosted WebM behind a poster image; GitHub caps markdown images at
     10 MB and does not render <video>. -->

![A job list showing a nightly backup scheduled at 03:00 with its last run green](docs/media/demo.gif)

<!-- WHY IT EXISTS. Up to ~120 words, only if the one-line hero does not settle
     it. State the problem you actually hit and what you refused to accept in the
     alternatives. Do NOT write "born out of a hackathon", "in today's fast-paced
     world", or a history of your evenings. -->

## Why

## Quick start

<!-- Must run from a clean machine, as written, with copy-paste. Show the single
     lowest-friction path first (one command, or one compose file), then say what
     you should see. If it needs 6 steps, the first one must still do something
     real. Every prerequisite belongs here, not in docs/. -->

```bash
docker compose up -d
# open http://localhost:8080 — you should see the dashboard
```

Prefer `curl | sh`? Say why it is safe, or don't offer it.

### Requirements

- OS/arch, runtime version, memory, and anything that must exist first (a bucket,
  a token, a port being free). List failure modes: "if you see ECONNREFUSED, ...".

## Configuration

Do not paste every option. Show the two or three people change, then link:
[docs/CONFIGURATION.md](docs/CONFIGURATION.md). Commit an `env.example` and link it.

## How it works

Only if the reader's trust depends on it (backups, security, data flow). A single
diagram beats 400 words. Deep detail goes in `docs/architecture.md`.

## Comparison

Optional, and only with every cell sourced to the competitor's own docs plus an
access date. Include at least one row you lose. Rules:
[references/comparison-tables.md](references/comparison-tables.md). If it needs
more than four footnotes, it belongs in `docs/why-project.md`.

## Docs

- [Configuration](docs/CONFIGURATION.md) · [API](docs/api.md) · [Troubleshooting](docs/troubleshooting.md)
- [CHANGELOG.md](CHANGELOG.md) — what changed, by release

<!-- A docs INDEX. Unlinked docs are invisible docs; the auditor flags orphans. -->

## Development

One paragraph and one command list: install, run, test. Link CONTRIBUTING.md for
the rest. Do not duplicate the contributor guide here.

## Support

Where to ask questions (Discussions/Matrix/Slack), and that issues are for bugs
and features. See [SUPPORT.md](.github/SUPPORT.md).

## Licence

One line, and it must match the LICENSE file and the badge:

> Released under the MIT Licence. See [LICENSE](LICENSE).

<!-- Deliberately NOT in this template, because they rot fastest and readers
     skip them: a "Roadmap" with no issue links, "Acknowledgements" paragraphs,
     "Why choose us" prose, a star-request banner, and a badge wall. -->
