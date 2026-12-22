"""Small helper for a finished recording: a thumbnail and the length."""

import gi

gi.require_version("Gst", "1.0")
gi.require_version("GstApp", "1.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib, Gst, GstApp  # noqa: F401  (GstApp adds pull_sample methods)

Gst.init(None)

SECOND = Gst.SECOND
WAIT = 10 * SECOND


def _location(path):
    return path.replace("\\", "\\\\").replace('"', '\\"')


def video_info(path, thumbnail_width=320):
    """Returns (pixbuf, seconds): a picture from the video and its length.

    The picture comes from one second in, or the middle of a very short video.
    pixbuf is None when the picture could not be made.
    """
    pipeline = Gst.parse_launch(
        'filesrc location="%s" ! decodebin ! videoconvert '
        "! video/x-raw,format=RGB ! appsink name=sink max-buffers=1 drop=false sync=false"
        % _location(path))
    sink = pipeline.get_by_name("sink")
    pipeline.set_state(Gst.State.PAUSED)
    pixbuf, seconds = None, 0.0
    if pipeline.get_state(WAIT)[0] == Gst.StateChangeReturn.SUCCESS:
        found, duration = pipeline.query_duration(Gst.Format.TIME)
        seconds = duration / SECOND if found else 0.0
        position = min(SECOND, int(duration / 2)) if found else 0
        pipeline.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE, position)
        pipeline.get_state(WAIT)
        sample = sink.try_pull_preroll(WAIT)
        if sample:
            pixbuf = _sample_to_pixbuf(sample)
            if pixbuf:
                height = thumbnail_width * pixbuf.get_height() // pixbuf.get_width()
                pixbuf = pixbuf.scale_simple(thumbnail_width, height, GdkPixbuf.InterpType.BILINEAR)
    pipeline.set_state(Gst.State.NULL)
    return pixbuf, seconds


def _sample_to_pixbuf(sample):
    structure = sample.get_caps().get_structure(0)
    width, height = structure.get_value("width"), structure.get_value("height")
    buffer = sample.get_buffer()
    ok, info = buffer.map(Gst.MapFlags.READ)
    if not ok:
        return None
    stride = len(info.data) // height  # rows are padded to a multiple of 4 bytes
    data = GLib.Bytes.new(bytes(info.data))
    buffer.unmap(info)
    return GdkPixbuf.Pixbuf.new_from_bytes(data, GdkPixbuf.Colorspace.RGB, False, 8, width, height, stride)
