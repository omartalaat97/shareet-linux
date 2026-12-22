"""Every encoder that exists here records a short test video."""
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shareet  # noqa: F401
from gi.repository import GLib

from shareet import encoders
from shareet.recorder import Recorder

print("working encoders:", encoders.working_encoders())
for name in encoders.working_encoders():
    path = "/tmp/shareet_enc_%s.mp4" % name
    loop = GLib.MainLoop()
    recorder = Recorder(path, "videotestsrc is-live=true ! video/x-raw,width=640,height=360", 30, "small", name)
    recorder.on_finished = lambda _p: loop.quit()
    recorder.on_error = lambda m: (print(name, "error", m), loop.quit())
    recorder.start()
    GLib.timeout_add(1500, recorder.stop)
    GLib.timeout_add(8000, loop.quit)
    loop.run()
    probe = subprocess.run([os.path.expanduser("~/bin/ffprobe"), "-v", "error", "-show_entries", "stream=codec_name,duration",
                            "-of", "compact", path], capture_output=True, text=True)
    print(name, "->", probe.stdout.strip().replace("\n", " | "))
