"""The bar must not change the settings it is given while it starts up."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from shareet import settings as settings_file
from shareet.window import ControlBar

settings = dict(settings_file.DEFAULTS, microphone="default", system_sound=False, fps=30, quality="small")
before = dict(settings)
bar = ControlBar(settings)
bar.show_all()
print("changed by startup:", {k: (before[k], settings[k]) for k in before if before[k] != settings[k]})
