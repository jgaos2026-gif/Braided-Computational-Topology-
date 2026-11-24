#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALL_ROOT="${BCT_GOVERNOR_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/jga/bct-computer/governor}"
PACKAGE_SOURCE="$REPO_ROOT/bct_computer"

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

mkdir -p "$INSTALL_ROOT"
VENV="$INSTALL_ROOT/.venv"
if [[ ! -x "$VENV/bin/python" ]]; then
  python3 -m venv "$VENV"
fi

# Validate before staging code. No existing app directory or state is overwritten.
(
  cd "$REPO_ROOT"
  "$VENV/bin/python" -m unittest discover -s tests -v
)

APP_ROOT="$INSTALL_ROOT/app"
if [[ -e "$APP_ROOT" ]]; then
  echo "Code directory already exists: $APP_ROOT. Installer will not overwrite it." >&2
  echo "Move it aside after reviewing/backing it up, then rerun." >&2
  exit 3
fi
mkdir -p "$APP_ROOT"
cp -a "$PACKAGE_SOURCE" "$APP_ROOT/bct_computer"

LAUNCHER="$INSTALL_ROOT/bct-governor"
cat > "$LAUNCHER" <<'LAUNCH'
#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT/app"
exec "$ROOT/.venv/bin/python" -m bct_computer.cli "$@"
LAUNCH
chmod 700 "$LAUNCHER"

echo "BCT / AVA Resource Governor installed for this user."
echo "Launcher: $LAUNCHER"
echo "Try: $LAUNCHER governor recommend"
echo "No sudo, system service, kernel module, or global shell configuration was changed."
