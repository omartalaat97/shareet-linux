"""A click on the capsule unrolls it; a press that moves starts a window move.
(A real drag needs a real mouse; this sends fake events to check the wiring.)"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["SHAREET_CONFIG_DIR"] = "/tmp/shareet_test_config_drag"

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk

from shareet import settings as settings_file
from shareet.window import Capsule

bar = Capsule(dict(settings_file.DEFAULTS))
bar.animate = False
bar.on_setting_changed = lambda: None
bar.show_all()
moves = []
bar.begin_move_drag = lambda *args: moves.append(args)


def press(target, x=100.0, y=50.0, button=1):
    event = Gdk.Event.new(Gdk.EventType.BUTTON_PRESS)
    event.button.button, event.button.x_root, event.button.y_root, event.button.time = button, x, y, 1
    target.emit("button-press-event", event)


def move(target, x, y):
    event = Gdk.Event.new(Gdk.EventType.MOTION_NOTIFY)
    event.motion.x_root, event.motion.y_root, event.motion.time = x, y, 2
    event.motion.state = Gdk.ModifierType.BUTTON1_MASK
    target.emit("motion-notify-event", event)


def release(target, x=100.0, y=50.0):
    event = Gdk.Event.new(Gdk.EventType.BUTTON_RELEASE)
    event.button.button, event.button.x_root, event.button.y_root, event.button.time = 1, x, y, 3
    target.emit("button-release-event", event)


print("capsule listens for presses:", bool(bar.get_events() & Gdk.EventMask.BUTTON_PRESS_MASK))

press(bar.head)
release(bar.head)
print("click on the capsule -> unrolled:", bar.expanded, "| no move started:", moves == [])
press(bar.head)
release(bar.head)
print("click again -> rolled up:", not bar.expanded)

press(bar.head)
move(bar.head, 103.0, 51.0)
print("a tiny wobble is still a click, no move:", moves == [])
move(bar.head, 160.0, 90.0)
print("a real drag starts a window move:", len(moves))
release(bar.head)
print("a drag does not unroll the strip:", not bar.expanded)

press(bar)
print("press on a free spot of the capsule starts a move:", len(moves))

bar.recording = True
bar.update_state()
press(bar.head)
release(bar.head)
print("while recording a click does not unroll it:", not bar.expanded)
