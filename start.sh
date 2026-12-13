#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$ROOT_DIR/.venv"
OPTIMAL=0
CLIENT_ARGS=()

for arg in "$@"; do
  if [[ "$arg" == "--optimal" ]]; then
    OPTIMAL=1
  else
    CLIENT_ARGS+=("$arg")
  fi
done

if command -v python3 >/dev/null 2>&1; then
  BASE_PYTHON="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
  BASE_PYTHON="$(command -v python)"
else
  echo "Python 3.11+ is required. Install Python and run this script again." >&2
  exit 1
fi

"$BASE_PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else "Python 3.11 or newer is required")'

if [[ ! -x "$VENV_DIR/bin/python" ]]; then
  "$BASE_PYTHON" -m venv "$VENV_DIR"
fi
VENV_PYTHON="$VENV_DIR/bin/python"
echo "Using virtual environment: $VENV_DIR"
"$VENV_PYTHON" -m pip install --upgrade pip
"$VENV_PYTHON" -m pip --version

if (( OPTIMAL )); then
  "$VENV_PYTHON" -m pip install --prefer-binary -e "$ROOT_DIR"
else
  "$VENV_PYTHON" -m pip install -e "$ROOT_DIR"
fi

cd "$ROOT_DIR"
exec "$VENV_PYTHON" -m localmcp client "${CLIENT_ARGS[@]}"
