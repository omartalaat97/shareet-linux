"""Grab one picture of the screen from the portal's PipeWire stream.

The area picker draws this picture as its background. A transparent full-screen
window is not reliable (on some desktops it comes out black), but a picture always works.
"""

import gi

gi.require_version("Gst", "1.0")
gi.require_version("GstApp", "1.0")
from gi.repository import Gst, GstApp  # GstApp adds the appsink methods

import cairo

Gst.init(None)


def grab_frame(video_source, timeout_seconds=3):
    """Return a cairo image of the first frame of the video source, or None if it fails.

    video_source is GStreamer text such as "pipewiresrc fd=12 path=45".
    """
    description = (
        "%s ! videoconvert ! video/x-raw,format=BGRx "
        "! appsink name=sink max-buffers=1 drop=true sync=false" % video_source)
    try:
        pipeline = Gst.parse_launch(description)
    except Exception:
        return None
    sink = pipeline.get_by_name("sink")
    pipeline.set_state(Gst.State.PLAYING)
    sample = sink.try_pull_sample(timeout_seconds * Gst.SECOND)
    surface = _to_surface(sample) if sample else None
    pipeline.set_state(Gst.State.NULL)
    return surface


def _to_surface(sample):
    structure = sample.get_caps().get_structure(0)
    width, height = structure.get_value("width"), structure.get_value("height")
    buffer = sample.get_buffer()
    ok, info = buffer.map(Gst.MapFlags.READ)
    if not ok:
        return None
    try:
        stride = len(info.data) // height  # bytes per row, including any padding
        # Copy the bytes: the buffer is released when we leave this function.
        data = bytearray(info.data)
    finally:
        buffer.unmap(info)
    return cairo.ImageSurface.create_for_data(data, cairo.FORMAT_RGB24, width, height, stride)
