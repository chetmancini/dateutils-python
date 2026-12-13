# Implementation Plans

The improve skill created plans 001–016 on 2026-11-06 at `4e1cad9` and plans 017–023 on 2026-12-13 at `9c20bd3`. Read each plan before starting and follow its stop conditions. The reviewer maintains the index for dispatched work.

## Execution order & status

| Plan | Title | Priority | Effort | Depends on | Status |
|------|-------|----------|--------|------------|--------|
| [001](001-fractional-datetime-parsing.md) | Accept space-separated fractional datetimes | P1 | S | — | DONE |
| [002](002-git-changelog-additions.md) | Derive changelog additions from Git status | P1 | S | — | DONE |
| [003](003-focused-pytest-without-coverage.md) | Allow focused pytest runs without coverage | P1 | S | — | DONE |
| [004](004-typecheck-scripts.md) | Type-check release and documentation scripts | P2 | S | 003 | DONE |
| [005](005-tomllib-version-parsing.md) | Parse project versions with tomllib | P1 | S | — | DONE |
| [006](006-boolean-input-validation.md) | Reject boolean quarter and relative-time inputs | P2 | S | — | DONE |
| 007 | Deduplicate CI quality tests/builds | P2 | S | — | REJECTED — live `make check` does not build; explicit CI builds and per-version tests are not duplicates |
| [008](008-scope-watch-test.md) | Scope watch-test to project files | P3 | S | 003, 004 | DONE |
| [009](009-bump-my-version.md) | Migrate release bumps to bump-my-version | P2 | S | 003, 004, 008 | DONE |
| [010](010-timezone-exception-docs.md) | Document InvalidTimezoneError consistently | P2 | S | — | DONE |
| [011](011-contributor-workflow-docs.md) | Align contributor check summary | P3 | S | — | DONE |
| [012](012-datetime-pretty-date-reference.md) | Accept datetime references in pretty_date | P2 | S | 006 | DONE |
| [013](013-point-in-time-timezone-offsets.md) | Resolve timezone offsets at a specified instant | P2 | S | 010 | DONE |
| [014](014-week-boundary-helpers.md) | Add week boundary helpers | P2 | S | 012 | DONE |
| [015](015-business-calendars.md) | Add configurable business calendars | P2 | M | 014 | DONE |
| [016](016-complete-api-reference.md) | Document the complete public API | P2 | M | 001, 003, 004, 006, 010, 011, 012, 013, 014, 015 | DONE |
| [017](017-period-inputs.md) | Bound period generators to integer endpoints | P1 | S | — | DONE |
| [018](018-datetime-zones.md) | Preserve parsed datetime offsets | P1 | S | — | DONE |
| [019](019-parse-error-pickle.md) | Keep ParseError intact across processes | P1 | S | 018 | DONE |
| [020](020-git-log-delimiters.md) | Retain commits with empty bodies | P1 | S | — | DONE |
| [021](021-literal-release-notes.md) | Preserve backslashes in release notes | P1 | S | 020 | DONE |
| [022](022-invalid-zone-keys.md) | Normalize malformed timezone names | P2 | S | — | DONE |
| [023](023-changelog-preflight.md) | Validate Unreleased notes before bumping versions | P2 | S | 021 | DONE |

Status values: TODO | IN PROGRESS | DONE | BLOCKED (with one-line reason) | REJECTED (with one-line rationale — finding fixed independently or approach abandoned).

## Dependency notes

- Plans 017–023 were added on 2026-12-13 at `9c20bd3` for audit findings 1–7. Execute in numeric order on a single isolated branch. Review each commit before proceeding.
- 018 → 019 share parsing and exception tests. 020 → 021 → 023 share changelog code and fixtures. 017 and 022 have no code dependencies. Preserve all Unreleased bullets.

