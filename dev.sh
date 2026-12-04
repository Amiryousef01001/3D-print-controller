#!/bin/sh
# Fast source-based developer workflow; packages are reused between runs.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$ROOT"
if [ "${1:-}" = "--update" ]; then
    git pull --ff-only
    shift
fi
if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi
# Skip pip entirely unless the requirements change or an import is missing.
STAMP=.venv/.printctl-requirements.sha256
SUM=$(sha256sum requirements.txt | cut -d ' ' -f 1)
if [ ! -f "$STAMP" ] || [ "$(cat "$STAMP")" != "$SUM" ] || ! .venv/bin/python -c 'import serial, PySide6' >/dev/null 2>&1; then
    .venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
    printf '%s\n' "$SUM" > "$STAMP"
fi
exec .venv/bin/python desktop.py "$@"
