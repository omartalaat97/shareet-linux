"""Record about 5 seconds of the real screen through the portal (no GUI), with a
440 Hz tone playing, then measure the sound. If Shareet already saved a portal
token, no dialog appears. Usage: python3 tests/real_recording.py [monitor|window] [mic]"""

import os
import subprocess
import sys
import threading

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from gi.repository import GLib

from shareet import audio, encoders, portal, settings as settings_file
from shareet.recorder import Recorder

kind = "window" if "window" in sys.argv else "monitor"
source = portal.SOURCE_WINDOW if kind == "window" else portal.SOURCE_MONITOR
path = "/tmp/shareet_real_test.mp4"
loop = GLib.MainLoop()
screencast = portal.ScreenCast()
saved_token = settings_file.load()["restore_tokens"].get(kind, "")


def ask_portal():
    try:
        info = screencast.open(source, show_pointer=True, restore_token=saved_token)
    except Exception as error:
        print("portal failed:", repr(error))
        GLib.idle_add(loop.quit)
        return
    print("portal gave stream:", info)
    GLib.idle_add(start_recording, info)


def start_recording(info):
    recorder = Recorder(
        path, "pipewiresrc fd=%d path=%d do-timestamp=true" % (screencast.pipewire_fd, info["node_id"]),
        fps=30, quality="crisp", encoder=encoders.working_encoders()[0],
        system_sound=audio.default_sink_monitor(),
        microphone=audio.default_microphone() if "mic" in sys.argv else None)
    recorder.on_finished = lambda p: (print("finished", p), loop.quit())
    recorder.on_error = lambda m: (print("ERROR:", m), loop.quit())
    tone = subprocess.Popen(["gst-launch-1.0", "-q", "audiotestsrc", "freq=440", "volume=0.5", "!",
                             "audioconvert", "!", "pulsesink"])
    recorder.start()

    def finish():
        recorder.stop()
        tone.terminate()
        return False

    GLib.timeout_add_seconds(5, finish)
    return False


threading.Thread(target=ask_portal, daemon=True).start()
GLib.timeout_add_seconds(45, lambda: (print("timed out waiting for the portal dialog"), loop.quit()))
loop.run()
screencast.close()

ffmpeg = os.path.expanduser("~/bin/ffmpeg")
if os.path.exists(path):
    report = subprocess.run([ffmpeg, "-hide_banner", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"],
                            capture_output=True, text=True).stderr
    print([l.strip() for l in report.splitlines() if "Audio:" in l or "mean_volume" in l or "max_volume" in l])
