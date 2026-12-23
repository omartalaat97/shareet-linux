<p align="center">
  <img src="data/icons/io.github.shareet.svg" alt="Shareet logo" width="112">
</p>

<h1 align="center">Shareet</h1>

<p align="center"><b>A tiny floating capsule that records your Linux screen.</b><br>
Wayland-native, GPU-encoded, with clean microphone sound.</p>

<p align="center">
  <img src="docs/screenshots/capsule.png" alt="Shareet capsule, closed" height="74">
  &nbsp;&nbsp;
  <img src="docs/screenshots/capsule-recording.png" alt="Shareet capsule while recording" height="74">
</p>

Shareet is a screen recorder for GNOME on Wayland, written in Python, GTK 3 and GStreamer. It stays out of
your way: a small capsule you can put anywhere, that unrolls into a strip when you need it and shrinks back
to a faded timer while you record. In Arabic the name is شريط ("strip").

## Screenshots

Click the capsule and it unrolls like a tape strip: what to capture, microphone, system sound, Record. It is a compact pill, about 34 px tall.

![The capsule, unrolled](docs/screenshots/capsule-unrolled.png)

While recording it is a small see-through capsule with a pulsing dot and the timer. Point at it to get Pause and Stop.

![The capsule while recording](docs/screenshots/capsule-recording.png)

Everything else lives in one clean Settings window.

<p align="center"><img src="docs/screenshots/settings.png" alt="Settings window" width="360"></p>

Choose an area: drag a rectangle, then press the round check button under it (Enter and double-click work too).

![Area picker](docs/screenshots/area-picker.png)

## Features

- **Record** the whole screen, a rectangle you draw, or a single window
- **GPU encoding** to H.264 in MP4. Order tried: VAAPI, NVENC, x264, OpenH264. The first one that really opens is used.
- **Sound**: system sound and a microphone, mixed into one AAC track
- **Clean voice**: high-pass filter, WebRTC noise suppression and gain, and RNNoise (optional) for the microphone
- **Pause and resume**: the paused time is not in the video
- **Camera bubble**: a round webcam window you can move and resize
- **Shortcut display**: show the shortcuts you press (like Ctrl+Alt+R) at the bottom of the video
- **Countdown** (3-2-1) before recording, **auto-stop** after a set time or when the disk is nearly full
- **After a recording**: a card with a thumbnail, Open, Folder, Copy path, a lossless quick cut and a GIF maker
- **Top-bar icon** with a menu (record, pause, settings, language) when the AppIndicator extension is on
- **Global shortcuts**: Ctrl+Alt+R start/stop, Ctrl+Alt+P pause/resume
- **English and Arabic** (right-to-left) interface
- Videos go to `~/Videos/Shareet`, settings to `~/.config/shareet/settings.json`

## Requirements

A normal GNOME desktop on Wayland already has most of these:

- Python 3 with `python3-gi` and GTK 3
- GStreamer with the `good`, `bad`, `ugly`, `libav` and `pipewire` plugins
- PipeWire and `pactl`
- `xdg-desktop-portal` with a backend (`xdg-desktop-portal-gnome`, `-kde`, ...)

On Ubuntu or Debian, this installs them (a fresh Ubuntu 24.04 misses `gir1.2-gst-plugins-base-1.0`,
`python3-gi-cairo` and `gstreamer1.0-plugins-bad`):

    sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-gst-plugins-base-1.0 \
        gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly \
        gstreamer1.0-libav gstreamer1.0-pipewire pulseaudio-utils

Ubuntu 24.04 has no `webrtcdsp` element, so there the microphone gets the high-pass filter (and RNNoise if
built) but no WebRTC noise suppression or automatic gain.

Optional:

- `ffmpeg`: the cut and GIF buttons on the result card
- `intel-media-va-driver` (Intel) or `mesa-va-drivers` (AMD) for VAAPI. NVIDIA uses NVENC with the normal driver.
  Shareet times each encoder at startup and skips a GPU encoder that is too slow for real time (some older
  AMD GPUs). To force one, start it with `SHAREET_ENCODER=x264` (or `vaapi`, `nvenc`, `openh264`).
- The RNNoise plugin, built once with `./tools/install_rnnoise.sh` (needs git, gcc/g++, make, python3-venv and internet)

## Install

### Option 1: install script

    git clone https://github.com/omartalaat97/shareet-linux.git
    cd shareet-linux
    ./install.sh        # menu entry, icons, and the app id the portal needs for shortcuts
    ./shareet.sh        # or start "Shareet" from the app menu

The menu entry points at this folder, so keep it where it is. Start Shareet from the menu entry rather than a
terminal, so the shortcuts portal can see the app id.