- 004 follows 003 because both edit `pyproject.toml`; 003 establishes the final pytest configuration first.
- 008 follows 003 and 004 because it changes the same `Makefile` and watches the script roots added to type checking.
- 009 follows 003, 004, and 008 because release migration touches `pyproject.toml`, `uv.lock`, and `Makefile`; landing it last avoids conflicting tooling edits.
- 012 follows 006 because both edit `pretty_date`, `_ts_difference`, and their tests; datetime references must retain the new boolean rejection.
- 013 follows 010 because both edit the same timezone docstrings; exception documentation must remain accurate after adding `at`.
- 014 follows 012, and 015 follows 014, to serialize changes to `dateutils/dateutils.py`, public exports, tests, and README.
- 016 is last because it must document the final parser behavior and every API addition or signature change from 006 and 012–015, preserve final contributor/timezone documentation, and extend the already type-checked documentation validator after 003 and 004.
- 001, 002, 003, 005, 006, 010, and 011 have no plan dependencies and may run independently in separate worktrees. Every plan updates `CHANGELOG.md`; resolve Unreleased entries by preserving all applicable bullets rather than dropping either side.

## Review of plans 017–023

Approved locally on `advisor/017-023-dateutils-fixes` on 2026-12-13. DONE means the isolated commit passed review. Merging and publishing are separate.

| Plan | Commit | Verification |
|------|--------|--------------|
| 017 | `adeb8cc` | First iteration rejects invalid endpoints. Signed and zero years still work. |
| 018 | `ade3ebb` | Verified numeric offsets, lowercase UTC markers, custom minute precision and unrelated literal suffixes on Python 3.11–3.15. |
| 019 | `bc1ec49` | A single worker returned structured errors from all three parsers and then parsed a leap day. |
| 020 | `a3a6e07` | Replayed 24 historical release ranges. All 150 commit hashes matched Git in order, including three previously omitted commits. |
| 021 | `4ff2c23` | Regex examples, paths and numeric references survived generation. Historical notes stayed unchanged. |
| 022 | `5658486` | Checked six entry points and verified that unrelated I/O and corrupt data errors propagate. |
| 023 | `a744460` | Malformed notes fail validation. Static inspection verified the clean-tree guard, validation and bump order without invoking a release. |

Each commit passed its focused tests and `make check`. The final stack passed 486 tests and an isolated installed-wheel smoke test on each of Python 3.11–3.15. Python 3.14.10 reported 100% statement and branch coverage. `make build-check` validated both distributions. Global uv configuration was disabled to keep the project lockfile unchanged.

## Findings considered and rejected

- **CI quality test/build deduplication (007):** disproven during plan review. Live `Makefile:112-120` ends `make check` after doctests; explicit CI `make build`/`twine check` steps are not duplicates, and each matrix job runs `make test-fast` once for a distinct Python version. No implementation plan was retained.
- **Unauthorized Claude workflow execution:** rejected as a vulnerability. `anthropics/claude-code-action` checks write access by default, and the workflow does not configure `allowed_non_write_users`; an earlier workflow-level actor filter would only save runner startup, not close the alleged access-control hole.
- **Curated Security/Documentation changelog notes are discarded:** disproven by direct execution and the existing nonstandard-section regression test. Current formatting preserves arbitrary `###` subsections.
- **Holiday cache redesign and canonical cache keys:** not worth doing. A cache-missing 56-year observed-holiday query averaged 0.546 ms locally; the proposed machinery exceeds the demonstrated cost.
- **Fast paths for large caller-provided holiday sets:** not planned. Full iterable validation is already linear, and trusting set contents or skipping validation would change established TypeError behavior for out-of-range invalid entries.
- **Positional argument alignment across holiday APIs:** rejected. Widening positional signatures adds API surface without correcting a runtime defect; new optional controls should remain keyword-only.
- **Removing `get_us_federal_holidays_list`:** rejected as standalone work. It is a documented public compatibility alias, not dead private code.
- **Reverse nth-weekday arithmetic:** latent private-helper defect, but every current holiday rule calls it with `n=1`; fix alongside any future rule that needs a different reverse occurrence rather than adding a no-consumer refactor now.
- **Duplicate doctest execution between pytest and make:** not worth a plan. The layers provide local test and documentation gates with negligible measured cost.
- **Regex/log-width single-test workarounds and broader pytest configuration redesign:** superseded by 003, which removes the underlying global coverage requirement instead of documenting more overrides.
- **Broad architectural rewrite or caching layer:** unjustified. The standard-library-only modules, pure helpers, focused tests, and release smoke tests are already proportionate to the package.
- **Additional performance work:** no algorithmic regression with meaningful consumer impact was established beyond the rejected holiday-cache and holiday-set proposals.
- **Additional dependency or secret findings:** none. `uv audit --frozen` reported no known vulnerabilities or adverse project statuses in 55 packages, and source/workflow review found no embedded credentials.
