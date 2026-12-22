#!/usr/bin/env bash
# Install the test environment for one Home Assistant version into the active Python.
#
#   scripts/install-test-env.sh 0.13.232   # pytest-homeassistant-custom-component version
#   scripts/install-test-env.sh latest
#
# Home Assistant pins its own dependency versions in package_constraints.txt. Without them, newer
# releases of indirect dependencies (habluetooth, pycares, ...) break the test plugin, so the
# second step reinstalls under exactly those constraints.
set -euo pipefail

VERSION="${1:?version or latest}"
SPEC="pytest-homeassistant-custom-component"
[[ "$VERSION" != "latest" ]] && SPEC="$SPEC==$VERSION"

uv pip install --no-config "$SPEC" ruff mypy
CONSTRAINTS="$(mktemp)"
python - <<'PY' > "$CONSTRAINTS"
import pathlib, homeassistant
constraints = pathlib.Path(homeassistant.__file__).with_name("package_constraints.txt").read_text()
print(constraints)
if "aiodns==3." in constraints and "pycares" not in constraints:
    print("pycares<5")  # aiodns 3.x (Home Assistant before 2026) breaks with pycares 5
PY
uv pip install --no-config "$SPEC" ruff mypy -c "$CONSTRAINTS"
python -c "import homeassistant.const as c, sys; print('Home Assistant', c.__version__, 'on Python', sys.version.split()[0])"
