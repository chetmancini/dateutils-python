# Contributing to dateutils-python

Thank you for your interest in contributing to `dateutils-python`! We welcome contributions from the community.

## Reporting Issues

If you encounter a bug or have a suggestion for improvement, please check the [issue tracker](https://github.com/chetmancini/dateutils-python/issues) to see if a similar issue already exists. If not, feel free to open a new issue.

When reporting bugs, please include:

*   Your operating system name and version.
*   Your Python version.
*   Steps to reproduce the bug.
*   The expected behavior.
*   The actual behavior.

## Suggesting Enhancements

If you have an idea for a new feature or an enhancement to an existing one, please open an issue first to discuss it. This allows us to coordinate efforts and ensure the proposed change fits the project's scope and direction.

## Development Setup

1.  **Fork and clone the repository:**
    ```bash
    git clone https://github.com/YOUR_USERNAME/dateutils-python.git
    cd dateutils-python
    ```

2.  **Set up the development environment:**
    ```bash
    make dev  # Complete setup: installs uv, dependencies, package, and pre-commit hooks
    ```

3.  **Verify setup:**
    ```bash
    make test  # Run tests to ensure everything works
    ```

## Development Workflow

### Key Commands

Run `make help` to see all available commands. The most important ones:

- **`make dev`** - Complete development environment setup
- **`make fix`** - Fix formatting and linting issues automatically
- **`make check`** - Run all quality checks (lint, format, changelog, typecheck, tests, doctests)
- **`make pre-commit-run`** - Run all pre-commit hooks manually
- **`make test-fast`** - Quick tests without coverage
- **`make watch-test`** - Continuous testing (requires `brew install entr`)

### Recommended Workflow

```bash
# 1. Make your changes
# 2. Fix common issues and run checks
make fix && make check

# 3. For continuous development (optional)
make watch-test  # In a separate terminal
```

**Note:** Pre-commit hooks are automatically installed and will run on every commit, checking your code before it's committed.

## Pull Request Process

1.  **Create a feature branch:**
    ```bash
    git checkout -b your-feature-name
    ```

2.  **Make your changes and add tests** for any new functionality.

3.  **Ensure all checks pass:**
    ```bash
    make check
    ```

4.  **Commit and push:**
    ```bash
    git commit -am "Add some feature"
    git push origin your-feature-name
    ```

5.  **Open a Pull Request** on GitHub with a clear description of your changes.

## Code Standards

This project uses automated tooling with pre-commit hooks:

- **`ruff`** for formatting and linting
- **`ty`** for type checking
- **`pytest`** for testing

Pre-commit hooks automatically run a fast subset of these checks on every
commit, and `make fix` resolves most style issues automatically. The canonical
quality gate is `make check`, which runs each stage in full:

- Ruff lint and format checks.
- Changelog structure validation.
- `ty` type checking.
- Full tests with 100% statement and branch coverage.
- Public doctests and executable documentation examples.

`make build-check` is a separate gate that builds the package, smoke-tests the
installed wheel in isolation, and validates the distributions with twine; it is
not part of `make check`. Ensure `make check` passes before submitting your PR.

The public API is documented in `docs/API.md`, which `make check` validates
for completeness (every `dateutils.__all__` export must be documented),
signature accuracy (documented signatures are compared against the live
package), and executable examples with asserted results. Update it whenever
you add, change, or remove a public export.

## Release Process

**Note:** This section is for maintainers who have push access to the repository.

We use automated semantic versioning and GitHub Actions for releases. The
current release flow is driven by the `version-*` Make targets.

### Quick Release Commands

```bash
# For bug fixes and patches
make version-patch  # 0.1.0 -> 0.1.1

# For new features (backward compatible)
make version-minor  # 0.1.0 -> 0.2.0

# For breaking changes
make version-major  # 0.1.0 -> 1.0.0
```

### What Happens During Release

The `version-*` target requires a clean working tree, runs `make check`, commits,
tags, and atomically pushes the branch and tag. GitHub Actions repeats the full
release validation after the tag is pushed.

1. **Version bump** - Updates the version in `pyproject.toml` and `.bumpversion.toml`
2. **Changelog update** - Updates `CHANGELOG.md` and refreshes `uv.lock`
3. **Local validation** - Verifies the release tag and runs `make check`
4. **Git operations** - Stages only release metadata, creates a commit and tag, and atomically pushes both
5. **GitHub Actions** - Revalidates the tag, runs `make check`, builds and smoke-tests the wheel, and attaches those files to a draft GitHub release for the tag. If an empty release already owns the tag, the files are uploaded to that release and it is returned to draft.
6. **PyPI publish** - Publishing the draft that contains the tested wheel and sdist triggers a workflow that checks out the tag and validates it, downloads those files from the published release, verifies the artifact pair and smoke-tests the wheel, and publishes them to PyPI using trusted publishing

### Manual Steps (if needed)

```bash
# Verify locally before release
make check

# Update changelog only
make update-changelog VERSION=x.y.z

# Build and check distribution artifacts locally
make build-check
```

See `docs/RELEASE_PROCESS.md` for the full operational release checklist.

## Getting Help

If you need help:
- Open an issue with the "question" label
- Check existing issues and discussions
- Review the codebase and tests for examples

We will review your pull request as soon as possible. Thank you for contributing!
