"""The capsule: a small floating pill that unrolls into a strip with the main controls.

Closed it looks like the logo: a dark pill with a red dot. Click it and the strip unrolls to the
right: what to capture, microphone, system sound, Record and a gear for the settings.
While recording it is a small see-through capsule with the timer; Pause and Stop appear on hover.
"""

import math

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from shareet.mic_meter import db_to_fraction
from shareet.slide import Slide
from shareet.i18n import tr

SOURCES = ["screen", "area", "window"]

STYLE = b"""
window.shareet, window.shareet.background { background: transparent; box-shadow: none; }

/* The capsule has the colours of the logo: a dark pill with a light edge. */
.capsule {
    background: #252c3d;
    border: 1px solid #66728f;
    border-radius: 20px;
    padding: 2px 7px;
    box-shadow: 0 3px 10px rgba(0, 0, 0, 0.40);
    color: #f2f4f8;
    font-size: 13px;
    transition: border-color 300ms ease;
}
.capsule.recording { border-color: rgba(255, 59, 59, 0.85); }
.capsule.paused { border-color: rgba(255, 191, 64, 0.85); }

.capsule button {
    background: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    border-radius: 14px;
    min-height: 28px;
    min-width: 28px;
    padding: 0 8px;
    color: #f2f4f8;
    text-shadow: none;
    transition: background 150ms ease, color 150ms ease;
}
.capsule button:hover { background: rgba(255, 255, 255, 0.12); }
.capsule button:active { background: rgba(255, 255, 255, 0.20); }
.capsule button:disabled { color: rgba(242, 244, 248, 0.35); }
.capsule button:checked { background: rgba(255, 255, 255, 0.16); }

/* What to capture: three choices in one rounded track. */
.capsule .segment { background: rgba(255, 255, 255, 0.07); border-radius: 16px; padding: 1px; }
.capsule .segment button { min-height: 26px; padding: 0 12px; border-radius: 13px; }
.capsule .segment button:checked { background: #f2f4f8; color: #1b2030; font-weight: 600; }

/* Microphone and system sound: light up red when they are on. */
.capsule button.sound:checked { background: rgba(255, 59, 59, 0.22); color: #ff8f8f; }

.capsule button.record { background: #ff3b3b; color: white; font-weight: 600; padding: 0 14px; }
.capsule button.record:hover { background: #ff5555; }
.capsule button.record:disabled { background: rgba(255, 59, 59, 0.45); color: rgba(255, 255, 255, 0.7); }
.capsule button.pause { background: rgba(255, 255, 255, 0.14); font-weight: 600; padding: 0 12px; }
.capsule button.pause:hover { background: rgba(255, 255, 255, 0.22); }

.capsule label.timer { font-weight: 600; font-feature-settings: "tnum"; }
.capsule separator { background: rgba(255, 255, 255, 0.14); min-width: 1px; min-height: 1px; margin: 6px 3px; }

/* The little volume slider that pops up above the microphone and system sound buttons. */
popover.volume { background: #252c3d; border: 1px solid #66728f; border-radius: 12px; color: #f2f4f8;
                 box-shadow: 0 3px 10px rgba(0, 0, 0, 0.40); }
popover.volume label { font-size: 12px; font-feature-settings: "tnum"; }
popover.volume scale trough { background: rgba(255, 255, 255, 0.18); min-width: 5px; min-height: 5px;
                              border: none; border-radius: 2px; }
popover.volume scale highlight { background: #ff3b3b; border: none; border-radius: 2px; }
popover.volume scale slider { background: #f2f4f8; min-width: 14px; min-height: 14px; border-radius: 7px;
                              border: none; box-shadow: none; }
"""

DIMMED_OPACITY = 0.35   # the capsule while recording, when the pointer is not over it
HIDE_CONTROLS_MS = 500  # how long the pointer must stay away before Pause and Stop slide back
HIDE_VOLUME_MS = 350    # how long the pointer must stay away before a volume slider closes
PILL_MARGIN = 8         # room around the pill for its shadow
ICON_SIZE = 18          # pixels


