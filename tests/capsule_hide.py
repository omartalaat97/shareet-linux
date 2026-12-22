"""The hide button: the capsule goes away, the app and a running recording carry on, and the capsule
comes back from the tray menu or when the app is started again (with stand-ins for portal and recorder)."""

import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["SHAREET_APP_ID"] = "io.github.shareet.test"
os.environ["SHAREET_CONFIG_DIR"] = "/tmp/shareet_test_config_hide"

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from shareet import app as app_module
from shareet import settings as settings_file
from shareet.tray import Tray
from shareet.window import Capsule


class FakeRecorder:
    paused = False
    stopped = False
    heard_nothing = False

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False

    def stop(self):
        self.stopped = True


def pump():
    while Gtk.events_pending():
        Gtk.main_iteration()


app = app_module.App()
app.settings = dict(settings_file.DEFAULTS)
app.bar = Capsule(app.settings)
app.bar.animate = False
app.bar.on_setting_changed = lambda: None
app.bar.on_hide = app.hide_bar
app.tray = Tray(app.show_bar, app.toggle_recording, app.toggle_pause, lambda: None, app.show_settings,
                lambda: None, app.quit_app)
notes = []
app.notify = lambda title, body: notes.append(title)
app.bar.show_all()
app.bar.set_expanded(True)
pump()

print("hide button is on the strip:", app.bar.hide_button.get_parent() is not None,
      "| tooltip:", app.bar.hide_button.get_tooltip_text())

print("== hide (tray icon is there)")
app.tray.available = True
app.bar.hide_button.clicked()
pump()
print("capsule hidden:", not app.bar.get_visible(), "| strip rolled up:", not app.bar.expanded,
      "| app remembers it:", app.bar_hidden, "| no notification:", notes == [])

print("== tray menu 'Show Shareet' brings it back")
print("menu entry:", [label for _n, key, label in app.tray.items if key == "show"])
app.tray._run("show")
pump()
print("capsule visible:", app.bar.get_visible(), "| flag cleared:", not app.bar_hidden)

print("== started again from the launcher while hidden")
app.bar.hide_button.clicked()
pump()
app.do_activate()
pump()
print("capsule visible:", app.bar.get_visible())

print("== hidden while recording")
app.recorder = FakeRecorder()
app.running_since = time.monotonic()  # as a started recording has
app.bar.recording = True
app.bar.update_state()
app.tray.update(True, False)
app.hide_bar()
pump()
print("capsule hidden:", not app.bar.get_visible(), "| still recording:", app.bar.recording,
      "| tray says recording:", app.tray.recording, [k for _n, k, _l in app.tray.items if k])
app.tray._run("pause")
print("Pause from the tray works:", app.recorder.paused, "| tray shows resume:", app.tray.paused)
app.tray._run("pause")
print("Resume from the tray works:", not app.recorder.paused)
app.tray._run("record")
print("Stop from the tray works:", app.recorder.stopped)
app.end_recording(None)
pump()
print("recording ended, the capsule stays hidden (the user hid it):", not app.bar.get_visible(),
      "| tray icon back to idle:", not app.tray.recording)
app.tray._run("show")
pump()
print("then Show Shareet brings it back:", app.bar.get_visible())

print("== no tray icon: the user is told how to get it back")
app.tray.available = False
notes.clear()
app.hide_bar()
print("notification:", notes)
