#!/usr/bin/env bash
# Run the CI version matrix (.github/workflows/tests.yml) locally, one throwaway container per row.
#
#   scripts/matrix.sh              # all rows
#   scripts/matrix.sh 0.13.232     # one row, by pytest-homeassistant-custom-component version
#
# Why containers: the older Home Assistant releases need packages that are compiled during installation
# (e.g. pyspeex-noise), and the official Python images bring the compiler. The project is mounted read-only;
# nothing is written to it. Keep the rows in sync with the CI workflow.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UV_VERSION="${UV_VERSION:-0.14.0}"

# python  plugin    Home Assistant
ROWS=(
  "3.13 0.13.232"   # 2025.4 (minimum)
  "3.13 0.13.313"   # 2026.2, last release on Python 3.13
  "3.14 0.13.375"   # 2026.10, pinned in uv.lock
  "3.14 latest"     # newest release available for tests
)

failed=0
for row in "${ROWS[@]}"; do
  read -r python phcc <<<"$row"
  [[ $# -gt 0 && "$1" != "$phcc" ]] && continue
  echo "== Python $python, plugin $phcc"
  # --python is needed: without it, uv may pick a newer interpreter than the image's.
  if ! docker run --rm -v "$ROOT:/src:ro" -w /src -e PYTHONDONTWRITEBYTECODE=1 "python:$python-bookworm" bash -c "
      pip install -q --root-user-action=ignore uv==$UV_VERSION 2>/dev/null
      uv venv -q --python /usr/local/bin/python$python /venv && . /venv/bin/activate
      scripts/install-test-env.sh $phcc | tail -1
      python -m pytest -q -p no:cacheprovider | tail -1"; then
    failed=1
  fi
done
exit "$failed"
