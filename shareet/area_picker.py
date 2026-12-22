"""Full-screen area picker: a picture of the desktop, dimmed, where the user drags a rectangle.

Drag to choose, drag again to change it. Confirm with the check button under the area,
Enter or double-click. Esc cancels.
The chosen rectangle is shown clear (not dimmed) with its size in pixels.
"""

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, Gtk, Pango, PangoCairo

from shareet.i18n import tr
from shareet.recorder import make_even


class AreaPicker(Gtk.Window):
    """Calls on_done((x, y, width, height)) in logical pixels, or on_done(None) on Esc.

    background is a cairo image of the desktop (see screenshot.py). Without one we
    fall back to a see-through window, which may look black on some desktops.
    """

    MIN_SIZE = 16
    BUTTON_RADIUS = 22
    BUTTON_GAP = 14  # space between the area and the check button

    def __init__(self, monitor_index, background, on_done):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.background = background
        self.on_done = on_done
        self.start = None      # where the mouse went down
        self.current = None    # where the mouse is now
        self.dragging = False
        self.previous = (None, None)  # the selection before the current drag
        self.confirm_on_release = False
        self.finished = False

        self.set_app_paintable(True)
        self.set_decorated(False)
        if background is None:
            visual = self.get_screen().get_rgba_visual()
            if visual:
                self.set_visual(visual)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                        | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.connect("draw", self._draw)
        self.connect("button-press-event", self._press)
        self.connect("motion-notify-event", self._motion)
        self.connect("button-release-event", self._release)
        self.connect("key-press-event", self._key)
        self.connect("realize", lambda w: w.get_window().set_cursor(
            Gdk.Cursor.new_from_name(w.get_display(), "crosshair")))
        self.fullscreen_on_monitor(self.get_screen(), monitor_index)

    # --- the chosen rectangle ----------------------------------------------------

    def _rectangle(self):
        if not self.start or not self.current:
            return None
        x = min(self.start[0], self.current[0])
        y = min(self.start[1], self.current[1])
        width = abs(self.start[0] - self.current[0])
        height = abs(self.start[1] - self.current[1])
        return int(x), int(y), int(width), int(height)

    def _usable_rectangle(self):
        rectangle = self._rectangle()
        if rectangle and rectangle[2] >= self.MIN_SIZE and rectangle[3] >= self.MIN_SIZE:
            return rectangle
        return None

    def _pixels_per_point(self):
        """The picture can have more pixels than the window has points (scaled screens)."""
        if self.background is None:
            return 1.0
        return self.background.get_width() / max(1, self.get_allocated_width())

    def _button_center(self):
        """Centre of the check button: just under the area, or inside it when the screen ends there."""
        rectangle = self._usable_rectangle()
        if not rectangle or self.dragging:
            return None
        x, y, width, height = rectangle
        radius = self.BUTTON_RADIUS
        below = y + height + self.BUTTON_GAP + radius
        if below + radius > self.get_allocated_height():
            below = y + height - self.BUTTON_GAP - radius
        return x + width / 2, below

    def _on_button(self, x, y):
        center = self._button_center()
        if not center:
            return False
        return (x - center[0]) ** 2 + (y - center[1]) ** 2 <= self.BUTTON_RADIUS ** 2

    def _draw_button(self, cr):
        center = self._button_center()
        if not center:
            return
        cx, cy = center
        radius = self.BUTTON_RADIUS
        cr.set_source_rgba(0.9, 0.22, 0.23, 1)
        cr.arc(cx, cy, radius, 0, 6.2831853)
        cr.fill()
        # the check mark
        cr.set_source_rgba(1, 1, 1, 1)
        cr.set_line_width(3.5)
        cr.set_line_cap(1)   # round
        cr.set_line_join(1)  # round
        cr.move_to(cx - 9, cy + 1)
        cr.line_to(cx - 3, cy + 7)
        cr.line_to(cx + 9, cy - 6)
        cr.stroke()

    # --- drawing -----------------------------------------------------------------

    def _paint_background(self, cr):
        if self.background is None:
            return
        cr.save()
        cr.scale(self.get_allocated_width() / self.background.get_width(),
                 self.get_allocated_height() / self.background.get_height())
        cr.set_source_surface(self.background, 0, 0)
        cr.paint()
        cr.restore()

    def _draw(self, widget, cr):
        if self.background is None:
            cr.set_operator(0)  # CLEAR: start see-through
            cr.paint()
            cr.set_operator(2)  # OVER
        self._paint_background(cr)
        cr.set_source_rgba(0, 0, 0, 0.55)
        cr.paint()  # dim everything

        rectangle = self._rectangle()
        if rectangle:
            x, y, width, height = rectangle
            cr.save()
            cr.rectangle(x, y, width, height)
            cr.clip()
            if self.background is None:
                cr.set_operator(0)
                cr.paint()  # punch a see-through hole
            else:
                self._paint_background(cr)  # the same picture again, not dimmed
            cr.restore()
            cr.set_source_rgba(1, 1, 1, 0.95)
            cr.set_line_width(2)
            cr.rectangle(x, y, width, height)
            cr.stroke()
            scale = self._pixels_per_point()
            self._label(cr, "%d × %d" % (make_even(width * scale), make_even(height * scale)),
                        x, y - 8 if y > 40 else y + height + 30)
            self._draw_button(cr)
        else:
            self._label(cr, tr("area_hint"), self.get_allocated_width() / 2, 56, center=True)
        return True

    @staticmethod
    def _label(cr, text, x, y, center=False):
        """A small dark rounded label with white text; y is the text's bottom."""
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription("Sans Bold 13"))
        layout.set_text(text, -1)
        text_width, text_height = layout.get_pixel_size()
        left = x - text_width / 2 - 12 if center else x
        top = y - text_height - 6
        cr.set_source_rgba(0.1, 0.1, 0.12, 0.88)
        radius = (text_height + 12) / 2
        cr.new_sub_path()
        cr.arc(left + radius, top + radius, radius, 1.5707963, 4.712389)
        cr.arc(left + text_width + 24 - radius, top + radius, radius, 4.712389, 1.5707963)
        cr.close_path()
        cr.fill()
        cr.set_source_rgba(1, 1, 1, 1)
        cr.move_to(left + 12, top + 6)
        PangoCairo.show_layout(cr, layout)

    # --- mouse and keys ----------------------------------------------------------

    def _press(self, widget, event):
        # A click is confirmed when the button is released, not pressed: the mouse
        # grab of the press must be over before the window closes.
        if event.type == Gdk.EventType._2BUTTON_PRESS:
            self.confirm_on_release = True
        elif event.type == Gdk.EventType.BUTTON_PRESS and event.button == 1:
            if self._on_button(event.x, event.y):
                self.confirm_on_release = True
                return
            self.previous = (self.start, self.current)
            self.start = (event.x, event.y)
            self.current = self.start
            self.dragging = True

    def _motion(self, widget, event):
        if self.dragging:
            self.current = (event.x, event.y)
            self.queue_draw()

    def _release(self, widget, event):
        if self.dragging:
            self.current = (event.x, event.y)
            self.dragging = False
            if not self._usable_rectangle():
                # Too small (a click): keep the earlier selection, or let the user try again.
                self.start, self.current = self.previous
            self.queue_draw()
        if self.confirm_on_release:
            self.confirm_on_release = False
            self._confirm()

    def _key(self, widget, event):
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self._confirm()
        elif event.keyval == Gdk.KEY_Escape:
            self._finish(None)

    def _confirm(self):
        rectangle = self._usable_rectangle()
        if rectangle:
            self._finish(rectangle)

    def _finish(self, rectangle):
        if self.finished:
            return
        self.finished = True
        window = self.get_window()
        if window:
            window.set_cursor(None)  # no crosshair left behind
        self.hide()
        Gdk.Display.get_default().flush()  # the desktop must see the window gone now
        self.destroy()
        self.on_done(rectangle)
