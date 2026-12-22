"""The camera bubble: a small round window with the webcam picture.

It is a normal window on the screen, so a screen or area recording contains it.
(A window recording does not, and an area recording only shows it inside the area.)
Drag it to move it, scroll over it to make it bigger or smaller.
"""

import math

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Gst", "1.0")
import cairo
from gi.repository import Gdk, GLib, Gst, Gtk

Gst.init(None)

MIN_SIZE = 120
MAX_SIZE = 480
SIZE_STEP = 20
FRAME_SIZE = 480  # the camera picture is made this big, then scaled to the bubble


def find_camera():
    """GStreamer text for the first webcam (v4l2src on its device), or None."""
    monitor = Gst.DeviceMonitor.new()
    monitor.add_filter("Video/Source", None)
    monitor.start()
    devices = monitor.get_devices()
    monitor.stop()
    for device in devices:
        properties = device.get_properties()
        path = properties.get_string("api.v4l2.path") if properties else None
        if path:
            return "v4l2src device=%s" % path
    return None


class CameraBubble(Gtk.Window):
    def __init__(self, size=200, source=None):
        """source: GStreamer text for the picture; a test can pass videotestsrc."""
        super().__init__(title="Shareet camera")
        self.size = size
        self.source = source
        self.frame = None   # latest picture, a cairo surface
        self.pipeline = None
        self.ok = True      # false when the camera could not start

        self.set_decorated(False)
        self.set_resizable(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)  # the corners outside the circle stay see-through
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.SCROLL_MASK)
        self.connect("button-press-event", self._press)
        self.connect("scroll-event", self._scroll)
        self.area = Gtk.DrawingArea()
        self.area.connect("draw", self._draw)
        self.add(self.area)
        self._apply_size()

    # --- camera ------------------------------------------------------------

    def start(self):
        """Open the camera. Returns False if there is none."""
        source = self.source or find_camera()
        if source is None:
            self.ok = False
            return False
        self.pipeline = Gst.parse_launch(
            source + " ! decodebin ! videoconvert ! videoflip method=horizontal-flip "  # a mirror picture, like a selfie
            "! aspectratiocrop aspect-ratio=1/1 ! videoscale "
            "! video/x-raw,format=BGRx,width=%d,height=%d ! appsink name=sink emit-signals=true "
            "max-buffers=1 drop=true sync=false" % (FRAME_SIZE, FRAME_SIZE))
        self.pipeline.get_by_name("sink").connect("new-sample", self._new_sample)
        bus = self.pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message::error", self._failed)
        self.pipeline.set_state(Gst.State.PLAYING)
        return True

    def stop(self):
        if self.pipeline:
            self.pipeline.get_bus().remove_signal_watch()
            self.pipeline.set_state(Gst.State.NULL)
            self.pipeline = None

    def _failed(self, _bus, message):
        print("Camera error:", message.parse_error()[0].message)
        self.ok = False
        self.stop()

    def _new_sample(self, sink):
        sample = sink.emit("pull-sample")
        buffer = sample.get_buffer()
        ok, info = buffer.map(Gst.MapFlags.READ)
        if ok:
            data = bytearray(info.data)  # copy: the buffer goes back to the camera
            buffer.unmap(info)
            surface = cairo.ImageSurface.create_for_data(
                data, cairo.FORMAT_RGB24, FRAME_SIZE, FRAME_SIZE, FRAME_SIZE * 4)
            GLib.idle_add(self._show_frame, surface)
        return Gst.FlowReturn.OK

    def _show_frame(self, surface):
        self.frame = surface
        self.area.queue_draw()
        return False

    # --- window ------------------------------------------------------------

    def _apply_size(self):
        self.area.set_size_request(self.size, self.size)
        self.resize(self.size, self.size)

    def _press(self, _widget, event):
        if event.button == 1:
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)
        return True

    def _scroll(self, _widget, event):
        if event.direction == Gdk.ScrollDirection.UP:
            self.size = min(MAX_SIZE, self.size + SIZE_STEP)
        elif event.direction == Gdk.ScrollDirection.DOWN:
            self.size = max(MIN_SIZE, self.size - SIZE_STEP)
        self._apply_size()
        return True

    def _draw(self, _widget, cr):
        size = self.size
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)  # clear: the corners stay see-through
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        radius = size / 2 - 3
        cr.arc(size / 2, size / 2, radius, 0, 2 * math.pi)
        if self.frame is None:
            cr.set_source_rgb(0.15, 0.16, 0.2)  # waiting for the first picture
            cr.fill_preserve()
        else:
            cr.save()
            cr.clip_preserve()
            scale = size / FRAME_SIZE
            cr.scale(scale, scale)
            cr.set_source_surface(self.frame, 0, 0)
            cr.paint()
            cr.restore()
        cr.set_source_rgba(1, 1, 1, 0.9)  # a thin white ring
        cr.set_line_width(3)
        cr.stroke()
        return False
