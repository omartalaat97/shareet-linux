"""Test Shareet's mic level on the real microphone (it changes the system input volume for a few
seconds and puts it back). Checks: the level is applied at the source, restored after stop,
restored after a crash, and a volume the user changed meanwhile is left alone.
Also records a short clip at 100% and at 30% and counts clipped samples."""

import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from gi.repository import GLib

from shareet import audio, encoders, mic_level, voice
from shareet.recorder import Recorder

device = audio.default_microphone()
start = mic_level.read_volume(device)
print("system volume at start: %s%%  raw %s" % (mic_level.percent(start), start))


def system():
    return mic_level.percent(mic_level.read_volume(device))


# 1. apply and restore
guard = mic_level.MicLevel(device, 50)
guard.apply()
print("Shareet 50%% -> source now %s%% (effective %s%%)" % (system(), mic_level.effective_percent(mic_level.percent(start), 50)))
guard.restore()
print("after restore: %s%%, restore file removed: %s" % (system(), not os.path.exists(mic_level.RESTORE_FILE)))

# 2. crash: apply, then forget the object (as if the process was killed) and restore from the file
mic_level.MicLevel(device, 30).apply()
print("crash simulated, source at %s%%, restore file there: %s" % (system(), os.path.exists(mic_level.RESTORE_FILE)))
mic_level.restore_after_crash()
print("restored after crash: %s%%" % system())

# 3. the user changes the system volume during the recording: keep their value
guard = mic_level.MicLevel(device, 50)
guard.apply()
mic_level.write_volume(device, [round(v * 0.7) for v in start])  # the user drags the slider to 70%
guard.restore()
print("user changed it meanwhile -> kept at %s%% (the user set 70%%, not forced back to 100%%)" % system())
mic_level.write_volume(device, start)


# 4. record 5 s at 100% and at 30%; count clipped samples
def record(level, path):
    guard = mic_level.MicLevel(device, level)
    guard.apply()
    loop = GLib.MainLoop()
    recorder = Recorder(path, "videotestsrc is-live=true ! video/x-raw,width=640,height=360",
                        fps=30, quality="small", encoder="x264", microphone=device, mic_cleanup=voice.best_chain() if "clean" in sys.argv else "")
    recorder.on_finished = lambda p: loop.quit()
    recorder.start()
    GLib.timeout_add_seconds(5, lambda: recorder.stop() or False)
    loop.run()
    guard.restore()
    ffmpeg = os.path.expanduser("~/bin/ffmpeg")
    report = subprocess.run([ffmpeg, "-hide_banner", "-i", path, "-vn", "-af", "astats=metadata=0", "-f", "null", "-"],
                            capture_output=True, text=True).stderr
    wanted = ("RMS level dB", "Peak level dB", "Number of samples", "Flat factor")
    values = [l.split("]")[1].strip() for l in report.splitlines() if any(w in l for w in wanted)][:4]
    print("Shareet %3d%% (%s):" % (level, "with voice clean-up" if "clean" in sys.argv else "raw, no clean-up"), "; ".join(values))


record(100, "/tmp/shareet_level_100.mp4")
record(30, "/tmp/shareet_level_30.mp4")
print("system volume at the end: %s%% (started at %s%%)" % (system(), mic_level.percent(start)))
