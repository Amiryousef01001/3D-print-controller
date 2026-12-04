#!/bin/sh
# Install only for the current user. No sudo or system configuration changes.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
DATA_HOME=${XDG_DATA_HOME:-"$HOME/.local/share"}
APP_DIR="$DATA_HOME/printctl"
DESKTOP_DIR="$DATA_HOME/applications"
command -v python3 >/dev/null 2>&1 || { echo 'Python 3 is required.' >&2; exit 1; }
mkdir -p "$APP_DIR" "$DESKTOP_DIR"
if [ "$ROOT" != "$APP_DIR" ]; then
    cp "$ROOT/server.py" "$ROOT/requirements.txt" "$ROOT/run.sh" "$APP_DIR/"
    mkdir -p "$APP_DIR/static"
    cp "$ROOT/static/index.html" "$ROOT/static/style.css" "$ROOT/static/app.js" "$APP_DIR/static/"
fi
python3 -m venv "$APP_DIR/.venv" || { echo 'Could not create virtual environment. Install your distribution python3-venv package.' >&2; exit 1; }
"$APP_DIR/.venv/bin/python" -m pip install -r "$APP_DIR/requirements.txt"
chmod +x "$APP_DIR/run.sh"
# Desktop Exec values use double quotes, not shell quoting.
PRINTCTL_DIR="$APP_DIR" PRINTCTL_DESKTOP="$DESKTOP_DIR/printctl.desktop" python3 - <<'PY'
import os
from pathlib import Path
app = Path(os.environ['PRINTCTL_DIR'])
exec_path = str(app / 'run.sh')
# Exec is parsed by the desktop environment, not a shell.
escaped = exec_path.replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$').replace('%', '%%')
Path(os.environ['PRINTCTL_DESKTOP']).write_text(
    '[Desktop Entry]\nType=Application\nName=PrintCTL\nComment=Local 3D printer dashboard\n'
    f'Exec="{escaped}" --open\nIcon=applications-engineering\nTerminal=true\nCategories=Utility;Engineering;\n', encoding='utf-8')
PY
printf '\nInstalled PrintCTL for this user. Launch it from your application menu or run:\n  %s/run.sh --open\n' "$APP_DIR"
printf 'A terminal remains open while the server is running. Closing it disconnects the app; it does not turn off heaters.\n'
