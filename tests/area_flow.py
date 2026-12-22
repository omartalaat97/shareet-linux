"""The App's area flow with stand-ins for the portal: while the area picker takes its picture the capsule
is invisible (but still on screen); after the area is confirmed the picker is closed and the capsule is
back at once (faded, arrow cursor) and stays so while recording."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["SHAREET_APP_ID"] = "io.github.shareet.test"
os.environ["SHAREET_CONFIG_DIR"] = "/tmp/shareet_test_config_area"

import gi

gi.require_version("Gdk", "3.0")
from gi.repository import Gdk

from shareet import app as app_module
from shareet import settings as settings_file
from shareet.tray import Tray
from shareet.window import DIMMED_OPACITY, Capsule


class FakeScreencast:
    pipewire_fd = None
    on_closed = None

    def close(self):
        pass


def faded(bar):
    return abs(bar.get_opacity() - DIMMED_OPACITY) < 0.01


scheduled = []
app_module.GLib.timeout_add = lambda ms, function, *args: scheduled.append((ms, function.__name__, args)) or 1

app = app_module.App()
app.settings = dict(settings_file.DEFAULTS)
app.settings["source"] = "area"
app.settings["countdown"] = 0
app.bar = Capsule(app.settings)
app.bar.on_setting_changed = lambda: None
app.tray = Tray(*[lambda: None] * 7)
app.bar.show_all()
info = {"node_id": 1, "size": (1920, 1080), "position": (0, 0)}

print("-- the portal answered: the picker takes its picture")
app.bar.busy = True
app.portal_ready(FakeScreencast(), info)
print("capsule invisible but still on screen:", app.bar.get_opacity() == 0.0, app.bar.get_visible(),
      "| iconified:", bool(app.bar.get_window().get_state() & Gdk.WindowState.ICONIFIED))

print("-- the area is confirmed")
picker = app_module.AreaPicker(0, None, lambda rectangle: app.area_picked(info, rectangle, (1920, 1080)))
picker.show_all()
picker.get_allocated_height = lambda: 1080
picker.start, picker.current = (100, 100), (500, 400)
picker._confirm()
print("picker closed:", picker.finished, "| picker has no window left:", picker.get_window() is None)
print("capsule visible again:", app.bar.get_visible(), "| not minimised:",
      not (app.bar.get_window().get_state() & Gdk.WindowState.ICONIFIED))
print("capsule faded right away:", faded(app.bar), "| not a ghost any more:", not app.bar.ghost)
print("recording start scheduled:", [s[1] for s in scheduled if s[1] == "begin_pipeline_later"])

print("-- hover")
crossing = Gdk.Event.new(Gdk.EventType.ENTER_NOTIFY)
crossing.crossing.detail = Gdk.NotifyType.ANCESTOR
app.bar.emit("enter-notify-event", crossing)
print("opaque on hover:", app.bar.get_opacity() == 1.0)
cursor = app.bar.get_window().get_cursor()
print("arrow cursor on the capsule:", cursor is not None and cursor.get_cursor_type() != Gdk.CursorType.CROSSHAIR)

print("-- the recording starts")
app.bar.recording = True
app.bar.starting = False
app.bar.update_state()
leave = Gdk.Event.new(Gdk.EventType.LEAVE_NOTIFY)
leave.crossing.detail = Gdk.NotifyType.ANCESTOR
app.bar.emit("leave-notify-event", leave)
print("still faded while recording:", faded(app.bar))

print("-- Esc in the picker brings the capsule back opaque")
app.bar.recording = False
app.bar.update_state()
app.bar.set_ghost(True)
app.screencast = FakeScreencast()
app.area_picked(info, None, (1920, 1080))
print("capsule shown, opaque:", app.bar.get_visible() and app.bar.get_opacity() == 1.0)
