# 018 Preserve parsed datetime offsets

> Follow in order. Reviewer maintains the index. First run `git diff --stat 9c20bd3..HEAD -- dateutils/parsing.py tests/test_parsing.py docs/API.md CHANGELOG.md`. Compare touched areas with the excerpts below. Earlier reviewed changes elsewhere in these files are expected.

## Status
P1 · S · MED risk · bug · Depends on none · Planned at `9c20bd3`, 2026-12-13.

## Why and current state
At dateutils/parsing.py:363–367 `if datetime_str.endswith("Z"):` overwrites even an explicit offset. Literal Z layouts at lines 76–77 also match lowercase z but return a naive result.

## Scope and Git workflow
Edit `dateutils/parsing.py`, `tests/test_parsing.py`, `docs/API.md` and add one brief Fixed bullet under Unreleased in `CHANGELOG.md`. Preserve earlier bullets. Match typed Python 3.11+, stdlib runtime and pytest conventions. Work on isolated `advisor/017-023-dateutils-fixes`, one imperative commit for this plan. No unrelated edits, dependencies, pushes, merges or releases.

## Steps and test plan
1. In the isolated checkout run `uv --no-config sync --locked --dev` once if needed. Run `export UV_NO_CONFIG=1 UV_NO_SYNC=1` in each shell, including for commit hooks, to avoid machine-specific lockfile updates. `uv run pytest -q tests/test_parsing.py` must pass before changes.
2. Follow tests/test_parsing.py:284–296 (`assert with_z == dt.datetime(..., tzinfo=dt.UTC)`). Test T-separated z and Z with and without fractional seconds, a custom `%z XYZ` suffix preserving +0300 and a literal custom XYZ with no offset. Check existing numeric and naive forms. Run the same suite. Confirm the regression fails for the stated reason before changing production code.
3. Handle lowercase UTC markers for supported default layouts without changing unrelated literals. Preserve explicit offsets and custom strptime semantics, including a standalone terminal literal Z as UTC after an unescaped hour, minute, second or fractional-second directive. Test `%H:%MZ` and escaped `%%SZ` as well. Document the default behavior in docs/API.md:233–237. Keep format order, error details and parse_iso8601 unchanged. Repeat the focused suite. All cases must pass.
4. Add the changelog bullet. Run `make check` for Ruff lint and format checks, changelog validation, ty, tests with 100% coverage and documentation. Expect exit 0. The reviewer runs `make build-check` once on the final stack for wheel smoke and Twine validation.

## Done criteria
- [x] Focused pytest and `make check` exit 0.
- [x] `git diff --check HEAD^ HEAD` is silent after commit and `git diff --name-only HEAD^ HEAD` lists only scoped files.

Approved in `ade3ebb` on 2026-12-13. The checks above refer to this commit and its parent.

## STOP conditions and maintenance
Stop on contradictory drift, out-of-scope requirements or two failed repair attempts. Do not rewrite arbitrary suffixes, widen the ISO grammar or change ambiguity policy. Review any new literal-Z format against both cases.
