"""Draw the README pictures into docs/screenshots/ (no window is shown, no clicks needed):
bar.png, bar-expanded.png and area-picker.png."""

import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
os.environ.setdefault("SHAREET_CONFIG_DIR", "/tmp/shareet_test_config_screenshots")

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk

from shareet import i18n, settings as settings_file
from shareet.area_picker import AreaPicker
from shareet.window import ControlBar

OUTPUT = os.path.join(ROOT, "docs", "screenshots")
os.makedirs(OUTPUT, exist_ok=True)

# A plain backdrop behind the see-through bar.
backdrop = Gtk.CssProvider()
backdrop.load_from_data(b".backdrop { background: #3b4252; padding: 16px; }")
Gtk.StyleContext.add_provider_for_screen(
    Gdk.Screen.get_default(), backdrop, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)


def render_bar(file_name, expanded):
    settings = dict(settings_file.DEFAULTS, language="en", slim=False, mic_level=60)
    i18n.set_language("en")
    Gtk.Widget.set_default_direction(Gtk.TextDirection.LTR)

    bar = ControlBar(settings)
    bar.get_system_mic_percent = lambda: 100
    bar.animate = False  # we want the final picture
    bar.apply_texts()
    bar._pack()

    offscreen = Gtk.OffscreenWindow()
    bar.remove(bar.frame)
    box = Gtk.Box()
    box.get_style_context().add_class("backdrop")
    box.pack_start(bar.frame, True, True, 0)
    offscreen.add(box)
    offscreen.show_all()
    bar.update_state()
    bar.set_expanded(expanded)
    while Gtk.events_pending():
        Gtk.main_iteration()
    offscreen.get_pixbuf().savev(os.path.join(OUTPUT, file_name), "png", [], [])
    print(file_name)


def fake_desktop(width, height):
    """A simple picture that stands in for a desktop: gradient wallpaper and two windows."""
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
    cr = cairo.Context(surface)
    gradient = cairo.LinearGradient(0, 0, width, height)
    gradient.add_color_stop_rgb(0, 0.16, 0.30, 0.52)
    gradient.add_color_stop_rgb(1, 0.52, 0.30, 0.55)
    cr.set_source(gradient)
    cr.paint()
    for x, y, w, h, shade in ((90, 70, 700, 430, 0.96), (520, 250, 640, 400, 0.88)):
        cr.set_source_rgb(shade, shade, shade)
        cr.rectangle(x, y, w, h)
        cr.fill()
        cr.set_source_rgb(0.20, 0.22, 0.27)  # title bar
        cr.rectangle(x, y, w, 36)
        cr.fill()
        cr.set_source_rgb(0.75, 0.78, 0.84)  # a few lines of "text"
        for line in range(7):
            cr.rectangle(x + 24, y + 70 + line * 44, w - 48 - (line % 3) * 90, 14)
            cr.fill()
    return surface


def render_picker(file_name, width=1280, height=720):
    i18n.set_language("en")
    picker = AreaPicker(0, fake_desktop(width, height), lambda rectangle: None)
    picker.get_allocated_width = lambda: width
    picker.get_allocated_height = lambda: height
    picker.start, picker.current = (260, 150), (860, 480)
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
    picker._draw(picker, cairo.Context(surface))
    surface.write_to_png(os.path.join(OUTPUT, file_name))
    print(file_name)


render_bar("bar.png", expanded=False)
render_bar("bar-expanded.png", expanded=True)
render_picker("area-picker.png")
