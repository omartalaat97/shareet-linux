"""A container that slides its child open and closed with its own easing.

GTK's Gtk.Revealer always uses one fixed curve. We want a calm open (fast start,
soft landing) and a calmer close (soft start, soft landing), so we animate the size
ourselves. A Gtk.Viewport clips its child, so the child is cut off while the size is
smaller than the child.
"""

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

OPEN_MS = 400    # opening: ease-out
CLOSE_MS = 500   # closing: ease-in-out


def ease_out(t):
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    if t < 0.5:
        return 4 * t ** 3
    return 1 - (-2 * t + 2) ** 3 / 2


class Slide(Gtk.Viewport):
    def __init__(self, vertical=False):
        super().__init__()
        self.set_shadow_type(Gtk.ShadowType.NONE)
        self.vertical = vertical
        self.progress = 0.0     # 0 = closed, 1 = open
        self.target = False     # where the animation is going
        self._tick_id = None
        self._size = 0          # the size we ask for while sliding (None: the child's size)
        self._start_progress = 0.0
        self._start_time = None
        self._duration = 0.0
        self._apply()

    # --- the same small interface as Gtk.Revealer ----------------------------

    def get_reveal_child(self):
        return self.target

    def set_reveal_child(self, open_it, animate=True):
        self.target = open_it
        goal = 1.0 if open_it else 0.0
        if not animate or not self.get_mapped():
            self._stop()
            self.progress = goal
            self._apply()
            return
        if self.progress == goal:
            return
        self._start_progress = self.progress
        self._start_time = None
        # A short way left takes proportionally less time.
        self._duration = (OPEN_MS if open_it else CLOSE_MS) / 1000 * abs(goal - self.progress)
        if self._tick_id is None:
            self._tick_id = self.add_tick_callback(self._tick)

    # --- animation ---------------------------------------------------------------

    def _tick(self, _widget, clock):
        now = clock.get_frame_time() / 1_000_000
        if self._start_time is None:
            self._start_time = now
        goal = 1.0 if self.target else 0.0
        t = min(1.0, (now - self._start_time) / self._duration) if self._duration > 0 else 1.0
        curve = ease_out if self.target else ease_in_out
        self.progress = self._start_progress + (goal - self._start_progress) * curve(t)
        self._apply()
        if t >= 1.0:
            self._tick_id = None
            return False  # done
        return True

    def _stop(self):
        if self._tick_id is not None:
            self.remove_tick_callback(self._tick_id)
            self._tick_id = None

    def _apply(self):
        child = self.get_child()
        if child is None:
            return
        if self.progress >= 1.0:
            self._size = None  # fully open: follow the child's own size
        elif self.vertical:
            self._size = round(child.get_preferred_height()[1] * self.progress)
        else:
            self._size = round(child.get_preferred_width()[1] * self.progress)
        self.queue_resize()
        self._anchor()

    # A viewport asks for its child's size. While sliding we ask for less.

    def do_get_preferred_width(self):
        if self._size is not None and not self.vertical:
            return self._size, self._size
        return Gtk.Viewport.do_get_preferred_width(self)

    def do_get_preferred_height(self):
        if self._size is not None and self.vertical:
            return self._size, self._size
        return Gtk.Viewport.do_get_preferred_height(self)

    # GTK may ask with the other dimension given. Answer the same way.

    def do_get_preferred_width_for_height(self, height):
        if self._size is not None and not self.vertical:
            return self._size, self._size
        return Gtk.Viewport.do_get_preferred_width_for_height(self, height)

    def do_get_preferred_height_for_width(self, width):
        if self._size is not None and self.vertical:
            return self._size, self._size
        return Gtk.Viewport.do_get_preferred_height_for_width(self, width)

    def _anchor(self):
        """Show the start edge first; in right-to-left text that is the right edge."""
        if self.vertical:
            return
        adjustment = self.get_hadjustment()
        if self.get_direction() == Gtk.TextDirection.RTL:
            adjustment.set_value(adjustment.get_upper() - adjustment.get_page_size())
        else:
            adjustment.set_value(0)
