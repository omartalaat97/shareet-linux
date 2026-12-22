"""Drive the real App through the portal (saved token, no dialog) like a user: Record, wait, Stop.
Then check the MP4 and that the screen share and the pipewire stream are gone.
Run it in an app scope (the portal needs the app id):
  systemd-run --user --scope --unit=app-gnome-io.github.shareet-99998.scope python3 -I tests/app_real_stop.py [seconds]
It uses a private copy of the settings, so the real ones are not touched."""

import json
import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
config = "/tmp/shareet_app_real_config"
shutil.rmtree(config, ignore_errors=True)
os.makedirs(config)
settings = json.load(open(os.path.expanduser("~/.config/shareet/settings.json")))
settings.update(countdown=0, source="screen", camera=False, show_keys=False)
json.dump(settings, open(config + "/settings.json", "w"))
os.environ["SHAREET_CONFIG_DIR"] = config

from gi.repository import Gio, GLib  # noqa: E402

from shareet import app as app_module  # noqa: E402

seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 15
app_module.VIDEO_DIR = "/tmp/shareet_app_real_videos"
shutil.rmtree(app_module.VIDEO_DIR, ignore_errors=True)
app = app_module.App()
app.set_flags(app.get_flags() | Gio.ApplicationFlags.NON_UNIQUE)  # do not talk to the user's running copy
app.bind_shortcuts = lambda: None
app_module.ResultCard = lambda path: type("C", (), {"show_all": lambda self: print("result card for", path)})()
app.notify = lambda title, body: print("notify:", title, body)


def record():
    print("record pressed")
    app.toggle_recording()
    GLib.timeout_add_seconds(4, pause)
    GLib.timeout_add_seconds(8, pause)
    GLib.timeout_add_seconds(seconds, stop)
    return False


def pause():
    app.toggle_pause()
    print("pause toggled; paused:", app.recorder.paused)
    return False


def stop():
    print("stop pressed; recorder busy:", app.bar.busy)
    app.toggle_recording()
    GLib.timeout_add_seconds(14, report)
    return False


def report():
    print("recorder gone:", app.recorder is None, "| screencast gone:", app.screencast is None)
    app.quit()
    return False


app.connect("activate", lambda _a: GLib.timeout_add_seconds(3, record))
app.run([])
print("files:", os.listdir(app_module.VIDEO_DIR))
