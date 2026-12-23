#!/usr/bin/env python3
"""Lint README/doc markdown the way a reader and GitHub actually hit it.

  check_readme.py [PATH ...] [--root DIR] [--offline] [--json] [--strict]
                           [--max-chars N] [--allow-localhost]

PATHs are markdown files (default: README.md plus docs/*.md). Checks are the ones
whose failure a *reader* experiences: a link that 404s, an anchor that lands on
the top of the page, an `<img>` with no alt text, a table with a ragged row, a
README so long that GitHub stops rendering it.

Exit codes: 0 clean · 1 problems found (warnings count with --strict) · 2 bad usage
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from bisect import bisect_right
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_repo import anchor_matches, heading_slugs  # noqa: E402

MD_LINK = re.compile(r"(?<!\!)\[([^\]]*)\]\((<?[^)\s>]*>?)\s*(?:\"[^\"]*\"|'[^']*')?\)")
MD_REF = re.compile(r"^\s{0,3}\[([^\]]+)\]:\s+\S+")
IMAGE = re.compile(r"!\[([^\]]*)\]\((<?[^)\s>]*>?)\)")
HTML_IMG = re.compile(r"<img\b[^>]*>", re.I)
BADGE_URL = re.compile(r"https://img\.shields\.io/[^\s)\"]+")
FENCE = re.compile(r"^\s*(```|~~~)")
HEAD = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
TABLE_ROW = re.compile(r"^\s*\|.*\|\s*$")
BAD_ALT = {"", "image", "img", "logo", "screenshot", "picture", "photo", "alt", "icon"}
LINK_CACHE: dict[str, tuple[int | None, str]] = {}

GITHUB_MD_CHAR_CAP = 125_000       # markdown content cap
GITHUB_RENDER_BYTES = 500 * 1024   # only the first 500 KiB of a README is rendered


class Problem:
    def __init__(self, file: str, line: int, level: str, code: str, message: str, fix: str = ""):
        self.file, self.line, self.level, self.code, self.message, self.fix = (
            file, line, level, code, message, fix)

    def as_dict(self) -> dict:
        return {"file": self.file, "line": self.line, "level": self.level,
                "code": self.code, "message": self.message, "fix": self.fix}


def fetch(url: str, timeout: float = 12.0) -> tuple[int | None, str]:
    """Return (status, body) for a URL, or (None, reason) when it never answered.

    Results are cached because a README links the same repo twice, and a slow
    host must not be asked the same question 20 times. A network/HTTP-error
    answer is still an answer here: 301/302/403 all mean "the host replied".
    """
    if url in LINK_CACHE:
        return LINK_CACHE[url]
    req = urllib.request.Request(
        url, headers={"User-Agent": "check_readme.py (link checker)", "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            result = (int(resp.status), resp.read(64 * 1024).decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:          # 4xx/5xx: a real answer
        result = (int(exc.code), str(exc.reason))
    except Exception as exc:                        # DNS, TLS, timeout, ...
        result = (None, f"{type(exc).__name__}: {exc}")
    LINK_CACHE[url] = result
    return result


def pipe_count(line: str) -> int:
    r"""Table delimiters on a row. Only `\|` is exempt: GFM splits a cell on every
    other pipe, including ones inside code spans, so `|a|b|` in a cell is a bug."""
    return line.replace("\\|", "").count("|")


def split_target(target: str) -> tuple[str, str, str]:
    """`path#anchor` -> (path, anchor, path). Angle brackets are optional syntax."""
    raw = target.strip().strip("<>")
    if raw.startswith("<") and raw.endswith(">"):
        raw = raw[1:-1]
    frag = ""
    if "#" in raw:
        raw, frag = raw.split("#", 1)
    return raw, frag, raw


def prose_document(lines: list[str]) -> str:
    """The document with fences and code spans blanked, length and line count intact.

    Scanning this instead of the raw text is what keeps the checker honest about
    *documentation about markup*: `` `<img>` ``, `[a-z0-9-]` and '"coming soon" is
    an anti-pattern' are prose about syntax, not syntax to be evaluated. The
    length is preserved on purpose so an offset in the result is still an offset
    in the original file, which is how reported line numbers stay correct.
    """
    out: list[str] = []
    in_fence, fence = False, ""
    for line in lines:
        m = FENCE.match(line)
        if m:
            if not in_fence:
                in_fence, fence = True, m.group(1)
            elif line.strip().startswith(fence):
                in_fence, fence = False, ""
            out.append(" " * len(line))
            continue
        out.append(" " * len(line) if in_fence else line)
    text = "\n".join(out)
    # A code span may cross a newline (or a whole paragraph, if a backtick is
    # unmatched); cap the span so one typo cannot blank the rest of the file.
    text = re.sub(r"(?<![\\`])`[^`]{0,400}`", lambda m: " " * len(m.group(0)), text, flags=re.S)
    return text


def line_at(offsets: list[int], pos: int) -> int:
    """1-based line number for an offset, given the list of line start offsets."""
    return bisect_right(offsets, pos)


def check_file(path: Path, root: Path, args, problems: list[Problem]) -> None:
    rel = str(path.relative_to(root)) if path.is_relative_to(root) else str(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.split("\n")
    prose = prose_document(lines)
    offsets = [0]
    for line in prose.split("\n"):
        offsets.append(offsets[-1] + len(line) + 1)
    slugs = heading_slugs(text)

    if len(text) > args.max_chars:
        problems.append(Problem(rel, 1, "error", "over-char-cap",
                                f"{len(text):,} characters; GitHub caps issue/PR markdown at {GITHUB_MD_CHAR_CAP:,}",
                                "Move prose into docs/ and link it; the README is a landing page."))
    elif len(text) > GITHUB_MD_CHAR_CAP:
        problems.append(Problem(rel, 1, "warning", "near-char-cap",
                                f"{len(text):,} characters, approaching the {GITHUB_MD_CHAR_CAP:,} cap", ""))
    if path.name.lower().startswith("readme"):
        rendered = len(text.encode("utf-8"))
        if rendered > GITHUB_RENDER_BYTES:
            problems.append(Problem(rel, 1, "error", "past-render-budget",
                                    f"{rendered:,} bytes; GitHub renders only the first {GITHUB_RENDER_BYTES:,}",
                                    "Anything past 500 KiB is not folded, it is invisible. Trim or split."))

    declared_refs = {m.group(1).lower() for m in MD_REF.finditer(prose, re.M)}

    # --- checks that do not depend on line structure, over the whole document ---

    for m in HTML_IMG.finditer(prose):
        tag = m.group(0)
        if re.search(r"\balt\s*=", tag, re.I):
            continue
        problems.append(Problem(rel, line_at(offsets, m.start()), "error", "img-no-alt",
                                f"<img> without alt: {' '.join(tag.split())[:70]}",
                                'Add alt="...". Empty alt is only correct for a decorative image.'))

    for m in MD_LINK.finditer(prose):
        n = line_at(offsets, m.start())
        target = m.group(2)
        raw, frag, _ = split_target(target)
        if not raw and frag:
            if not anchor_matches(frag, slugs):
                problems.append(Problem(rel, n, "error", "anchor-broken",
                                        f"#{frag} does not exist in this file",
                                        "The heading changed; re-derive the anchor or add <a id=...>."))
            continue
        if raw.lower().startswith(("mailto:", "javascript:", "data:")):
            continue
        if not _link_ok(raw, rel, n, path, root, args, problems, frag):
            continue
        if BADGE_URL.fullmatch(raw):
            _check_badge(raw, rel, n, args, problems)

    for m in IMAGE.finditer(prose):
        n = line_at(offsets, m.start())
        alt, target = m.group(1).strip(), split_target(m.group(2))[0]
        if target:
            _link_ok(target, rel, n, path, root, args, problems)
        if alt.lower() in BAD_ALT:
            problems.append(Problem(rel, n, "warning", "weak-alt",
                                    f'image alt text is "{alt}"',
                                    "Alt text is the only thing a screen reader and a failed load have. Describe the frame."))

    for m in re.finditer(r"\[([^\]]+)\]\[([^\]]*)\]", prose):
        label = (m.group(2) or m.group(1)).lower()
        if label not in declared_refs:
            problems.append(Problem(rel, line_at(offsets, m.start()), "error", "undefined-ref",
                                    f"reference link [{m.group(1)}][{m.group(2) or m.group(1)}] has no definition",
                                    "Add `[label]: https://...` at the bottom, or use an inline link."))

    if path.name.lower().startswith("readme"):
        for m in re.finditer(r"^\s{0,3}#{1,6}[^\n]*coming[^\n]*soon[^\n]*$", prose, re.I | re.M):
            n = line_at(offsets, m.start())
            if "issues/" not in lines[n - 1]:
                problems.append(Problem(rel, n, "warning", "coming-soon-heading",
                                        "roadmap heading with no issue link",
                                        "Point each promise at a tracking issue, or delete the heading."))

    # --- line-structure checks, over the raw lines ---

    seen_headings: dict[str, int] = {}
    skipped: list[tuple[int, int, int]] = []
    prev_level = 0
    in_fence = False
    for n, raw_line in enumerate(lines, 1):
        if FENCE.match(raw_line):
            in_fence = not in_fence     # a ``` block's "# comments" are not headings
            continue
        if in_fence:
            continue
        if (h := HEAD.match(raw_line)):
            level, title = len(h.group(1)), h.group(2).strip()
            key = title.lower()
            if key in seen_headings:
                problems.append(Problem(rel, n, "warning", "duplicate-heading",
                                        f'heading "{title}" already used on line {seen_headings[key]}; anchors collide',
                                        "Rename one, or add an explicit <a id=\"...\"> to the second."))
            else:
                seen_headings[key] = n
            if level > prev_level + 1 and prev_level:
                skipped.append((n, prev_level, level))
            prev_level = level
            if not title:
                problems.append(Problem(rel, n, "warning", "empty-heading",
                                        "heading with no text", "Delete it."))

        if TABLE_ROW.match(raw_line) and n > 1 and not TABLE_ROW.match(lines[n - 2]):
            width, j, bad = pipe_count(raw_line), n, []
            while j < len(lines) and TABLE_ROW.match(lines[j]):
                if pipe_count(lines[j]) != width:
                    bad.append(j + 1)
                j += 1
            if bad:
                problems.append(Problem(rel, n, "warning", "table-ragged",
                                        f"table from line {n}: rows {bad} have a different column count",
                                        "Only `\\|` is safe inside a cell; a raw | splits the row."))


    if skipped:
        # One aggregated note: a doc with 40 skipped levels has one structural
        # problem, and 40 identical notes train people to ignore the report.
        problems.append(Problem(rel, skipped[0][0], "note", "heading-skipped",
                                f"{len(skipped)} heading level skips (e.g. h{skipped[0][2]} after h{skipped[0][1]} on line {skipped[0][0]})",
                                "Structure is how screen readers build the outline; add the missing level or use h2."))


def _link_ok(target: str, rel: str, n: int, path: Path, root: Path, args,
             problems: list[Problem], frag: str = "") -> bool:
    """Resolve one link target to a path or URL; report and return False if broken."""
    parsed = urllib.parse.urlparse(target)
    if parsed.scheme in ("http", "https"):
        if args.offline:
            return True
        if parsed.hostname in ("localhost", "127.0.0.1", "0.0.0.0") and not args.allow_localhost:
            problems.append(Problem(rel, n, "warning", "localhost-link",
                                    f"links to {target} which only exists on the author's machine",
                            "Replace with the deployed URL or a placeholder a reader can fill."))
            return False
        status, body = fetch(target)
        if status is None:
            problems.append(Problem(rel, n, "warning", "link-unreachable",
                                    f"{target} did not answer ({body[:60]})",
                                    "If the host is merely blocking bots, leave it; otherwise fix the URL."))
            return False
        if status == 429 or status >= 500:
            # Rate limits and server errors say nothing about the link. Failing
            # on them trains people to run the checker with --offline.
            problems.append(Problem(rel, n, "note", "link-unverifiable",
                                    f"HTTP {status} for {target}",
                                    "Could not verify right now; re-run later rather than editing the link."))
            return True
        if status == 403:
            # A refusal, not a 404. Registries and docs hosts block scripted
            # clients constantly; claiming the link is broken makes people delete
            # good links, so this stays a warning for a human to eyeball.
            problems.append(Problem(rel, n, "warning", "link-refused",
                                    f"HTTP 403 for {target} (blocked, not missing)",
                                    "Open it in a browser to confirm; many hosts refuse scripted clients."))
            return False
        if status >= 400:
            problems.append(Problem(rel, n, "error", "link-broken",
                                    f"HTTP {status} for {target}", "Update or remove the link."))
            return False
        if status in (301, 302, 303, 307, 308):
            problems.append(Problem(rel, n, "note", "link-redirect",
                                    f"{target} redirects", "Point straight at the final URL."))
        return True
    if parsed.scheme:
        return True

    # relative path
    dest = (path.parent / urllib.parse.unquote(target)).resolve()
    if not dest.exists():
        problems.append(Problem(rel, n, "error", "file-broken",
                                f'[{target}] does not exist' + (f" (resolved {dest})" if len(target) < 60 else ""),
                                "Broken link: the reader sees a GitHub 404. Fix the path or add the file."))
        return False
    if frag and dest.suffix.lower() in (".md", ".markdown") and dest.is_file():
        if not anchor_matches(frag, heading_slugs(dest.read_text(encoding="utf-8", errors="replace"))):
            problems.append(Problem(rel, n, "error", "anchor-broken",
                                    f'{target} has no matching heading',
                                    "The section was renamed; link the file or restore the heading."))
            return False
    if dest.is_dir() and not any((dest / name).exists() for name in ("index.md", "README.md", "readme.md")):
        problems.append(Problem(rel, n, "note", "dir-link",
                                f"{target} opens a directory listing on GitHub",
                                "Link a file; directory URLs are the ugliest click in a README."))
    return True


def _check_badge(url: str, rel: str, n: int, args, problems: list[Problem]) -> None:
    if args.offline:
        return
    probe = url.split("?")[0]
    if "/badge/" in probe:
        return                                            # static claim, nothing to fetch-decide
    probe = probe[:-4] + ".json" if probe.endswith("/") else probe + ".json"
    status, body = fetch(probe)
    if status is None or status >= 400:
        problems.append(Problem(rel, n, "error", "badge-dead",
                                f"badge endpoint returns {status} ({url[:80]})",
                                "Delete the badge or fix its owner/repo/workflow arguments."))
    elif re.search(r'"(?:value|message)"\s*:\s*"(?i:invalid|unknown|not found|not released|no builds|inaccessible)', body):
        problems.append(Problem(rel, n, "error", "badge-invalid",
                                f'badge renders "invalid" ({url[:80]})',
                                "A red/invalid badge is a public claim that is currently false."))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="check_readme.py", description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", default=None, help="markdown files (default: README.md + docs/*.md)")
    ap.add_argument("--root", default=".", help="repo root for relative reporting (default: cwd)")
    ap.add_argument("--offline", action="store_true", help="skip URL and badge fetches")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="warnings and notes fail the run")
    ap.add_argument("--max-chars", type=int, default=GITHUB_MD_CHAR_CAP)
    ap.add_argument("--allow-localhost", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if args.paths:
        files = [Path(p).resolve() for p in args.paths]
    else:
        files = sorted(p for p in root.glob("README*") if p.is_file())
        files += sorted((root / "docs").glob("*.md"))
    files = [f for f in files if f.is_file()]
    if not files:
        print("error: no markdown files found", file=sys.stderr)
        return 2

    problems: list[Problem] = []
    for f in files:
        try:
            check_file(f, root, args, problems)
        except OSError as exc:
            print(f"error: {f}: {exc}", file=sys.stderr)
            return 2

    # `[![alt](img)](target)` is matched by both the link and the image scan, so
    # the same problem can arrive twice. Report it once.
    unique, seen = [], set()
    for prob in problems:
        key = (prob.file, prob.line, prob.code, prob.message)
        if key not in seen:
            seen.add(key)
            unique.append(prob)
    problems = unique

    counts = {lvl: sum(1 for p in problems if p.level == lvl) for lvl in ("error", "warning", "note")}
    ok = counts["error"] == 0 and not (args.strict and (counts["warning"] or counts["note"]))

    if args.json:
        print(json.dumps({"files": [str(f) for f in files], "counts": counts, "ok": ok,
                          "problems": [p.as_dict() for p in problems]}, indent=2))
    else:
        print(f"\n  {len(files)} file(s) checked")
        order = {"error": 0, "warning": 1, "note": 2}
        for p in sorted(problems, key=lambda p: (order[p.level], p.file, p.line)):
            flag = {"error": "✗", "warning": "~", "note": "·"}[p.level]
            print(f"  {flag} {p.file}:{p.line} [{p.code}] {p.message}")
            if p.fix:
                print(f"      ↳ {p.fix}")
        print(f"\n  {counts['error']} error(s), {counts['warning']} warning(s), {counts['note']} note(s)"
              + ("  (offline: URLs not fetched)" if args.offline else ""))
        print(f"  {'PASS' if ok else 'PROBLEMS'}\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
