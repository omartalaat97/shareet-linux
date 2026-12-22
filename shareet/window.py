"""The control bar: a small always-on-top pill with the recording controls."""

import math

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango

from shareet import audio
from shareet.mic_meter import db_to_fraction
from shareet.limits import MAX_MINUTES
from shareet.slide import Slide
from shareet.i18n import tr

SOURCES = ["screen", "area", "window"]
QUALITIES = ["crisp", "small", "maximum", "smallest"]
COUNTDOWNS = [0, 1, 2, 3, 5, 10]  # seconds; 0 = off

STYLE = b"""
window.shareet, window.shareet.background { background: transparent; box-shadow: none; }

/* The pill: dark, a little see-through, with a thin light edge. */
.bar {
    background: rgba(24, 25, 30, 0.84);
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 30px;
    padding: 6px 10px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
    color: #eceef2;
    transition: border-color 300ms ease;
}
.bar.recording { border-color: rgba(229, 56, 59, 0.65); }
.bar.paused { border-color: rgba(255, 191, 64, 0.65); }

/* Every button: flat, round, light on hover. */
.bar button {
    background: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    border-radius: 18px;
    min-height: 34px;
    min-width: 34px;
    padding: 0 8px;
    color: #eceef2;
    text-shadow: none;
    transition: background 150ms ease, color 150ms ease;
}
.bar button:hover { background: rgba(255, 255, 255, 0.12); }
.bar button:active { background: rgba(255, 255, 255, 0.20); }
.bar button:disabled { color: rgba(236, 238, 242, 0.35); }
.bar button:checked { background: rgba(255, 99, 99, 0.22); color: #ff9a9a; }
.bar button:checked:hover { background: rgba(255, 99, 99, 0.32); }

/* The two main buttons. */
.bar button.record { background: #e5383b; color: white; font-weight: 600; padding: 0 16px; }
.bar button.record:hover { background: #f04a4d; }
.bar button.record:disabled { background: rgba(229, 56, 59, 0.45); color: rgba(255, 255, 255, 0.7); }
.bar button.pause { background: rgba(255, 255, 255, 0.14); font-weight: 600; padding: 0 14px; }
.bar button.pause:hover { background: rgba(255, 255, 255, 0.22); }

/* Drop-down lists look like flat buttons. */
.bar combobox button.combo { padding: 0 8px; }
.bar combobox arrow { min-width: 14px; }

/* The mic level slider: a thin track with a round knob. */
.bar scale trough { background: rgba(255, 255, 255, 0.18); min-height: 4px; border-radius: 2px; border: none; }
.bar scale highlight { background: #e5383b; border-radius: 2px; border: none; }
.bar scale slider { background: #ffffff; min-width: 14px; min-height: 14px; border-radius: 7px;
                    border: none; box-shadow: none; }
.bar label.level { font-size: 12px; font-feature-settings: "tnum"; color: rgba(236, 238, 242, 0.75); }

.bar label.timer { font-weight: 600; font-size: 13px; font-feature-settings: "tnum"; }
.bar .grip { color: rgba(236, 238, 242, 0.35); padding: 0 6px; }
.bar separator { background: rgba(255, 255, 255, 0.14); min-width: 1px; min-height: 1px; margin: 8px 4px; }
"""

DIMMED_OPACITY = 0.35  # the bar while recording, when the pointer is not over it
COLLAPSE_DELAY_MS = 650  # how long the pointer must stay away before the bar closes
PILL_MARGIN = 14  # room around the pill for its shadow


class RecordDot(Gtk.DrawingArea):
    """A small dot: grey when idle, a pulsing red when recording, amber when paused."""

    def __init__(self):
        super().__init__()
        self.mode = "idle"  # "idle", "recording" or "paused"
        self.phase = 0.0
        self.set_size_request(14, 14)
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
            cr.set_source_rgba(1.0, 0.27, 0.27, alpha)
        elif self.mode == "paused":
            cr.set_source_rgba(1.0, 0.75, 0.25, 1.0)
        else:
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.35)
        cr.arc(width / 2, height / 2, 5, 0, 2 * math.pi)
        cr.fill()
        return False


class LevelMeter(Gtk.DrawingArea):
    """A thin bar that shows the microphone level: green, then amber, then red when too loud."""

    FALL_PER_UPDATE = 0.12  # the bar drops slowly, so it is easy to read

    def __init__(self):
        super().__init__()
        self.fraction = 0.0
        self.set_size_request(52, 8)
        self.set_valign(Gtk.Align.CENTER)
        self.set_no_show_all(True)  # hidden until the App has a level to show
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


