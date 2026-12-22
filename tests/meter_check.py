"""Live mic meter: idle monitor, recorder callback, and the widget colours."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import shareet  # noqa: F401
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from shareet import audio
from shareet.mic_meter import MicMeter, db_to_fraction
from shareet.recorder import Recorder
from shareet.window import LevelMeter

print("fractions:", [round(db_to_fraction(d), 2) for d in (-80, -60, -30, -6, 0)])

loop = GLib.MainLoop()

# 1. the idle monitor, fed by a test tone
tone = []
meter = MicMeter("", tone.append, source="audiotestsrc wave=sine freq=440 volume=0.5 is-live=true")
meter.start()
GLib.timeout_add(1000, lambda: (meter.stop(), loop.quit()))
loop.run()
print("tone readings: %d, last peak %.1f dB (expect about -6)" % (len(tone), tone[-1]))

# 2. the recorder reports the microphone while recording
mic = audio.default_microphone()
heard = []
recorder = Recorder("/tmp/shareet_meter.mp4",
                    "videotestsrc is-live=true ! video/x-raw,width=320,height=180",
                    30, "small", "x264", microphone=mic, mic_cleanup="")
recorder.on_mic_level = heard.append
recorder.start()
GLib.timeout_add(1500, recorder.stop)
recorder.on_finished = lambda _p: loop.quit()
GLib.timeout_add(6000, loop.quit)
loop.run()
print("mic %s: %d readings while recording" % (mic, len(heard)))

# 3. the widget: hidden without a level, falls slowly, colour by level
widget = LevelMeter()
widget.set_db(-20.0)
first = widget.fraction
widget.set_db(-80.0)
print("shows: %s, falls slowly: %s" % (widget.fraction > 0, 0 < widget.fraction < first))
widget.set_db(None)
print("hidden after None:", widget.fraction == 0.0)
