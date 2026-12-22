"""The system sound level step is valid GStreamer: the pipeline with "volume" parses and reaches PLAYING."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst

from shareet import audio
from shareet.recorder import Recorder

Gst.init(None)
for level in (100, 40):
    recorder = Recorder("/tmp/shareet_level_%d.mp4" % level, "videotestsrc is-live=true ! video/x-raw,width=320,height=240",
                        30, "small", "x264", system_sound=audio.default_sink_monitor(), system_level=level)
    pipeline = Gst.parse_launch(recorder._description())
    state = pipeline.set_state(Gst.State.PLAYING)
    result = pipeline.get_state(3 * Gst.SECOND)
    print("level %3d%%: parsed, state change: %s -> %s" % (level, state.value_nick, result[1].value_nick))
    pipeline.set_state(Gst.State.NULL)
    os.path.exists("/tmp/shareet_level_%d.mp4" % level) and os.remove("/tmp/shareet_level_%d.mp4" % level)