class RecordDot(Gtk.DrawingArea):
    """The red dot of the logo: grey-red when idle, pulsing when recording, amber when paused."""

    def __init__(self):
        super().__init__()
        self.mode = "idle"  # "idle", "recording" or "paused"
        self.phase = 0.0
        self.set_size_request(20, 20)
        self.set_valign(Gtk.Align.CENTER)
        self.connect("draw", self._draw)
        GLib.timeout_add(60, self._pulse)

    def _pulse(self):
        if self.mode == "recording":
            self.phase += 0.2
            self.queue_draw()
        return True

    def _draw(self, _widget, cr):
        width, height = self.get_allocated_width(), self.get_allocated_height()
        if self.mode == "recording":
            alpha = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(self.phase))
            cr.set_source_rgba(1.0, 0.23, 0.23, alpha)
        elif self.mode == "paused":
            cr.set_source_rgba(1.0, 0.75, 0.25, 1.0)
        else:
            cr.set_source_rgba(1.0, 0.23, 0.23, 1.0)
        cr.arc(width / 2, height / 2, min(width, height) / 2 - 1, 0, 2 * math.pi)
        cr.fill()
        return False


class Tape(Gtk.DrawingArea):
    """The light bar of the logo (where the timer goes). Shown while the capsule is idle."""

    def __init__(self):
        super().__init__()
        self.set_size_request(28, 11)
        self.set_valign(Gtk.Align.CENTER)
        self.connect("draw", self._draw)

    def _draw(self, _widget, cr):
        width, height = self.get_allocated_width(), self.get_allocated_height()
        radius = height / 2
        cr.set_source_rgb(0.95, 0.96, 0.97)
        cr.new_sub_path()
        cr.arc(radius, radius, radius, math.pi / 2, 3 * math.pi / 2)
        cr.arc(width - radius, radius, radius, -math.pi / 2, math.pi / 2)
        cr.close_path()
        cr.fill()
        return False


class LevelMeter(Gtk.DrawingArea):
    """A thin bar that shows the microphone level: green, then amber, then red when too loud."""

    FALL_PER_UPDATE = 0.12  # the bar drops slowly, so it is easy to read

    def __init__(self, width=44):
        super().__init__()
        self.fraction = 0.0
        self.set_size_request(width, 7)
        self.set_valign(Gtk.Align.CENTER)
        self.set_no_show_all(True)  # hidden until there is a level to show
        self.connect("draw", self._draw)

    def set_db(self, db):
        """db is the peak level in dB, or None to hide the meter."""
        if db is None:
            self.fraction = 0.0
            self.hide()
            return
        self.show()
        wanted = db_to_fraction(db)
        self.fraction = max(wanted, self.fraction - self.FALL_PER_UPDATE)
        self.queue_draw()

    def _draw(self, _widget, cr):
        width, height = self.get_allocated_width(), self.get_allocated_height()
        radius = height / 2
        cr.set_source_rgba(1, 1, 1, 0.18)  # the empty track
        self._pill(cr, width, height, radius)
        cr.fill()
        if self.fraction <= 0:
            return False
        filled = max(height, width * self.fraction)
        if self.fraction > 0.9:
            cr.set_source_rgb(0.9, 0.22, 0.23)
        elif self.fraction > 0.7:
            cr.set_source_rgb(1.0, 0.75, 0.25)
        else:
            cr.set_source_rgb(0.24, 0.86, 0.52)
        self._pill(cr, filled, height, radius)
        cr.fill()
        return False

    @staticmethod
    def _pill(cr, width, height, radius):
        cr.new_sub_path()
        cr.arc(radius, radius, radius, math.pi / 2, 3 * math.pi / 2)
        cr.arc(width - radius, radius, radius, -math.pi / 2, math.pi / 2)
        cr.close_path()


