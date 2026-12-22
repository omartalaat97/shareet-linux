"""The Settings window: everything that is not needed on every recording."""

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Pango", "1.0")
from gi.repository import GLib, Gtk, Pango

from shareet import audio
from shareet.i18n import tr
from shareet.limits import MAX_MINUTES
from shareet.window import LevelMeter

QUALITIES = ["crisp", "small", "maximum", "smallest"]
COUNTDOWNS = [0, 1, 2, 3, 5, 10]  # seconds; 0 = off


class SettingsWindow(Gtk.Window):
    """Only draws the settings. The App saves them and acts on them."""

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        # The App sets these:
        self.on_setting_changed = None
        self.on_language = None
        self.on_open_folder = None
        self.on_quit = None
        self.on_visibility_changed = None  # the App watches the microphone only while this is open
        self.get_system_mic_percent = lambda: None
        self.loading = False
        self.texts = []  # (label, text key, bold) for every label, to fill them again
        self.row = 0

        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("delete-event", self._close_requested)
        self.connect("show", lambda _w: self._visibility_changed())
        self.connect("hide", lambda _w: self._visibility_changed())

        self.grid = Gtk.Grid(column_spacing=18, row_spacing=10)
        self.grid.set_border_width(20)
        self.add(self.grid)
        self._build_widgets()
        self.apply_texts()

    # --- widgets -----------------------------------------------------------

    def _heading(self, key):
        label = Gtk.Label(xalign=0)
        label.set_margin_top(10 if self.row else 0)
        self.texts.append((label, key, True))
        self.grid.attach(label, 0, self.row, 2, 1)
        self.row += 1

    def _row(self, key, widget):
        label = Gtk.Label(xalign=0)
        self.texts.append((label, key, False))
        widget.set_halign(Gtk.Align.END)
        label.set_hexpand(True)
        self.grid.attach(label, 0, self.row, 1, 1)
        self.grid.attach(widget, 1, self.row, 1, 1)
        self.row += 1

    def _hint(self, key):
        label = Gtk.Label(xalign=0)
        label.get_style_context().add_class("dim-label")
        self.texts.append((label, key, False))
        self.grid.attach(label, 0, self.row, 2, 1)
        self.row += 1

    def _build_widgets(self):
        self.quality_combo = Gtk.ComboBoxText()
        self.fps_combo = Gtk.ComboBoxText()
        self.pointer_switch = Gtk.Switch()
        self.mic_combo = Gtk.ComboBoxText()
        self.mic_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 5, 100, 1)
        self.mic_scale.set_draw_value(False)
        self.mic_scale.set_size_request(150, -1)
        self.mic_level_label = Gtk.Label()
        self.mic_level_label.set_width_chars(11)
        self.meter = LevelMeter(width=150)
        self.countdown_combo = Gtk.ComboBoxText()
        self.limit_combo = Gtk.ComboBoxText()
        self.camera_switch = Gtk.Switch()
        self.keys_switch = Gtk.Switch()
        self.position_switch = Gtk.Switch()
        self.language_button = Gtk.Button()
        self.folder_button = Gtk.Button()
        self.quit_button = Gtk.Button()

        # A long microphone name must not make the window huge.
        for cell in self.mic_combo.get_cells():
            cell.set_property("ellipsize", Pango.EllipsizeMode.END)
            cell.set_property("max-width-chars", 26)

        self.quality_combo.connect("changed", self._combo_changed, "quality")
        self.fps_combo.connect("changed", self._combo_changed, "fps")
        self.mic_combo.connect("changed", self._combo_changed, "microphone")
        self.countdown_combo.connect("changed", self._combo_changed, "countdown")
        self.limit_combo.connect("changed", self._combo_changed, "max_minutes")
        self.mic_scale.connect("value-changed", self._level_changed)
        for switch, key in ((self.pointer_switch, "pointer"), (self.camera_switch, "camera"),
                            (self.keys_switch, "show_keys"), (self.position_switch, "xwayland")):
            switch.connect("notify::active", self._switch_changed, key)
        self.language_button.connect("clicked", lambda _b: self.on_language())
        self.folder_button.connect("clicked", lambda _b: self.on_open_folder())
        self.quit_button.connect("clicked", lambda _b: self.on_quit())

        self._heading("section_video")
        self._row("setting_quality", self.quality_combo)
        self._row("setting_fps", self.fps_combo)
        self._row("setting_pointer", self.pointer_switch)

        self._heading("section_sound")
        self._row("setting_microphone", self.mic_combo)
        level = Gtk.Box(spacing=8)
        level.pack_start(self.mic_scale, False, False, 0)
        level.pack_start(self.mic_level_label, False, False, 0)
        self._row("setting_mic_level", level)
        self._row("setting_mic_meter", self.meter)

        self._heading("section_recording")
        self._row("setting_countdown", self.countdown_combo)
        self._row("setting_limit", self.limit_combo)

        self._heading("section_extras")
        self._row("setting_camera", self.camera_switch)
        self._row("setting_keys", self.keys_switch)

        self._heading("section_app")
        self._row("setting_language", self.language_button)
        self._row("setting_position", self.position_switch)
        self._hint("position_hint")
        self._row("setting_folder", self.folder_button)
        buttons = Gtk.Box()
        buttons.pack_end(self.quit_button, False, False, 0)
        buttons.set_margin_top(10)
        self.grid.attach(buttons, 0, self.row, 2, 1)

    # --- texts and state ---------------------------------------------------

    def apply_texts(self):
        """Fill every text and value again, for example after the language changed."""
        self.loading = True  # the "changed" signals must not change the settings now
        self.set_title(tr("settings_title"))
        for label, key, bold in self.texts:
            text = GLib.markup_escape_text(tr(key))
            label.set_markup("<b>%s</b>" % text if bold else text)
        self._fill(self.quality_combo, [(q, tr("quality_" + q)) for q in QUALITIES], self.settings["quality"])
        self._fill(self.fps_combo, [("30", tr("fps_30")), ("60", tr("fps_60"))], str(self.settings["fps"]))
        self._fill(self.countdown_combo, [(str(n), tr("countdown_item") % n if n else tr("countdown_item_off"))
                                          for n in COUNTDOWNS], str(self.settings["countdown"]))
        self._fill(self.limit_combo, [(str(n), tr("limit_item") % n if n else tr("limit_item_off"))
                                      for n in MAX_MINUTES], str(self.settings["max_minutes"]))
        self._fill_microphones()
        self.pointer_switch.set_active(self.settings["pointer"])
        self.camera_switch.set_active(self.settings["camera"])
        self.keys_switch.set_active(self.settings["show_keys"])
        self.position_switch.set_active(self.settings["xwayland"])
        self.mic_scale.set_value(self.settings["mic_level"])
        self.refresh_mic_label()
        self.mic_scale.set_sensitive(self.settings["microphone"] != "")
        self.language_button.set_label(tr("language"))
        self.folder_button.set_label(tr("open_folder"))
        self.quit_button.set_label(tr("quit"))
        self.loading = False

    @staticmethod
    def _fill(combo, items, active_id):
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

    def refresh_mic_label(self):
        """Show  <Shareet level> -> <effective level>  next to the slider."""
        level = self.settings["mic_level"]
        system = self.get_system_mic_percent()
        if system is None:
            self.mic_level_label.set_text("%d%%" % level)
            self.mic_scale.set_tooltip_text(tr("mic_level_unknown"))
            return
        effective = round(system * level / 100)
        self.mic_level_label.set_text("⁦%d%% → %d%%⁩" % (level, effective))  # keep the order in Arabic
        self.mic_scale.set_tooltip_text(tr("mic_level_tip") % (level, system, effective))

    # --- events ------------------------------------------------------------

    def _combo_changed(self, combo, key):
        if self.loading or combo.get_active_id() is None:
            return
        value = combo.get_active_id()
        if key in ("fps", "countdown", "max_minutes"):
            value = int(value)
        self.settings[key] = value
        if key == "microphone":
            if value:
                self.settings["microphone_last"] = value
            self.mic_scale.set_sensitive(value != "")
            self.refresh_mic_label()
        self.on_setting_changed()

    def _level_changed(self, scale):
        if self.loading:
            return
        self.settings["mic_level"] = int(scale.get_value())
        self.refresh_mic_label()
        self.on_setting_changed()

    def _switch_changed(self, switch, _property, key):
        if self.loading:
            return
        self.settings[key] = switch.get_active()
        self.on_setting_changed()

    def _close_requested(self, _window, _event):
        self.hide()  # keep the window: it is opened again from the gear
        return True

    def _visibility_changed(self):
        if self.on_visibility_changed:
            self.on_visibility_changed()

