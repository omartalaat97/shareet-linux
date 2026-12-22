"""Camera bubble: test picture and the real webcam; saves /tmp/shareet_camera_*.png"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import shareet  # noqa: F401
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from shareet.camera import CameraBubble, find_camera


def run_for(bubble, seconds, name):
    offscreen = Gtk.OffscreenWindow()
    bubble.remove(bubble.area)
    offscreen.add(bubble.area)
    offscreen.show_all()
    started = bubble.start()
    loop = GLib.MainLoop()
    GLib.timeout_add(int(seconds * 1000), loop.quit)
    loop.run()
    got_frame = bubble.frame is not None
    offscreen.get_pixbuf().savev("/tmp/shareet_camera_%s.png" % name, "png", [], [])
    bubble.stop()
    print("%s: started=%s frame=%s" % (name, started, got_frame))


run_for(CameraBubble(200, source="videotestsrc is-live=true pattern=smpte"), 1.5, "test")
print("webcam found:", find_camera() is not None)
if find_camera():
    run_for(CameraBubble(200), 6, "webcam")
