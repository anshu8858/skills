# Comparison tables that survive being read carefully

A comparison table is the most-shared part of a README and the fastest way to
lose all credibility. It is allowed only if you can defend every cell in public,
today, with a link.

## The sourcing rule

Every verdict must be traceable to something a reader can open, and the footnote
must be reachable in one click:

```markdown
| | **RackMap** | NetBox | Snipe-IT |
|---|---|---|---|
| Runs with one `docker compose up` | ✅ | ❌<sup>1</sup> | ❌<sup>2</sup> |
| Backup to S3 **and** SSH | ✅ | ❌ | ❌ |

[^1]: Their docs describe a multi-service stack (external Postgres, Redis,
      workers; NetBox features, accessed 2026-12-22).
[^2]: Requires PHP + MySQL/MariaDB + cron, and the docs do not offer a
      single-container install (Snipe-IT install guide, accessed 2026-12-22).
```

Rules:

1. **Cite the competitor's own docs**, not your reading of a Reddit thread.
2. **Date every external claim.** Competitors ship; an undated "❌" becomes a lie
   silently. Re-check cells quarterly, or delete the table.
3. **Compare features, not motives.** "No telemetry" is checkable; "respects your
   privacy" is not.
4. **Include the row where you lose.** A table with no ❌ in your column is
   advertising. If nothing real is worse about your project, write prose instead.
5. **Name comparable things only.** NetBox is an IPAM/DCIM, not "a rack map";
   comparing against a category-of-one project is the tell.
6. Prefer **three columns total** (you + two). Beyond that it is a spreadsheet
   nobody reads on a phone.

## What the audit checks

`comparison-bias` fires when a table exists whose header row looks like a
comparison (a header row, an immediate `|---|` separator, and verdict glyphs
✅ ❌ ⚠) and the cell ratio is implausible — e.g. all-green for you, all-red for
others. It deliberately ignores internal tables (`docs/files.md`-style "| | local
| s3 | ssh |" support matrices) because those describe your own features rather
than another project.

## When to move it out of the README

Put the table in `docs/why-<project>.md` and keep the README to two sentences and
a link when:

- it needs more than four footnotes,
- more than three competitors,
- or the claims need legal nuance.

Kept short and inline, it does real work: it intercepts the reader who is
already evaluating NetBox. Moved to `docs/`, it stays maintainable. The audit
accepts either location (`docs/why-*.md` counts).

## Alternatives that are usually better

| Instead of | Do this |
|---|---|
| 8-row feature grid vs 3 rivals | one paragraph: "if you need X, use Y — we are for Z" |
| "Faster than X" | a benchmark script committed in `bench/` plus the output and machine specs |
| "Easier to install" | your install command printed next to theirs, copied from their docs |
| "Active project" | the CHANGELOG and `last commit` badge |
| Star-count flexing | delete it; it says nothing about fitness for the reader's job |

## The final test

Read the table as the *maintainer of the other project*. If your first reaction
is "that cell is unfair, and I could post a screenshot of it", rewrite the cell —
because someone will.
