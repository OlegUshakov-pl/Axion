#!/bin/sh
# Axion — one-command developer setup (POSIX).
# Creates .venv, installs dev + optional kernel deps, then runs verification.
set -eu
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
echo "=== Axion setup ==="
"$PY" -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" || {
    echo "Python 3.11+ is required." >&2; exit 1; }

if [ ! -d .venv ]; then
    echo "Creating virtual environment in .venv ..."
    "$PY" -m venv .venv
fi
VPY=".venv/bin/python"

echo "Installing dev dependencies ..."
"$VPY" -m pip install --upgrade pip -q
"$VPY" -m pip install -e . -r requirements-dev.txt -q

if [ "${AXION_SKIP_KERNEL:-0}" != "1" ]; then
    echo "Installing optional OpenCascade kernel ..."
    "$VPY" -m pip install -r requirements-kernel.txt -q || echo "kernel install skipped"
fi

echo "Running verification ..."
if command -v node >/dev/null 2>&1; then
    CHROMIUM_PATH="${CHROMIUM_PATH:-}" "$VPY" tools/verify.py
else
    echo "node not found; skipping node/browser suites."
fi

echo "=== Setup finished. Start with: ./start.sh ==="
