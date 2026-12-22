"""Draw the README pictures into docs/screenshots/ (no window is shown, no clicks needed):
capsule.png, capsule-unrolled.png, capsule-recording.png, settings.png and area-picker.png."""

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

from shareet import audio, i18n, settings as settings_file
from shareet.area_picker import AreaPicker
from shareet.settings_window import SettingsWindow
from shareet.window import Capsule

OUTPUT = os.path.join(ROOT, "docs", "screenshots")
os.makedirs(OUTPUT, exist_ok=True)

Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", True)
i18n.set_language("en")
audio.list_microphones = lambda: [("usb-microphone", "USB Microphone")]  # not the real devices of this computer

# A soft colourful backdrop behind the see-through capsule.
backdrop = Gtk.CssProvider()
backdrop.load_from_data(b""".backdrop { background-image: linear-gradient(135deg, #2f4b7c, #7a4a86);
                                        padding: 22px 26px; }
                           .settings-page { background: #2b2d33; }""")
Gtk.StyleContext.add_provider_for_screen(
    Gdk.Screen.get_default(), backdrop, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)


def save_widget(widget, file_name, css_class):
    """Draw a widget in an off-screen window and save it as a PNG."""
    offscreen = Gtk.OffscreenWindow()
    box = Gtk.Box()
    box.get_style_context().add_class(css_class)
    box.pack_start(widget, True, True, 0)
    offscreen.add(box)
    offscreen.show_all()
    while Gtk.events_pending():
        Gtk.main_iteration()
    offscreen.get_pixbuf().savev(os.path.join(OUTPUT, file_name), "png", [], [])
    print(file_name)


def new_capsule():
    settings = dict(settings_file.DEFAULTS, language="en")
    bar = Capsule(settings)
    bar.animate = False  # we want the final picture
    bar.remove(bar.frame)
    return bar


def render_capsule(file_name, expanded=False, recording=False):
    bar = new_capsule()
    bar.recording = recording
    bar.set_timer("01:23")
    bar.update_state()
    bar.set_expanded(expanded)
    if recording:
        bar.dot.phase = 1.2  # a bright moment of the pulse
        bar._show_controls(True)  # what you see when the pointer is over it
        bar.meter.set_db(-14.0)
    save_widget(bar.frame, file_name, "backdrop")


def render_settings(file_name):
    settings = dict(settings_file.DEFAULTS, language="en", mic_level=60, max_minutes=30)
    window = SettingsWindow(settings)
    window.get_system_mic_percent = lambda: 100
    window.apply_texts()
    window.meter.set_db(-18.0)
    window.remove(window.grid)
    save_widget(window.grid, file_name, "settings-page")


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
    picker = AreaPicker(0, fake_desktop(width, height), lambda rectangle: None)
    picker.get_allocated_width = lambda: width
    picker.get_allocated_height = lambda: height
    picker.start, picker.current = (260, 150), (860, 480)
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
    picker._draw(picker, cairo.Context(surface))
    surface.write_to_png(os.path.join(OUTPUT, file_name))
    print(file_name)


render_capsule("capsule.png")
render_capsule("capsule-unrolled.png", expanded=True)
render_capsule("capsule-recording.png", recording=True)
render_settings("settings.png")
render_picker("area-picker.png")
