"""The App's countdown flow with stand-ins for the portal and the windows (nothing is shown):
countdown on -> show the 3-2-1, start only after it ends;
countdown off -> start at once; Record pressed again / Esc -> cancel and close the share."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["SHAREET_APP_ID"] = "io.github.shareet.test"
os.environ["SHAREET_CONFIG_DIR"] = "/tmp/shareet_test_config_flow"

from shareet import app as app_module
from shareet import settings as settings_file
from shareet.tray import Tray
from shareet.window import ControlBar


class FakeCountdown:
    def __init__(self, seconds, on_done):
        self.seconds, self.on_done = seconds, on_done

    def show_all(self): pass
    def present(self): pass

    def cancel(self):
        self.on_done(False)


class FakeScreencast:
    pipewire_fd = None
    closed = False

    def close(self):
        self.closed = True


app_module.Countdown = FakeCountdown
scheduled = []
app_module.GLib.timeout_add = lambda ms, function, *args: scheduled.append((ms, function.__name__)) or 1
begin_calls = lambda: [s for s in scheduled if s[1] == "begin_pipeline_later"]

app = app_module.App()
app.settings = dict(settings_file.DEFAULTS)
app.bar = ControlBar(app.settings)
app.bar.on_setting_changed = lambda: None
app.tray = Tray(*[lambda: None] * 7)
info = {"node_id": 1, "size": (1920, 1080), "position": (0, 0)}

print("-- countdown 3 s")
app.screencast = FakeScreencast()
app.bar.busy = True
app.after_selection(info, None)
print("3-2-1 window created for", app.countdown.seconds, "s; recording not started yet:", begin_calls() == [], "; bar button says Cancel:", app.bar.counting)
app.countdown.on_done(True)
print("after the countdown finished -> start scheduled after a short delay:", begin_calls(), "; countdown cleared:", app.countdown is None)

print("-- Record pressed again during the countdown")
scheduled.clear()
screencast = app.screencast = FakeScreencast()
app.bar.busy = True
app.after_selection(info, None)
app.toggle_recording()
print("cancelled: share closed:", screencast.closed, "; nothing scheduled:", begin_calls() == [],
      "; bar free again:", not app.bar.busy and not app.bar.counting)

print("-- Esc in the countdown window")
screencast = app.screencast = FakeScreencast()
app.bar.busy = True
app.after_selection(info, None)
app.countdown.cancel()  # what Esc calls
print("cancelled: share closed:", screencast.closed, "; bar free again:", not app.bar.busy and not app.bar.counting)

print("-- countdown off")
scheduled.clear()
app.settings["countdown"] = 0
app.screencast = FakeScreencast()
app.after_selection(info, None)
print("no countdown window:", app.countdown is None, "; start scheduled:", begin_calls())
