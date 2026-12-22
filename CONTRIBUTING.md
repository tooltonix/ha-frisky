# Contributing to Frisky

Thanks for your interest! Frisky is in **alpha** (v0.1). Bug reports, feedback on the specification and
translation reviews are the most valuable contributions right now.

## Ways to contribute

- **Spec feedback** – open an issue via the *Specification feedback* form, referencing the requirement or scenario ID (e.g. `NOTIF-6`, `SC-10`).
- **Bugs and feature requests** – use the issue forms; see [issue tracking](docs/guidelines/issue-tracking.md) for labels and linking.
- **Open questions** – each spec document lists `Q-*` items; opinions and use cases are welcome.
- **Translations** – native-speaker review of the seed texts and new languages are very welcome (see [`09-localization.md`](docs/specification/09-localization.md)).

## Guidelines

- Read the [security guidelines](docs/guidelines/security.md) and, for code, the [coding standards](docs/guidelines/coding-standards.md).
- Never include tokens, real user IDs, names, hostnames or IP addresses in code, commits, issues or PRs – use placeholders.
- English for issues, pull requests, code and documentation.
- Keep everything family-safe: no explicit content in examples, defaults, screenshots or discussions.
- Spec changes follow the process in [`docs/README.md`](docs/README.md).
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/) and reference IDs where relevant, e.g.
  `docs(spec): clarify quiet-hour collapse order (LIFE-16)`.

## Development

Work test-first. Before every commit run:

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy custom_components scripts && uv run pytest
```

## Releasing

Maintainers only. Versions follow [Semantic Versioning](https://semver.org/) (CS-24).

1. On a branch, set `"version"` in `custom_components/frisky/manifest.json` to `X.Y.Z`.
2. In `CHANGELOG.md`, rename `## [Unreleased]` to `## [X.Y.Z] – YYYY-MM-DD`, add an empty `## [Unreleased]` above it
   and update the link references at the bottom.
3. Check locally: `python3 scripts/release.py vX.Y.Z`.
4. Open a pull request and merge it once CI is green.
5. Tag the merge commit on `main` and push the tag:
   ```sh
   git switch main && git pull
   git tag -a vX.Y.Z -m "vX.Y.Z" && git push origin vX.Y.Z
   ```
6. The *Release* workflow checks the version, runs tests and validation and publishes the GitHub release with the
   CHANGELOG section as notes. HACS then offers the update.

Pre-releases use a suffix such as `vX.Y.Z-beta.1` (also in `manifest.json` and the CHANGELOG heading); they are
published as GitHub pre-releases, which HACS shows only to users who enabled beta versions. Never move or delete a
published tag; fix mistakes with a new patch version.

## Privacy reports

If you find a way Frisky could leak a mood, please follow [SECURITY.md](SECURITY.md) instead of opening a public issue.
