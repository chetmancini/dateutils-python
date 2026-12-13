# 017 Bound period generators to integer endpoints

> Follow in order. Reviewer maintains the index. First run `git diff --stat 9c20bd3..HEAD -- dateutils/dateutils.py tests/test_dateutils.py docs/API.md CHANGELOG.md`. Compare touched areas with the excerpts below. Earlier reviewed changes elsewhere in these files are expected.

## Status
P1 · S · LOW risk · bug · Depends on none · Planned at `9c20bd3`, 2026-12-13.

## Why and current state
`_walk_inclusive` stops at `if current == target:` (dateutils/dateutils.py:322). Fractional endpoints can never be reached by unit steps. Lines 361–369, 415–416 and 512–516 pass unchecked values into that walk.

## Scope and Git workflow
Edit `dateutils/dateutils.py`, `tests/test_dateutils.py`, `docs/API.md` and add one brief Fixed bullet under Unreleased in `CHANGELOG.md`. Preserve earlier bullets. Match typed Python 3.11+, stdlib runtime and pytest conventions. Work on isolated `advisor/017-023-dateutils-fixes`, one imperative commit for this plan. No unrelated edits, dependencies, pushes, merges or releases.

## Steps and test plan
1. In the isolated checkout run `uv --no-config sync --locked --dev` once if needed. Run `export UV_NO_CONFIG=1 UV_NO_SYNC=1` in each shell, including for commit hooks, to avoid machine-specific lockfile updates. `uv run pytest -q tests/test_dateutils.py` must pass before changes.
2. Use `next()` only on invalid generators. Like tests/test_dateutils.py:340 and :1830, preserve `start_year=0` and use `cast(Any, 1.5)` for invalid values. Test fractional starts and targets across years, months and quarters, integral floats, booleans and both directions. Run the same suite. Confirm the regression fails for the stated reason before changing production code.
3. Validate integer years before doing arithmetic in all three generators, including explicit starts. Reject bool and non-int years with TypeError. Preserve the existing quarter and month ValueError messages while rejecting non-int and bool period numbers. Leave other APIs alone. Document these rules in docstrings and docs/API.md:468–513. Repeat the focused suite. All cases must pass.
4. Add the changelog bullet. Run `make check` for Ruff lint and format checks, changelog validation, ty, tests with 100% coverage and documentation. Expect exit 0. The reviewer runs `make build-check` once on the final stack for wheel smoke and Twine validation.

## Done criteria
- [x] Focused pytest and `make check` exit 0.
- [x] `git diff --check HEAD^ HEAD` is silent after commit and `git diff --name-only HEAD^ HEAD` lists only scoped files.

Approved in `adeb8cc` on 2026-12-13. The checks above refer to this commit and its parent.

## STOP conditions and maintenance
Stop on contradictory drift, out-of-scope requirements or two failed repair attempts. Never exhaust a potentially unbounded input in a test. Keep signed years, inclusive endpoints and current defaults.
