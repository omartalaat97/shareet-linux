"""Draw the area picker and the countdown to PNG files (no window is shown).
/tmp/shareet_picker_*.png and /tmp/shareet_countdown_*.png"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk

from shareet import i18n
from shareet.area_picker import AreaPicker
from shareet.countdown import Countdown, SIZE
from shareet.screenshot import grab_frame

# A busy picture stands in for the desktop.
picture = grab_frame("videotestsrc pattern=smpte num-buffers=5 ! video/x-raw,width=2560,height=1440")


def paint_picker(name, start, current, width=1280, height=720):
    picker = AreaPicker(0, picture, lambda rectangle: None)
    picker.get_allocated_width = lambda: width     # pretend the window is shown (the picture has 2x the pixels)
    picker.get_allocated_height = lambda: height
    picker.start, picker.current = start, current
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
    picker._draw(picker, cairo.Context(surface))
    surface.write_to_png("/tmp/shareet_picker_%s.png" % name)


for language in ("en", "ar"):
    i18n.set_language(language)
    Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL if language == "ar" else Gtk.TextDirection.LTR)
    paint_picker(language + "_start", None, None)
    paint_picker(language + "_selected", (300, 180), (900, 520))

    for part in (0.1, 0.5, 0.9):
        countdown = Countdown(3, lambda finished: None)
        countdown.started = 100.0
        countdown._elapsed = lambda p=part: 1 + p  # second number "2", at `part` of its second
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, SIZE, SIZE)
        context = cairo.Context(surface)
        context.set_source_rgb(0.55, 0.58, 0.65)  # a grey desktop behind the card
        context.paint()
        countdown._draw(countdown, context)
        surface.write_to_png("/tmp/shareet_countdown_%s_%d.png" % (language, int(part * 10)))
print("done")
