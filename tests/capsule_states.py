"""The capsule in each state: closed, unrolled, recording (faded, Pause and Stop on hover), ghost."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["SHAREET_CONFIG_DIR"] = "/tmp/shareet_test_config_capsule"

import gi

gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib

from shareet import settings as settings_file
from shareet.window import DIMMED_OPACITY, Capsule

settings = dict(settings_file.DEFAULTS)
bar = Capsule(settings)
bar.animate = False  # no animation: we want the final state
changes = []
bar.on_setting_changed = lambda: changes.append(dict(settings))
bar.show_all()


def faded():
    return abs(bar.get_opacity() - DIMMED_OPACITY) < 0.01


def crossing(kind):
    event = Gdk.Event.new(kind)
    event.crossing.detail = Gdk.NotifyType.ANCESTOR
    return event


def strip_width():
    return bar.strip.get_child().get_preferred_width()[1] * bar.strip.progress


print("== closed")
print("starts rolled up:", not bar.expanded and strip_width() == 0)
print("light bar shown, timer hidden:", bar.tape.get_visible(), not bar.timer_label.get_visible())
print("opaque:", bar.get_opacity() == 1.0)

print("== unrolled")
bar.set_expanded(True)
print("strip open:", bar.expanded and strip_width() > 0)
print("capture type follows the setting:", [s for s, b in bar.source_buttons.items() if b.get_active()])
bar.source_buttons["area"].set_active(True)
print("pick Area -> setting:", settings["source"], "| only one choice active:",
      [s for s, b in bar.source_buttons.items() if b.get_active()])
bar.source_buttons["area"].set_active(False)
print("clicking the active choice again keeps it:", bar.source_buttons["area"].get_active(), settings["source"])

print("== microphone and system sound")
bar.mic_toggle.set_active(False)
print("mic off ->", repr(settings["microphone"]), "| remembered:", settings["microphone_last"])
settings["microphone_last"] = "some-device"
bar.mic_toggle.set_active(True)
print("mic on again ->", settings["microphone"])
bar.sound_toggle.set_active(False)
print("system sound off ->", settings["system_sound"])
print("settings saved after each change:", len(changes))

print("== recording")
bar.recording = True
bar.update_state()
print("strip rolled up by itself:", not bar.expanded)
print("timer shown instead of the light bar:", bar.timer_label.get_visible(), not bar.tape.get_visible())
print("faded while the pointer is away:", faded(), "| window still visible:", bar.get_visible())
print("Pause and Stop not out yet:", bar.controls.progress == 0)
bar.emit("enter-notify-event", crossing(Gdk.EventType.ENTER_NOTIFY))
print("hover -> opaque:", bar.get_opacity() == 1.0, "| Pause and Stop out:", bar.controls.progress == 1.0,
      "| pause button visible:", bar.pause_button.get_visible())
bar.emit("leave-notify-event", crossing(Gdk.EventType.LEAVE_NOTIFY))
print("pointer left -> faded again:", faded())
loop = GLib.MainLoop()
GLib.timeout_add(900, loop.quit)
loop.run()
print("a moment later Pause and Stop are back in:", bar.controls.progress == 0)
bar.paused = True
bar.update_state()
print("paused -> amber edge:", bar.pill.get_style_context().has_class("paused"))

print("== counting down: only Stop (it cancels)")
bar.recording = bar.paused = False
bar.counting = True
bar.update_state()
print("faded:", faded(), "| pause hidden:", not bar.pause_button.get_visible())
bar.counting = False

print("== recording stopped")
bar.update_state()
print("opaque again:", bar.get_opacity() == 1.0, "| light bar back:", bar.tape.get_visible())

print("== ghost (while the area picker takes its picture)")
bar.set_ghost(True)
print("invisible:", bar.get_opacity() == 0.0, "| still on screen:", bar.get_visible())
bar.set_ghost(False)
print("back:", bar.get_opacity() == 1.0)
