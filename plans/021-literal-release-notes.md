# 021 Preserve backslashes in release notes

> Follow in order. Reviewer maintains the index. First run `git diff --stat 9c20bd3..HEAD -- scripts/update_changelog.py tests/test_update_changelog.py CHANGELOG.md`. Compare touched areas with the excerpts below. Earlier reviewed changes elsewhere in these files are expected.

## Status
P1 · S · LOW risk · bug · Depends on 020 · Planned at `9c20bd3`, 2026-12-13.

## Why and current state
At scripts/update_changelog.py:358–364 `UNRELEASED_SECTION + new_version_entry` is a regex replacement template. A literal backslash followed by d aborts generation and a backslash followed by t turns into a tab.

## Scope and Git workflow
Edit `scripts/update_changelog.py`, `tests/test_update_changelog.py` and add one brief Fixed bullet under Unreleased in `CHANGELOG.md`. Preserve earlier bullets. Match typed Python 3.11+, stdlib runtime and pytest conventions. Work on isolated `advisor/017-023-dateutils-fixes`, one imperative commit for this plan. No unrelated edits, dependencies, pushes, merges or releases.

## Steps and test plan
1. In the isolated checkout run `uv --no-config sync --locked --dev` once if needed. Run `export UV_NO_CONFIG=1 UV_NO_SYNC=1` in each shell, including for commit hooks, to avoid machine-specific lockfile updates. `uv run pytest -q tests/test_update_changelog.py` must pass before changes.
2. Use `_run_update_with_unreleased` and `_release_entry` as in tests/test_update_changelog.py:614–630. Verify exact raw backslashes in curated notes and generated subjects, including regex, path and numeric reference text. Check one refreshed Unreleased section and unchanged prior history. Run the same suite. Confirm the regression fails for the stated reason before changing production code.
3. Return the assembled replacement from a callable in the existing-section substitution, like `lambda match: ...` at scripts/update_changelog.py:371. Keep the pattern, count, flags, ordering, formatting and fallback behavior. Repeat the focused suite. All cases must pass.
4. Add the changelog bullet. Run `make check` for Ruff lint and format checks, changelog validation, ty, tests with 100% coverage and documentation. Expect exit 0. The reviewer runs `make build-check` once on the final stack for wheel smoke and Twine validation.

## Done criteria
- [x] Focused pytest and `make check` exit 0.
- [x] `git diff --check HEAD^ HEAD` is silent after commit and `git diff --name-only HEAD^ HEAD` lists only scoped files.

Approved in `4ff2c23` on 2026-12-13. The checks above refer to this commit and its parent.

## STOP conditions and maintenance
Stop on contradictory drift, out-of-scope requirements or two failed repair attempts. Never run release generation against the checkout for a test. Keep user text literal when changing substitutions.
