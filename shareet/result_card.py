"""The small card shown after a recording: thumbnail, open, folder, copy path, trim and GIF."""

import os
import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk

from shareet import convert, media
from shareet.i18n import tr


def format_length(seconds):
    minutes, seconds = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return "%d:%02d:%02d" % (hours, minutes, seconds)
    return "%d:%02d" % (minutes, seconds)


class ResultCard(Gtk.Window):
    def __init__(self, path):
        super().__init__(title=tr("card_title"))
        self.path = path
        self.seconds = 0.0
        self.set_resizable(False)
        self.set_keep_above(True)
        self.set_border_width(14)
        self.set_default_size(340, -1)

        self.thumbnail = Gtk.Image()
        self.thumbnail.set_size_request(320, 180)
        self.name_label = Gtk.Label(label=os.path.basename(path), xalign=0)
        self.name_label.set_ellipsize(3)  # Pango.EllipsizeMode.MIDDLE
        self.name_label.get_style_context().add_class("title")
        self.length_label = Gtk.Label(xalign=0)
        self.status_label = Gtk.Label(xalign=0)
        self.status_label.set_line_wrap(True)
        self.status_label.set_max_width_chars(40)

        buttons = Gtk.Box(spacing=6)
        for text, handler in (("open", self._open), ("card_folder", self._show_folder),
                              ("copy_path", self._copy_path)):
            button = Gtk.Button(label=tr(text))
            button.connect("clicked", lambda _b, h=handler: h())
            buttons.pack_start(button, True, True, 0)

        self.start_spin = self._seconds_spin()
        self.end_spin = self._seconds_spin()
        self.trim_button = Gtk.Button(label=tr("trim_save"))
        self.trim_button.connect("clicked", lambda _b: self._trim())
        trim_row = Gtk.Box(spacing=6)
        for widget in (Gtk.Label(label=tr("trim_start")), self.start_spin,
                       Gtk.Label(label=tr("trim_end")), self.end_spin, self.trim_button):
            trim_row.pack_start(widget, False, False, 0)
        self.gif_button = Gtk.Button(label=tr("make_gif"))
        self.gif_button.connect("clicked", lambda _b: self._gif())

        # Trim and GIF need ffmpeg. Without it, say so instead of failing later.
        if not convert.find_ffmpeg():
            for widget in (self.start_spin, self.end_spin, self.trim_button, self.gif_button):
                widget.set_sensitive(False)
                widget.set_tooltip_text(tr("needs_ffmpeg"))

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for widget in (self.thumbnail, self.name_label, self.length_label, buttons,
                       Gtk.Separator(), trim_row, self.gif_button, self.status_label):
            box.pack_start(widget, False, False, 0)
        self.add(box)
        threading.Thread(target=self._load_picture, daemon=True).start()

    @staticmethod
    def _seconds_spin():
        spin = Gtk.SpinButton.new_with_range(0, 0, 0.5)
        spin.set_digits(1)
        spin.set_width_chars(6)
        return spin

    # --- picture and length ------------------------------------------------

    def _load_picture(self):
        pixbuf, seconds = media.video_info(self.path)
        GLib.idle_add(self._show_picture, pixbuf, seconds)

    def _show_picture(self, pixbuf, seconds):
        if pixbuf:
            self.thumbnail.set_from_pixbuf(pixbuf)
        self.seconds = seconds
        self.length_label.set_text(format_length(seconds))
        self.start_spin.set_range(0, seconds)
        self.end_spin.set_range(0, seconds)
        self.start_spin.set_value(0)
        self.end_spin.set_value(seconds)
        return False

    # --- buttons -----------------------------------------------------------

    def _open(self):
        Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(self.path).get_uri(), None)

    def _show_folder(self):
        folder = Gio.File.new_for_path(os.path.dirname(self.path))
        Gio.AppInfo.launch_default_for_uri(folder.get_uri(), None)

    def _copy_path(self):
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(self.path, -1)
        self.status_label.set_text(tr("copied"))

    def _trim(self):
        start, end = self.start_spin.get_value(), self.end_spin.get_value()
        if end - start < 0.5:
            self.status_label.set_text(tr("trim_range"))
            return
        base, extension = os.path.splitext(self.path)
        target = convert.free_name("%s (%s)%s" % (base, tr("trimmed"), extension))
        self._run_job(lambda: convert.trim(self.path, target, start, end), target, tr("trimming"))

    def _gif(self):
        start, end = self.start_spin.get_value(), self.end_spin.get_value()
        target = convert.free_name(os.path.splitext(self.path)[0] + ".gif")
        self._run_job(lambda: convert.make_gif(self.path, target, start, end), target, tr("making_gif"))

    def _run_job(self, job, target, busy_text):
        """Run a slow ffmpeg job in a thread, so the card stays alive."""
        self.status_label.set_text(busy_text)
        for button in (self.trim_button, self.gif_button):
            button.set_sensitive(False)

        def work():
            error = job()
            GLib.idle_add(self._job_done, error, target)

        threading.Thread(target=work, daemon=True).start()

    def _job_done(self, error, target):
        for button in (self.trim_button, self.gif_button):
            button.set_sensitive(True)
        if error:
            self.status_label.set_text(tr("job_failed") % error)
        else:
            self.status_label.set_text(tr("file_saved") % os.path.basename(target))
        return False
