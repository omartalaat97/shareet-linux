"""The big 3-2-1 shown before a recording starts.

It is a window of its own, and the recording starts only after it has closed,
so it can never be in the video.
"""

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, Gtk, Pango, PangoCairo

from shareet import i18n
from shareet.i18n import tr

SIZE = 280
ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


class Countdown(Gtk.Window):
    """Counts down `seconds`, one second per number. Then on_done(True).
    Esc or a click cancels: on_done(False)."""

    def __init__(self, seconds, on_done):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.seconds = seconds
        self.on_done = on_done
        self.started = None
        self.finished = False

        self.set_decorated(False)
        self.set_resizable(False)
        self.set_default_size(SIZE, SIZE)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)  # rounded corners; on a desktop without it they are just dark
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.connect("draw", self._draw)
        self.connect("button-press-event", lambda _w, _e: self.cancel())
        self.connect("key-press-event", self._key)
        self.connect("map", lambda _w: self.add_tick_callback(self._tick))

    def cancel(self):
        self._finish(False)

    def _key(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self.cancel()

    def _finish(self, completed):
        if self.finished:
            return
        self.finished = True
        self.destroy()
        self.on_done(completed)

    # --- animation: each number fades in while it shrinks to size, then fades out --

    def _tick(self, _widget, clock):
        now = clock.get_frame_time() / 1_000_000
        if self.started is None:
            self.started = now
        if self.finished:
            return False
        if now - self.started >= self.seconds:
            self._finish(True)
            return False
        self.queue_draw()
        return True

    def _draw(self, _widget, cr):
        elapsed = 0 if self.started is None else max(0.0, self._elapsed())
        number = max(1, self.seconds - int(elapsed))
        part = elapsed - int(elapsed)  # 0..1 inside the current second

        fade_in = min(1.0, part / 0.2)
        fade_out = min(1.0, (1 - part) / 0.25)
        alpha = min(fade_in, fade_out)
        grow = 1.35 - 0.35 * (1 - (1 - min(1.0, part / 0.4)) ** 3)  # 1.35 -> 1.0, ease-out

        cr.set_operator(0)
        cr.paint()  # clear: see-through where the card has its rounded corners
        cr.set_operator(2)
        self._card(cr)

        text = str(number)
        if i18n.current_language() == "ar":
            text = text.translate(ARABIC_DIGITS)
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription("Sans Bold 120"))
        layout.set_text(text, -1)
        width, height = layout.get_pixel_size()
        cr.save()
        cr.translate(SIZE / 2, SIZE / 2 - 14)
        cr.scale(grow, grow)
        cr.translate(-width / 2, -height / 2)
        cr.set_source_rgba(1, 1, 1, alpha)
        cr.move_to(0, 0)
        PangoCairo.show_layout(cr, layout)
        cr.restore()

        hint = PangoCairo.create_layout(cr)
        hint.set_font_description(Pango.FontDescription("Sans 11"))
        hint.set_text(tr("countdown_cancel"), -1)
        hint_width, hint_height = hint.get_pixel_size()
        cr.set_source_rgba(1, 1, 1, 0.55)
        cr.move_to((SIZE - hint_width) / 2, SIZE - hint_height - 20)
        PangoCairo.show_layout(cr, hint)
        return True

    def _elapsed(self):
        clock = self.get_frame_clock()
        return clock.get_frame_time() / 1_000_000 - self.started if clock else 0.0

    @staticmethod
    def _card(cr):
        """A dark rounded square."""
        radius = 46
        cr.new_sub_path()
        cr.arc(SIZE - radius, radius, radius, -1.5708, 0)
        cr.arc(SIZE - radius, SIZE - radius, radius, 0, 1.5708)
        cr.arc(radius, SIZE - radius, radius, 1.5708, 3.1416)
        cr.arc(radius, radius, radius, 3.1416, 4.7124)
        cr.close_path()
        cr.set_source_rgba(0.09, 0.1, 0.12, 0.9)
        cr.fill()