class VolumePopup:
    """A slim vertical slider above a button. It opens when the pointer is on the button and stays
    open while the pointer is on the button or on the slider. It closes a moment after it leaves both."""

    def __init__(self, button, minimum, on_changed):
        self.button = button
        self.on_changed = on_changed
        self.loading = False
        self.close_timer = None

        self.label = Gtk.Label()
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.VERTICAL, minimum, 100, 1)
        self.scale.set_inverted(True)  # the top is the loudest
        self.scale.set_draw_value(False)
        self.scale.set_size_request(-1, 96)
        self.scale.connect("value-changed", self._value_changed)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_border_width(6)
        box.pack_start(self.label, False, False, 0)
        box.pack_start(self.scale, True, True, 0)
        box.show_all()

        self.popover = Gtk.Popover.new(button)
        self.popover.get_style_context().add_class("volume")
        self.popover.set_position(Gtk.PositionType.TOP)
        self.popover.set_modal(False)  # no grab: the capsule keeps working while it is open
        self.popover.add(box)
        for widget in (button, self.popover):
            widget.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
            widget.connect("enter-notify-event", self._pointer_entered)
            widget.connect("leave-notify-event", self._pointer_left)

    def set_value(self, value):
        self.loading = True
        self.scale.set_value(value)
        self.label.set_text("%d%%" % value)
        self.loading = False

    def is_open(self):
        return self.popover.get_visible()

    def open(self):
        self._cancel_close()
        if self.button.get_sensitive():
            self.popover.popup()

    def close(self):
        self._cancel_close()
        self.popover.popdown()

    def _value_changed(self, scale):
        self.label.set_text("%d%%" % scale.get_value())
        if not self.loading:
            self.on_changed(int(scale.get_value()))

    def _pointer_entered(self, _widget, _event):
        self.open()

    def _pointer_left(self, _widget, event):
        if event.detail == Gdk.NotifyType.INFERIOR:  # only moved onto something inside it
            return
        self._cancel_close()
        self.close_timer = GLib.timeout_add(HIDE_VOLUME_MS, self._close_later)

    def _close_later(self):
        self.close_timer = None
        self.popover.popdown()
        return False

    def _cancel_close(self):
        if self.close_timer:
            GLib.source_remove(self.close_timer)
            self.close_timer = None