class ControlBar(Gtk.Window):
    """Only draws the bar. The App decides what the buttons do."""

    def __init__(self, settings):
        super().__init__(title="Shareet")
        self.settings = settings
        # The App sets these:
        self.on_record = None
        self.on_pause = None
        self.on_minimise = None
        self.on_quit = None
        self.on_language = None
        self.on_open_folder = None
        self.get_system_mic_percent = lambda: None  # the App tells us the system input volume
        self.on_setting_changed = None  # called after any option changes
        self.on_expanded_changed = None  # called after the bar opens or closes
        self.recording = False
        self.paused = False
        self.busy = False  # starting or saving
        self.counting = False  # the 3-2-1 is running: the record button cancels it
        self.loading = False
        self.starting = False  # the area is chosen, the recording is about to begin
        self.pointer_inside = False

        self.set_decorated(False)
        self.set_resizable(False)
        self.set_keep_above(True)
        self.set_app_paintable(True)
        self.get_style_context().add_class("shareet")
        visual = self.get_screen().get_rgba_visual()  # lets the pill be see-through
        if visual:
            self.set_visual(visual)
        Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", True)

        self.connect("delete-event", self._close_requested)
        # A window only gets mouse presses if it asks for them. The bar has no
        # title bar, so a press on any free spot of the bar starts a move.
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("button-press-event", self._drag_window)
        self.add_events(Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK)
        self.connect("enter-notify-event", self._pointer_entered)
        self.connect("leave-notify-event", self._pointer_left)
        self.connect("configure-event", self._moved)
        self.position_timer = None
        self._restore_position()

        provider = Gtk.CssProvider()
        provider.load_from_data(STYLE)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self._build_widgets()
        self._pack()
        self.apply_texts()

    # --- widgets -----------------------------------------------------------

    @staticmethod
    def _icon_button(icon_name, toggle=False):
        button = Gtk.ToggleButton() if toggle else Gtk.Button()
        button.set_image(Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.BUTTON))
        button.set_relief(Gtk.ReliefStyle.NONE)
        return button

    def _text_button(self, css_class):
        """A button with an icon and a text (the text is hidden in the slim bar)."""
        button = Gtk.Button()
        button.get_style_context().add_class(css_class)
        button.set_relief(Gtk.ReliefStyle.NONE)
        content = Gtk.Box(spacing=6)
        button.icon = Gtk.Image()
        button.text = Gtk.Label()
        button.text.set_no_show_all(True)
        content.pack_start(button.icon, False, False, 0)
        content.pack_start(button.text, False, False, 0)
        button.add(content)
        return button

    def _build_widgets(self):
        # A grip at the start of the bar: press and drag to move the bar.
        self.handle = Gtk.EventBox()
        grip = Gtk.Label(label="⠿")
        grip.get_style_context().add_class("grip")
        self.handle.add(grip)
        self.handle.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.handle.connect("button-press-event", self._drag_window)

        self.record_button = self._text_button("record")
        self.record_button.connect("clicked", lambda _b: self.on_record())
        self.pause_button = self._text_button("pause")
        self.pause_button.connect("clicked", lambda _b: self.on_pause())

        self.dot = RecordDot()
        self.timer_label = Gtk.Label(label="00:00", width_chars=5)
        self.timer_label.get_style_context().add_class("timer")
        self.status_box = Gtk.Box(spacing=8)
        self.status_box.set_border_width(4)
        self.status_box.pack_start(self.dot, False, False, 0)
        self.status_box.pack_start(self.timer_label, False, False, 0)
        self.meter = LevelMeter()
        self.status_box.pack_start(self.meter, False, False, 0)

        self.source_combo = Gtk.ComboBoxText()
        self.fps_combo = Gtk.ComboBoxText()
        self.quality_combo = Gtk.ComboBoxText()
        self.countdown_combo = Gtk.ComboBoxText()
        self.limit_combo = Gtk.ComboBoxText()
        self.mic_combo = Gtk.ComboBoxText()
        # Shareet's own mic level: a share of the system input volume.
        self.mic_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 5, 100, 1)
        self.mic_scale.set_draw_value(False)
        self.mic_scale.set_size_request(110, -1)
        self.mic_scale.set_valign(Gtk.Align.CENTER)
        self.mic_scale.connect("value-changed", self._option_changed, "mic_level")
        self.mic_level_label = Gtk.Label()
        self.mic_level_label.get_style_context().add_class("level")
        self.mic_level_label.set_width_chars(10)
        self.mic_level_box = Gtk.Box(spacing=6)
        self.mic_level_box.pack_start(self.mic_scale, False, False, 0)
        self.mic_level_box.pack_start(self.mic_level_label, False, False, 0)
        self.mic_level_box.set_valign(Gtk.Align.CENTER)

        self.sound_toggle = self._icon_button("audio-speakers-symbolic", toggle=True)
        self.pointer_toggle = self._icon_button("input-mouse-symbolic", toggle=True)
        self.camera_toggle = self._icon_button("camera-web-symbolic", toggle=True)
        self.keys_toggle = self._icon_button("input-keyboard-symbolic", toggle=True)

        self.source_combo.connect("changed", self._option_changed, "source")
        self.fps_combo.connect("changed", self._option_changed, "fps")
        self.quality_combo.connect("changed", self._option_changed, "quality")
        self.countdown_combo.connect("changed", self._option_changed, "countdown")
        self.limit_combo.connect("changed", self._option_changed, "max_minutes")
        self.mic_combo.connect("changed", self._option_changed, "microphone")
        self.sound_toggle.connect("toggled", self._option_changed, "system_sound")
        self.pointer_toggle.connect("toggled", self._option_changed, "pointer")
        self.camera_toggle.connect("toggled", self._option_changed, "camera")
        self.keys_toggle.connect("toggled", self._option_changed, "show_keys")

        self.folder_button = self._icon_button("folder-videos-symbolic")
        self.folder_button.connect("clicked", lambda _b: self.on_open_folder())
        self.language_button = Gtk.Button()
        self.language_button.set_relief(Gtk.ReliefStyle.NONE)
        self.language_button.connect("clicked", lambda _b: self.on_language())
        self.layout_button = self._icon_button("sidebar-show-symbolic")
        self.layout_button.connect("clicked", self._switch_layout)
        self.minimise_button = self._icon_button("window-minimize-symbolic")
        self.minimise_button.connect("clicked", lambda _b: self.on_minimise())
        self.close_button = self._icon_button("window-close-symbolic")
        self.close_button.connect("clicked", lambda _b: self.on_quit())

        # A long microphone name must not make the bar huge.
        for cell in self.mic_combo.get_cells():
            cell.set_property("ellipsize", Pango.EllipsizeMode.END)
            cell.set_property("width-chars", 20)
            cell.set_property("max-width-chars", 22)

        # The main options sit in the row. The less used ones live in a second box that
        # opens from a "more" button (wide bar). In the slim bar both go into one pop-over.
        self.separators = [Gtk.Separator() for _ in range(4)]
        self.options_box = Gtk.Box(spacing=4)
        self.more_button = self._icon_button("view-more-symbolic")
        for widget in (self.source_combo, self.fps_combo, self.quality_combo, self.separators[0],
                       self.sound_toggle, self.mic_combo, self.mic_level_box, self.separators[1],
                       self.more_button):
            self.options_box.pack_start(widget, False, False, 0)

        toggles = Gtk.Box(spacing=4)
        for widget in (self.pointer_toggle, self.camera_toggle, self.keys_toggle):
            toggles.pack_start(widget, False, False, 0)
        links = Gtk.Box(spacing=4)
        for widget in (self.folder_button, self.language_button):
            links.pack_start(widget, False, False, 0)
        self.more_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        for widget in (self.countdown_combo, self.limit_combo, toggles, links):
            self.more_box.pack_start(widget, False, False, 0)

        self.options_button = self._icon_button("emblem-system-symbolic")
        self.popover = Gtk.Popover.new(self.options_button)  # slim bar: everything
        self.options_button.connect("clicked", lambda _b: self.popover.popup())
        self.popover.set_border_width(8)
        self.more_popover = Gtk.Popover.new(self.more_button)  # wide bar: the less used options
        self.more_button.connect("clicked", lambda _b: self.more_popover.popup())
        self.more_popover.set_border_width(8)

        # Keep every control at its own height, in the middle of the pill.
        for widget in (self.record_button, self.pause_button, self.status_box, self.source_combo,
                       self.fps_combo, self.quality_combo, self.countdown_combo, self.limit_combo, self.mic_combo, self.sound_toggle,
                       self.pointer_toggle, self.camera_toggle, self.keys_toggle, self.folder_button, self.language_button,
                       self.layout_button, self.minimise_button, self.close_button,
                       self.options_button, self.more_button, self.handle):
            widget.set_valign(Gtk.Align.CENTER)

        # The compact bar shows the first part only. The arrow button (or hovering
        # it) slides the rest in: pause, options, tools.
        self.expand_button = self._icon_button("pan-end-symbolic")
        self.expand_button.set_valign(Gtk.Align.CENTER)
        self.expand_button.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK)
        self.expand_button.connect("enter-notify-event", lambda _w, _e: self.set_expanded(True))
        self.expand_button.connect("clicked", lambda _b: self.set_expanded(not self.expanded))
        self.extras = Gtk.Box(spacing=4)
        self.extras.set_margin_start(4)
        self.extras.set_margin_end(2)
        self.revealer = Slide()
        self.revealer.add(self.extras)
        self.expanded = False
        self.animate = True  # tests switch this off to get the final picture at once
        self.collapse_timer = None
        self.open_lists = 0  # drop-down lists and pop-overs that are open right now
        for combo in (self.source_combo, self.fps_combo, self.quality_combo, self.countdown_combo,
                      self.limit_combo, self.mic_combo):
            combo.connect("notify::popup-shown", self._list_toggled)
        self.popover.connect("notify::visible", self._list_toggled)
        self.more_popover.connect("notify::visible", self._list_toggled)

        self.main_box = Gtk.Box(spacing=4)
        self.main_box.get_style_context().add_class("bar")
        self.frame = Gtk.Box()
        self.frame.set_margin_start(PILL_MARGIN)
        self.frame.set_margin_end(PILL_MARGIN)
        self.frame.set_margin_top(PILL_MARGIN)
        self.frame.set_margin_bottom(PILL_MARGIN)
        self.frame.pack_start(self.main_box, True, True, 0)
        self.add(self.frame)

    def _pack(self):
        """(Re)build the layout: wide row or slim column."""
        for box in (self.main_box, self.extras):
            for child in box.get_children():
                box.remove(child)
        for popover in (self.popover, self.more_popover):
            if popover.get_child():
                popover.remove(popover.get_child())
        for box in (self.options_box, self.more_box):
            if box.get_parent():
                box.get_parent().remove(box)

        slim = self.settings["slim"]
        row = Gtk.Orientation.VERTICAL if slim else Gtk.Orientation.HORIZONTAL
        line = Gtk.Orientation.HORIZONTAL if slim else Gtk.Orientation.VERTICAL
        for box in (self.main_box, self.extras, self.status_box, self.options_box):
            box.set_orientation(row)
        for separator in self.separators:
            separator.set_orientation(line)

        # Slid in when you hover the arrow (see set_expanded).
        if slim:
            everything = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            everything.pack_start(self.options_box, False, False, 0)
            everything.pack_start(self.more_box, False, False, 0)
            self.popover.add(everything)
            everything.show()
            more = [self.pause_button, self.options_button, self.layout_button,
                    self.minimise_button, self.close_button]
        else:
            self.more_popover.add(self.more_box)
            more = [self.pause_button, self.separators[2], self.options_box, self.separators[3],
                    self.layout_button, self.minimise_button, self.close_button]
        for widget in more:
            self.extras.pack_start(widget, False, False, 0)
        # Always visible: the essentials, then the arrow, then the part that slides in.
        for widget in (self.handle, self.record_button, self.status_box, self.expand_button, self.revealer):
            self.main_box.pack_start(widget, False, False, 0)

        self._set_transition()
        self.main_box.show_all()
        self.options_box.show_all()
        self.more_box.show_all()
        self.more_button.set_visible(not slim)  # the slim bar has one options button instead
        self.update_state()

    def _set_transition(self):
        """The slim bar slides down; the wide bar slides sideways."""
        self.revealer.vertical = self.settings["slim"]

    # --- expanding and collapsing ---------------------------------------------

    def set_expanded(self, expanded):
        self._cancel_collapse()
        if expanded:
            self.refresh_mic_label()  # the system volume may have changed since
        self.expanded = expanded
        self.revealer.set_reveal_child(expanded, animate=self.animate)
        # The arrow points away from the bar when it can open, back when it can close.
        icon = "pan-start-symbolic" if expanded else "pan-end-symbolic"
        if self.settings["slim"]:
            icon = "pan-up-symbolic" if expanded else "pan-down-symbolic"
        self.expand_button.set_image(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.BUTTON))
        if self.on_expanded_changed:
            self.on_expanded_changed()

    def _pointer_entered(self, _window, _event):
        self.pointer_inside = True
        self._cancel_collapse()
        self._update_opacity()

    def _pointer_left(self, _window, event):
        # Moving onto a button inside the bar also "leaves" the window: ignore that.
        if event.detail == Gdk.NotifyType.INFERIOR:
            return
        self.pointer_inside = False
        self._schedule_collapse()
        self._update_opacity()

    def reset_cursor(self):
        """A normal arrow over the bar (a crosshair from the area picker must not stay)."""
        window = self.get_window()
        if window:
            window.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), "default"))

    def _update_opacity(self):
        """While recording the bar fades, so it is hard to see in the video. Hover brings it back."""
        faded = (self.recording or self.counting or self.starting) and not self.pointer_inside and self.open_lists == 0
        self.set_opacity(DIMMED_OPACITY if faded else 1.0)

    def _schedule_collapse(self):
        self._cancel_collapse()
        if self.expanded and self.open_lists == 0:
            self.collapse_timer = GLib.timeout_add(COLLAPSE_DELAY_MS, self._collapse_now)

    def _collapse_now(self):
        self.collapse_timer = None
        self.set_expanded(False)
        return False

    def _cancel_collapse(self):
        if self.collapse_timer:
            GLib.source_remove(self.collapse_timer)
            self.collapse_timer = None

    def _list_toggled(self, widget, _property):
        """Keep the bar open while a drop-down list is open (it is a separate window)."""
        shown = widget.get_property("popup-shown") if isinstance(widget, Gtk.ComboBox) else widget.get_visible()
        self.open_lists = max(0, self.open_lists + (1 if shown else -1))
        if self.open_lists == 0:
            self._schedule_collapse()
        self._update_opacity()

    def show_all(self):
        super().show_all()
        self.update_state()  # hides what should be hidden (the pause button, the slim options)

    def _switch_layout(self, _button):
        self.settings["slim"] = not self.settings["slim"]
        self._pack()
        self.set_expanded(False)
        self.apply_texts()
        self.resize(1, 1)
        self.on_setting_changed()

    # --- texts and state ---------------------------------------------------

    def apply_texts(self):
        """Fill every text again, for example after the language changed."""
        self.loading = True  # stop the combo "changed" signals while we refill
        self._fill(self.source_combo, [(s, tr("source_" + s)) for s in SOURCES], self.settings["source"])
        self._fill(self.fps_combo, [("30", tr("fps_30")), ("60", tr("fps_60"))], str(self.settings["fps"]))
        self._fill(self.quality_combo, [(q, tr("quality_" + q)) for q in QUALITIES], self.settings["quality"])
        self._fill(self.countdown_combo, [(str(n), tr("countdown_seconds") % n if n else tr("countdown_off"))
                                          for n in COUNTDOWNS], str(self.settings["countdown"]))
        self._fill(self.limit_combo, [(str(n), tr("limit_minutes") % n if n else tr("limit_off"))
                                      for n in MAX_MINUTES], str(self.settings["max_minutes"]))
        self._fill_microphones()
        self.sound_toggle.set_active(self.settings["system_sound"])
        self.pointer_toggle.set_active(self.settings["pointer"])
        self.camera_toggle.set_active(self.settings["camera"])
        self.keys_toggle.set_active(self.settings["show_keys"])
        self.mic_scale.set_value(self.settings["mic_level"])
        self.refresh_mic_label()
        self.language_button.set_label(tr("language"))
        self.sound_toggle.set_tooltip_text(tr("system_sound"))
        self.pointer_toggle.set_tooltip_text(tr("pointer"))
        self.camera_toggle.set_tooltip_text(tr("camera_tip"))
        self.keys_toggle.set_tooltip_text(tr("keys_tip"))
        self.folder_button.set_tooltip_text(tr("open_folder"))
        self.minimise_button.set_tooltip_text(tr("minimise"))
        self.options_button.set_tooltip_text(tr("options"))
        self.close_button.set_tooltip_text(tr("quit"))
        self.layout_button.set_tooltip_text(tr("wide_bar") if self.settings["slim"] else tr("slim_bar"))
        self.loading = False
        self.update_state()

    def _fill(self, combo, items, active_id):
        combo.remove_all()
        for item_id, text in items:
            combo.append(item_id, text)
        combo.set_active_id(active_id)

    def _fill_microphones(self):
        items = [("", tr("microphone_off")), ("default", tr("microphone_default"))]
        items += audio.list_microphones()
        self._fill(self.mic_combo, items, self.settings["microphone"])
        if self.mic_combo.get_active_id() is None:  # the saved device is gone
            self.mic_combo.set_active_id("default")

    def update_state(self):
        slim = self.settings["slim"]

        if self.counting:
            record_text = tr("cancel")
        elif self.busy:
            record_text = tr("saving") if self.recording else tr("starting")
        else:
            record_text = tr("stop") if self.recording else tr("record")
        self.record_button.icon.set_from_icon_name(
            "media-playback-stop-symbolic" if self.recording or self.counting else "media-record-symbolic",
            Gtk.IconSize.BUTTON)
        self.record_button.text.set_text(record_text)
        self.record_button.set_tooltip_text(record_text)
        self.record_button.set_sensitive(self.counting or not self.busy)

        self.pause_button.icon.set_from_icon_name(
            "media-playback-start-symbolic" if self.paused else "media-playback-pause-symbolic", Gtk.IconSize.BUTTON)
        pause_text = tr("resume") if self.paused else tr("pause")
        self.pause_button.text.set_text(pause_text)
        self.pause_button.set_tooltip_text(pause_text)
        self.pause_button.set_sensitive(self.recording and not self.busy)
        self.pause_button.set_visible(self.recording)  # clearer: it appears only while recording

        for button in (self.record_button, self.pause_button):
            button.text.set_visible(not slim)  # the slim bar shows icons only

        self._update_opacity()
        self.dot.mode = "paused" if self.paused else "recording" if self.recording else "idle"
        self.dot.queue_draw()
        edge = self.main_box.get_style_context()
        edge.remove_class("recording")
        edge.remove_class("paused")
        if self.dot.mode != "idle":
            edge.add_class(self.dot.mode)

        self.options_button.set_visible(slim)
        self.expand_button.set_tooltip_text(tr("options"))
        self.mic_level_box.set_sensitive(self.settings["microphone"] != "")  # no mic, no level
        # The options cannot change while a recording runs.
        self.options_box.set_sensitive(not self.recording and not self.busy)
        self.more_box.set_sensitive(not self.recording and not self.busy)
        self.options_button.set_sensitive(not self.recording and not self.busy)

    def refresh_mic_label(self):
        """Show  <Shareet level> -> <effective level>  next to the slider."""
        level = self.settings["mic_level"]
        system = self.get_system_mic_percent()
        if system is None:
            self.mic_level_label.set_text("%d%%" % level)
            self.mic_level_label.set_tooltip_text(tr("mic_level_unknown"))
            self.mic_scale.set_tooltip_text(tr("mic_level_unknown"))
            return
        effective = round(system * level / 100)
        self.mic_level_label.set_text("\u2066%d%% → %d%%\u2069" % (level, effective))  # keep the order in Arabic
        tip = tr("mic_level_tip") % (level, system, effective)
        self.mic_level_label.set_tooltip_text(tip)
        self.mic_scale.set_tooltip_text(tip)

    def set_timer(self, text):
        self.timer_label.set_text(text)

    # --- events ------------------------------------------------------------

    def _option_changed(self, widget, key):
        if self.loading:
            return
        if key in ("system_sound", "pointer", "camera", "show_keys"):
            self.settings[key] = widget.get_active()
        elif key in ("fps", "countdown", "max_minutes"):
            self.settings[key] = int(widget.get_active_id())
        elif key == "mic_level":
            self.settings[key] = int(widget.get_value())
            self.refresh_mic_label()
        elif widget.get_active_id() is not None:
            self.settings[key] = widget.get_active_id()
            self.mic_level_box.set_sensitive(self.settings["microphone"] != "")
            self.refresh_mic_label()
        self.on_setting_changed()

    def _close_requested(self, _window, _event):
        self.on_quit()
        return True

    def _drag_window(self, _widget, event):
        if event.button == 1:
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)
            return True

    # --- remembering where the bar was ---------------------------------------
    # GNOME on Wayland does not tell a program where its window is and ignores
    # move(). X11 (and XWayland) do both. So this works there and is harmless here.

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
