# Coding standards

> Applies from the implementation phase on. Based on the Home Assistant developer documentation,
> the conventions of the Home Assistant core repository and common practice in modern Python projects.

## 1. Language and tooling

| Topic | Standard |
|-------|----------|
| Python | Runtime: whatever the supported Home Assistant releases ship (3.13 and 3.14 today); code must run on the oldest. Development environment: Python 3.14. |
| Project config | Single `pyproject.toml` for all tool configuration. |
| Environment | `uv` for virtual environments and dependency locking. |
| Formatting | `ruff format` (Black-compatible). No manual style debates. |
| Linting | `ruff check` with the Home Assistant core rule selection as baseline. |
| Types | Type hints everywhere; `mypy --strict` for `core/`, `mypy` for the rest. |
| Tests | `pytest`, `pytest-asyncio`, `pytest-homeassistant-custom-component`, `pytest-cov`. |
| Hooks | `pre-commit`: ruff, ruff-format, mypy, gitleaks, end-of-file/trailing-whitespace, JSON/YAML checks. |
| Validation | `hassfest` and `hacs/action` in CI. |
| Compatibility | Test matrix against the minimum, the last Python 3.13 release, the pinned current and the latest Home Assistant (ADR-0008). Import `vol` from `schema.py`, never `voluptuous` or `probatio` directly. |

## 2. Design principles

- **CS-1 Pure core.** Business logic lives in `core/` without Home Assistant imports (architecture principle 1).
- **CS-2 Single responsibility.** One module = one concern; functions do one thing and stay short (guideline: ≤ 30 lines).
- **CS-3 Explicit over clever.** Readable code beats compact code. No metaprogramming.
- **CS-4 Immutable data.** Core models are frozen dataclasses; state changes create new objects.
- **CS-5 Injected time.** Never call `datetime.now()` in `core/`; pass `now` as an argument. In the adapter use `dt_util.utcnow()`.
  This makes every time-based requirement testable.
- **CS-6 No magic values.** Constants in `const.py`, settings defaults in one place, mood IDs as constants.
- **CS-7 Fail loudly at boundaries.** Validate input at service/config-flow boundaries; inside the core, invalid state is a bug (`assert`/exception).
- **CS-8 No premature abstraction.** Add an abstraction when the second use case exists, not before.
- **CS-9 Traceability.** Docstrings or comments reference requirement IDs where behaviour is specified (e.g. `"""Evaluate outcome (MATCH-5, MATCH-6)."""`).

## 3. Home Assistant conventions

- **CS-10** Config-entry–only setup; store runtime objects in `entry.runtime_data` (typed `ConfigEntry[FriskyData]`).
- **CS-11** Entities: `has_entity_name = True`, `translation_key`, `unique_id` = `<entry_id>_<partner_id>_<key>`, one device per couple.
- **CS-12** Never block the event loop: no synchronous I/O in async functions; use `hass.async_add_executor_job` if unavoidable.
- **CS-13** Use HA helpers instead of own implementations: `async_track_point_in_time`, `Store`, `async_redact_data`, `dt_util`.
- **CS-14** Raise `ServiceValidationError` / `HomeAssistantError` with `translation_domain` and `translation_key`.
- **CS-15** Clean up every listener and timer on unload (`entry.async_on_unload`).
- **CS-16** Follow applicable rules of the [Integration Quality Scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/).

## 4. Style details

- Names: `snake_case` functions/variables, `PascalCase` classes, `UPPER_CASE` constants; descriptive, no abbreviations (`partner`, not `ptnr`).
- Docstrings: one-line summary in imperative mood; Google style for arguments when needed. Every public module, class and function has one.
- Imports: absolute within the package; sorted by ruff (isort rules); `from __future__ import annotations` in every module.
- Logging: module logger `_LOGGER = logging.getLogger(__name__)`; lazy formatting (`_LOGGER.debug("Outcome %s", outcome)`), never f-strings in log calls; respect `PRIV-3`.
- Errors: catch specific exceptions only; never bare `except:`.
- Comments explain *why*, not *what*.

## 5. Testing

- **CS-17** Every acceptance scenario `SC-xx` has at least one test named `test_sc_xx_<short_name>`.
- **CS-18** Tests follow Arrange–Act–Assert and use frozen time (`freezer` fixture) instead of sleeps.
- **CS-19** `core/` requires 100 % branch coverage; the integration as a whole ≥ 95 %.
- **CS-20** Tests use placeholder data only (see [security guidelines](security.md)).

## 6. Git workflow

- **CS-21** Branches: `feat/<topic>`, `fix/<topic>`, `docs/<topic>`, `chore/<topic>`. `main` is always releasable.
- **CS-22** Commits follow [Conventional Commits](https://www.conventionalcommits.org/): `feat(matching): reset a match on a new mood (MATCH-18)`.
  Subject ≤ 72 characters, imperative, English; body explains *why*.
- **CS-23** Pull requests: small and focused, linked to requirement/scenario IDs, CI green, CHANGELOG updated.
- **CS-24** Releases: [Semantic Versioning](https://semver.org/), tag `vX.Y.Z` (pre-releases `vX.Y.Z-beta.N`), GitHub release notes from CHANGELOG; `manifest.json` version matches the tag. `.github/workflows/release.yml` enforces this and publishes the release; steps in [`CONTRIBUTING.md`](../../CONTRIBUTING.md#releasing).
