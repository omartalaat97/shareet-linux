"""Record a test video with a shortcut pill drawn in; saves /tmp/shareet_keys_frame.png"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shareet  # noqa: F401
from gi.repository import GLib

from shareet.recorder import Recorder


class FakeKeys:
    def __init__(self):
        self.on = False

    def current(self):
        return "Ctrl + Alt + R" if self.on else None


fake = FakeKeys()
loop = GLib.MainLoop()
path = "/tmp/shareet_keys.mp4"
recorder = Recorder(path, "videotestsrc is-live=true pattern=smpte ! video/x-raw,width=1280,height=720",
                    30, "small", "x264", key_display=fake, crop=((0, 0, 1280, 720), (1280, 720)))
recorder.on_finished = lambda _p: loop.quit()
recorder.on_error = lambda m: (print("error", m), loop.quit())
recorder.start()
GLib.timeout_add(1500, lambda: setattr(fake, "on", True))
GLib.timeout_add(3000, recorder.stop)
GLib.timeout_add(9000, loop.quit)
loop.run()
ffmpeg = os.path.expanduser("~/bin/ffmpeg")
subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-ss", "2.4", "-i", path, "-frames:v", "1", "/tmp/shareet_keys_frame.png"], check=True)
print("frame saved")
