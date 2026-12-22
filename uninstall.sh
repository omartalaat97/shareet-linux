#!/bin/sh
# Remove what install.sh added. Settings and videos are kept.
app_id="io.github.shareet"
rm -f "$HOME/.local/share/applications/$app_id.desktop"
rm -f "$HOME"/.local/share/icons/hicolor/*/apps/"$app_id".png
rm -f "$HOME/.local/share/icons/hicolor/scalable/apps/$app_id.svg"
rm -f "$HOME/.local/share/icons/hicolor/symbolic/apps/$app_id-symbolic.svg"
gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
echo "Removed the Shareet menu entry and icons."
echo "Settings stay in ~/.config/shareet and videos in ~/Videos/Shareet."
