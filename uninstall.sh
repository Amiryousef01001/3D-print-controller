#!/bin/sh
set -eu
DATA_HOME=${XDG_DATA_HOME:-"$HOME/.local/share"}
APP_DIR="$DATA_HOME/printctl"
DESKTOP_FILE="$DATA_HOME/applications/printctl.desktop"
printf 'Remove the per-user PrintCTL installation at %s? [y/N] ' "$APP_DIR"
read -r answer
case "$answer" in y|Y|yes|YES) ;; *) echo 'Cancelled.'; exit 0;; esac
rm -f -- "$DESKTOP_FILE"
rm -rf -- "$APP_DIR"
echo 'PrintCTL uninstalled. Stop any running instance separately.'
