"""Draw the control bar to PNG files to check the layout.
Writes /tmp/shareet_bar_<language>_<wide|slim>_<idle|recording|paused>_<collapsed|expanded>.png
on a grey backdrop, so the see-through pill is visible."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk

from shareet import i18n, settings as settings_file
from shareet.window import ControlBar

backdrop = Gtk.CssProvider()
backdrop.load_from_data(b".backdrop { background: #8a93a6; }")
Gtk.StyleContext.add_provider_for_screen(
    Gdk.Screen.get_default(), backdrop, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)


def render(language, slim, state, expanded):
    settings = dict(settings_file.DEFAULTS, language=language, slim=slim, mic_level=50)
    i18n.set_language(language)
    direction = Gtk.TextDirection.RTL if language == "ar" else Gtk.TextDirection.LTR
    Gtk.Widget.set_default_direction(direction)

    bar = ControlBar(settings)
    bar.get_system_mic_percent = lambda: 100  # pretend the system input is at 100%
    bar.recording = state != "idle"
    bar.paused = state == "paused"
    bar.animate = False  # no animation: we want the final picture
    bar.apply_texts()
    bar._pack()
    bar.set_timer("01:23" if bar.recording else "00:00")

    offscreen = Gtk.OffscreenWindow()
    bar.remove(bar.frame)
    backdrop_box = Gtk.Box()
    backdrop_box.get_style_context().add_class("backdrop")
    backdrop_box.pack_start(bar.frame, True, True, 0)
    offscreen.add(backdrop_box)
    offscreen.show_all()
    bar.update_state()
    bar.set_expanded(expanded)
    if bar.recording:
        bar.meter.set_db(-14.0)  # show the live level meter
    while Gtk.events_pending():
        Gtk.main_iteration()

    name = "/tmp/shareet_bar_%s_%s_%s_%s.png" % (
        language, "slim" if slim else "wide", state, "expanded" if expanded else "collapsed")
    offscreen.get_pixbuf().savev(name, "png", [], [])
    print(name)


for language in ("en", "ar"):
    for slim in (False, True):
        for state in ("idle", "recording", "paused"):
            for expanded in (False, True):
                render(language, slim, state, expanded)
