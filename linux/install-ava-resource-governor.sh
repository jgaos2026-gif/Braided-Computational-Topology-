#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALL_ROOT="${BCT_GOVERNOR_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/jga/bct-computer/governor}"
PACKAGE_SOURCE="$REPO_ROOT/bct_computer"
APP_ROOT="$INSTALL_ROOT/app"
APP_STAGE="$INSTALL_ROOT/.app-staging.$$"

if [[ ! -f "$PACKAGE_SOURCE/governor.py" ]]; then
  echo "Run this installer from the checked-out BCT repository." >&2
  exit 2
fi
if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 3.10+ is required." >&2
  exit 2
fi
python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)' || {
  echo "Python 3.10 or newer is required." >&2
  exit 2
}
if [[ -e "$APP_ROOT" ]]; then
  echo "Code directory already exists: $APP_ROOT. Nothing was overwritten." >&2
  exit 3
fi
if [[ -e "$APP_STAGE" ]]; then
  echo "Staging path already exists: $APP_STAGE. Inspect it before retrying." >&2
  exit 3
fi

mkdir -p "$INSTALL_ROOT"
VENV="$INSTALL_ROOT/.venv"
if [[ ! -x "$VENV/bin/python" ]]; then
  python3 -m venv "$VENV"
fi

# The complete source test suite must pass three times before staging.
(
  cd "$REPO_ROOT"
  "$VENV/bin/python" -m compileall -q bct_computer tests
  for pass in 1 2 3; do
    echo "=== BCT FULL TEST PASS ${pass}/3 ==="
    "$VENV/bin/python" -m unittest discover -s tests -v
  done
)

cleanup() {
  if [[ -d "$APP_STAGE" ]]; then rm -rf -- "$APP_STAGE"; fi
}
trap cleanup EXIT

mkdir -m 700 "$APP_STAGE"
cp -a "$PACKAGE_SOURCE" "$APP_STAGE/bct_computer"

# Exercise the copied package before atomically promoting it to app/.
(
  cd "$APP_STAGE"
  export PYTHONPATH="$APP_STAGE"
  export BCT_ROOT="$INSTALL_ROOT"
  export BCT_STATE="$INSTALL_ROOT/state"
  for command in status proof braid; do
    echo "=== INSTALLED CLI SMOKE: $command ==="
    "$VENV/bin/python" -m bct_computer.cli "$command"
  done
  "$VENV/bin/python" -m bct_computer.cli governor sample
  "$VENV/bin/python" -m bct_computer.cli governor profile
)

mv -- "$APP_STAGE" "$APP_ROOT"
LAUNCHER="$INSTALL_ROOT/bct-governor"
cat > "$LAUNCHER" <<'LAUNCH'
#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT/app"
export BCT_ROOT="${BCT_ROOT:-$ROOT}"
export BCT_STATE="${BCT_STATE:-$ROOT/state}"
exec "$ROOT/.venv/bin/python" -m bct_computer.cli "$@"
LAUNCH
chmod 700 "$LAUNCHER"

echo "BCT / AVA Resource Governor installed for this user."
echo "Launcher: $LAUNCHER"
echo "No sudo, system service, kernel module, or global shell configuration was changed."
