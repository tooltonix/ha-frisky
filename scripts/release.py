"""Check a release tag and print its notes from CHANGELOG.md (CS-24).

Usage: python scripts/release.py vX.Y.Z [--root DIR] [--notes FILE]

The tag must be Semantic Versioning with a leading "v", equal the version in
manifest.json, and have a non-empty "## [X.Y.Z]" section in CHANGELOG.md.
The section body becomes the GitHub release notes.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

MANIFEST = Path("custom_components/frisky/manifest.json")
CHANGELOG = Path("CHANGELOG.md")

_SEMVER = re.compile(
    r"^v(?P<version>(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(-[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?)$"
)
_LINK_REF = re.compile(r"^\[[^\]]+\]:\s")


class ReleaseError(Exception):
    """The tag, manifest and CHANGELOG do not form a valid release."""


def release_notes(tag: str, manifest_version: str, changelog: str) -> str:
    """Validate the release and return the CHANGELOG section body for it."""
    match = _SEMVER.match(tag)
    if match is None:
        msg = f"Tag {tag!r} is not Semantic Versioning (expected vX.Y.Z or vX.Y.Z-pre)."
        raise ReleaseError(msg)
    version = match["version"]
    if version != manifest_version:
        msg = f"Tag {tag} does not match manifest.json version {manifest_version!r}."
        raise ReleaseError(msg)

    heading = re.compile(rf"^## \[{re.escape(version)}\]")
    lines = changelog.splitlines()
    start = next((i for i, line in enumerate(lines) if heading.match(line)), None)
    if start is None:
        msg = f"CHANGELOG.md has no section '## [{version}]'."
        raise ReleaseError(msg)

    body: list[str] = []
    for line in lines[start + 1 :]:
        if line.startswith("## ") or _LINK_REF.match(line):
            break
        body.append(line)
    notes = "\n".join(body).strip()
    if not notes:
        msg = f"CHANGELOG.md section '## [{version}]' is empty."
        raise ReleaseError(msg)
    return notes


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point used by the release workflow."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("tag")
    parser.add_argument("--root", type=Path, default=Path())
    parser.add_argument("--notes", type=Path, help="write the release notes to this file")
    args = parser.parse_args(argv)

    manifest = json.loads((args.root / MANIFEST).read_text(encoding="utf-8"))
    changelog = (args.root / CHANGELOG).read_text(encoding="utf-8")
    try:
        notes = release_notes(args.tag, str(manifest.get("version", "")), changelog)
    except ReleaseError as err:
        print(f"error: {err}", file=sys.stderr)  # noqa: T201
        return 1
    if args.notes:
        args.notes.write_text(notes + "\n", encoding="utf-8")
    else:
        print(notes)  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
