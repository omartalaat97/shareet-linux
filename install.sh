#!/bin/sh
# Register Shareet as a desktop app: menu entry, icons, and the app id the portal
# needs for global shortcuts. Nothing is copied: the entry points at this folder.
set -e
here="$(cd "$(dirname "$0")" && pwd)"
app_id="io.github.shareet"
target="$HOME/.local/share/applications/$app_id.desktop"

python3 -I "$here/tools/make_icons.py"
gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true

# The old Laqta menu entry is not needed any more.
rm -f "$HOME/.local/share/applications/io.github.laqta_linux.desktop"

mkdir -p "$(dirname "$target")"
cat > "$target" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Shareet
Name[ar]=شريط
Comment=Screen recorder
Exec=$here/shareet.sh %U
Icon=$app_id
Terminal=false
Categories=AudioVideo;Recorder;
StartupNotify=false
DBusActivatable=false
DESKTOP
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
echo "Installed $target"
