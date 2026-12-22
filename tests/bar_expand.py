"""Hover logic of the compact bar, with fake pointer events (no window is shown):
enter the arrow -> opens; leave the bar -> closes after a short delay;
leave onto a child widget -> stays open; a drop-down list open -> stays open."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib

from shareet import settings as settings_file
from shareet.window import ControlBar

bar = ControlBar(dict(settings_file.DEFAULTS))
bar.on_setting_changed = lambda: None
loop = GLib.MainLoop()


def crossing(kind, detail):
    event = Gdk.Event.new(kind)
    event.crossing.detail = detail
    return event


def wait(milliseconds):
    GLib.timeout_add(milliseconds, loop.quit)
    loop.run()


print("starts collapsed:", not bar.expanded and not bar.revealer.get_reveal_child())
bar.expand_button.emit("enter-notify-event", crossing(Gdk.EventType.ENTER_NOTIFY, Gdk.NotifyType.ANCESTOR))
print("hover arrow -> expanded:", bar.expanded and bar.revealer.get_reveal_child())

bar.emit("leave-notify-event", crossing(Gdk.EventType.LEAVE_NOTIFY, Gdk.NotifyType.INFERIOR))
wait(900)
print("pointer moved onto a child -> still expanded:", bar.expanded)

bar.open_lists = 1  # a drop-down list is open
bar.emit("leave-notify-event", crossing(Gdk.EventType.LEAVE_NOTIFY, Gdk.NotifyType.ANCESTOR))
wait(900)
print("drop-down open, pointer outside -> still expanded:", bar.expanded)

bar.open_lists = 0
bar.emit("leave-notify-event", crossing(Gdk.EventType.LEAVE_NOTIFY, Gdk.NotifyType.ANCESTOR))
wait(150)
print("just after leaving -> still expanded (short delay):", bar.expanded)
wait(800)
print("after the delay -> collapsed:", not bar.expanded and not bar.revealer.get_reveal_child())

bar.set_expanded(True)
bar.emit("leave-notify-event", crossing(Gdk.EventType.LEAVE_NOTIFY, Gdk.NotifyType.ANCESTOR))
wait(150)
bar.emit("enter-notify-event", crossing(Gdk.EventType.ENTER_NOTIFY, Gdk.NotifyType.ANCESTOR))
wait(900)
print("left and came back quickly -> stays expanded:", bar.expanded)