### Option 2: Flatpak

    flatpak install flathub org.gnome.Platform//50 org.gnome.Sdk//50 org.flatpak.Builder
    flatpak run org.flatpak.Builder --user --install --force-clean build-dir flatpak/io.github.shareet.yml
    flatpak run io.github.shareet

The recipe also builds `pactl`, `ffmpeg` and the RNNoise plugin, so the first build takes a while. If
`rofiles-fuse` fails in your environment, add `--disable-rofiles-fuse`. NVENC needs the NVIDIA Flatpak GL
extension; without a GPU encoder, OpenH264 is used.

### Option 3: Snap

Install it from the edge channel of the Snap Store:

    sudo snap install shareet --edge
    sudo snap connect shareet:audio-record      # the microphone: run this once
    snap connections shareet                     # see what is connected

The microphone needs that one `snap connect` until the Store approves auto-connect for `audio-record`.
Until then, when the microphone is on and the interface is not connected, a notice tells you what to run.
System sound (`audio-playback`) connects by itself; if it is silent, run `sudo snap connect shareet:audio-playback`.

Strict confinement keeps the permissions apart, so check `snap connections shareet` if a sound or the camera is silent.
The screen share goes through the desktop portal, which asks you every time (and remembers the choice).

The shortcut display reads the keyboard, so it needs one more permission, and your user in the `input` group
(see below):

    sudo snap connect shareet:raw-input

Without it Shareet works the same, minus that option: when you turn it on, a notice tells you what to run.

Build it yourself (the recipe is `snap/snapcraft.yaml`; it builds on Ubuntu 24.04; running it inside the sandbox is still to be checked):

    sudo snap install snapcraft --classic
    sudo snap install lxd
    sudo lxd init --auto
    sudo usermod -aG lxd $USER          # log out and in again
    snapcraft                            # in the folder of this repository: makes shareet_0.1.0_amd64.snap
    sudo snap install --dangerous ./shareet_0.1.0_amd64.snap
    sudo snap connect shareet:audio-record
    sudo snap connect shareet:audio-playback
    shareet

Things to check in the sandbox: the screen picker dialog, a recording with the microphone, the top-bar icon (the
snap needs the `unity7` interface for its D-Bus name), and the GPU encoders (VAAPI and NVENC; without them x264 is used).

### Uninstall

    ./uninstall.sh                          # script install: removes the menu entry and icons
    flatpak uninstall io.github.shareet     # Flatpak install
    sudo snap remove shareet                # Snap install

Your settings (`~/.config/shareet`) and videos (`~/Videos/Shareet`) stay. Delete them by hand if you want.

## Usage

1. **Click the capsule** to unroll it. Pick *Screen*, *Area* or *Window*, switch the microphone and system sound
   on or off, and press **Record**. Point at the microphone or speaker button and a slim volume slider pops up
   above it: the microphone level, and how loud the system sound is in the video.
2. The first time, the desktop asks which screen or window to share. The choice is remembered.
3. While recording, the capsule shrinks to a faded dot and timer, and stays on screen. **Point at it** for Pause and
   Stop. You can also use Ctrl+Alt+R and Ctrl+Alt+P, or the icon in the top bar.
4. When you stop, a card shows the video with Open, Folder, Copy path, cut and GIF.

**Move the capsule** by dragging it anywhere. **Right-click** it for the desktop's window menu, which has
*Always on top*. The **eye** button at the end of the strip hides the capsule completely; Shareet keeps running
(and keeps recording, if it is) with its icon in the top bar. Bring the capsule back with **Show Shareet** in
that icon's menu, or by starting Shareet again from the app launcher. Pause and Stop work from the same menu.
The **gear** opens the Settings: quality, frame rate, mouse pointer, microphone and its level,
countdown, time limit, camera bubble, shortcut display, language, videos folder.

### Where the capsule stays

GNOME on Wayland does not let an app read or set where its window is, so Shareet cannot restore the capsule's
position by itself. What works:

- Dragging works, and the capsule keeps its place as long as Shareet runs. Shareet never hides or minimises it
  while it runs, so it does not jump.
- For a position that survives restarts, turn on **Remember the capsule position** in the Settings and restart.
  Shareet then runs on XWayland, which can place windows. Everything else works the same, but text on a
  fractionally scaled screen may look slightly softer.
- On Wayland, "always on top" is up to the desktop. The right-click window menu has it.

### Area recording

Drag a rectangle; drag again to change it. The round check button under it, Enter or a double-click confirms and
starts the recording (after the countdown, if one is set). Esc cancels. The picker shows a fresh picture of the
screen, so it works even where see-through windows come out black.

### Shortcut display and the `input` group

Wayland does not let an app see keys pressed in other programs. To draw shortcuts in the video, Shareet reads the
keyboard from `/dev/input`, which needs your user in the `input` group:

    sudo usermod -aG input $USER     # then log out and in again
    # Snap only, one more step: sudo snap connect shareet:raw-input

