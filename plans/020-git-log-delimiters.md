# 020 Retain commits with empty bodies

> Follow in order. Reviewer maintains the index. First run `git diff --stat 9c20bd3..HEAD -- scripts/update_changelog.py tests/test_update_changelog.py CHANGELOG.md`. Compare touched areas with the excerpts below. Earlier reviewed changes elsewhere in these files are expected.

## Status
P1 · S · LOW risk · bug · Depends on none · Planned at `9c20bd3`, 2026-12-13.

## Why and current state
`return result.stdout.strip()` at scripts/update_changelog.py:40 removes the final unit separator of `%H%x1f%s%x1f%b` at line 68. A bodyless oldest commit then fails the field-count check at line 56. Only two of three commits survived the 0.8.4 replay.

## Scope and Git workflow
Edit `scripts/update_changelog.py`, `tests/test_update_changelog.py` and add one brief Fixed bullet under Unreleased in `CHANGELOG.md`. Preserve earlier bullets. Match typed Python 3.11+, stdlib runtime and pytest conventions. Work on isolated `advisor/017-023-dateutils-fixes`, one imperative commit for this plan. No unrelated edits, dependencies, pushes, merges or releases.

## Steps and test plan
1. In the isolated checkout run `uv --no-config sync --locked --dev` once if needed. Run `export UV_NO_CONFIG=1 UV_NO_SYNC=1` in each shell, including for commit hooks, to avoid machine-specific lockfile updates. `uv run pytest -q tests/test_update_changelog.py` must pass before changes.
2. Use the `SimpleNamespace(stdout=...)` subprocess fake in tests/test_update_changelog.py:60–70 so the test exercises the real `run_git_command`. Exercise get_commits_since_tag with one bodyless commit and with a final bodyless record following a populated record. Assert ordered hashes, subjects and empty bodies. Run the same suite. Confirm the regression fails for the stated reason before changing production code.
3. Trim only ordinary surrounding spaces, tabs and line endings while preserving the unit separator. Maintain existing status-output trimming, malformed-record handling and empty output. Leave tag selection, categorization and historic notes unchanged. Repeat the focused suite. All cases must pass.
4. Add the changelog bullet. Run `make check` for Ruff lint and format checks, changelog validation, ty, tests with 100% coverage and documentation. Expect exit 0. The reviewer runs `make build-check` once on the final stack for wheel smoke and Twine validation.

## Done criteria
- [x] Focused pytest and `make check` exit 0.
- [x] `git diff --check HEAD^ HEAD` is silent after commit and `git diff --name-only HEAD^ HEAD` lists only scoped files.

Approved in `a3a6e07` on 2026-12-13. The checks above refer to this commit and its parent.

## STOP conditions and maintenance
Stop on contradictory drift, out-of-scope requirements or two failed repair attempts. Keep transport delimiters distinct from whitespace. Do not replace the log parser or alter commit classification.
