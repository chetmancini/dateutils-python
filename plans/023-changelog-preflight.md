# 023 Validate Unreleased notes before bumping versions

> Follow in order. Reviewer maintains the index. First run `git diff --stat 9c20bd3..HEAD -- scripts/update_changelog.py tests/test_update_changelog.py Makefile CHANGELOG.md`. Compare touched areas with the excerpts below. Earlier reviewed changes elsewhere in these files are expected.

## Status
P2 · S · LOW risk · dx · Depends on 021 · Planned at `9c20bd3`, 2026-12-13.

## Why and current state
At scripts/update_changelog.py:271–296 validation checks headings only. `curated = extract_unreleased_notes(content)` at line 301 rejects orphan notes only after `uv run bump-my-version bump $(1)` at Makefile:183. A failed release can leave changed metadata.

## Scope and Git workflow
Edit `scripts/update_changelog.py`, `tests/test_update_changelog.py`, `Makefile` and add one brief Fixed bullet under Unreleased in `CHANGELOG.md`. Preserve earlier bullets. Match typed Python 3.11+, stdlib runtime and pytest conventions. Work on isolated `advisor/017-023-dateutils-fixes`, one imperative commit for this plan. No unrelated edits, dependencies, pushes, merges or releases.

## Steps and test plan
1. In the isolated checkout run `uv --no-config sync --locked --dev` once if needed. Run `export UV_NO_CONFIG=1 UV_NO_SYNC=1` in each shell, including for commit hooks, to avoid machine-specific lockfile updates. `uv run pytest -q tests/test_update_changelog.py` must pass before changes.
2. Like tests/test_update_changelog.py:287–307 and :669–703, use `pytest.raises(ValueError, match=...)` for free text, orphan bullets and malformed subsection content through validation. Check legal continuation lines, placeholders, custom headings and historical prose. Test the actual preflight order with a safe fake if feasible. Run the same suite. Confirm the regression fails for the stated reason before changing production code.
3. Call extract_unreleased_notes after existing heading checks in validate_changelog_content. Invoke the validate-changelog Make target after the clean-tree guard and before any version mutation. Preserve legacy generation fallback and post-generation checks. Inspect the recipe statically. Never run a version target, even with make -n. Repeat the focused suite. All cases must pass.
4. Add the changelog bullet. Run `make check` for Ruff lint and format checks, changelog validation, ty, tests with 100% coverage and documentation. Expect exit 0. The reviewer runs `make build-check` once on the final stack for wheel smoke and Twine validation.

## Done criteria
- [x] Focused pytest and `make check` exit 0.
- [x] `git diff --check HEAD^ HEAD` is silent after commit and `git diff --name-only HEAD^ HEAD` lists only scoped files.

Approved in `a744460` on 2026-12-13. The checks above refer to this commit and its parent.

## STOP conditions and maintenance
Stop on contradictory drift, out-of-scope requirements or two failed repair attempts. Keep validation and generation on the same grammar. Never bump, tag, publish or edit historical notes. Preserve clean-tree guard and atomic push.
