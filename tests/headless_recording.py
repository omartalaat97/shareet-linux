"""Record a test picture (no portal, no screen) to check the encoder, audio,
pause/resume and crop code. Usage: python3 tests/headless_recording.py [nvenc|x264] [crop]
Needs a PulseAudio/PipeWire session for the audio part."""

import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from gi.repository import GLib

from shareet import audio, encoders
from shareet.recorder import Recorder

encoder = sys.argv[1] if len(sys.argv) > 1 else encoders.working_encoders()[0]
use_crop = "crop" in sys.argv
path = "/tmp/shareet_headless_%s%s.mp4" % (encoder, "_crop" if use_crop else "")

loop = GLib.MainLoop()
crop = ((100, 50, 801, 451), (1920, 1080)) if use_crop else None  # odd numbers on purpose
recorder = Recorder(
    path,
    "videotestsrc is-live=true pattern=ball ! video/x-raw,width=1920,height=1080",
    fps=30, quality="crisp", encoder=encoder,
    system_sound=audio.default_sink_monitor(), microphone=audio.default_microphone(),
    crop=crop,
)
recorder.on_finished = lambda p: loop.quit()
recorder.on_error = lambda m: (print("ERROR:", m), loop.quit())

print("encoders that work:", encoders.working_encoders())
recorder.start()
GLib.timeout_add_seconds(3, lambda: recorder.pause() or False)   # record 3 s
GLib.timeout_add_seconds(5, lambda: recorder.resume() or False)  # 2 s paused
GLib.timeout_add_seconds(8, lambda: recorder.stop() or False)    # record 3 s more
loop.run()

ffprobe = os.path.expanduser("~/bin/ffprobe")
print(subprocess.run([ffprobe, "-v", "error", "-show_entries",
                      "stream=codec_name,width,height,avg_frame_rate,duration:format=duration,size",
                      "-of", "default=nw=1", path], capture_output=True, text=True).stdout)
