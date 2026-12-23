## What changed

<!-- One or two sentences: what can an agent do after this that it could not before? -->

## Why

<!-- Closes #. If there is no issue, one line on what prompted it. A skill change
     without a "why" becomes a rule nobody can defend six months later. -->

## Verification

Run these in the repository root; they are exactly what CI runs.

- [ ] `python3 scripts/validate_skills.py --strict` passes
- [ ] `python3 skills/repo-launch-kit/scripts/check_readme.py README.md docs/*.md` passes
- [ ] I ran the changed script on a real repo (not only `--help`) and read its output
- [ ] For a checker change: a fixture that fails before the fix and passes after
- [ ] For a false positive fixed: the ~10 line snippet that triggered it, pasted below

## Facts cited

<!-- Skills assert things about external services: GitHub's size limits, shields.io
     endpoints, curated-list rules. For each claim touched, name the primary source
     read and when. "Other READMEs do it" is not a source. -->

- Source:
- Accessed:

## Checklist

- [ ] `SKILL.md` body still under 500 lines; long material moved to `references/`
- [ ] Frontmatter uses only the six legal keys; `name` still matches the directory
- [ ] New/changed script has `--help`, mode 755, and distinct exit codes
- [ ] No absolute local paths, no machine-specific assumptions, no secrets or real hostnames
- [ ] Every example command runs verbatim from inside the skill directory
