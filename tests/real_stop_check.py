"""Real screen through the portal (saved token, no dialog): record, stop, then check that
the MP4 is finished and that the screen share is closed. Run it inside an app scope so the
portal sees the Shareet app id:
  systemd-run --user --scope --unit=app-gnome-io.github.shareet-99999.scope python3 -I tests/real_stop_check.py [seconds]"""

import os
import subprocess
import sys
import threading

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from gi.repository import GLib

from shareet import audio, encoders, portal, settings as settings_file
from shareet.recorder import Recorder

seconds = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 20
path = "/tmp/shareet_real_stop.mp4"
loop = GLib.MainLoop()
screencast = portal.ScreenCast()
token = settings_file.load()["restore_tokens"].get("monitor", "")


def ask_portal():
    info = screencast.open(portal.SOURCE_MONITOR, show_pointer=True, restore_token=token)
    GLib.idle_add(start, info)


def start(info):
    recorder = Recorder(
        path, "pipewiresrc fd=%d path=%d do-timestamp=true" % (screencast.pipewire_fd, info["node_id"]),
        60, "crisp", encoders.working_encoders()[0],
        system_sound=audio.default_sink_monitor(), microphone=audio.default_microphone())
    recorder.on_finished = lambda p: (print("FINISHED"), loop.quit())
    recorder.on_error = lambda m: (print("ERROR:", m), loop.quit())
    recorder.start()
    if "pause" in sys.argv:
        GLib.timeout_add_seconds(5, lambda: (print("pause"), recorder.pause(), False)[2])
        GLib.timeout_add_seconds(9, lambda: (print("resume"), recorder.resume(), False)[2])
    GLib.timeout_add_seconds(seconds, lambda: (print("stopping"), recorder.stop(), False)[2])
    return False


threading.Thread(target=ask_portal, daemon=True).start()
GLib.timeout_add_seconds(seconds + 30, lambda: (print("TIMEOUT"), loop.quit()))
loop.run()
screencast.close()
os.close(screencast.pipewire_fd)
print("portal closed")
