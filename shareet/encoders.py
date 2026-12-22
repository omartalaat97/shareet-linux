"""Pick the H.264 video encoder: GPU first, then x264 or OpenH264 on the CPU.

VAAPI (Intel/AMD) needs the GStreamer "va" plugin and a VA driver. NVENC needs
an NVIDIA GPU. We try them in this order and keep the first one that really
opens, because an encoder can be installed and still fail on a hybrid laptop.
"""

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

_working = None  # cache: the probe takes a moment, so run it only once


def _opens(element):
    """Run a tiny test clip through the element. True if it finishes."""
    if Gst.ElementFactory.find(element) is None:
        return False
    description = (
        "videotestsrc num-buffers=10 ! video/x-raw,width=640,height=360,framerate=30/1 "
        "! videoconvert ! %s ! fakesink" % element
    )
    try:
        pipeline = Gst.parse_launch(description)
    except Exception:
        return False
    pipeline.set_state(Gst.State.PLAYING)
    message = pipeline.get_bus().timed_pop_filtered(
        5 * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR
    )
    pipeline.set_state(Gst.State.NULL)
    return message is not None and message.type == Gst.MessageType.EOS


def working_encoders():
    """Names of the encoders that work here, best first, e.g. ["nvenc", "x264"]."""
    global _working
    if _working is None:
        _working = [name for name, element in CANDIDATES if _opens(element)]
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
