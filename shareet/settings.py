"""Load and save the user's settings as a small JSON file."""

import json
import os

from shareet import migrate

CONFIG_DIR = os.environ.get("SHAREET_CONFIG_DIR", migrate.NEW_CONFIG)
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")

SETTINGS_VERSION = 2  # 2: the microphone is on by default

DEFAULTS = {
    "version": SETTINGS_VERSION,
    "language": "en",      # "en" or "ar"
    "source": "screen",    # "screen", "area" or "window"
    "fps": 60,             # 30 or 60
    "quality": "crisp",    # crisp, small, maximum, smallest
    "system_sound": True,
    "microphone": "default",  # "" = off, "default" = default input, or a device name
    "max_minutes": 0,      # stop by itself after this many minutes; 0 = no limit
    "countdown": 3,        # seconds of 3-2-1 before recording; 0 = off
    "mic_level": 100,      # percent of the system input volume, used while recording
    "system_level": 100,   # percent of the system sound that goes into the video
    "pointer": True,
    "show_keys": False,    # draw shortcuts like Ctrl+C at the bottom of the video
    "camera": False,       # round camera bubble on the screen
    "microphone_last": "default",  # the microphone that comes back when the capsule button is turned on
    "xwayland": False,     # run on XWayland so the capsule position can be remembered (needs a restart)
    "position": None,      # [x, y] of the capsule, where the desktop allows it
    "restore_tokens": {},  # portal tokens, so the screen picker is skipped next time
}


def load():
    settings = dict(DEFAULTS)
    saved = {}
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            saved = json.load(f)
    except (OSError, ValueError):
        pass  # first run, or a damaged file: use the defaults
    settings.update(saved)
    if saved and saved.get("version", 1) < SETTINGS_VERSION:
        # Older versions saved "microphone off" as a default. Turn it on once;
        # after that, the user's own choice is kept.
        settings["microphone"] = "default"
        settings["version"] = SETTINGS_VERSION
    return settings


def save(settings):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)
