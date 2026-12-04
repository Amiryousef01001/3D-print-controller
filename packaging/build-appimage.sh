#!/bin/sh
# Build a self-contained x86_64 AppImage on glibc Linux. Requires gh, sha256sum, tar and pip network access.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$(uname -m)" = x86_64 ] || { echo 'Only x86_64 builds are supported.' >&2; exit 1; }
for tool in gh sha256sum tar; do command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }; done
WORK="$ROOT/build/appimage"
CACHE="$ROOT/build/appimage-cache"
DEST="$ROOT/dist"
mkdir -p "$WORK" "$CACHE" "$DEST"
PYTHON_ARCHIVE='cpython-3.12.16+20261201-x86_64-unknown-linux-gnu-install_only.tar.gz'
TOOL='appimagetool-x86_64.AppImage'
if [ ! -f "$CACHE/$PYTHON_ARCHIVE" ]; then gh release download 20261201 --repo astral-sh/python-build-standalone --pattern "$PYTHON_ARCHIVE" --dir "$CACHE"; fi
if [ ! -f "$CACHE/$TOOL" ]; then gh release download 1.9.1 --repo AppImage/appimagetool --pattern "$TOOL" --dir "$CACHE"; fi
printf '%s  %s\n' ed82eead6b80ced86c75b6c7ecaa204e2dc4cb5b780eea0475f68414595afe55 "$CACHE/$PYTHON_ARCHIVE" | sha256sum -c -
printf '%s  %s\n' ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0 "$CACHE/$TOOL" | sha256sum -c -
rm -rf "$WORK/AppDir"
APP="$WORK/AppDir"
mkdir -p "$APP/usr/python" "$APP/usr/share/printctl"
tar -xzf "$CACHE/$PYTHON_ARCHIVE" -C "$APP/usr/python" --strip-components=1
"$APP/usr/python/bin/python3" -m pip install --no-cache-dir --disable-pip-version-check -r "$ROOT/requirements.txt"
cp "$ROOT/server.py" "$ROOT/desktop.py" "$APP/usr/share/printctl/"
cp -R "$ROOT/static" "$APP/usr/share/printctl/static"
cp "$ROOT/packaging/appimage/AppRun" "$ROOT/packaging/appimage/printctl.desktop" "$ROOT/packaging/appimage/printctl.svg" "$APP/"
chmod +x "$APP/AppRun" "$CACHE/$TOOL"
# Extract-and-run avoids requiring FUSE on the build host.
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$CACHE/$TOOL" "$APP" "$DEST/PrintCTL-x86_64.AppImage"
chmod +x "$DEST/PrintCTL-x86_64.AppImage"
(cd "$DEST" && sha256sum PrintCTL-x86_64.AppImage > PrintCTL-x86_64.AppImage.sha256)
printf 'Built %s\n' "$DEST/PrintCTL-x86_64.AppImage"