This group lets any program you run read all your keystrokes. Shareet draws only combinations with Ctrl, Alt or
Super held (never plain typing), and reads the keyboard only while a recording runs. Without the group the option
switches itself off and tells you why. It is optional.

### Top-bar icon (AppIndicator extension)

GNOME shows no tray icons by itself. For the Shareet icon in the top bar, enable the *AppIndicator and
KStatusNotifierItem Support* extension (on Ubuntu it is already installed):

    gnome-extensions enable ubuntu-appindicators@ubuntu.com

Without it Shareet still works: use the capsule, the gear, or the keyboard shortcuts. If your desktop has no
GlobalShortcuts portal, bind two custom shortcuts to `shareet.sh --toggle` and `shareet.sh --pause`.

## How the sound works

The microphone is mono 48 kHz and goes through this chain (`shareet/voice.py`):

1. high-pass filter (cuts rumble and thumps)
2. WebRTC audio processing: noise suppression, automatic gain (up to +30 dB) and a limiter
3. RNNoise, a small neural network that mutes everything that is not a voice (needs the plugin, see above)

Steady noise (fans, hiss, hum) is removed almost completely. A second person talking nearby, or music, sounds like
a voice to RNNoise and stays.

**Microphone level.** The slider in the Settings is Shareet's own level, as a share of the system input volume
(system 100% with Shareet 50% gives 50%). While recording, Shareet sets the system input volume to that value, so
a hot input is turned down before it clips, and puts it back when the recording ends. The original value is
also kept in `~/.config/shareet/mic_restore.json`, so it is restored on quit, on SIGTERM, SIGINT and SIGHUP, and
at the next start after a crash. A very high input volume clips the sound before any filter sees it: Shareet shows a
notice above 70%. About 30-40% is cleaner.

## Limits of Wayland

- Wayland cannot hide one window from a capture. While recording, the capsule stays on screen, faded to 35% until
  you point at it. A faded capsule can still be seen in a screen or area video: drag it out of the recorded area, or
  use window capture, which never contains it.
- The camera bubble is a normal window, so screen and area recordings contain it. A window recording does not, and an
  area recording only shows it if it is inside the area.
- Mouse highlight and click ripples are not possible: apps get neither the pointer position nor the clicks over
  other windows.

## Troubleshooting

- **No shortcuts (Ctrl+Alt+R)**: start Shareet from the menu entry, not from a terminal. See the GlobalShortcuts note above.
- **No icon in the top bar**: enable the AppIndicator extension.
- **The capsule starts in a different place**: see *Where the capsule stays*.
- **The capsule is gone**: you pressed the hide button. Use **Show Shareet** in the top-bar menu, or start Shareet
  again from the app launcher.
- **No sound in the video**: Shareet records the default output and the microphone you pick. If nothing was playing and
  the microphone is off, the audio track is silent, and a "No sound was recorded" notice appears.
- **Microphone too loud or distorted**: keep the system input volume near 30-40% and use the Shareet level slider.
- **Cut and GIF buttons are grey**: install `ffmpeg`.
- **Choppy video**: choose 30 fps or a lighter quality. The chosen encoder is printed at the start
  (`~/.local/state/shareet/shareet.log` when started from the menu).
- **Settings look wrong**: delete `~/.config/shareet/settings.json`.

## Development

Most tests run without a portal. A few need a real screen, microphone or camera.

    python3 -I tests/capsule_states.py      # closed, unrolled, recording, hover, ghost
    python3 -I tests/capsule_drag.py        # click unrolls, drag moves
    python3 -I tests/capsule_volume.py      # hover volume sliders, short tooltips, whole-head click
    python3 -I tests/capsule_hide.py        # hide button, tray menu, hidden while recording
    python3 -I tests/single_instance_check.py   # one copy in a snap: second start, --toggle, --pause
    python3 -I tests/capsule_animation.py   # the unroll happens in steps
    python3 -I tests/capsule_position.py    # position on Wayland and on XWayland
    python3 -I tests/settings_window_check.py
    python3 -I tests/area_flow.py           # area flow: picker closed, capsule back and faded
    python3 -I tests/overlay_logic.py       # area picker and countdown logic
    python3 -I tests/countdown_flow.py
    python3 -I tests/headless_recording.py nvenc   # test picture, audio, pause, crop: no portal needed
    python3 -I tests/real_recording.py      # real screen (answer the picker dialog)
    python3 -I tests/render_screenshots.py  # draws the pictures in docs/screenshots

The `tests/` folder has more: sound, camera, encoders, tray, media and result card checks.

## License

MIT, see [LICENSE](LICENSE). Copyright (c) 2026 Omar Talaat Mahmoud.
