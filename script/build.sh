#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$REPO_ROOT"

VENV_DIR=".venv_release"
PYTHON=${PYTHON:-python3}

echo "=== Building pyrandwallpaper (onefile) ==="

if [ ! -d "$VENV_DIR" ]; then
  echo "Creating virtualenv in $VENV_DIR"
  "$PYTHON" -m venv "$VENV_DIR"
fi

source "$VENV_DIR/bin/activate"

echo "Upgrading pip and installing Python deps from requirements.txt"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

rm -rf build dist pyrandwallpaper.spec

echo "Running PyInstaller (onefile, strip, clean)"
PYI_ADD_DATA="pyrandwallpaper/icon.png:."

pyinstaller --noconfirm --onefile --clean --strip --log-level WARN \
  --add-data "$PYI_ADD_DATA" \
  --name pyrandwallpaper pyrandwallpaper/tray.py

BIN_PATH="dist/pyrandwallpaper"

if [ ! -f "$BIN_PATH" ]; then
  echo "Build failed: $BIN_PATH not found" >&2
  exit 1
fi

if command -v strip >/dev/null 2>&1; then
  echo "Stripping symbols from binary"
  strip --strip-all "$BIN_PATH" || true
fi


echo "Cleaning PyInstaller build directories to save space"
rm -rf build __pycache__ *.spec

echo "Final artifact:" && ls -lh "$BIN_PATH"

ARCHIVE_NAME="pyrandwallpaper-$(date +%Y%m%d%H%M%S)-linux.tar.gz"
echo "Packaging artifact as $ARCHIVE_NAME (smaller transportable file)"
tar -C dist -czf "$ARCHIVE_NAME" pyrandwallpaper

echo "Build complete. Artifact: $ARCHIVE_NAME (contents: dist/pyrandwallpaper)"

if [ "${1:-}" = "--install" ]; then
  echo "Installing application..."
  mkdir -p ~/.local/bin
  mkdir -p ~/.local/share/applications

  cp "$BIN_PATH" ~/.local/bin/
  chmod +x ~/.local/bin/pyrandwallpaper

  cp pyrandwallpaper/pyrandwallpaper.desktop ~/.local/share/applications/
  
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database ~/.local/share/applications
  fi

  if ! echo "$PATH" | tr ':' '\n' | grep -q "$HOME/.local/bin"; then
    echo "Notice: Adding ~/.local/bin to your fish config for persistent PATH updates"
    FISH_CONFIG_DIR="$HOME/.config/fish"
    mkdir -p "$FISH_CONFIG_DIR/conf.d"
    echo '# Added by pyrandwallpaper installer
if not contains -- "$HOME/.local/bin" $PATH
    set -gx PATH "$HOME/.local/bin" $PATH
end' > "$FISH_CONFIG_DIR/conf.d/pyrandwallpaper.fish"
    
    export PATH="$HOME/.local/bin:$PATH"
  fi

  echo "Installation complete!"
  echo "The application is installed as:"
  echo "  - Menu entry: 'Caelestia Wallpaper' in your applications menu"
  echo "  - Command: 'pyrandwallpaper' in terminal"
  echo ""
  if ! command -v pyrandwallpaper >/dev/null 2>&1; then
    echo "NOTE: You may need to start a new terminal or run this command to use pyrandwallpaper now:"
    echo "    set -gx PATH \"$HOME/.local/bin\" \$PATH"
  fi
else
  echo "To install, run: $0 --install"
fi

deactivate || true

exit 0
