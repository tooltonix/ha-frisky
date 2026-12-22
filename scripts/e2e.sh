#!/usr/bin/env bash
# Run the end-to-end test against a throwaway Home Assistant container.
set -euo pipefail

HA_IMAGE="${HA_IMAGE:-ghcr.io/home-assistant/home-assistant:stable}"
NAME="${NAME:-ha-frisky-e2e}"
PORT="${PORT:-8123}" # on this computer; 8123 may be taken by another Home Assistant
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RUN="$ROOT/tests/e2e/.run"

# The container writes its files as root. Remove them with the same image, otherwise a second
# run would silently reuse the old, already onboarded configuration.
clean_run() {
  [[ -e "$RUN" ]] || return 0
  if ! rm -rf "$RUN" 2>/dev/null; then
    docker run --rm -v "$RUN:/e2e-run" --entrypoint rm "$HA_IMAGE" -rf /e2e-run/config
    rm -rf "$RUN"
  fi
}

docker rm -f "$NAME" >/dev/null 2>&1 || true
clean_run
mkdir -p "$RUN"
cp -r "$ROOT/tests/e2e/config" "$RUN/config"

docker run -d --name "$NAME" -p "$PORT:8123" \
  -v "$RUN/config:/config" \
  -v "$ROOT/custom_components/frisky:/config/custom_components/frisky:ro" \
  ${DOCKER_EXTRA_ARGS:-} "$HA_IMAGE" >/dev/null
trap 'docker rm -f "$NAME" >/dev/null 2>&1 || true' EXIT

uv run python "$ROOT/tests/e2e/run_e2e.py" --url "http://localhost:$PORT" --config "$RUN/config" \
  --restart-cmd "docker restart $NAME"
