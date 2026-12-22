"""The bar stays on screen while recording: faded when the pointer is away, opaque on hover."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["SHAREET_CONFIG_DIR"] = "/tmp/shareet_test_config_opacity"

import gi

gi.require_version("Gdk", "3.0")
from gi.repository import Gdk

from shareet import settings as settings_file
from shareet.window import DIMMED_OPACITY, ControlBar

bar = ControlBar(dict(settings_file.DEFAULTS))
bar.show_all()


def crossing(kind):
    event = Gdk.Event.new(kind)
    event.crossing.detail = Gdk.NotifyType.ANCESTOR
    return event


print("idle: opaque:", bar.get_opacity() == 1.0)

bar.recording = True
bar.update_state()
print("recording, pointer away: faded:", abs(bar.get_opacity() - DIMMED_OPACITY) < 0.01, "| visible:", bar.get_visible())

bar.emit("enter-notify-event", crossing(Gdk.EventType.ENTER_NOTIFY))
print("pointer over the bar: opaque:", bar.get_opacity() == 1.0)

bar.emit("leave-notify-event", crossing(Gdk.EventType.LEAVE_NOTIFY))
print("pointer left: faded again:", abs(bar.get_opacity() - DIMMED_OPACITY) < 0.01)

bar.recording = False
bar.update_state()
print("recording stopped: opaque:", bar.get_opacity() == 1.0)
