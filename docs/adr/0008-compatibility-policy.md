# ADR-0008: Compatibility policy and test matrix

- Status: Accepted
- Date: 2026-12-21

## Context

Custom integrations run inside the user's Home Assistant, on its Python, on any operating system and hardware.
Home Assistant changes internal APIs regularly: between 2025.4 and 2026.12 it moved from Python 3.13 to 3.14,
introduced `AddConfigEntryEntitiesCallback` (2025.3) and replaced voluptuous with the API-compatible probatio
(after 2026.2). Testing against a single version hides such breaks.

## Decision

- Minimum supported release: **2025.4**, declared in `hacs.json`. It is raised only deliberately (CHANGELOG entry).
- No extra requirements and no compiled code, so operating system and hardware do not matter.
- CI test matrix: minimum (2025.4, Python 3.13), last Python 3.13 release (2026.2), pinned current (lock file),
  and `latest` (newest test plugin, unpinned). It runs on every push, on pull requests and weekly.
- Test environments install Home Assistant's own `package_constraints.txt` (`scripts/install-test-env.sh`);
  otherwise drifting indirect dependencies break the test plugin, not the integration.
- An end-to-end job runs against the official `stable` container image.
- `schema.py` imports probatio when present and voluptuous otherwise.

## Consequences

- Breaking changes in new Home Assistant releases surface within a week, usually before users notice.
- Supporting old releases costs a little: no use of APIs newer than the minimum without raising it.

## Alternatives considered

- Test only the newest release – cheap, but the declared minimum would be a guess.
- Pin a very recent minimum – simpler, but excludes users who update less often.