class Capsule(Gtk.Window):
    """Only draws the capsule. The App decides what the buttons do."""

    def __init__(self, settings):
        super().__init__(title="Shareet")
        self.settings = settings
        # The App sets these:
        self.on_record = None
        self.on_pause = None
        self.on_settings = None
        self.on_hide = None
        self.on_quit = None
        self.on_setting_changed = None  # called after an option changes
        self.recording = False
        self.paused = False
        self.busy = False       # starting or saving
        self.counting = False   # the 3-2-1 is running: Stop cancels it
        self.starting = False   # the area is chosen, the recording is about to begin
        self.loading = False
        self.expanded = False   # the strip is unrolled
        self.animate = True
        self.ghost = False      # invisible and click-through (while the area picker takes its picture)
        self.pointer_inside = False
        self.press = None       # where a press on the capsule began: (x, y, time)
        self.controls_timer = None
        self.position_timer = None

        self.set_decorated(False)
        self.set_resizable(False)
        self.set_keep_above(True)
        self.set_app_paintable(True)
        self.set_skip_taskbar_hint(True)
        self.get_style_context().add_class("shareet")
        visual = self.get_screen().get_rgba_visual()  # lets the pill be see-through
        if visual:
            self.set_visual(visual)
        Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", True)

        self.connect("delete-event", self._close_requested)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK
                        | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("button-press-event", self._drag_window)  # a press on a free spot moves the capsule
        self.connect("enter-notify-event", self._pointer_entered)
        self.connect("leave-notify-event", self._pointer_left)
        self.connect("configure-event", self._moved)
        self._restore_position()

        provider = Gtk.CssProvider()
        provider.load_from_data(STYLE)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self._build_widgets()
        self.apply_texts()

    # --- widgets -----------------------------------------------------------

    @staticmethod
    def _icon_button(icon_name, toggle=False):
        button = Gtk.ToggleButton() if toggle else Gtk.Button()
        image = Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.MENU)
        image.set_pixel_size(ICON_SIZE)
        button.set_image(image)
        button.set_relief(Gtk.ReliefStyle.NONE)
        return button

    @staticmethod
    def _text_button(css_class):
        """A button with an icon and a text."""
        button = Gtk.Button()
        button.get_style_context().add_class(css_class)
        button.set_relief(Gtk.ReliefStyle.NONE)
        content = Gtk.Box(spacing=5)
        button.icon = Gtk.Image()
        button.icon.set_pixel_size(ICON_SIZE)
        button.text = Gtk.Label()
        content.pack_start(button.icon, False, False, 0)
        content.pack_start(button.text, False, False, 0)
        button.add(content)
        return button

    def _build_widgets(self):
        # The head is always there: dot, then the light bar (idle) or the timer (recording).
        self.dot = RecordDot()
        self.tape = Tape()
        self.tape.set_no_show_all(True)  # update_state() decides when it is shown
        self.timer_label = Gtk.Label(label="00:00", width_chars=5)
        self.timer_label.get_style_context().add_class("timer")
        self.timer_label.set_no_show_all(True)
        self.meter = LevelMeter()
        self.head = Gtk.EventBox()
        self.head.set_visible_window(False)
        self.head.set_above_child(True)  # the dot and the light bar must not swallow the click
        self.head.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                             | Gdk.EventMask.POINTER_MOTION_MASK)
        self.head.connect("button-press-event", self._head_pressed)
        self.head.connect("motion-notify-event", self._head_moved)
        self.head.connect("button-release-event", self._head_released)
        head_box = Gtk.Box(spacing=7)
        head_box.set_border_width(3)
        for widget in (self.dot, self.tape, self.timer_label, self.meter):
            head_box.pack_start(widget, False, False, 0)
        self.head.add(head_box)

        # The strip that unrolls: capture type, sound, Record, settings.
        self.source_buttons = {}
        segment = Gtk.Box(spacing=2)
        segment.get_style_context().add_class("segment")
        for source in SOURCES:
            button = Gtk.ToggleButton()
            button.set_relief(Gtk.ReliefStyle.NONE)
            button.connect("toggled", self._source_toggled, source)
            segment.pack_start(button, False, False, 0)
            self.source_buttons[source] = button

        self.mic_toggle = self._icon_button("audio-input-microphone-symbolic", toggle=True)
        self.sound_toggle = self._icon_button("audio-speakers-symbolic", toggle=True)
        for toggle in (self.mic_toggle, self.sound_toggle):
            toggle.get_style_context().add_class("sound")
        self.mic_toggle.connect("toggled", self._mic_toggled)
        self.sound_toggle.connect("toggled", self._sound_toggled)
        self.mic_volume = VolumePopup(self.mic_toggle, 5, lambda value: self._level_changed("mic_level", value))
        self.sound_volume = VolumePopup(self.sound_toggle, 0, lambda value: self._level_changed("system_level", value))

        self.record_button = self._text_button("record")
        self.record_button.connect("clicked", self._record_clicked)
        self.settings_button = self._icon_button("emblem-system-symbolic")
        self.settings_button.connect("clicked", lambda _b: self.on_settings())
        self.hide_button = self._icon_button("view-conceal-symbolic")
        self.hide_button.connect("clicked", lambda _b: self.on_hide())

        strip = Gtk.Box(spacing=5)
        strip.set_margin_start(7)
        for widget in (segment, Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), self.mic_toggle,
                       self.sound_toggle, Gtk.Separator(orientation=Gtk.Orientation.VERTICAL),
                       self.record_button, self.settings_button, self.hide_button):
            strip.pack_start(widget, False, False, 0)
        self.strip = Slide()
        self.strip.add(strip)

        # Pause and Stop slide out of the recording capsule when the pointer is over it.
        self.pause_button = self._text_button("pause")
        self.pause_button.connect("clicked", lambda _b: self.on_pause())
        self.stop_button = self._icon_button("media-playback-stop-symbolic")
        self.stop_button.connect("clicked", lambda _b: self.on_record())
        controls = Gtk.Box(spacing=4)
        controls.set_margin_start(7)
        for widget in (self.pause_button, self.stop_button):
            controls.pack_start(widget, False, False, 0)
        self.controls = Slide()
        self.controls.add(controls)

        self.pill = Gtk.Box()
        self.pill.get_style_context().add_class("capsule")
        for widget in (self.head, self.strip, self.controls):
            self.pill.pack_start(widget, False, False, 0)
        self.frame = Gtk.Box()  # the margin leaves room for the shadow
        for side in ("start", "end", "top", "bottom"):
            getattr(self.frame, "set_margin_" + side)(PILL_MARGIN)
        self.frame.pack_start(self.pill, True, True, 0)
        self.add(self.frame)

    def show_all(self):
        super().show_all()
        self.update_state()  # hides what should be hidden

    # --- unrolling ---------------------------------------------------------

    def set_expanded(self, expanded):
        self.expanded = expanded
        if not expanded:
            self.mic_volume.close()
            self.sound_volume.close()
        self.strip.set_reveal_child(expanded, animate=self.animate)

    def _show_controls(self, shown):
        self.controls.set_reveal_child(shown and (self.recording or self.counting), animate=self.animate)

    # --- mouse: click, drag, hover -------------------------------------------

    def _head_pressed(self, _widget, event):
        if event.button == 3:
            self._show_window_menu(event)
            return True
        if event.button == 1:
            self.press = (event.x_root, event.y_root)
        return True

    def _head_moved(self, _widget, event):
        """A press that moves is a drag: the desktop takes over and moves the window."""
        if not self.press or not event.state & Gdk.ModifierType.BUTTON1_MASK:
            return False
        threshold = Gtk.Settings.get_default().get_property("gtk-dnd-drag-threshold")
        if max(abs(event.x_root - self.press[0]), abs(event.y_root - self.press[1])) <= threshold:
            return False
        self.press = None
        self.begin_move_drag(1, int(event.x_root), int(event.y_root), event.time)
        return True

    def _head_released(self, _widget, _event):
        """A press that did not move is a click: unroll or roll up the strip."""
        if self.press and not self.recording and not self.counting and not self.busy:
            self.set_expanded(not self.expanded)
        self.press = None
        return True

    def _drag_window(self, _widget, event):
        if event.button == 1:
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)
            return True
        if event.button == 3:
            self._show_window_menu(event)
            return True

    def _show_window_menu(self, event):
        """The desktop's own window menu: it has "Always on top"."""
        window = self.get_window()
        if window and hasattr(window, "show_window_menu"):
            window.show_window_menu(event)

    def _pointer_entered(self, _window, _event):
        self.pointer_inside = True
        self._cancel_controls_timer()
        self._show_controls(True)
        self._update_opacity()

    def _pointer_left(self, _window, event):
        # Moving onto a button inside the capsule also "leaves" the window: ignore that.
        if event.detail == Gdk.NotifyType.INFERIOR:
            return
        self.pointer_inside = False
        self._cancel_controls_timer()
        self.controls_timer = GLib.timeout_add(HIDE_CONTROLS_MS, self._hide_controls)
        self._update_opacity()

    def _hide_controls(self):
        self.controls_timer = None
        self._show_controls(False)
        return False

    def _cancel_controls_timer(self):
        if self.controls_timer:
            GLib.source_remove(self.controls_timer)
            self.controls_timer = None

    def reset_cursor(self):
        """A normal arrow over the capsule (a crosshair from the area picker must not stay)."""
        window = self.get_window()
        if window:
            window.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), "default"))

    def set_ghost(self, ghost):
        """Invisible and click-through, but still on screen, so its place is kept.
        The area picker uses this while it takes a picture of the desktop."""
        self.ghost = ghost
        self.input_shape_combine_region(cairo.Region() if ghost else None)
        self._update_opacity()

    def _update_opacity(self):
        """While recording the capsule fades, so it is hard to see in the video. Hover brings it back."""
        faded = (self.recording or self.counting or self.starting) and not self.pointer_inside
        if self.ghost:
            self.set_opacity(0.0)
        else:
            self.set_opacity(DIMMED_OPACITY if faded else 1.0)

    # --- texts and state ---------------------------------------------------

    def apply_texts(self):
        """Fill every text again, for example after the language changed."""
        self.loading = True  # the "toggled" signals must not change the settings now
        for source, button in self.source_buttons.items():
            button.set_label(tr("source_short_" + source))
            button.set_active(self.settings["source"] == source)
        self.mic_toggle.set_active(self.settings["microphone"] != "")
        self.sound_toggle.set_active(self.settings["system_sound"])
        self.mic_volume.set_value(self.settings["mic_level"])
        self.sound_volume.set_value(self.settings["system_level"])
        self.mic_volume.scale.set_sensitive(self.settings["microphone"] != "")
        self.sound_volume.scale.set_sensitive(self.settings["system_sound"])
        self.settings_button.set_tooltip_text(tr("settings"))
        self.hide_button.set_tooltip_text(tr("hide"))
        self.stop_button.set_tooltip_text(tr("stop"))
        self.loading = False
        self.update_state()

    def update_state(self):
        if self.counting:
            record_text = tr("cancel")
        elif self.busy:
            record_text = tr("saving") if self.recording else tr("starting")
        else:
            record_text = tr("record")
        self.record_button.icon.set_from_icon_name("media-record-symbolic", Gtk.IconSize.BUTTON)
        self.record_button.text.set_text(record_text)
        self.record_button.set_sensitive(self.counting or not self.busy)

        self.pause_button.icon.set_from_icon_name(
            "media-playback-start-symbolic" if self.paused else "media-playback-pause-symbolic", Gtk.IconSize.BUTTON)
        pause_text = tr("resume") if self.paused else tr("pause")
        self.pause_button.text.set_text(pause_text)
        self.pause_button.set_sensitive(self.recording and not self.busy)
        self.pause_button.set_visible(self.recording)  # while counting down, only Stop (it cancels)

        # Recording: the capsule shrinks to the head. Idle: the light bar of the logo is shown.
        busy_recording = self.recording or self.counting
        self.tape.set_visible(not self.recording)
        self.timer_label.set_visible(self.recording)
        if busy_recording and self.expanded:
            self.set_expanded(False)
        self.dot.mode = "paused" if self.paused else "recording" if self.recording else "idle"
        self.dot.queue_draw()
        edge = self.pill.get_style_context()
        edge.remove_class("recording")
        edge.remove_class("paused")
        if self.dot.mode != "idle":
            edge.add_class(self.dot.mode)
        self._update_opacity()
        if not busy_recording:
            self._show_controls(False)

    def set_timer(self, text):
        self.timer_label.set_text(text)

    # --- events ------------------------------------------------------------

    def _record_clicked(self, _button):
        self.on_record()

    def _source_toggled(self, button, source):
        if self.loading:
            return
        if not button.get_active():
            # A choice cannot be switched off by clicking it again.
            if self.settings["source"] == source:
                self.loading = True
                button.set_active(True)
                self.loading = False
            return
        self.settings["source"] = source
        self.loading = True
        for other, other_button in self.source_buttons.items():
            other_button.set_active(other == source)
        self.loading = False
        self.on_setting_changed()

    def _mic_toggled(self, button):
        if self.loading:
            return
        if button.get_active():
            self.settings["microphone"] = self.settings["microphone_last"]
        else:
            self.settings["microphone_last"] = self.settings["microphone"] or "default"
            self.settings["microphone"] = ""
        self.mic_volume.scale.set_sensitive(button.get_active())
        self.on_setting_changed()

    def _sound_toggled(self, button):
        if self.loading:
            return
        self.settings["system_sound"] = button.get_active()
        self.sound_volume.scale.set_sensitive(button.get_active())
        self.on_setting_changed()

    def _level_changed(self, key, value):
        self.settings[key] = value
        self.on_setting_changed()

    def _close_requested(self, _window, _event):
        self.on_quit()
        return True

    # --- remembering where the capsule was -----------------------------------
    # GNOME on Wayland does not tell a program where its window is and ignores
    # move(). X11 (and XWayland) do both: see "Remember the capsule position" in the settings.

    def _restore_position(self):
        position = self.settings.get("position")
        if position:
            self.move(position[0], position[1])

    def _moved(self, _window, _event):
        if self.position_timer:
            GLib.source_remove(self.position_timer)
        self.position_timer = GLib.timeout_add(500, self._save_position)

    def _save_position(self):
        self.position_timer = None
        x, y = self.get_position()
        if (x, y) != (0, 0) and self.settings.get("position") != [x, y]:
            self.settings["position"] = [x, y]
            self.on_setting_changed()
        return False
