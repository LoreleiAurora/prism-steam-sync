# Changesets

Changesets are small markdown files in `.changeset/`. Add one whenever a change is something users would notice.

## Format

Pick any filename, like `fix-banner-cleanup.md`, and write:

```md
---
minor
---
Fix stale banner cleanup for portrait and hero images
```

The line between the two `---` markers is the bump type: `patch`, `minor`, or `major`. Everything after the closing `---` becomes the changelog entry, so keep it short and written for users.

If a release has several changesets, the highest bump wins. Entries show up in the changelog in filename order.

## What happens next

1. Open your PR with the changeset file included.
2. When it lands on `main`, the release workflow opens or updates a PR titled `chore(release): X.Y.Z`. It bumps the version in `pyproject.toml` and `src/prism_steam_sync/__init__.py`, adds the entries to `CHANGELOG.md`, and removes the changeset files it used.
3. Normal CI (lint and tests) runs on that PR.
4. Merge the release PR and the publish job tags `vX.Y.Z`, builds the wheel and sdist, and creates the GitHub release using those changelog notes.

For the first release, the version in `pyproject.toml` (`1.0.0`) is published as-is. Bump types start applying once a `vX.Y.Z` tag already exists.
