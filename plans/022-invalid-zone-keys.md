# 022 Normalize malformed timezone names

> Follow in order. Reviewer maintains the index. First run `git diff --stat 9c20bd3..HEAD -- dateutils/timezones.py tests/test_timezones.py CHANGELOG.md`. Compare touched areas with the excerpts below. Earlier reviewed changes elsewhere in these files are expected.

## Status
P2 · S · LOW risk · bug · Depends on none · Planned at `9c20bd3`, 2026-12-13.

## Why and current state
At dateutils/timezones.py:49–53 `except ZoneInfoNotFoundError as e:` misses malformed keys. Empty names and trailing slash names raise plain ValueError, violating the public InvalidTimezoneError contract in docs/API.md:1042–1044.

## Scope and Git workflow
Edit `dateutils/timezones.py`, `tests/test_timezones.py` and add one brief Fixed bullet under Unreleased in `CHANGELOG.md`. Preserve earlier bullets. Match typed Python 3.11+, stdlib runtime and pytest conventions. Work on isolated `advisor/017-023-dateutils-fixes`, one imperative commit for this plan. No unrelated edits, dependencies, pushes, merges or releases.

## Steps and test plan
1. In the isolated checkout run `uv --no-config sync --locked --dev` once if needed. Run `export UV_NO_CONFIG=1 UV_NO_SYNC=1` in each shell, including for commit hooks, to avoid machine-specific lockfile updates. `uv run pytest -q tests/test_timezones.py` must pass before changes.
2. Extend the six-call `with pytest.raises(InvalidTimezoneError) as exc_info:` matrix at tests/test_timezones.py:626–646. Include empty, unnormalized and unknown names, checking message, chaining and dual inheritance. Simulate an overly long component with errno.ENAMETOOLONG and confirm unrelated I/O errors propagate. Run the same suite. Confirm the regression fails for the stated reason before changing production code.
3. Translate malformed-key ValueError and name-too-long errors only around ZoneInfo construction alongside missing zones. Reuse the existing message and exception chain. Preserve non-string TypeError, supplied tzinfo handling and real filesystem errors. Repeat the focused suite. All cases must pass.
4. Add the changelog bullet. Run `make check` for Ruff lint and format checks, changelog validation, ty, tests with 100% coverage and documentation. Expect exit 0. The reviewer runs `make build-check` once on the final stack for wheel smoke and Twine validation.

## Done criteria
- [x] Focused pytest and `make check` exit 0.
- [x] `git diff --check HEAD^ HEAD` is silent after commit and `git diff --name-only HEAD^ HEAD` lists only scoped files.

Approved in `5658486` on 2026-12-13. The checks above refer to this commit and its parent.

## STOP conditions and maintenance
Stop on contradictory drift, out-of-scope requirements or two failed repair attempts. Keep the resolver as the single translation boundary. Do not suppress operational failures or change DST policy.
