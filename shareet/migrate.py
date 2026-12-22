"""One-time move of the old Laqta folders to the Shareet names."""

import json
import os
import shutil

HOME = os.path.expanduser("~")
# Where the user's files go. A Flatpak sets these two variables to its own folders.
CONFIG_HOME = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
DATA_HOME = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")

OLD_CONFIG = os.path.join(CONFIG_HOME, "laqta")
NEW_CONFIG = os.path.join(CONFIG_HOME, "shareet")
OLD_DATA = os.path.join(DATA_HOME, "laqta")
NEW_DATA = os.path.join(DATA_HOME, "shareet")
OLD_DESKTOP = os.path.join(DATA_HOME, "applications", "io.github.laqta_linux.desktop")


def move_config():
    """Move settings and the mic restore file. Portal tokens belong to the old app id, so drop them."""
    if not os.path.isdir(OLD_CONFIG) or os.path.exists(NEW_CONFIG):
        return
    shutil.move(OLD_CONFIG, NEW_CONFIG)
    settings_file = os.path.join(NEW_CONFIG, "settings.json")
    try:
        with open(settings_file, encoding="utf-8") as f:
            settings = json.load(f)
        settings["restore_tokens"] = {}
        with open(settings_file, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2, ensure_ascii=False)
    except (OSError, ValueError):
        pass  # no settings file or a damaged one: nothing to clean
    stray_desktop = os.path.join(NEW_CONFIG, "io.github.laqta_linux.desktop")
    if os.path.exists(stray_desktop):
        os.remove(stray_desktop)


def move_data():
    """Move the folder that holds the RNNoise plugin."""
    if os.path.isdir(OLD_DATA) and not os.path.exists(NEW_DATA):
        shutil.move(OLD_DATA, NEW_DATA)


def remove_old_desktop_entry():
    if os.path.exists(OLD_DESKTOP):
        os.remove(OLD_DESKTOP)


def run():
    """Skipped for a test that uses its own folders, and in a Flatpak (it has no old folders)."""
    if "SHAREET_CONFIG_DIR" in os.environ or os.path.exists("/.flatpak-info"):
        return
    move_config()
    move_data()
    remove_old_desktop_entry()
