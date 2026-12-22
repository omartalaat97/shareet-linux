"""Record a test picture while a 440 Hz tone plays, then measure the sound level.
Usage: python3 tests/audio_check.py [system|mic|both]   (system = the tone through the speakers)"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from gi.repository import GLib

from shareet import audio, encoders
from shareet.recorder import Recorder

mode = sys.argv[1] if len(sys.argv) > 1 else "system"
path = "/tmp/shareet_audio_%s.mp4" % mode
loop = GLib.MainLoop()
recorder = Recorder(
    path, "videotestsrc is-live=true pattern=ball ! video/x-raw,width=1280,height=720",
    fps=30, quality="small", encoder=encoders.working_encoders()[0],
    system_sound=audio.default_sink_monitor() if mode in ("system", "both") else None,
    microphone=audio.default_microphone() if mode in ("mic", "both") else None)
recorder.on_finished = lambda p: loop.quit()
recorder.on_error = lambda m: (print("ERROR:", m), loop.quit())

tone_command = (["gst-launch-1.0", "-q", "audiotestsrc", "freq=440", "volume=0.5", "!",
                         "audioconvert", "!", "pulsesink"])
tone = None if "notone" in sys.argv else subprocess.Popen(tone_command)
recorder.start()
GLib.timeout_add_seconds(4, lambda: recorder.stop() or False)
loop.run()
if tone:
    tone.terminate()
print("loudest peak: %.1f dB, heard_nothing: %s" % (recorder.loudest_db, recorder.heard_nothing))

ffmpeg = os.path.expanduser("~/bin/ffmpeg")
report = subprocess.run([ffmpeg, "-hide_banner", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"],
                        capture_output=True, text=True).stderr
print([l.strip() for l in report.splitlines() if "mean_volume" in l or "max_volume" in l])
