<p align="center">
  <img src="data/icons/io.github.shareet.svg" alt="Shareet logo" width="96">
</p>

# Shareet

A small screen recorder for Linux (GNOME on Wayland), written in Python, GTK 3 and GStreamer.
In Arabic the name is شريط ("bar").

## Screenshots

The control bar, closed and open:

![Control bar](docs/screenshots/bar.png)
![Control bar with options](docs/screenshots/bar-expanded.png)

Choosing an area (confirm with the check button, Enter or a double-click):

![Area picker](docs/screenshots/area-picker.png)

The pictures are drawn by `python3 -I tests/render_screenshots.py`.

## Features

- Record the whole screen, a rectangle you draw, or a single window
- Area picker with a check button under the selection (Enter and double-click work too)
- 30 or 60 frames per second, four quality levels
- System sound and a microphone, mixed into one AAC track
- Voice clean-up for the microphone, own level slider and live level meter
- Pause and resume (paused time is not in the video)
- A small bar that fades while recording and becomes solid when you point at it
- Mouse pointer in the video, on or off
- Round camera bubble you can move and resize
- Shortcuts you press (like Ctrl+Alt+R) shown at the bottom of the video, if you allow it
- 3-2-1 countdown, stop after a set time, stop when the disk is nearly full
- After a recording: thumbnail card with Open, Folder, Copy path, quick cut and GIF maker
- Top-bar icon with a menu (record, pause, settings, language)
- English and Arabic (right-to-left) interface
- Videos go to `~/Videos/Shareet`, settings to `~/.config/shareet/settings.json`
- Global shortcuts: Ctrl+Alt+R start/stop, Ctrl+Alt+P pause/resume

Encoders are tried in this order: VAAPI, NVENC, x264, OpenH264. The first one that really opens is used.

## Requirements

A normal GNOME desktop on Wayland already has most of these:

- Python 3 with `python3-gi`, GTK 3
- GStreamer with the `good`, `bad`, `ugly`, `libav` and `pipewire` plugins
- PipeWire, `pactl`
- `xdg-desktop-portal` with a backend (`xdg-desktop-portal-gnome`, `-kde`, ...)

Optional:

- `ffmpeg`: cut and GIF buttons on the result card
- `intel-media-va-driver` (Intel) or `mesa-va-drivers` (AMD): VAAPI encoding. NVIDIA uses NVENC with the normal driver.
- RNNoise plugin for the best microphone clean-up: `./tools/install_rnnoise.sh` (needs git, gcc/g++, make, python3-venv)

## Install

### Option 1: install script

    git clone <this repository>
    cd shareet
    ./install.sh        # menu entry, icons, and the app id the portal needs for shortcuts
    ./shareet.sh        # or start "Shareet" from the app menu

The menu entry points at this folder, so keep the folder where it is. Start Shareet from the
menu entry (not from a terminal) so the shortcuts portal can see the app id.

### Option 2: Flatpak (build it yourself)

    flatpak install flathub org.gnome.Platform//50 org.gnome.Sdk//50 org.flatpak.Builder
    flatpak run org.flatpak.Builder --user --install --force-clean build-dir flatpak/io.github.shareet.yml
    flatpak run io.github.shareet

The recipe builds `pactl`, `ffmpeg` and the RNNoise plugin too, so the first build takes a while.
If `rofiles-fuse` fails in your environment, add `--disable-rofiles-fuse`.
NVENC needs the NVIDIA Flatpak GL extension; without a GPU encoder, OpenH264 is used.

## Uninstall

    ./uninstall.sh                          # script install: removes the menu entry and icons
    flatpak uninstall io.github.shareet     # Flatpak install

Settings (`~/.config/shareet`) and videos (`~/Videos/Shareet`) stay. Delete them by hand if you want.

## GNOME top-bar icon (AppIndicator extension)

GNOME does not show tray icons by itself. For the Shareet icon in the top bar, enable the
"AppIndicator and KStatusNotifierItem Support" extension (on Ubuntu it is already installed):

    gnome-extensions enable ubuntu-appindicators@ubuntu.com

On other distributions install the extension first, then log out and in. Without it Shareet still works:
use the bar, or the keyboard shortcuts.

## Shortcut display and the `input` group

Wayland does not let an app see keys pressed in other programs. To draw shortcuts in the video, Shareet reads
the keyboard from `/dev/input`. That needs your user in the `input` group:

    sudo usermod -aG input $USER     # then log out and in again

Be aware: this group lets any program you run read all your keystrokes. Shareet draws only combinations
with Ctrl, Alt or Super held (never plain typing) and reads the keyboard only while a recording runs.
Without the group, the option switches itself off and tells you why. This is optional.

## Usage notes

- The first time, the desktop asks which screen or window to share. The choice is remembered.
- While recording, the bar stays on screen with the timer, faded until you point at it. Wayland cannot hide one
  window from a screen capture, so a faded bar can still be seen in a screen or area video. Move it out of the
  recorded area, or use window capture, which never contains the bar.
- The camera bubble is a normal window, so screen and area recordings contain it.
- Area recording: drag a rectangle, then press the check button under it (or Enter, or double-click). Esc cancels.
- Mouse highlight and click ripples are not available: Wayland does not give apps the pointer position over other windows.

## Troubleshooting

- **No shortcuts (Ctrl+Alt+R)**: start Shareet from the menu entry, not a terminal. If your desktop has no
  GlobalShortcuts portal, bind two custom shortcuts to `shareet.sh --toggle` and `shareet.sh --pause`.
- **No icon in the top bar**: enable the AppIndicator extension (see above).
- **No sound in the video**: Shareet records the default output and the microphone you pick. If nothing played and
  the microphone is off, the audio track is silent. A "No sound was recorded" notice appears in that case.
- **Microphone too loud or distorted**: a high system input volume clips before any filter. Keep it around 30-40%
  and use the Shareet level slider.
- **Black picture in the area picker**: it uses a frame from the screen share, so it should not happen. Report it with
  your desktop and portal backend.
- **Cut and GIF buttons are grey**: install `ffmpeg`.
- **Slow or choppy video**: choose 30 fps or a lighter quality. Check the encoder line printed at start.
- **Settings reset**: delete `~/.config/shareet/settings.json`.

## Tests

Most tests run without a portal. A few need a real screen, microphone or camera.

    python3 -I tests/overlay_logic.py       # area picker and countdown logic
    python3 -I tests/bar_opacity.py         # the bar fades while recording
    python3 -I tests/area_flow.py           # after the area is confirmed: picker closed, bar back, faded
    python3 -I tests/countdown_flow.py      # countdown and cancel flow
    python3 -I tests/headless_recording.py nvenc   # test picture, audio, pause, crop
    python3 -I tests/real_recording.py      # real screen (answer the picker dialog)

See the `tests/` folder for the rest.

## License

MIT, see [LICENSE](LICENSE). Copyright (c) 2026 Omar Talaat Mahmoud.
