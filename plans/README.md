# Implementation Plans

No active plans.

## Findings considered and rejected

- **CI quality test/build deduplication:** disproven during plan review. Live `Makefile:112-120` ends `make check` after doctests; explicit CI `make build`/`twine check` steps are not duplicates, and each matrix job runs `make test-fast` once for a distinct Python version. No implementation plan was retained.
- **Unauthorized Claude workflow execution:** rejected as a vulnerability. `anthropics/claude-code-action` checks write access by default, and the workflow does not configure `allowed_non_write_users`; an earlier workflow-level actor filter would only save runner startup, not close the alleged access-control hole.
- **Curated Security/Documentation changelog notes are discarded:** disproven by direct execution and the existing nonstandard-section regression test. Current formatting preserves arbitrary `###` subsections.
- **Holiday cache redesign and canonical cache keys:** not worth doing. A cache-missing 56-year observed-holiday query averaged 0.546 ms locally; the proposed machinery exceeds the demonstrated cost.
- **Fast paths for large caller-provided holiday sets:** not planned. Full iterable validation is already linear, and trusting set contents or skipping validation would change established TypeError behavior for out-of-range invalid entries.
- **Positional argument alignment across holiday APIs:** rejected. Widening positional signatures adds API surface without correcting a runtime defect; new optional controls should remain keyword-only.
- **Removing `get_us_federal_holidays_list`:** rejected as standalone work. It is a documented public compatibility alias, not dead private code.
- **Reverse nth-weekday arithmetic:** latent private-helper defect, but every current holiday rule calls it with `n=1`; fix alongside any future rule that needs a different reverse occurrence rather than adding a no-consumer refactor now.
- **Duplicate doctest execution between pytest and make:** not worth a plan. The layers provide local test and documentation gates with negligible measured cost.
- **Regex/log-width single-test workarounds and broader pytest configuration redesign:** focused pytest runs no longer require global coverage overrides.
- **Broad architectural rewrite or caching layer:** unjustified. The standard-library-only modules, pure helpers, focused tests, and release smoke tests are already proportionate to the package.
- **Additional performance work:** no algorithmic regression with meaningful consumer impact was established beyond the rejected holiday-cache and holiday-set proposals.
- **Additional dependency or secret findings:** none. `uv audit --frozen` reported no known vulnerabilities or adverse project statuses in 55 packages, and source/workflow review found no embedded credentials.
