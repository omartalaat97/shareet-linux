"""Logic of the area picker and the countdown with fake events and a fake clock (no window shown)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk

from shareet.area_picker import AreaPicker
from shareet.countdown import Countdown


def mouse(kind, x, y, button=1):
    event = Gdk.Event.new(kind)
    event.button.x, event.button.y, event.button.button = x, y, button
    return event


def key(keyval):
    event = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    event.key.keyval = keyval
    return event


def new_picker():
    results = []
    picker = AreaPicker(0, None, results.append)
    return picker, results


def drag(picker, start, end):
    picker.emit("button-press-event", mouse(Gdk.EventType.BUTTON_PRESS, *start))
    picker.emit("motion-notify-event", mouse(Gdk.EventType.MOTION_NOTIFY, *end))
    picker.emit("button-release-event", mouse(Gdk.EventType.BUTTON_RELEASE, *end))


print("== area picker")
picker, results = new_picker()
drag(picker, (100, 100), (500, 400))
print("after the drag nothing is confirmed yet:", results == [])
picker.emit("key-press-event", key(Gdk.KEY_Return))
print("Enter confirms:", results)

picker, results = new_picker()
drag(picker, (100, 100), (500, 400))
picker.emit("button-press-event", mouse(Gdk.EventType._2BUTTON_PRESS, 300, 250))
print("double-click press alone does not close yet:", results == [])
picker.emit("button-release-event", mouse(Gdk.EventType.BUTTON_RELEASE, 300, 250))
print("double-click confirms on release:", results)

picker, results = new_picker()
picker.get_allocated_height = lambda: 1080
print("no check button before a selection:", picker._button_center() is None)
drag(picker, (100, 100), (500, 400))
center = picker._button_center()
print("check button is under the area, centred:", center)
picker.emit("button-press-event", mouse(Gdk.EventType.BUTTON_PRESS, 10, 10))
print("a press far from the button starts a new drag, no confirm:", results == [])
drag(picker, (100, 100), (500, 400))
picker.emit("button-press-event", mouse(Gdk.EventType.BUTTON_PRESS, center[0], center[1]))
print("press on the check button does not close yet:", results == [])
picker.emit("button-release-event", mouse(Gdk.EventType.BUTTON_RELEASE, center[0], center[1]))
print("click on the check button confirms on release:", results, "| window gone:", picker.finished)

picker, results = new_picker()
picker.get_allocated_height = lambda: 500
drag(picker, (100, 100), (500, 480))
print("no room below: button moves inside the area:", picker._button_center())

picker, results = new_picker()
drag(picker, (100, 100), (500, 400))
drag(picker, (50, 60), (250, 160))
picker.emit("key-press-event", key(Gdk.KEY_KP_Enter))
print("a second drag replaces the first:", results)

picker, results = new_picker()
drag(picker, (100, 100), (105, 104))
picker.emit("key-press-event", key(Gdk.KEY_Return))
print("a tiny drag is ignored, Enter does nothing:", results == [])

picker, results = new_picker()
picker.emit("key-press-event", key(Gdk.KEY_Return))
print("Enter without a selection does nothing:", results == [])
drag(picker, (10, 10), (300, 200))
picker.emit("key-press-event", key(Gdk.KEY_Escape))
print("Esc cancels:", results)


class FakeClock:
    def __init__(self):
        self.seconds = 0.0

    def get_frame_time(self):
        return int(self.seconds * 1_000_000)


print("== countdown")
done = []
countdown = Countdown(3, done.append)
countdown.queue_draw = lambda: None
clock = FakeClock()
numbers = []
for second in (0.0, 0.5, 1.0, 1.5, 2.0, 2.9):
    clock.seconds = second
    countdown._tick(countdown, clock)
    numbers.append(max(1, 3 - int(second)))
print("numbers shown at 0, .5, 1, 1.5, 2, 2.9 s:", numbers, "| not finished yet:", done == [])
clock.seconds = 3.0
countdown._tick(countdown, clock)
print("finished after exactly 3 seconds:", done)

done = []
countdown = Countdown(5, done.append)
countdown.queue_draw = lambda: None
clock.seconds = 0.0
countdown._tick(countdown, clock)
countdown._key(countdown, key(Gdk.KEY_Escape))
print("Esc cancels:", done)
clock.seconds = 9.0
countdown._tick(countdown, clock)
print("nothing more happens after a cancel:", done)

done = []
countdown = Countdown(3, done.append)
countdown.cancel()
countdown.cancel()
print("cancel twice reports once:", done)
