#!/bin/sh
# Start a TEST copy of the app (own app id and own settings folder, so a Shareet you are
# using is not touched), play a tone, record ~6 s with --toggle, and measure the sound.
# The test copy starts from the saved portal token in your real settings (no dialog).
cd "$(dirname "$0")/.."
export SHAREET_APP_ID=io.github.shareet.test
export SHAREET_CONFIG_DIR=/tmp/shareet_test_config
export PYTHONUNBUFFERED=1
mkdir -p "$SHAREET_CONFIG_DIR"
cp "$HOME/.config/shareet/settings.json" "$SHAREET_CONFIG_DIR/settings.json"
rm -f "$SHAREET_CONFIG_DIR/.touched"
scope="app-gnome-io.github.shareet-$$.scope"
systemd-run --user --scope --quiet --unit="$scope" python3 -m shareet > /tmp/shareet_app.log 2>&1 &
sleep 4
[ -n "$NO_TONE" ] || gst-launch-1.0 -q audiotestsrc freq=440 volume=0.5 ! audioconvert ! pulsesink &
tone=$!
python3 -m shareet --toggle
sleep 6
python3 -m shareet --toggle
sleep 4
kill $tone 2>/dev/null
newest=$(ls -t "$HOME/Videos/Shareet" | head -1)
echo "newest file: $newest"
~/bin/ffmpeg -hide_banner -i "$HOME/Videos/Shareet/$newest" -vn -af volumedetect -f null - 2>&1 | grep -E "mean_volume|max_volume"
systemctl --user stop "$scope" 2>/dev/null
