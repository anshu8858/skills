#!/usr/bin/env python3
"""Audit a repository's public "launch surface" and score it.

Answers one question: if a stranger landed on this repo right now, would they
trust it enough to run it? Every check is mechanical and names the file that
needs to change, so "done" is a passing run, not a feeling.

  audit_repo.py [REPO] [--json] [--min-score N] [--fail-warnings]
                [--only ID,ID] [--skip ID,ID] [--offline]

Exit codes: 0 pass · 1 gates failed · 2 bad usage
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
MAX_README_LINES = 500          # beyond this, split into docs/
MAX_README_HERO_BADGES = 8
TYPICAL_SEED_HINTS = ("seed", "demo", "sample", "fixture", "example-data")


# --------------------------------------------------------------------------
# Result plumbing
# --------------------------------------------------------------------------
@dataclass
class Check:
    id: str
    title: str
    level: str                  # error | warning | note | pass
    detail: str
    fix: str = ""
    weight: int = 1
    group: str = "general"

    def as_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "level": self.level,
                "detail": self.detail, "fix": self.fix, "weight": self.weight, "group": self.group}


@dataclass
class Findings:
    items: list[Check] = field(default_factory=list)

    def add(self, cid: str, title: str, level: str, detail: str, fix: str = "",
            weight: int = 1, group: str = "general") -> None:
        self.items.append(Check(cid, title, level, detail, fix, weight, group))

    def ok(self, cid: str, title: str, detail: str, weight: int = 1, group: str = "general") -> None:
        self.add(cid, title, "pass", detail, "", weight, group)

    def count(self, level: str) -> int:
        return sum(1 for i in self.items if i.level == level)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def find_file(root: Path, names: list[str]) -> Path | None:
    """Case-insensitive search at root and in .github/ (GitHub accepts both)."""
    for name in names:
        for base in (root, root / ".github", root / "docs"):
            for candidate in (base / name, base / name.upper(), base / name.lower()):
                if candidate.is_file():
                    return candidate
    for path in sorted(root.glob(".github/*")):
        for name in names:
            if path.name.lower() == name.lower():
                return path
    return None


FENCED_BLOCK = re.compile(r"^(```|~~~).*?^\1.*$", re.M | re.S)


def _blank_fenced(match: re.Match) -> str:
    """Replace a fenced block with the same number of newlines, so a link's
    reported line number is still the real one after the block disappears."""
    return "\n" * match.group(0).count("\n")


def is_licence(name: str) -> bool:
    return bool(re.match(r"^(unlicence|licence|license)(\.(md|txt))?$", name, re.I))


def detect_spdx(root: Path) -> tuple[str | None, Path | None]:
    """Best-effort SPDX id from the LICENSE file or package metadata."""
    lic = next((p for p in sorted(root.iterdir()) if p.is_file() and is_licence(p.name)), None)
    text = read(lic).lower() if lic else ""
    table = {
        "GNU Affero General Public License v3": "AGPL-3.0",
        "GNU General Public License v3": "GPL-3.0",
        "GNU Lesser General Public License": "LGPL-3.0",
        "Apache License\n           Version 2": "Apache-2.0",
        "apache license, version 2.0": "Apache-2.0",
        "mit license": "MIT",
        "the mit license": "MIT",
        "bsd 3-clause": "BSD-3-Clause",
        "mozilla public license version 2": "MPL-2.0",
        "server side public license": "SSPL-1.0",
        "business source license": "BUSL-1.1",
        "elastic license 2.0": "Elastic-2.0",
        "unlicence": "Unlicense",
    }
    for needle, spdx in table.items():
        if needle in text:
            return spdx, lic
    pkg = root / "package.json"
    if pkg.is_file():
        match = re.search(r'"license"\s*:\s*"([^"]+)"', read(pkg))
        if match:
            return match.group(1), lic
    return (None, lic)


def anchor_matches(anchor: str, slugs: set[str]) -> bool:
    """True if a link could resolve.

    Anchors arrive percent-encoded in real markdown (that is how a browser writes
    an emoji anchor: #%EF%B8%8F-configuration), and is deliberately lenient on
    repeated hyphens: a false alarm is a warning a maintainer learns to ignore,
    which costs more than one missed break.
    """
    decoded = urllib.parse.unquote(anchor).lower()
    if decoded in slugs:
        return True

    def norm(v: str) -> str:
        return re.sub(r"-{2,}", "-", v).strip("-\ufe0f")

    needle = norm(decoded)
    return needle in {norm(s) for s in slugs}


def _slug_variants(title: str) -> set[str]:
    """Candidate anchors for one heading text, per GitHub's documented rules.

    GitHub: lowercase; spaces become hyphens; any other whitespace or
    punctuation is removed; markup is stripped leaving its contents; letters of
    any alphabet survive (Θ stays Θ). Emoji behave differently from punctuation —
    a pictograph collapses to whitespace, so "## 🚀 Quick Start" anchors as
    --quick-start while "Hello, World!" loses its comma to give hello-world.
    Both readings are returned so a link check never reports a false break.
    """
    import unicodedata

    title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title)      # [text](url) -> text
    # Emphasis is stripped to its contents, but ONLY when paired: an underscore
    # inside an identifier (snake_case, migration names) is a word character and
    # GitHub keeps it. "a _Helpful_ Section" -> "a Helpful Section", while
    # "on `2026_postgres_baseline`" keeps its underscores.
    title = re.sub(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", r"\2", title)
    title = re.sub(r"(?<![\w*])([*_])(?=\S)(.+?)(?<=\S)\1(?![\w*])", r"\2", title)
    title = title.lower()

    def build(pictograph: str) -> str:
        out = []
        for ch in title:
            cat = unicodedata.category(ch)
            if ch in (" ", "\t", "-"):
                out.append(ch)
            elif ch.isalnum() or ch == "_":          # any alphabet, incl. accents
                out.append(ch)
            elif cat == "Mn" and ch == "\ufe0f":
                # Text-presentation selectors (U+FE0F) survive GitHub's slugs, so
                # "## ⚙️ Configuration" anchors as <emoji>-configuration.
                out.append(ch)
            elif ord(ch) > 127 and cat in {"So", "Sk", "Cn", "Co"}:
                # Only non-ASCII symbols are pictographs. ASCII ` and ~ are
                # category Sk too, but they are markup and must simply vanish.
                out.append(pictograph)
            # Everything else (punctuation, symbols, stray markup) is deleted.
            # Underscores reach isalnum()==False but are word characters, so
            # they are kept explicitly to mirror GitHub\'s \w-based filter.
        slug = "".join(out).replace(" ", "-")
        return slug.strip("-") if pictograph == "" else slug

    # Observed GitHub output keeps the hyphens an emoji leaves behind
    # ("🚀 Quick Start" -> --quick-start), so the pictograph-as-gap reading is the
    # primary one; the deletion reading is kept as a fallback.
    return {v for v in (build("-"), build(" ")) if v}


def heading_slugs(text: str) -> set[str]:
    """Every anchor a reader could link to inside this markdown document."""
    slugs: set[str] = set()
    in_fence = False
    for line in text.split("\n"):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        # Explicit anchors are stable and are the recommended fix for emoji
        # headings: <a id="quick-start"></a> or <a name="quick-start"></a>.
        for explicit in re.findall(r"<a\s+(?:id|name)=\"([^\"]+)\"", line, re.I):
            slugs.add(explicit.lower())
        match = re.match(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if not match:
            continue
        slugs |= _slug_variants(match.group(2))
    return slugs


def fetch_status(url: str, timeout: float = 8.0) -> tuple[int | None, str]:
    request = urllib.request.Request(url, headers={"User-Agent": "repo-launch-kit/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (https from shields)
            body = response.read(4096).decode("utf-8", "replace")
            return response.status, body
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except Exception as exc:  # noqa: BLE001 - network is network
        return None, str(exc)


# --------------------------------------------------------------------------
# Checks, grouped
# --------------------------------------------------------------------------
def check_identity(root: Path, f: Findings) -> dict:
    readme = find_file(root, ["README.md", "readme.md", "README.rst", "README"])
    info: dict = {"readme": readme}
    if not readme:
        f.add("readme-missing", "README exists", "error", "No README at the repository root.",
              "Create README.md; start from assets/readme/README.template.md", 5, "hero")
        return info

    text = read(readme)
    lines = text.split("\n")
    info["text"] = text
    info["lines"] = lines
    f.ok("readme-missing", "README exists", f"{readme.relative_to(root)} ({len(lines)} lines)", 5, "hero")

    # Hero: first non-badge, non-shield sentence outside a div/img block.
    body_start = next((i for i, l in enumerate(lines) if l.strip() and not l.startswith(("<div", "<p", "<img", "<a", "[![", "![", "#", "|", "--"))), None)
    hero = lines[body_start].strip() if body_start is not None else ""
    if body_start is not None:
        for extra in lines[body_start + 1 : body_start + 4]:
            if extra.strip() and not extra.startswith(("<", "[!", "![")):
                hero += " " + extra.strip()
    if not hero:
        f.add("hero-missing", "One-sentence hero", "error",
              "No introductory sentence before the first section.",
              "Add one sentence naming what this is and who it is for.", 4, "hero")
    else:
        words = len(hero.split())
        vague = [w for w in ("powerful", "seamless", "revolutionary", "cutting-edge", "modern", "robust", "scalable solution") if w in hero.lower()]
        if words > 60:
            f.add("hero-verbose", "One-sentence hero", "warning",
                  f"Hero is {words} words: {hero[:90]}…", "Cut to one sentence under ~35 words.", 2, "hero")
        elif vague:
            f.add("hero-vague", "One-sentence hero", "warning",
                  f"Hero leads with adjectives a competitor could also use ({', '.join(vague)}): {hero[:90]}…",
                  "Say what it does and for whom; adjectives are not information.", 3, "hero")
        else:
            f.ok("hero-clear", "One-sentence hero", f'"{hero[:80]}{"…" if len(hero) > 80 else ""}"', 3, "hero")

    # Badge spam, measured before the first prose line.
    pre = "\n".join(lines[: max(0, (body_start if body_start is not None else 20))])
    badges = len(re.findall(r"!\[[^\]]*\]\([^)]*(?:img\.shields\.io|badge|badge\.badge)[^)]*\)", pre))
    if badges > MAX_README_HERO_BADGES:
        f.add("badge-spam", "Badge count", "warning", f"{badges} badges above the fold (>{MAX_README_HERO_BADGES}).",
              "Keep the 5 that a stranger acts on: license, release, CI, coverage, package.", 1, "hero")
    elif badges:
        f.ok("badge-count", "Badge count", f"{badges} badges above the fold", 1, "hero")

    # Anti-patterns.
    if re.search(r"^\s*#+\s*(.*\b(coming soon|road map|roadmap)\b.*)$", text, re.I | re.M):
        f.add("roadmap-section", 'No "coming soon" section', "warning",
              "README advertises unreleased work; readers discount everything else.",
              "Move to a milestone or issue link, or delete.", 2, "hero")
    if re.search(r"\b(world[- ]?class|best[- ]in[- ]class|game[- ]chang|unmatched|ultimate solution)\b", text, re.I):
        f.add("superlatives", "No unverifiable superlatives", "note",
              "Marketing superlatives present; open-source readers read them as a warning sign.",
              "Replace with a number or a link that proves it.", 1, "hero")

    # Quick start must exist and be near the top.
    m = re.search(r"^#{1,3}\s*(?:\S*\s*)?quick\s*start\b", text, re.I | re.M)
    if not m:
        f.add("quickstart-missing", "Quick start near top", "error",
              "No Quick Start heading; readers must hunt for how to run it.",
              "Add a Quick Start within the first ~60 lines with copy-pasteable commands.", 5, "hero")
    else:
        line_no = text[: m.start()].count("\n")
        if line_no > 130:
            f.add("quickstart-buried", "Quick start near top", "warning",
                  f"Quick Start is at line {line_no + 1}, after {line_no} lines of preamble.",
                  "Move it above the feature discussion.", 2, "hero")
        else:
            block = text[m.end(): m.end() + 2000]
            fenced = re.search(r"```[a-zA-Z0-9]*\n(.*?)```", block, re.S)
            if not fenced:
                f.add("quickstart-no-code", "Quick start has runnable code", "error",
                      "Quick Start has no fenced code block.", "Add the exact commands; prose is not a quick start.", 3, "hero")
            else:
                code = fenced.group(1)
                if len([l for l in code.split("\n") if l.strip()]) < 2:
                    f.add("quickstart-thin", "Quick start has runnable code", "warning",
                          "Quick Start code block is a single line; probably incomplete.",
                          "Show install, start and the URL or command to verify it worked.", 1, "hero")
                else:
                    f.ok("quickstart-ok", "Quick start runnable", f"at line {line_no + 1}, {len([l for l in code.split(chr(10)) if l.strip()])} commands", 3, "hero")

    # Hard platform limit: GitHub truncates a rendered README beyond 500 KiB.
    raw = readme.stat().st_size
    if raw > 500 * 1024:
        f.add("readme-truncated", "README renders without truncation", "error",
              f"{readme.name} is {raw / 1024:.0f} KiB; GitHub renders only the first 500 KiB and drops the rest silently.",
              "Split into docs/ (docs/README.md is linked from repo root) or shorten.", 4, "hero")
    elif raw > 350 * 1024:
        f.add("readme-near-cap", "README renders without truncation", "warning",
              f"{readme.name} is {raw / 1024:.0f} KiB, approaching GitHub's 500 KiB render limit.",
              "Move long sections to docs/ before the next addition crosses the line.", 1, "hero")

    # Length / split.
    if len(lines) > MAX_README_LINES:
        f.add("readme-too-long", "README length", "warning",
              f"{len(lines)} lines; the whole product story rarely needs that many.",
              "Move configuration, architecture and deployment detail to docs/ and link.", 1, "hero")
    return info


def check_meta(root: Path, f: Findings, info: dict) -> None:
    spdx, lic_path = detect_spdx(root)
    if not lic_path:
        f.add("license-missing", "LICENSE file", "error",
              "No LICENSE at the root. Without one, default copyright applies and adopters cannot legally use it.",
              "Add the full licence text; AGPL-3.0 or MIT are the usual choices for self-hosted tools.", 5, "trust")
    else:
        if spdx is None:
            f.add("license-unknown", "LICENSE file", "warning",
                  f"{lic_path.name} exists but its licence could not be identified.",
                  "Ensure the standard licence text is unmodified so scanners recognise it.", 2, "trust")
        elif "no liability" not in read(lic_path).lower() and len(read(lic_path)) < 1000:
            f.add("license-stub", "LICENSE file", "error",
                  f"{lic_path.name} is only {len(read(lic_path))} bytes — a stub, not a licence.",
                  "Paste the canonical full text.", 4, "trust")
        else:
            f.ok("license-present", "LICENSE file", f"{lic_path.name} → {spdx}", 3, "trust")

    readme = info.get("text", "")
    declared = set(re.findall(r"(?:license|licence)\]?\s*(?:\([^)]*\))?\s*:?\s*\*{0,2}([A-Za-z0-9.\-]+)", readme, re.I))
    declared |= set(re.findall(r"([AGPL|GPL|LGPL|MIT|Apache|BSD|MPL|BUSL|SSPL][\w.\-]*)", " ".join(
        l for l in readme.split("\n") if re.search(r"licen[cs]e", l, re.I))))
    if spdx and declared:
        norm = spdx.lower().replace("-", "")
        hits = {d.lower().replace("-", "") for d in declared if len(d) > 2}
        if not any(norm.startswith(h) or h.startswith(norm) or norm.split(".")[0] in h for h in hits):
            f.add("license-mismatch", "README agrees with LICENSE", "error",
                  f"README implies {sorted(declared)[:3]} but LICENSE reads as {spdx}.",
                  "Reconcile them; a mismatch is a legal trap for adopters.", 3, "trust")
        else:
            f.ok("license-consistent", "README agrees with LICENSE", spdx, 2, "trust")

    # Contribution / support / security files.
    for cid, names, title, level, weight, why in (
        ("contrib-missing", ["CONTRIBUTING.md", "CONTRIBUTING"], "CONTRIBUTING exists", "warning", 3,
         "Contributors must know how to build, test and send a patch."),
        ("security-missing", ["SECURITY.md", "SECURITY"], "SECURITY exists", "error", 4,
         "A self-hosted tool that stores credentials needs a private disclosure path."),
        ("support-missing", ["SUPPORT.md", "SUPPORT"], "SUPPORT exists", "note", 1,
         "Tells users where to ask questions instead of opening a bug."),
        ("coc-missing", ["CODE_OF_CONDUCT.md", "CODE_OF_CONDUCT"], "CODE_OF_CONDUCT exists", "note", 1,
         "Required by some curated lists and by the CNCF/opensource guides."),
    ):
        path = find_file(root, names)
        if not path:
            f.add(cid, title, level, f"No {'/'.join(names)}. {why}",
                  "Copy assets/templates/ and tailor it — generic boilerplate is worse than none.", weight, "trust")
            continue
        text = read(path)
        f.ok(cid, title, f"{path.relative_to(root)} ({len(text.splitlines())} lines)", weight, "trust")
        if cid == "security-missing":
            if not re.search(r"(mailto:|hackerone|tidelift|github\.com/.*/security/advisories|private contact)", text, re.I):
                f.add("security-no-channel", "SECURITY gives a private intake channel", "error",
                      "SECURITY.md exists but names no way to report a vulnerability privately.",
                      "Add an email address or a GitHub private-vulnerability-report link.", 3, "trust")
            elif not re.search(r"\b(\d{1,2})\s*(business\s*)?days?\b|\b\d{1,2}h\b", text, re.I):
                f.add("security-no-sla", "SECURITY states response timings", "warning",
                      "SECURITY.md promises no response window.",
                      "State when a reporter hears back (e.g. acknowledged in 3 business days).", 1, "trust")
            else:
                f.ok("security-actionable", "SECURITY is actionable", "channel + timings present", 2, "trust")
        if cid == "contrib-missing" and not re.search(r"(test|lint|build)", text, re.I):
            f.add("contrib-no-verify", "CONTRIBUTING explains how to verify", "warning",
                  "CONTRIBUTING does not mention how to build, lint or test.",
                  "Give the exact commands; untested PRs cost the maintainer more than they add.", 1, "trust")

    # FUNDING.yml.
    funding = root / ".github" / "FUNDING.yml"
    if not funding.is_file():
        alt = root / "FUNDING.yml"
        funding = alt if alt.is_file() else None  # type: ignore[assignment]
    if not funding or not funding.is_file():
        f.add("funding-missing", "FUNDING.yml", "warning",
              "No .github/FUNDING.yml, so no Sponsor button and no visible support path.",
              "Add one; keep only channels you will actually use.", 2, "trust")
    else:
        text = read(funding)
        keys = re.findall(r"^([a-z_]+):\s*(.+)?", text, re.M)
        live = [(k, (v or "").strip()) for k, v in keys if (v or "").strip() and not (v or "").lstrip().startswith("#")]
        dead = [(k, v) for k, v in keys if not (v or "").strip() or (v or "").lstrip().startswith("#")]
        if not live:
            f.add("funding-empty", "FUNDING.yml", "note",
                  f"{funding.relative_to(root)} is a template with every entry commented out (safe: no dead links).",
                  "Fill in at least one real channel before launching, or delete the file.", 1, "trust")
        else:
            f.ok("funding-present", "FUNDING.yml", f"{len(live)} live channel(s): {', '.join(k for k, _ in live)}", 2, "trust")
        for key, value in live:
            for url in re.findall(r"https?://[^\s,\]'\"]+", value):
                if "example.com" in url or url.rstrip("/").endswith(("your-", "CHANGE_ME", "todo")):
                    f.add("funding-placeholder", "FUNDING.yml has no placeholders", "error",
                          f"{key}: {url} is a placeholder.", "Point it at a real page or remove the key.", 2, "trust")
        if dead and not live:
            pass

    # Repo metadata via gh, if available and not offline.
    if not os.environ.get("LAUNCHKIT_OFFLINE") and shutil_which("gh"):
        meta = gh_meta(root)
        if meta is None:
            f.add("meta-unreadable", "Repo description / topics", "note",
                  "Could not read repo metadata (no gh auth or not a GitHub remote).",
                  "Set the About description and up to 25 topics in repo settings.", 1, "trust")
        else:
            desc = (meta.get("description") or "").strip()
            if len(desc) < 20:
                f.add("gh-description", "GitHub About description", "error",
                      f"Remote description is {desc!r} — it is the first thing search and social shares show.",
                      "gh repo edit --description \"…\" matching the README hero.", 2, "trust")
            elif len(desc) > 250:
                f.add("gh-description-long", "GitHub About description length", "warning",
                      f"Description is {len(desc)} chars; curated lists cap it at 250 and search truncates earlier.",
                      "Aim for 40-160 chars, one sentence, no links.", 1, "trust")
            else:
                f.ok("gh-description", "GitHub About description", f"{len(desc)} chars", 2, "trust")
            topics = meta.get("repositoryTopics") or []
            names = [t.get("name", "") for t in topics if isinstance(t, dict)]
            bad = [t for t in names if not re.fullmatch(r"[a-z0-9]([a-z0-9-]{0,48}[a-z0-9])?", t or "")]
            if bad:
                f.add("gh-topic-format", "Topic names are valid", "warning",
                      f"Invalid topic(s) {bad[:4]}: must be lowercase alphanumerics/hyphens, <=50 chars.",
                      "gh repo edit topic names must match ^[a-z0-9][a-z0-9-]*$", 1, "trust")
            if len(names) > 20:
                f.add("gh-topic-cap", "Topic count within 20", "warning",
                      f"{len(names)} topics; GitHub accepts no more than 20 and extras are dropped.",
                      "Keep the 20 most-searched.", 1, "trust")
            if len(names) < 3:
                f.add("gh-topics", "GitHub topics", "warning",
                      f"Only {len(names)} topic(s): {names}. Topics drive discovery (up to 20 are honoured).",
                      "Add the words users search: self-hosted, plus the domain and stack.", 1, "trust")
            else:
                f.ok("gh-topics", "GitHub topics", f"{len(names)} topics", 1, "trust")
            if meta.get("hasIssuesDisabled"):
                f.add("gh-issues", "Issues enabled", "warning", "Issues are disabled; contributions have nowhere to start.",
                      "gh repo edit --enable-issues", 1, "trust")


def shutil_which(name: str) -> str | None:
    from shutil import which
    return which(name)


def gh_meta(root: Path) -> dict | None:
    try:
        out = subprocess.run(  # noqa: S603
            ["gh", "repo", "view", "--json", "description,repositoryTopics,hasIssuesDisabled,licenseInfo,homepageUrl"],
            cwd=root, capture_output=True, text=True, timeout=25,
        )
        if out.returncode != 0:
            return None
        return json.loads(out.stdout)
    except Exception:  # noqa: BLE001
        return None


def check_templates(root: Path, f: Findings) -> None:
    gh = root / ".github"
    kinds = {"ISSUE_TEMPLATE", "PULL_REQUEST_TEMPLATE"}
    tpl = [p for p in gh.glob("*") if any(p.name.upper().startswith(k) for k in kinds)] if gh.is_dir() else []
    has_issue_forms = (gh / "ISSUE_TEMPLATE").is_dir() and any((gh / "ISSUE_TEMPLATE").glob("*.yml"))
    has_issue_md = (gh / "ISSUE_TEMPLATE").is_dir() and any((gh / "ISSUE_TEMPLATE").glob("*.md"))
    if not tpl and not (gh / "PULL_REQUEST_TEMPLATE.md").is_file():
        f.add("pr-template-missing", "Pull request template", "warning",
              "No PULL_REQUEST_TEMPLATE, so every PR arrives with no checklist.",
              "Add .github/PULL_REQUEST_TEMPLATE.md (assets/templates has one).", 1, "contribute")
    else:
        f.ok("pr-template", "Pull request template", "present", 1, "contribute")

    config_yml = (gh / "ISSUE_TEMPLATE" / "config.yml") if gh.is_dir() else None
    if config_yml and config_yml.is_file():
        cfg = read(config_yml)
        problems = []
        if not re.search(r"^blank_issues_enabled:\s*(true|false)\s*(#.*)?$", cfg, re.M):
            problems.append("blank_issues_enabled missing or not a boolean")
        for block in re.findall(r"^\s*-\s+name:\s*(.+)$", cfg, re.M):
            tail = cfg[cfg.index(block):]
            if not re.search(r"^\s*url:\s*https?://", tail[:400], re.M):
                problems.append(f"contact link {block.strip()!r} has no url")
        if problems:
            f.add("issue-config-invalid", "ISSUE_TEMPLATE/config.yml valid", "warning", "; ".join(problems),
                  "config.yml needs blank_issues_enabled and contact_links with name/url/about.", 1, "contribute")
        else:
            f.ok("issue-config", "ISSUE_TEMPLATE/config.yml valid",
                 "blank_issues_enabled + contact links with URLs", 1, "contribute")

    if not has_issue_forms and not has_issue_md:
        f.add("issue-templates-missing", "Issue templates", "warning",
              "No issue templates; expect unstructured reports and duplicate feature asks.",
              "Add .github/ISSUE_TEMPLATE/*.yml issue forms (bug, feature, question).", 2, "contribute")
    elif has_issue_forms:
        forms = list((gh / "ISSUE_TEMPLATE").glob("*.yml")) + list((gh / "ISSUE_TEMPLATE").glob("*.yaml"))
        broken = []
        forms = [f for f in forms if f.name.lower() != "config.yml"]
        for form in forms:
            text = read(form)
            for required in ("name", "description"):
                if not re.search(rf"^{required}:", text, re.M):
                    broken.append(f"{form.name}: missing '{required}'")
            if not re.search(r"^body:", text, re.M):
                broken.append(f"{form.name}: no body blocks")
            # A form whose only markdown is prose with no input collects nothing.
            if not re.search(r"type:\s*(input|textarea|dropdown|checkboxes)", text):
                broken.append(f"{form.name}: collects no user input")
        if broken:
            f.add("issue-form-invalid", "Issue forms are valid", "error", "; ".join(broken),
                  "Each form needs name, description and at least one body input block.", 2, "contribute")
        else:
            extra = " + config.yml contact links" if (gh / "ISSUE_TEMPLATE" / "config.yml").is_file() else ""
            f.ok("issue-forms", "Issue forms", f"{len(forms)} form(s) with input blocks{extra}", 2, "contribute")
    else:
        f.ok("issue-templates", "Issue templates (markdown style)", "present", 1, "contribute")

    if (gh / "dependabot.yml").is_file():
        f.ok("dependabot", "Dependency updates automated", ".github/dependabot.yml present", 1, "trust")
    else:
        f.add("dependabot-missing", "Dependency updates automated", "note",
              "No dependabot/renovate config; dependency drift is a security story adopters ask about.",
              "Add .github/dependabot.yml for the ecosystems you use.", 1, "trust")

    # CI present and green-ish at the surface.
    workflows = list((root / ".github" / "workflows").glob("*.yml")) if (root / ".github" / "workflows").is_dir() else []
    if not workflows:
        f.add("ci-missing", "CI workflow", "warning", "No GitHub Actions workflows.",
              "At minimum: lint, test, build on push and PR.", 3, "trust")
    else:
        names = [w.name for w in workflows]
        f.ok("ci-present", "CI workflow", f"{len(names)} workflow(s): {', '.join(names[:4])}", 2, "trust")
        if not re.search(r"\b(push|pull_request)\b", "\n".join(read(w) for w in workflows)):
            f.add("ci-not-triggered", "CI triggers on push/PR", "warning",
                  "No workflow triggers on push or pull_request.", "Add `on: [push, pull_request]`.", 1, "trust")


def check_media(root: Path, f: Findings, info: dict) -> None:
    text = info.get("text", "")
    if not text:
        return
    refs = [r for r in re.findall(r"!\[[^\]]*\]\(([^)\s]+)", text) if not r.startswith(("http://", "https://", "data:"))]
    readme = info.get("readme") or root / "README.md"
    missing = [r for r in dict.fromkeys(refs) if not (readme.parent / r).exists()]
    if missing:
        f.add("media-missing", "Embedded media resolves", "error",
              f"README references {', '.join(missing[:5])} which do not exist.",
              "Commit the file or remove the reference; a broken hero image is a broken launch.", 3, "media")
    else:
        f.ok("media-resolves", "Embedded media resolves", f"{len(set(refs))} local asset(s)", 1, "media")

    local = [r for r in set(refs) if (readme.parent / r).exists()]
    gifs = [r for r in local if r.lower().endswith(".gif")]
    stills = [r for r in local if r.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]
    if not local:
        f.add("no-visuals", "README shows the product", "error",
              "README has no images at all. For a UI product this is the single biggest conversion loss.",
              "Run the repo-demo-capture skill: one hero screenshot plus a demo GIF.", 4, "media")
        return
    if not gifs and stills:
        f.add("no-motion", "README has motion", "warning",
              "Only still screenshots; a 20-second reel answers questions six captions cannot.",
              "Add a demo GIF (repo-demo-capture: capture.mjs then make_gif.sh).", 2, "media")
    total = 0
    for ref in local:
        size = (readme.parent / ref).stat().st_size
        total += size
        if size > 10 * 1024 * 1024:
            f.add("media-github-cap", "Media under GitHub's 10MB image cap", "error",
                  f"{ref} is {size / 1e6:.1f} MB; GitHub refuses images and GIFs over 10MB in markdown.",
                  "make_gif.sh --max-bytes, or ship the video as a release asset and link it.", 3, "media")
        if ref.lower().endswith(".gif") and size > 5_000_000:
            f.add("gif-heavy", "GIFs inside README budget", "error",
                  f"{ref} is {size / 1e6:.1f} MB. GitHub will load it on every README view.",
                  "Re-encode with make_gif.sh --max-bytes 2000000, or link a WebM from a smaller GIF.", 2, "media")
    if total > 12_000_000:  # 12MB of README media is ~3 render-blocking GIFs
        f.add("media-total-heavy", "README media weight", "warning",
              f"Local media totals {total / 1e6:.1f} MB; README readers pay this on every load.",
              "Optimise stills (optimize_images.sh) and keep one GIF, not four.", 1, "media")
    else:
        f.ok("media-weight", "README media weight", f"{total / 1e6:.1f} MB across {len(local)} file(s)", 1, "media")


def check_links_anchors(root: Path, f: Findings, offline: bool) -> None:
    # Templates and README skeletons under assets/ are meant to be copied into
    # someone else's repo: their links point at paths that do not exist *here*,
    # which is correct, not broken.
    def skip(path: Path) -> bool:
        parts = set(path.parts)
        if {"node_modules", ".git", "vendor"} & parts:
            return True
        return "assets" in parts and ("templates" in parts or "readme" in parts)

    docs = [p for p in root.rglob("*.md") if not skip(p)]
    broken_local: list[str] = []
    broken_anchors: list[str] = []
    bad_relative_style: list[str] = []
    for doc in docs:
        text = read(doc)
        # Example snippets inside ``` fences are illustrations of someone else's
        # tree; link-checking them turns every skill doc into a wall of errors.
        text = FENCED_BLOCK.sub(_blank_fenced, text)
        slugs = heading_slugs(text)
        own: dict[Path, set[str]] = {}
        for target, anchor in re.findall(r"\]\((?!https?:)([^)#\s]+)(?:#([^)\s]+))?\)", text):
            if target.startswith(("mailto:", "#")) or target == "":
                continue
            # Intra-document anchor only.
            if not target and anchor:
                if not anchor_matches(anchor, slugs):
                    broken_anchors.append(f"{doc.relative_to(root)}: #{anchor}")
                continue
            resolved = (doc.parent / target).resolve()
            if not resolved.exists():
                broken_local.append(f"{doc.relative_to(root)} → {target}")
                continue
            if anchor and resolved.suffix == ".md":
                other = own.get(resolved)
                if other is None:
                    other = heading_slugs(read(resolved))
                    own[resolved] = other
                if not anchor_matches(anchor, other):
                    broken_anchors.append(f"{doc.relative_to(root)} → {target}#{anchor}")
        if re.search(r"\]\(/(?!/)", text):
            bad_relative_style.append(str(doc.relative_to(root)))
    if broken_local:
        f.add("links-broken", "Internal links resolve", "error",
              f"{len(broken_local)} broken: {'; '.join(broken_local[:6])}",
              "Fix paths; docs/ links that 404 read as an abandoned project.", 3, "docs")
    else:
        f.ok("links-ok", "Internal links resolve", f"{len(docs)} markdown file(s) scanned", 2, "docs")
    if broken_anchors:
        f.add("anchors-broken", "Heading anchors resolve", "error",
              f"{len(broken_anchors)} dangling anchors (emoji headings are the usual cause): {'; '.join(broken_anchors[:5])}",
              "Match GitHub's slug rule: emoji/punctuation removed, spaces to hyphens, lowercase.", 2, "docs")
    else:
        f.ok("anchors-ok", "Heading anchors resolve", "all intra-doc anchors found", 1, "docs")
    if bad_relative_style:
        f.add("links-root-relative", "Markdown links are relative", "warning",
              f"{', '.join(bad_relative_style[:4])} use root-relative links (/docs/x.md), which break on git.sr, Gitea, forks in subpaths.",
              "Use paths relative to the file.", 1, "docs")

    if offline:
        f.add("external-offline", "External links checked", "note", "--offline: external URLs not fetched.",
              "Re-run without --offline before launching.", 1, "docs")
        return
    text = read(root / "README.md") if (root / "README.md").is_file() else ""
    urls = [u for u in dict.fromkeys(re.findall(r"https?://[^\s<>)\]\"']+", text))]
    shields = [u for u in urls if "img.shields.io" in u]
    failing = []
    for url in shields[:12]:
        status, body = fetch_status(url.replace("__", "-").replace("&colorB=", "&colorB="))
        if status != 200 or ('"status":"failing"' in body or '"status":"unknown"' in body):
            failing.append(f"{url.split('/')[-1][:46]} → {status or 'unreachable'}")
    if shields and failing:
        f.add("badges-failing", "Badges resolve green", "error",
              f"{len(failing)}/{len(shields)} shields endpoint(s) are not passing: {'; '.join(failing[:4])}",
              "Fix the URL (workflow path, repo slug) or delete the badge.", 3, "docs")
    elif shields:
        f.ok("badges-green", "Badges resolve green", f"{len(shields)} endpoint(s) checked", 2, "docs")

    placeholders = [u for u in urls if re.search(r"(your-|YOUR_|CHANGE_ME|example\.com|todo\.local|<|\{\{)", u)]
    if placeholders:
        f.add("placeholder-links", "No template placeholders left", "error",
              f"Unreplaced links: {', '.join(placeholders[:4])}", "Replace with real URLs.", 2, "docs")


def check_docs(root: Path, f: Findings, info: dict) -> None:
    docs_dir = root / "docs"
    text = info.get("text", "")
    if docs_dir.is_dir():
        md = list(docs_dir.rglob("*.md"))
        if md:
            f.ok("docs-dir", "docs/ exists", f"{len(md)} page(s)", 1, "docs")
            index = next((p for p in md if p.name.lower() in ("index.md", "readme.md")), None)
            if not index:
                f.add("docs-index", "docs index page", "warning",
                      "docs/ has no index or README, so readers cannot see the map.",
                      "Add docs/README.md listing each page and who needs it.", 1, "docs")
            linked = set(re.findall(r"docs/([\w./\-]+\.md)", text))
            orphan = [p.relative_to(docs_dir).as_posix() for p in md
                      if p.relative_to(docs_dir).as_posix() not in linked
                      and p.read_text(encoding="utf-8", errors="replace").count("](docs/") == 0][:6]
            if len(orphan) > 3:
                f.add("docs-orphans", "docs linked from README", "warning",
                      f"{len(orphan)} docs pages are not linked from the README: {', '.join(orphan[:4])}…",
                      "Link the ones that matter from a Documentation section.", 1, "docs")
            else:
                f.ok("docs-linked", "docs linked from README", f"{len(linked)} linked", 1, "docs")
    else:
        f.add("docs-dir-missing", "docs/ exists", "note",
              "No docs/ directory; everything lives in the README.",
              "Fine while small. Split when the README passes ~500 lines.", 1, "docs")

    changelog = find_file(root, ["CHANGELOG.md", "CHANGELOG"])
    if changelog:
        cl = read(changelog)
        versions = re.findall(r"^##\s*\[?(\d+\.\d+\.\d+)\]?", cl, re.M)
        if not versions:
            f.add("changelog-unstructured", "CHANGELOG is structured", "warning",
                  "CHANGELOG has no '## [x.y.z]' headings; release tooling and readers cannot parse it.",
                  "Adopt Keep a Changelog headings.", 1, "trust")
        else:
            f.ok("changelog-present", "CHANGELOG structured", f"latest {versions[0]}, {len(versions)} releases", 2, "trust")
            dates = re.findall(r"##\s*\[?\d+\.\d+\.\d+\]?\s*[—–-]+\s*(\d{4}-\d{2}-\d{2})", cl)
            if len(dates) < len(versions):
                f.add("changelog-no-dates", "CHANGELOG entries are dated", "warning",
                      f"{len(versions) - len(dates)} release section(s) have no date.",
                      "Add — YYYY-MM-DD after the version.", 1, "trust")
    else:
        f.add("changelog-missing", "CHANGELOG exists", "warning",
              "No CHANGELOG; users cannot tell what changed before upgrading.",
              "Add CHANGELOG.md in Keep a Changelog format.", 2, "trust")

    cfg = find_file(root, [".env.example", ".env.sample", ".env.template", "config.example.yaml"])
    if cfg:
        f.ok("env-example", "Configuration example committed", cfg.name, 2, "contribute")
    elif (root / "docker-compose.yml").is_file() or (root / "compose.yaml").is_file():
        f.add("env-example-missing", "Configuration example committed", "warning",
              "The compose file needs environment variables but no .env.example exists.",
              "Commit .env.example with every variable and a comment; secrets stay out.", 2, "contribute")

    compose = next((p for p in (root / "docker-compose.yml", root / "docker-compose.yaml", root / "compose.yaml", root / "compose.yml") if p.is_file()), None)
    if compose:
        text_c = read(compose)
        pinned = len(re.findall(r"image:\s*\S+:\S+", text_c))
        unpinned = len(re.findall(r"image:\s*[\w./-]+\s*$", text_c, re.M)) + len(re.findall(r"image:\s*\S+:(latest|\$)", text_c))
        if unpinned and pinned == 0:
            f.add("compose-unpinned", "Compose images pinned", "warning",
                  "Every base image is :latest or unpinned; a rebuild months later will not be reproducible.",
                  "Pin the tag (or digest) of each image.", 1, "contribute")
        elif unpinned:
            f.ok("compose-mostly-pinned", "Compose images pinned", f"{pinned} pinned, {unpinned} not", 1, "contribute")
        else:
            f.ok("compose-pinned", "Compose images pinned", f"{pinned} pinned image(s)", 1, "contribute")

    if find_file(root, ["Dockerfile", "docker/Dockerfile"]):
        f.ok("dockerfile", "Containerised", "Dockerfile present", 1, "contribute")


def check_comparison(root: Path, f: Findings, info: dict) -> None:
    """Judge comparison tables: are the verdicts sourced, and is the table fair?

    Only tables with a header row, an immediate |---| separator AND a verdict
    column (✅/❌/⚠) are treated as comparisons. "Which backend does what"
    internals tables have no claim to substantiate, so flagging them would train
    maintainers to ignore this check.
    """
    text = info.get("text", "")
    docs_dir = root / "docs"
    candidates = {"README.md": text}
    if docs_dir.is_dir():
        for doc in docs_dir.glob("*.md"):
            candidates[str(doc.relative_to(root))] = read(doc)

    sep = re.compile(r"^\s*\|?[\s:|-]+\|\s*$")
    tables: list[tuple[str, int, list[str], list[str]]] = []
    for name, body in candidates.items():
        body_lines = body.split("\n")
        for i, line in enumerate(body_lines):
            if not re.match(r"^\s*\|.*\|\s*$", line) or line.count("|") < 4:
                continue
            if i + 1 >= len(body_lines) or not sep.match(body_lines[i + 1]):
                continue                                   # not a header row
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 3:
                continue
            if not re.search(r"feature|capabilit|support|compare|versus|\bvs\b", line, re.I):
                continue
            tables.append((name, i + 1, cells, body_lines[i : i + 30]))

    if not tables:
        f.add("no-comparison", "Honest comparison exists", "warning",
              "No comparison table for what a reader is choosing between.",
              "Add one with a source per verdict (references/comparison-tables.md), or docs/why-<name>.md.",
              1, "docs")
        return

    verdict_tables = [t for t in tables if re.search(r"[✅❌⚠]", "\n".join(t[3]))]
    if not verdict_tables:
        f.ok("comparison-fair", "Comparison is sourced and fair",
             f"{len(tables)} descriptive table(s); no verdict columns to substantiate", 1, "docs")
        return

    problems: list[str] = []
    for name, line_no, _cells, block in verdict_tables:
        body = "\n".join(block)
        sourced = re.search(r"\[\^\d+|https?://|accessed|as of|checked|\bsince\s+v?\d|\bv\d+\.\d+", body, re.I)
        if not sourced:
            problems.append(f"{name}:{line_no} — verdicts with no source or date behind them")
        rival_credit = re.search(r"\|[^|\n]*(stronger|better at|more mature|best in|deeper|richer)[^|\n]*\|", body, re.I)
        if not rival_credit and sum(1 for ln in block if "❌" in ln) > 3:
            problems.append(f"{name}:{line_no} — the competitor never wins a single row")

    if problems:
        f.add("comparison-bias", "Comparison is sourced and fair", "warning", "; ".join(problems[:3]),
              "Date the table, cite competitor docs per row, and say where a rival is stronger.", 2, "docs")
    else:
        f.ok("comparison-fair", "Comparison is sourced and fair",
             f"{len(verdict_tables)} verdict table(s): {', '.join(t[0] for t in verdict_tables[:3])}", 2, "docs")




def check_version_release(root: Path, f: Findings) -> None:
    pkg = root / "package.json"
    versions: dict[str, str] = {}
    if pkg.is_file():
        try:
            data = json.loads(read(pkg))
            if data.get("version"):
                versions["package.json"] = data["version"]
        except json.JSONDecodeError:
            f.add("packagejson-invalid", "package.json parses", "error", "package.json is not valid JSON.", "Fix it.", 3, "release")
    for candidate in root.glob("*/package.json"):
        try:
            v = json.loads(read(candidate)).get("version")
            if v:
                versions[str(candidate.parent)] = v
        except json.JSONDecodeError:
            pass
    if versions:
        distinct = set(versions.values())
        if len(distinct) > 1:
            f.add("version-drift", "Workspace versions agree", "warning",
                  f"Versions differ: {versions}. A release tag that matches no package confuses installers.",
                  "Bump every workspace package in one release commit.", 1, "release")
        else:
            f.ok("version-consistent", "Workspace versions agree", f"{next(iter(distinct))} across {len(versions)} package(s)", 1, "release")

    proc = None
    if shutil_which("git") and (root / ".git").exists():
        try:
            proc = subprocess.run(  # noqa: S603
                ["git", "-C", str(root), "tag", "--sort=-creatordate", "--format=%(refname:short)\t%(creatordate:iso)"],
                capture_output=True, text=True, timeout=20,
            )
        except Exception:  # noqa: BLE001
            proc = None
    if proc and proc.returncode == 0 and proc.stdout.strip():
        tags = [l.split("\t")[0] for l in proc.stdout.strip().split("\n") if l.strip()]
        vtags = [t for t in tags if re.match(r"^v?\d+\.\d+\.\d+$", t)]
        if not vtags:
            f.add("no-version-tags", "Version tags exist", "warning",
                  "No semver tags, so no 'latest release' badge and no pinned installs.",
                  "Cut a release: bump versions, CHANGELOG, `git tag -a vX.Y.Z`.", 2, "release")
        else:
            latest = next((t for t in tags if re.match(r"^v?\d+\.\d+\.\d+$", t)), None)
            if versions and latest and latest.lstrip("v") not in versions.values():
                f.add("tag-version-mismatch", "Latest tag matches package versions", "error",
                      f"Newest tag {latest} is not present in {versions}. The badge and the code disagree.",
                      "Either tag the current versions or state which is authoritative.", 2, "release")
            else:
                f.ok("tag-latest", "Latest version tag", f"{latest} ({len(vtags)} tags)", 2, "release")
    elif versions:
        f.add("tags-unreadable", "Version tags", "note", "Could not list git tags.",
              "Tag releases so installs can be pinned.", 1, "release")


def score(f: Findings) -> tuple[int, dict]:
    """Weighted score: 100 minus the penalty of everything that is not passing."""
    earned = sum(i.weight for i in f.items if i.level in ("pass",))
    possible = sum(i.weight for i in f.items if i.level in ("pass", "error", "warning", "note"))
    penalty = sum(
        i.weight * {"error": 1.0, "warning": 0.45, "note": 0.15}[i.level]
        for i in f.items if i.level in ("error", "warning", "note")
    )
    base = (earned / possible * 100) if possible else 0
    value = max(0, min(100, round(base - penalty * 2.2)))
    gate = {
        "errors": f.count("error"),
        "warnings": f.count("warning"),
        "notes": f.count("note"),
        "passing": f.count("pass"),
    }
    return value, gate


# --------------------------------------------------------------------------
def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="audit_repo.py", description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", nargs="?", default=".", help="repository root (default: cwd)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--min-score", type=int, default=0, help="fail if the score is below N")
    ap.add_argument("--fail-warnings", action="store_true", help="treat warnings as failures")
    ap.add_argument("--only", default="", help="run only these top-level groups: hero,trust,contribute,media,docs,release")
    ap.add_argument("--offline", action="store_true", help="skip network checks")
    ap.add_argument("--sort", choices=["severity", "group"], default="group")
    args = ap.parse_args(argv)

    root = Path(args.repo).resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2

    f = Findings()
    info = check_identity(root, f)
    check_meta(root, f, info)
    check_templates(root, f)
    if args.offline:
        os.environ["LAUNCHKIT_OFFLINE"] = "1"
    check_media(root, f, info)
    check_links_anchors(root, f, args.offline)
    check_docs(root, f, info)
    check_comparison(root, f, info)
    check_version_release(root, f)

    groups = {g.strip() for g in args.only.split(",") if g.strip()}
    if groups:
        f.items = [i for i in f.items if i.group in groups or i.level == "pass" and False]

    order = {"error": 0, "warning": 1, "note": 2, "pass": 3}
    if args.sort == "severity":
        f.items.sort(key=lambda i: (order[i.level], -i.weight))
    else:
        f.items.sort(key=lambda i: (["hero", "trust", "contribute", "media", "docs", "release"].index(i.group), order[i.level]))

    value, gates = score(f)
    failed = gates["errors"] > 0 or (args.fail_warnings and gates["warnings"] > 0) or value < args.min_score

    if args.json:
        print(json.dumps({"repo": str(root), "score": value, "gates": gates, "ok": not failed,
                          "checks": [i.as_dict() for i in f.items]}, indent=2))
    else:
        print(f"\n  {root.name} — launch readiness {value}/100")
        print(f"  {gates['errors']} error(s), {gates['warnings']} warning(s), {gates['notes']} note(s), {gates['passing']} passing\n")
        current = None
        for item in f.items:
            if item.group != current:
                current = item.group
                print(f"  ── {current} " + "─" * max(0, 60 - len(current)))
            flag = {"error": "✗", "warning": "~", "note": "·", "pass": "✓"}[item.level]
            print(f"   {flag} [{item.weight}] {item.title}: {item.detail}")
            if item.level != "pass" and item.fix:
                print(f"       ↳ {item.fix}")
        print(f"\n  {'PASS' if not failed else 'NOT READY'}: score {value}/100"
              + (f", minimum {args.min_score}" if args.min_score else "") + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
