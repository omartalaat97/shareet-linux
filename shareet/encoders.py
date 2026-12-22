"""Pick the H.264 video encoder: GPU first, then x264 or OpenH264 on the CPU.

VAAPI (Intel/AMD) needs the GStreamer "va" plugin and a VA driver. NVENC needs
an NVIDIA GPU. We try them in this order and keep the ones that really open,
because an encoder can be installed and still fail on a hybrid laptop.

An encoder can also open and still be too slow: an older GPU (AMD Vega "Raven")
encodes 1080p at about 20 fps. Its dropped frames make the video shorter than the
sound: it plays fast, then freezes. So the probe also times a 1080p clip, and an
encoder that cannot keep real time goes after the ones that can.
"""

import os
import threading
import time

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst

Gst.init(None)

# Bitrate in kbit/s for 1080p at 30 fps. Other frame rates scale from this.
QUALITY_KBPS = {
    "crisp": 8000,     # the default: sharp text, moderate size
    "small": 3500,     # about half the size of crisp
    "maximum": 20000,  # high bitrate, good for editing later
    "smallest": 1800,  # the lowest bitrate: tiny files, softer picture
}

# (name, GStreamer element). The order is the order of preference.
CANDIDATES = [
    ("vaapi", "vah264enc"),
    ("nvenc", "nvh264enc"),
    ("x264", "x264enc"),
    ("openh264", "openh264enc"),  # what the Flatpak has, when x264 is missing
]

PROBE_FRAMES = 60    # one second of 60 fps video: enough to see the speed, short enough for startup
PROBE_TIMEOUT = 10   # seconds; an encoder slower than 6 fps counts as not working
REALTIME_FPS = 30    # the lowest frame rate in Settings: an encoder must reach it to keep its place

_working = None  # cache: the probe takes a moment, so run it only once
_lock = threading.Lock()  # the app probes at startup and again at the first recording


def _speed(name, element):
    """Encode a short 1080p clip with the settings a recording uses.
    Returns frames per second (start-up included), or 0 if the encoder does not work."""
    if Gst.ElementFactory.find(element) is None:
        return 0
    description = (
        "videotestsrc num-buffers=%d pattern=smpte "
        "! video/x-raw,format=BGRx,width=1920,height=1080,framerate=60/1 "
        "! videoconvert ! video/x-raw,format=%s ! %s ! fakesink"
        % (PROBE_FRAMES, input_format(name), encoder_description(name, "crisp", 60))
    )
    try:
        pipeline = Gst.parse_launch(description)
    except Exception:
        return 0
    started = time.monotonic()
    pipeline.set_state(Gst.State.PLAYING)
    message = pipeline.get_bus().timed_pop_filtered(
        PROBE_TIMEOUT * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR
    )
    seconds = time.monotonic() - started
    pipeline.set_state(Gst.State.NULL)
    if message is None or message.type != Gst.MessageType.EOS:
        return 0
    return PROBE_FRAMES / seconds


def order_encoders(speeds):
    """speeds: {name: fps} in order of preference, 0 for an encoder that does not work.
    Encoders that keep real time stay in preference order; slower ones follow, fastest first."""
    fast = [name for name, fps in speeds.items() if fps >= REALTIME_FPS]
    slow = [name for name, fps in speeds.items() if 0 < fps < REALTIME_FPS]
    slow.sort(key=lambda name: speeds[name], reverse=True)
    return fast + slow


def working_encoders():
    """Names of the encoders that work here, best first, e.g. ["nvenc", "x264"].
    SHAREET_ENCODER=x264 (or vaapi, nvenc, openh264) puts that encoder first."""
    global _working
    with _lock:
        if _working is None:
            speeds = {name: _speed(name, element) for name, element in CANDIDATES}
            print("Encoder speed at 1080p: " + ", ".join(
                "%s %.0f fps" % (name, fps) for name, fps in speeds.items() if fps))
            _working = order_encoders(speeds)
            preferred = os.environ.get("SHAREET_ENCODER")
            if preferred in _working:
                _working = [preferred] + [name for name in _working if name != preferred]
        return _working


def input_format(name):
    """Pixel format the encoder takes. OpenH264 wants I420; the others work with NV12."""
    return "I420" if name == "openh264" else "NV12"


def encoder_description(name, quality, fps):
    """The GStreamer text for the encoder element, with the bitrate set."""
    kbps = QUALITY_KBPS[quality] * fps // 30
    if name == "vaapi":
        return "vah264enc bitrate=%d key-int-max=%d" % (kbps, fps * 2)
    if name == "nvenc":
        return "nvh264enc bitrate=%d gop-size=%d" % (kbps, fps * 2)
    if name == "openh264":
        return "openh264enc bitrate=%d gop-size=%d" % (kbps * 1000, fps * 2)  # this one counts in bit/s
    return "x264enc bitrate=%d speed-preset=veryfast key-int-max=%d" % (kbps, fps * 2)
