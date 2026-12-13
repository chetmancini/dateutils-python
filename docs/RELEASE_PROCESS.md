# Release Process

This document describes the release flow implemented by the current `Makefile`
and GitHub Actions workflows.

## Prerequisites

1. **Clean, reviewed working tree**: `make version-*` refuses to start when
   tracked or untracked changes are present.
2. **Local quality gate**: the target runs the full check before committing;
   you can also run it before starting a release:
   ```bash
   make check
   ```
3. **Git remote access**: the version command pushes to `origin`, so make sure
   your branch can push to GitHub.

## Release Workflow

Choose the appropriate version bump based on the release contents:

```bash
# For bug fixes and patches
make version-patch  # 0.2.1 -> 0.2.2

# For new backward-compatible features
make version-minor  # 0.2.1 -> 0.3.0

# For breaking changes
make version-major  # 0.2.1 -> 1.0.0
```

The selected `version-*` target:

- Reads the current version with `bump-my-version`
- Runs `bump-my-version` for the selected bump type
- Updates `CHANGELOG.md` with `make update-changelog VERSION=<new-version>`
  - Bullets written under ## [Unreleased] are carried into the new version entry, ahead of commit-derived notes.
- Refreshes `uv.lock`
- Validates that `v<new-version>` matches the version in `pyproject.toml`
- Runs `make check` before creating the release commit
- Stages only `.bumpversion.toml`, `pyproject.toml`, `CHANGELOG.md`, and `uv.lock`
- Commits the release changes with a `Bump version: <old> -> <new>` message
- Creates a local `v<new-version>` git tag
- Atomically pushes the current branch and new tag to `origin`

Pushing the tag starts `.github/workflows/release.yml`, which runs `make check`,
revalidates the tag, builds the distributions, checks them with twine, and
smoke-tests the wheel on every supported Python version. It then attaches the
wheel and sdist to a **draft** GitHub release for that tag.

If a release for the tag already exists, the workflow uploads those tested
files onto that release instead of creating another one. Creating a second
release for a tag that is already taken stores the files on an untagged draft,
and the tagged release stays empty. When the existing release does not already
have both distribution files, the workflow marks it as a draft again so the
artifacts can be reviewed before anything is published.

After that draft contains the wheel and sdist, review the release notes and
artifacts in GitHub. Publishing that draft starts `.github/workflows/publish.yml`,
which downloads the wheel and sdist from the published release (the same files
the release workflow smoke-tested), verifies their names against the tag,
re-runs `twine check` and the installed-wheel smoke test, and publishes exactly
those files to PyPI. Do not add, remove, or replace release assets before
publishing; the publish job fails unless that release has exactly one matching
wheel and one matching sdist.

## Important Behavior

- There are no `make gh-status`, `make release-draft`, `make release`,
  `make release-patch`, `make release-minor`, or `make release-major` targets.
- `make version-*` is not a local-only preparation step. It commits, tags, and
  pushes.
- `make version-*` runs `make check` before committing locally, and the release
  workflow repeats it after the tag is pushed.
- The version command fails before changing files if the working tree is dirty.
- Branch and tag updates are sent with one atomic push, so GitHub accepts both
  refs or neither ref.

## Example Workflow

```bash
# 1. Finish code and documentation changes.

# 2. Verify locally (the release target repeats this gate).
make check

# 3. Review the working tree so only intended files are present.
git status
git diff

# 4. Bump, commit, tag, and push.
make version-patch

# 5. Wait for the GitHub release workflow to attach the wheel and sdist
#    to the draft release for the tag.

# 6. Review that draft on GitHub, then publish it to trigger PyPI.
```

## Manual Operations

### Update Changelog Only

```bash
make update-changelog VERSION=x.y.z
```

### Build and Check Distribution Locally

```bash
make build-check
```

### Show Current Version

```bash
make version
```

## Troubleshooting

### Release Workflow Fails

Fix the issue on the release branch, then decide whether to move the release tag
or create a new version. Do not rerun `make version-*` blindly; it will create
another version bump commit and tag.

### Empty release already exists for the tag

Pushing the tag can publish an empty GitHub release before the release workflow
has built the distributions. Wait for the release workflow to succeed. It
uploads the tested wheel and sdist onto the release that owns the tag, and it
returns that release to draft when those files were missing. Confirm the draft
has both distribution files, then publish it.

Do not publish the empty release, and do not publish an untagged draft.
`publish.yml` downloads assets from the release that was published. Publishing
before the release workflow finishes fails because that release has no
distributions yet.

### Tag Push Fails

If the tag push fails, inspect local and remote tags before retrying:

```bash
git tag --list 'v*'
git ls-remote --tags origin
```

Only push or recreate a tag after confirming which version should be released.
