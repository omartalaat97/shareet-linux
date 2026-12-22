"""The volume sliders that pop up above the microphone and system sound buttons, the click on the whole
head of the capsule, and the short tooltips. Runs on the real display (the pop-ups need a mapped window)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["SHAREET_CONFIG_DIR"] = "/tmp/shareet_test_config_volume"

import gi

gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib

from shareet import settings as settings_file
from shareet.recorder import Recorder
from shareet.window import HIDE_VOLUME_MS, Capsule

settings = dict(settings_file.DEFAULTS, mic_level=60, system_level=80)
bar = Capsule(settings)
bar.animate = False
changes = []
bar.on_setting_changed = lambda: changes.append(1)
bar.show_all()
bar.set_expanded(True)


def pump(milliseconds):
    loop = GLib.MainLoop()
    GLib.timeout_add(milliseconds, loop.quit)
    loop.run()


def crossing(kind, detail=Gdk.NotifyType.ANCESTOR):
    event = Gdk.Event.new(kind)
    event.crossing.detail = detail
    return event


def enter(widget):
    widget.emit("enter-notify-event", crossing(Gdk.EventType.ENTER_NOTIFY))


def leave(widget, detail=Gdk.NotifyType.ANCESTOR):
    widget.emit("leave-notify-event", crossing(Gdk.EventType.LEAVE_NOTIFY, detail))


pump(300)

print("== the whole head is the click target")
print("head catches clicks above the dot and the light bar:", bar.head.get_above_child())

print("== tooltips are short (or none)")
tips = {"mic": bar.mic_toggle, "sound": bar.sound_toggle, "gear": bar.settings_button,
        "record": bar.record_button, "stop": bar.stop_button, "head": bar.head}
print({name: widget.get_tooltip_text() for name, widget in tips.items()})
print("none longer than two words:", all(len((w.get_tooltip_text() or "").split()) <= 2 for w in tips.values()))

print("== sliders start at the saved levels")
print("mic:", bar.mic_volume.scale.get_value(), "| system:", bar.sound_volume.scale.get_value())

print("== hover the microphone button")
enter(bar.mic_toggle)
pump(300)
print("slider is open:", bar.mic_volume.is_open(), "| the other one is closed:", not bar.sound_volume.is_open())
print("slider is vertical:", bar.mic_volume.scale.get_orientation().value_nick)
leave(bar.mic_toggle)
pump(HIDE_VOLUME_MS // 3)
enter(bar.mic_volume.popover)  # the pointer went up onto the slider
pump(HIDE_VOLUME_MS * 2)
print("still open while the pointer is on the slider:", bar.mic_volume.is_open())
bar.mic_volume.scale.set_value(35)
print("moving it sets the microphone level:", settings["mic_level"], "| saved:", len(changes) > 0)
leave(bar.mic_volume.popover)
pump(HIDE_VOLUME_MS * 2)
print("closed after the pointer left both:", not bar.mic_volume.is_open())

print("== hover the system sound button")
enter(bar.sound_toggle)
pump(300)
print("slider is open:", bar.sound_volume.is_open())
bar.sound_volume.scale.set_value(50)
print("system sound level:", settings["system_level"])
leave(bar.sound_toggle)
pump(HIDE_VOLUME_MS * 2)
print("closed:", not bar.sound_volume.is_open())

print("== a slider is greyed out when its sound is off")
bar.mic_toggle.set_active(False)
bar.sound_toggle.set_active(False)
print("mic slider:", bar.mic_volume.scale.get_sensitive(), "| sound slider:", bar.sound_volume.scale.get_sensitive())
bar.mic_toggle.set_active(True)
bar.sound_toggle.set_active(True)
print("both back:", bar.mic_volume.scale.get_sensitive(), bar.sound_volume.scale.get_sensitive())

print("== rolling the strip up closes an open slider")
enter(bar.mic_toggle)
pump(300)
bar.set_expanded(False)
pump(300)
print("closed:", not bar.mic_volume.is_open())

print("== the recording uses the system sound level")
for level in (100, 50, 0):
    recorder = Recorder("/tmp/x.mp4", "videotestsrc", 30, "small", "x264", system_sound="sink.monitor",
                        system_level=level)
    part = recorder._audio_part()
    print("level %3d%% -> %s" % (level, "volume volume=%.2f" % (level / 100) if "volume volume" in part
                                 else "no volume step"))
