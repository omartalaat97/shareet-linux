"""Encoder order: a GPU encoder too slow for real time goes after the CPU ones,
and the microphone chain works without webrtcdsp."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shareet import encoders, voice  # noqa: E402 (sets the GStreamer version first)
from gi.repository import Gst  # noqa: E402

order = encoders.order_encoders
# A fast GPU keeps its place.
assert order({"vaapi": 200, "nvenc": 0, "x264": 80, "openh264": 50}) == ["vaapi", "x264", "openh264"]
# A slow GPU (AMD Vega "Raven": about 20 fps at 1080p) goes after the encoders that keep up.
assert order({"vaapi": 20, "nvenc": 0, "x264": 35, "openh264": 48}) == ["x264", "openh264", "vaapi"]
# Nothing keeps up: fastest first.
assert order({"vaapi": 12, "nvenc": 0, "x264": 25, "openh264": 18}) == ["x264", "openh264", "vaapi"]
# Nothing works.
assert order({"vaapi": 0, "nvenc": 0, "x264": 0, "openh264": 0}) == []
print("order: ok")

# Without webrtcdsp the chain must still build.
real_has = voice.has_webrtcdsp
voice.has_webrtcdsp = lambda: False
chain = voice.best_chain()
voice.has_webrtcdsp = real_has
assert "webrtcdsp" not in chain
Gst.parse_launch("audiotestsrc num-buffers=10 " + chain + "! fakesink")
print("microphone chain without webrtcdsp: ok")

print("this machine:", encoders.working_encoders())
