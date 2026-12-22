"""Send fake left-button presses to the bar and check that a window move starts.
(A real drag needs a real mouse; this checks the wiring: event mask and handlers.)"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk

from shareet import settings as settings_file
from shareet.window import ControlBar

bar = ControlBar(dict(settings_file.DEFAULTS))
bar.on_setting_changed = lambda: None
bar.show_all()
moves = []
bar.begin_move_drag = lambda *args: moves.append(args)

print("bar listens for presses:", bool(bar.get_events() & Gdk.EventMask.BUTTON_PRESS_MASK))
for name, target in (("bar background", bar), ("grip handle", bar.handle)):
    event = Gdk.Event.new(Gdk.EventType.BUTTON_PRESS)
    event.button.button = 1
    event.button.x_root, event.button.y_root, event.button.time = 100.0, 50.0, 1
    target.emit("button-press-event", event)
    print(name, "-> move started:", len(moves))
