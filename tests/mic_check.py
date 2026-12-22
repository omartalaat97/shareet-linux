"""Compare the microphone with and without voice clean-up.
Records 8 s from the real mic. A sound plays on the speakers from second 4 on, so the
first part measures the background noise and the second part measures the "voice" level.
Usage: python3 tests/mic_check.py raw|basic|strong"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from gi.repository import GLib

from shareet import audio, encoders, voice
from shareet.recorder import Recorder

mode = sys.argv[1] if len(sys.argv) > 1 else "strong"
chains = {"raw": "! audioconvert ! audioresample ! audio/x-raw,rate=48000,channels=1 ",
          "basic": voice.BASIC_CHAIN, "strong": voice.STRONG_CHAIN}
path = "/tmp/shareet_mic_%s.mp4" % mode
loop = GLib.MainLoop()
recorder = Recorder(
    path, "videotestsrc is-live=true ! video/x-raw,width=640,height=360",
    fps=30, quality="small", encoder="x264", microphone=audio.default_microphone(),
    mic_cleanup=chains[mode])
recorder.on_finished = lambda p: loop.quit()
recorder.on_error = lambda m: (print("ERROR:", m), loop.quit())

SOUND = ["spd-say", "-w", "Hello, this is a test of the microphone. One, two, three, four, five."]


def play_voice():
    subprocess.Popen(SOUND)
    return False


recorder.start()
GLib.timeout_add_seconds(4, play_voice)
GLib.timeout_add_seconds(10, lambda: recorder.stop() or False)
loop.run()


def level(start, length):
    ffmpeg = os.path.expanduser("~/bin/ffmpeg")
    report = subprocess.run([ffmpeg, "-hide_banner", "-ss", str(start), "-t", str(length), "-i", path,
                             "-vn", "-af", "volumedetect", "-f", "null", "-"],
                            capture_output=True, text=True).stderr
    values = [l.split(":")[1].strip() for l in report.splitlines() if "mean_volume" in l or "max_volume" in l]
    return "mean/max " + " / ".join(values)


print(mode, "| background noise (0.5-3.5 s):", level(0.5, 3))
print(mode, "| with sound playing (4.5-9 s):", level(4.5, 4.5))
