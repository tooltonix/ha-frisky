# End-to-end test

Black-box test against a real Home Assistant instance. It creates an admin, the two partners and a third ordinary
user (a household member such as a child) with random throwaway credentials, sets up Frisky through the
real config and options flow and plays through an evening: privacy, ownership (SC-60), no match → match →
accepted, statistics, the recorder database and a restart.

Requirements: Docker, uv and a free port 8123 (or another one with `PORT=8124`). Tested against Home Assistant 2026.12.3 (`stable` on 2026-12-21).

## Run it

```bash
./scripts/e2e.sh                      # uses ghcr.io/home-assistant/home-assistant:stable
HA_IMAGE=my/home-assistant:tag ./scripts/e2e.sh
```

The script copies `tests/e2e/config` to `tests/e2e/.run/` (git-ignored), mounts the integration read-only,
starts the container on that port and runs `tests/e2e/run_e2e.py`. The container writes its files as root; the
script removes them with the same image before the next run.

The configuration contains the recorder and logbook settings recommended in the README. At the end of the evening the
test searches the recorder database for any mood or answer and fails if it finds one (PRIV-7).

`custom_components/e2e_notify` is a test helper that registers `notify.mobile_app_alex` and
`notify.mobile_app_sam` and writes every call to `e2e_notifications.jsonl`, so the test can check exactly which
notifications were sent.

Never point the script at a production instance.
