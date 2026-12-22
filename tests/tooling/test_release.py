"""Tests for the release check script (CS-24)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pytest

from scripts.release import ReleaseError, release_notes

CHANGELOG = """# Changelog

## [Unreleased]

## [0.2.0-beta.1] – 2027-01-10

### Added

- Beta feature.

## [0.1.0] – 2026-12-21

### Added

- First release.

[Unreleased]: https://example.invalid/compare/v0.1.0...HEAD
[0.1.0]: https://example.invalid/releases/tag/v0.1.0
"""


def test_returns_notes_of_the_matching_section() -> None:
    """The notes are the body of the version's section, without link references."""
    notes = release_notes("v0.1.0", "0.1.0", CHANGELOG)
    assert notes == "### Added\n\n- First release."


def test_prerelease_section() -> None:
    """A pre-release tag finds its own section."""
    assert release_notes("v0.2.0-beta.1", "0.2.0-beta.1", CHANGELOG) == (
        "### Added\n\n- Beta feature."
    )


@pytest.mark.parametrize("tag", ["0.1.0", "v0.1", "v0.1.0.1", "release-0.1.0", "v01.0.0"])
def test_rejects_tags_that_are_not_semver(tag: str) -> None:
    """Tags must look like vX.Y.Z or vX.Y.Z-pre."""
    with pytest.raises(ReleaseError, match="Semantic"):
        release_notes(tag, "0.1.0", CHANGELOG)


def test_rejects_manifest_mismatch() -> None:
    """The tag must equal the version in manifest.json."""
    with pytest.raises(ReleaseError, match=r"manifest\.json"):
        release_notes("v0.1.0", "0.1.1", CHANGELOG)


def test_rejects_missing_changelog_section() -> None:
    """Every release needs its own CHANGELOG section."""
    with pytest.raises(ReleaseError, match="CHANGELOG"):
        release_notes("v0.3.0", "0.3.0", CHANGELOG)


def test_rejects_empty_changelog_section() -> None:
    """An empty section is no release note."""
    text = "## [Unreleased]\n\n## [0.3.0] – 2027-02-01\n\n## [0.1.0] – 2026-12-21\n\n- x\n"
    with pytest.raises(ReleaseError, match="empty"):
        release_notes("v0.3.0", "0.3.0", text)


def test_command_line(tmp_path: Path) -> None:
    """The script reads the real files and writes the notes to a file."""
    root = tmp_path
    (root / "custom_components" / "frisky").mkdir(parents=True)
    (root / "custom_components" / "frisky" / "manifest.json").write_text(
        json.dumps({"version": "0.1.0"}), encoding="utf-8"
    )
    (root / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    out = root / "notes.md"
    script = Path(__file__).parents[2] / "scripts" / "release.py"

    ok = subprocess.run(  # noqa: S603
        [sys.executable, str(script), "v0.1.0", "--root", str(root), "--notes", str(out)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert ok.returncode == 0, ok.stderr
    assert out.read_text(encoding="utf-8") == "### Added\n\n- First release.\n"

    bad = subprocess.run(  # noqa: S603
        [sys.executable, str(script), "v9.9.9", "--root", str(root), "--notes", str(out)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert bad.returncode == 1
    assert "manifest.json" in bad.stderr
