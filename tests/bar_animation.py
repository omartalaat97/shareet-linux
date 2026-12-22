"""Measure how the bar slides: duration and curve (off-screen window, so it works with a locked screen)."""

import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import GLib, Gtk

from shareet import settings as settings_file
from shareet.window import ControlBar

bar = ControlBar(dict(settings_file.DEFAULTS))
bar.on_setting_changed = lambda: None
offscreen = Gtk.OffscreenWindow()
bar.remove(bar.frame)
offscreen.add(bar.frame)
offscreen.show_all()
bar.update_state()
samples = []  # (milliseconds since the start, width)
started = [0.0]


def sample():
    samples.append((round((time.monotonic() - started[0]) * 1000), bar.revealer.get_allocated_width()))
    return True


def begin(opening):
    samples.clear()
    started[0] = time.monotonic()
    bar.set_expanded(opening)


def report(name):
    first, last = samples[0][1], samples[-1][1]
    span = abs(last - first) or 1
    reached = lambda share: next(ms for ms, w in samples if abs(w - first) >= share * span)
    print("%s: %d -> %d px | 10%% at %d ms, 50%% at %d ms, 90%% at %d ms, 99%% at %d ms"
          % (name, first, last, reached(0.1), reached(0.5), reached(0.9), reached(0.99)))
    print("   width every 40 ms:", [w for ms, w in samples][::2][:20])


GLib.timeout_add(20, sample)
GLib.timeout_add(500, lambda: (begin(True), False)[-1])
GLib.timeout_add(1500, lambda: (report("open "), False)[-1])
GLib.timeout_add(1700, lambda: (begin(False), False)[-1])
GLib.timeout_add(2800, lambda: (report("close"), Gtk.main_quit(), False)[-1])
Gtk.main()
