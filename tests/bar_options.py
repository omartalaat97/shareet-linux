"""Change the bar's options the way a click would, and check the settings follow."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from shareet import audio, settings as settings_file
from shareet.window import ControlBar

settings = dict(settings_file.DEFAULTS)
bar = ControlBar(settings)
bar.on_setting_changed = lambda: None
print("microphones listed:", audio.list_microphones())
for mic_id in ("default", audio.list_microphones()[0][0], ""):
    bar.mic_combo.set_active_id(mic_id)
    print("mic combo ->", repr(mic_id), "settings:", repr(settings["microphone"]))
bar.sound_toggle.set_active(False)
print("system sound off ->", settings["system_sound"])
