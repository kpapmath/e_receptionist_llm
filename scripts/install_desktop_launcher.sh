#!/usr/bin/env bash
# Add "Camping Louisa Guide" to the Ubuntu applications menu (and optionally the desktop).
#   scripts/install_desktop_launcher.sh            # normal window
#   KIOSK=1 scripts/install_desktop_launcher.sh    # opens full screen (guest screen)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ARGS=""; [ "${KIOSK:-0}" = "1" ] && ARGS="--fullscreen"
DEST="$HOME/.local/share/applications/camping-louisa-guide.desktop"
mkdir -p "$(dirname "$DEST")"
cat > "$DEST" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Camping Louisa Guide
Comment=Local guide for Platania, Pelion
Exec="$ROOT/.venv/bin/python" "$ROOT/desktop.py" $ARGS
Path=$ROOT
Icon=$ROOT/platania_guide/web/icon.png
StartupWMClass=camping-louisa-guide
Terminal=false
Categories=Education;Geography;
DESKTOP
chmod +x "$DEST"
command -v update-desktop-database >/dev/null && update-desktop-database "$HOME/.local/share/applications" || true
if [ -d "$HOME/Desktop" ]; then
  cp "$DEST" "$HOME/Desktop/" && chmod +x "$HOME/Desktop/camping-louisa-guide.desktop"
  # GNOME: mark the desktop icon as trusted so it launches without the "Allow launching" step
  command -v gio >/dev/null && gio set "$HOME/Desktop/camping-louisa-guide.desktop" metadata::trusted true 2>/dev/null || true
fi
echo "Installed: $DEST"
