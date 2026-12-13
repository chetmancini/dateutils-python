# 019 Keep ParseError intact across processes

> Follow in order. Reviewer maintains the index. First run `git diff --stat 9c20bd3..HEAD -- dateutils/parsing.py tests/test_parsing.py CHANGELOG.md`. Compare touched areas with the excerpts below. Earlier reviewed changes elsewhere in these files are expected.

## Status
P1 · S · LOW risk · bug · Depends on 018 · Planned at `9c20bd3`, 2026-12-13.

## Why and current state
At dateutils/parsing.py:163–179 the constructor is keyword-only but `super().__init__(details)` stores one positional message. Reconstructing a parse failure raises TypeError and breaks ProcessPoolExecutor.

## Scope and Git workflow
Edit `dateutils/parsing.py`, `tests/test_parsing.py` and add one brief Fixed bullet under Unreleased in `CHANGELOG.md`. Preserve earlier bullets. Match typed Python 3.11+, stdlib runtime and pytest conventions. Work on isolated `advisor/017-023-dateutils-fixes`, one imperative commit for this plan. No unrelated edits, dependencies, pushes, merges or releases.

## Steps and test plan
1. In the isolated checkout run `uv --no-config sync --locked --dev` once if needed. Run `export UV_NO_CONFIG=1 UV_NO_SYNC=1` in each shell, including for commit hooks, to avoid machine-specific lockfile updates. `uv run pytest -q tests/test_parsing.py` must pass before changes.
2. Use tests/test_parsing.py:257–264 (`err = _parse_error(exc_info)`). Round-trip actual parser errors with empty and populated attempted_formats through pickle using only locally created data. Assert type, message, args and all four fields. Verify a worker reports ParseError then accepts another job. Run the same suite. Confirm the regression fails for the stated reason before changing production code.
3. Add a minimal typed pickle reduction with an importable reconstruction callable that supplies parser, value, reason and attempted_formats by keyword. Preserve public signatures, normal error text and tuple normalization. Keep any necessary lint exception narrow and justified. Repeat the focused suite. All cases must pass.
4. Add the changelog bullet. Run `make check` for Ruff lint and format checks, changelog validation, ty, tests with 100% coverage and documentation. Expect exit 0. The reviewer runs `make build-check` once on the final stack for wheel smoke and Twine validation.

## Done criteria
- [x] Focused pytest and `make check` exit 0.
- [x] `git diff --check HEAD^ HEAD` is silent after commit and `git diff --name-only HEAD^ HEAD` lists only scoped files.

Approved in `bc1ec49` on 2026-12-13. The checks above refer to this commit and its parent.

## STOP conditions and maintenance
Stop on contradictory drift, out-of-scope requirements or two failed repair attempts. Do not add dependencies, change public exports or accept positional construction. Keep reconstruction in sync with future diagnostic fields.
