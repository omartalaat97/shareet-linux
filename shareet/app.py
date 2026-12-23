"""The application: connects the control bar, the portal and the recorder."""

import os
import shutil
import subprocess
import threading
import time
from datetime import datetime

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk

import signal

from shareet import APP_ID, audio, encoders, i18n, mic_level, portal, settings as settings_file
from shareet import keys, limits, screenshot, single_instance
from shareet.mic_meter import MicMeter
from shareet.area_picker import AreaPicker
from shareet.camera import CameraBubble
from shareet.countdown import Countdown
from shareet.i18n import tr
from shareet.recorder import Recorder
from shareet.result_card import ResultCard
from shareet.tray import Tray
from shareet.settings_window import SettingsWindow
from shareet.window import Capsule



def videos_folder():
    """The Videos folder of the user (its name can be translated).
    In a snap, HOME is the snap's own folder, so the real home is used."""
    real_home = os.environ.get("SNAP_REAL_HOME")
    if real_home:
        return os.path.join(real_home, "Videos")
    return GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS) or os.path.join(
        os.path.expanduser("~"), "Videos")


VIDEO_DIR = os.path.join(videos_folder(), "Shareet")

SHORTCUTS = [
    ("toggle-record", "Start or stop recording", "CTRL+ALT+r"),
    ("toggle-pause", "Pause or resume recording", "CTRL+ALT+p"),
]


class App(Gtk.Application):
    def __init__(self):
        # A snap may not own a D-Bus name (the Store reviews those by hand): see single_instance.py.
        if single_instance.in_snap():
            flags = Gio.ApplicationFlags.NON_UNIQUE
        else:
            flags = Gio.ApplicationFlags.FLAGS_NONE
        super().__init__(application_id=APP_ID, flags=flags)
        self.add_main_option("toggle", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Start or stop recording (for a custom desktop shortcut)", None)
        self.add_main_option("pause", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Pause or resume recording (for a custom desktop shortcut)", None)
        self.settings = settings_file.load()
        self.bar = None              # the capsule
        self.settings_window = None
        self.bar_hidden = False      # the user pressed the hide button
        self.recorder = None
        self.screencast = None
        self.last_file = None
        self.shortcuts_ok = False
        self.shortcuts = None
        self.tray = None
        self.seconds_before_pause = 0.0
        self.running_since = None
        self.timer_id = None
        self.timer_ticks = 0
        self.free_bytes = 0
        self.mic_guard = None        # lowers the mic volume while recording
        self.quit_when_saved = False
        self.countdown = None        # the 3-2-1 window while it runs
        self.key_display = None      # reads shortcuts while a recording runs
        self.camera_bubble = None    # the round camera window, while it is on
        self.idle_meter = None       # watches the microphone while the settings are open
        self.idle_meter_device = None
        self.mic_warned = False  # the snap microphone message was shown for this microphone-on period
        self.listener = None         # in a snap: waits for a second start or --toggle

    # --- start-up ----------------------------------------------------------

    def do_handle_local_options(self, options):
        """`shareet --toggle` talks to the running copy and exits."""
        if single_instance.in_snap():
            return self.handle_local_options_in_snap(options)
        for option, action in (("toggle", "toggle-record"), ("pause", "toggle-pause")):
            if options.contains(option):
                self.register()
                self.activate_action(action, None)
                return 0
        return -1

    def handle_local_options_in_snap(self, options):
        """The same, through the socket of single_instance.py. Returns the exit code, or -1 to start."""
        command = "activate"
        if options.contains("toggle"):
            command = "toggle-record"
        elif options.contains("pause"):
            command = "toggle-pause"
        if single_instance.send(command):
            return 0  # the running copy does it
        if command != "activate":
            print("Shareet is not running.")
            return 1
        return -1  # no copy runs: this one starts

    def do_startup(self):
        Gtk.Application.do_startup(self)
        Gtk.Window.set_default_icon_name(APP_ID)
        mic_level.restore_after_crash()  # a recording that died may have left the mic volume lowered
        # A normal "close" signal ends the recording properly, so the file is finished
        # and the microphone volume is put back.
        for signal_number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal_number, self.on_close_signal)
        for name, handler in (("toggle-record", self.toggle_recording), ("toggle-pause", self.toggle_pause)):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda _a, _p, h=handler: h())
            self.add_action(action)
        if single_instance.in_snap():
            self.listener = single_instance.Listener({
                "activate": self.activate,
                "toggle-record": self.toggle_recording,
                "toggle-pause": self.toggle_pause,
            })
            self.listener.start()

    def do_activate(self):
        if self.bar:  # started a second time: just show the bar
            self.show_bar()
            return
        i18n.set_language(self.settings["language"])
        self.apply_text_direction()

        self.bar = Capsule(self.settings)
        self.bar.on_record = self.toggle_recording
        self.bar.on_pause = self.toggle_pause
        self.bar.on_settings = self.show_settings
        self.bar.on_hide = self.hide_bar
        self.bar.on_quit = self.quit_app
        self.bar.on_setting_changed = self.setting_changed
        self.tray = Tray(self.show_bar, self.toggle_recording, self.toggle_pause,
                         self.open_folder, self.show_settings, self.switch_language, self.quit_app)
        self.tray.update(False, False)
        self.add_window(self.bar)
        self.hold()  # keep running when the capsule is hidden; quit_app() ends it
        self.bar.show_all()
        self.refresh_camera()  # the camera may have been left on last time
        self.check_mic_allowed()  # the microphone may have been left on last time

        threading.Thread(target=self.bind_shortcuts, daemon=True).start()
        # Testing the encoders takes a moment: do it now, not at the first click.
        threading.Thread(target=encoders.working_encoders, daemon=True).start()

    def setting_changed(self):
        """The capsule changed an option."""
        self.save_and_apply()
        if self.settings_window and self.settings_window.get_visible():
            self.settings_window.apply_texts()  # for example the microphone button

    def settings_window_changed(self):
        """The Settings window changed an option."""
        self.save_and_apply()
        self.bar.apply_texts()

    def save_and_apply(self):
        settings_file.save(self.settings)
        self.refresh_idle_meter()  # the microphone choice may have changed
        self.refresh_camera()
        self.check_keys_available()
        self.check_mic_allowed()

    def refresh_windows(self):
        """Show the settings again in the capsule and in the Settings window."""
        self.bar.apply_texts()
        if self.settings_window:
            self.settings_window.apply_texts()

    def check_keys_available(self):
        """The shortcut display needs access to /dev/input. Say so, and switch it off, if missing."""
        if self.settings["show_keys"] and not keys.is_available():
            hint = tr("keys_unavailable_snap") if os.environ.get("SNAP") else tr("keys_unavailable_hint")
            self.notify(tr("keys_unavailable"), hint)
            self.settings["show_keys"] = False
            settings_file.save(self.settings)
            self.refresh_windows()

    def check_mic_allowed(self):
        """In a snap the microphone needs the audio-record interface. Say how to connect it, once."""
        if not self.settings["microphone"]:
            self.mic_warned = False
        elif not self.mic_warned and audio.snap_blocks_microphone():
            self.mic_warned = True
            self.notify(tr("mic_blocked"), tr("mic_blocked_hint"))

    def refresh_camera(self):
        """Show or hide the camera bubble to match the setting."""
        if self.settings["camera"] and not self.camera_bubble:
            bubble = CameraBubble()
            if bubble.start():
                bubble.show_all()
                self.camera_bubble = bubble
            else:
                bubble.destroy()
                self.notify(tr("no_camera"), "")
                self.settings["camera"] = False
                settings_file.save(self.settings)
                self.refresh_windows()
        elif not self.settings["camera"] and self.camera_bubble:
            self.camera_bubble.stop()
            self.camera_bubble.destroy()
            self.camera_bubble = None

    def refresh_idle_meter(self):
        """Show the live level in the Settings window while it is open (and no recording runs)."""
        window = self.settings_window
        watching = window is not None and window.get_visible() and not self.recorder
        device = self.chosen_microphone() if watching else None
        if device == self.idle_meter_device:
            return
        if self.idle_meter:
            self.idle_meter.stop()
            self.idle_meter = None
        self.idle_meter_device = device
        if window:
            window.meter.set_db(None)
        if device:
            self.idle_meter = MicMeter(device, window.meter.set_db)
            self.idle_meter.start()

    def apply_text_direction(self):
        if self.settings["language"] == "ar":
            Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL)
        else:
            Gtk.Widget.set_default_direction(Gtk.TextDirection.LTR)

    def bind_shortcuts(self):
        """Runs in a thread: the portal may show a dialog and wait for the user."""
        shortcuts = portal.GlobalShortcuts(lambda shortcut_id: self.on_shortcut(shortcut_id))
        try:
            if shortcuts.is_available():
                shortcuts.bind(SHORTCUTS)
                self.shortcuts_ok = True
        except (portal.PortalError, portal.PortalCancelled):
            self.shortcuts_ok = False
        self.shortcuts = shortcuts  # keep it alive: it owns the D-Bus subscription
        message = tr("shortcuts_ok") if self.shortcuts_ok else tr("shortcuts_missing")
        GLib.idle_add(self.bar.set_tooltip_text, message)
        print(message)

    def on_shortcut(self, shortcut_id):
        if shortcut_id == "toggle-record":
            self.toggle_recording()
        elif shortcut_id == "toggle-pause":
            self.toggle_pause()
        return False

    # --- window actions ----------------------------------------------------

    def hide_bar(self):
        """The hide button: the capsule goes away, the app (and a running recording) carries on.
        It comes back from the tray menu, or when the app is started again."""
        self.bar_hidden = True
        self.bar.set_expanded(False)
        self.bar.hide()
        if not self.tray.available:
            self.notify(tr("hidden"), tr("hidden_hint"))  # no tray icon to bring it back from

    def raise_bar(self):
        """Make the capsule visible again after a picker or a recording, unless the user hid it."""
        if self.bar_hidden:
            self.bar.set_ghost(False)
        else:
            self.show_bar()

    def show_bar(self):
        """Show the capsule and put it on top. Apart from the hide button, it is never hidden or
        minimised (the desktop would place it somewhere else when it comes back)."""
        self.bar_hidden = False
        self.bar.set_ghost(False)
        self.bar.show()
        self.bar.set_keep_above(True)
        self.bar.present()
        self.bar.reset_cursor()

    def show_settings(self):
        """The gear and the tray menu: open the Settings window."""
        if not self.settings_window:
            window = SettingsWindow(self.settings)
            window.on_setting_changed = self.settings_window_changed
            window.on_language = self.switch_language
            window.on_open_folder = self.open_folder
            window.on_quit = self.quit_app
            window.on_visibility_changed = self.refresh_idle_meter
            window.get_system_mic_percent = self.system_mic_percent
            window.apply_texts()
            self.settings_window = window
        else:
            self.settings_window.apply_texts()  # the system volume may have changed since
        self.settings_window.show_all()
        self.settings_window.present()

    def switch_language(self):
        self.settings["language"] = "en" if self.settings["language"] == "ar" else "ar"
        settings_file.save(self.settings)
        i18n.set_language(self.settings["language"])
        self.apply_text_direction()
        self.refresh_windows()
        self.tray.update(self.recorder is not None, self.bar.paused)

    def open_folder(self):
        os.makedirs(VIDEO_DIR, exist_ok=True)
        Gio.AppInfo.launch_default_for_uri("file://" + VIDEO_DIR, None)

    def quit_app(self):
        if self.recorder:
            # Finish the file first; recording_finished() quits when it is closed.
            self.quit_when_saved = True
            self.stop_recording()
        else:
            self.quit()

    def on_close_signal(self):
        self.quit_app()
        return False  # handled; remove this signal source

    def do_shutdown(self):
        """Last chance: never leave the microphone volume lowered."""
        if self.mic_guard:
            self.mic_guard.restore()
        if self.camera_bubble:
            self.camera_bubble.stop()
        if self.idle_meter:
            self.idle_meter.stop()
        settings_file.save(self.settings)
        if self.listener:
            self.listener.stop()
        Gtk.Application.do_shutdown(self)

    def system_mic_percent(self):
        """System input volume of the chosen microphone (the original, while recording)."""
        if self.mic_guard and self.mic_guard.active:
            return self.mic_guard.system_percent()
        device = self.chosen_microphone()
        return mic_level.percent(mic_level.read_volume(device)) if device else None

    def chosen_microphone(self):
        """Device name of the microphone in the settings, or None when it is off."""
        microphone = self.settings["microphone"]
        if microphone == "default":
            return audio.default_microphone()
        return microphone or None

    # --- recording ---------------------------------------------------------

    def toggle_recording(self):
        if self.countdown:  # pressing Record or Stop again cancels the countdown
            self.countdown.cancel()
            return
        if self.bar.busy:
            return
        if self.recorder:
            self.stop_recording()
        else:
            self.start_recording()

    def toggle_pause(self):
        if not self.recorder or self.bar.busy:
            return
        if self.recorder.paused:
            self.recorder.resume()
            self.running_since = time.monotonic()
        else:
            self.recorder.pause()
            self.bar.meter.set_db(-100.0)
            self.seconds_before_pause += time.monotonic() - self.running_since
            self.running_since = None
        self.bar.paused = self.recorder.paused
        self.bar.update_state()
        self.tray.update(True, self.bar.paused)

    def start_recording(self):
        self.bar.busy = True
        self.bar.update_state()
        # The portal may wait for the user (picker dialog): use a thread.
        threading.Thread(target=self.open_portal, daemon=True).start()

    def open_portal(self):
        source = self.settings["source"]
        source_type = portal.SOURCE_WINDOW if source == "window" else portal.SOURCE_MONITOR
        token_key = "window" if source == "window" else "monitor"
        screencast = portal.ScreenCast()
        try:
            info = screencast.open(
                source_type, self.settings["pointer"],
                self.settings["restore_tokens"].get(token_key, ""))
        except portal.PortalCancelled:
            GLib.idle_add(self.reset_after_failure, None)
            return
        except portal.PortalError as error:
            GLib.idle_add(self.reset_after_failure, str(error))
            return
        if info["restore_token"]:
            self.settings["restore_tokens"][token_key] = info["restore_token"]
            settings_file.save(self.settings)
        GLib.idle_add(self.portal_ready, screencast, info)

    def portal_ready(self, screencast, info):
        """Back in the GTK thread: the screen or window is chosen."""
        self.screencast = screencast
        self.screencast.on_closed = self.portal_session_closed
        if self.settings["source"] == "area":
            self.bar.set_ghost(True)
            # Give the capsule a moment to fade out, then take the picture
            # the picker will show.
            GLib.timeout_add(450, self.pick_area, info)
        else:
            self.after_selection(info, None)
        return False

    def video_source_text(self, info, fd=None):
        return "pipewiresrc fd=%d path=%d do-timestamp=true" % (
            self.screencast.pipewire_fd if fd is None else fd, info["node_id"])

    def pick_area(self, info):
        # Use a copy of the file descriptor: the grab must not close the real one.
        fd = os.dup(self.screencast.pipewire_fd)
        try:
            picture = screenshot.grab_frame(self.video_source_text(info, fd))
        finally:
            try:
                os.close(fd)
            except OSError:
                pass  # the grab already closed it
        monitor_index, logical_size = self.find_monitor(info)
        picker = AreaPicker(
            monitor_index, picture, lambda rectangle: self.area_picked(info, rectangle, logical_size))
        picker.show_all()
        picker.present()
        return False

    def find_monitor(self, info):
        """Which GTK monitor shows the chosen stream? Returns (index, (width, height))."""
        display = Gdk.Display.get_default()
        for index in range(display.get_n_monitors()):
            geometry = display.get_monitor(index).get_geometry()
            if info["position"] and tuple(info["position"]) != (geometry.x, geometry.y):
                continue
            return index, (geometry.width, geometry.height)
        geometry = display.get_monitor(0).get_geometry()
        return 0, (geometry.width, geometry.height)

    def area_picked(self, info, rectangle, logical_size):
        if rectangle is None:
            self.cancel_start()
            return
        # The picker is closed: bring the bar back now, faded, until the recording starts.
        self.bar.starting = True
        self.bar.update_state()
        self.raise_bar()
        self.after_selection(info, (rectangle, logical_size))

    def after_selection(self, info, crop):
        """The source is chosen. Count down (if wanted), then start."""
        seconds = self.settings["countdown"]
        if seconds <= 0:
            # Wait a moment so a picker that was just closed is gone from the first frames.
            GLib.timeout_add(400, self.begin_pipeline_later, info, crop)
            return
        self.bar.counting = True
        self.bar.update_state()
        self.countdown = Countdown(seconds, lambda finished: self.countdown_done(finished, info, crop))
        self.countdown.show_all()
        self.countdown.present()

    def countdown_done(self, finished, info, crop):
        self.countdown = None
        self.bar.counting = False
        if finished:
            # The countdown window is closed; wait a moment so it is not in the first frames.
            GLib.timeout_add(400, self.begin_pipeline_later, info, crop)
        else:
            self.cancel_start()

    def cancel_start(self):
        """The user cancelled before the recording began: close the share and show the bar."""
        if self.screencast:
            self.screencast.close()
            if self.screencast.pipewire_fd is not None:
                os.close(self.screencast.pipewire_fd)
            self.screencast = None
        self.reset_after_failure(None)

    def begin_pipeline_later(self, info, crop):
        self.begin_pipeline(info, crop)
        return False  # run the timer only once

    def begin_pipeline(self, info, crop):
        os.makedirs(VIDEO_DIR, exist_ok=True)
        name = "Recording %s.mp4" % datetime.now().strftime("%Y-%m-%d %H.%M.%S")
        path = os.path.join(VIDEO_DIR, name)

        working = encoders.working_encoders()
        if not {"vaapi", "nvenc"} & set(working):
            print(tr("no_gpu"))
        video_source = self.video_source_text(info)
        microphone = self.chosen_microphone()
        self.start_mic_level(microphone)

        self.recorder = Recorder(
            path, video_source, self.settings["fps"], self.settings["quality"], working[0],
            system_sound=audio.default_sink_monitor() if self.settings["system_sound"] else None,
            microphone=microphone or None,
            crop=crop,
            system_level=self.settings["system_level"],
            window_size=info["size"] if self.settings["source"] == "window" else None,
            key_display=self.start_key_display(),
        )
        self.recorder.on_finished = self.recording_finished
        self.recorder.on_error = self.recording_failed
        self.recorder.on_mic_level = self.bar.meter.set_db
        self.refresh_idle_meter()  # the recording takes the microphone over
        try:
            self.recorder.start()
        except GLib.Error as error:
            self.recording_failed(error.message)
            return

        self.last_file = path
        self.seconds_before_pause = 0.0
        self.running_since = time.monotonic()
        self.timer_ticks = 0
        self.timer_id = GLib.timeout_add(500, self.update_timer)
        self.bar.recording = True
        self.bar.starting = False
        self.bar.paused = False
        self.bar.busy = False
        self.bar.update_state()
        self.tray.update(True, False)

    def start_key_display(self):
        """Start reading shortcuts for this recording, or None when the option is off."""
        if not self.settings["show_keys"]:
            return None
        self.key_display = keys.KeyDisplay()
        if not self.key_display.start():
            self.key_display = None
        return self.key_display

    def start_mic_level(self, microphone):
        """Set the source volume to  system x Shareet level  for this recording."""
        if not microphone:
            return
        self.mic_guard = mic_level.MicLevel(microphone, self.settings["mic_level"])
        system = mic_level.percent(mic_level.read_volume(microphone))
        self.mic_guard.apply()
        if system is not None:
            effective = mic_level.effective_percent(system, self.settings["mic_level"])
            print("Microphone: system %d%% x Shareet %d%% = %d%%" % (system, self.settings["mic_level"], effective))
            if effective > 70:
                self.notify(tr("mic_too_loud") % effective, tr("mic_too_loud_hint"))

    def stop_recording(self):
        self.bar.busy = True
        self.bar.update_state()
        self.recorder.stop()

    def recording_finished(self, path):
        silent = self.recorder.heard_nothing
        self.end_recording(None)
        self.notify(tr("saved"), os.path.basename(path))
        if not self.quit_when_saved:
            ResultCard(path).show_all()
        if silent:
            self.notify(tr("no_sound"), tr("no_sound_hint"))
            print(tr("no_sound"), tr("no_sound_hint"))
        self.quit_if_asked()

    def recording_failed(self, message):
        self.end_recording(None)
        self.notify(tr("error") % message, "")
        print(tr("error") % message)
        self.quit_if_asked()

    def quit_if_asked(self):
        if self.quit_when_saved:
            self.quit()

    def portal_session_closed(self):
        """The desktop ended the share (for example the top-bar stop button)."""
        if self.recorder:
            self.stop_recording()

    def reset_after_failure(self, message):
        self.recorder = None
        self.bar.busy = False
        self.bar.starting = False
        self.bar.update_state()
        self.raise_bar()
        if message:
            self.notify(tr("error") % message, "")
        return False

    def end_recording(self, _summary):
        if self.key_display:
            self.key_display.stop()
            self.key_display = None
        if self.mic_guard:
            self.mic_guard.restore()
            self.mic_guard = None
        if self.timer_id:
            GLib.source_remove(self.timer_id)
            self.timer_id = None
        if self.screencast:
            self.screencast.close()
            if self.screencast.pipewire_fd is not None:
                os.close(self.screencast.pipewire_fd)
            self.screencast = None
        self.recorder = None
        self.bar.meter.set_db(None)
        self.refresh_idle_meter()
        self.bar.recording = False
        self.bar.paused = False
        self.bar.busy = False
        self.bar.starting = False
        self.bar.set_timer("00:00")
        self.bar.update_state()
        self.tray.update(False, False)
        self.raise_bar()

    def update_timer(self):
        seconds = self.seconds_before_pause
        if self.running_since:
            seconds += time.monotonic() - self.running_since
        recorded = seconds
        minutes, seconds = divmod(int(seconds), 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            self.bar.set_timer("%d:%02d:%02d" % (hours, minutes, seconds))
        else:
            self.bar.set_timer("%02d:%02d" % (minutes, seconds))
        self.check_limits(recorded)
        return True

    def check_limits(self, recorded_seconds):
        """Stop by itself at the time limit, or when the disk is almost full."""
        if self.bar.busy:
            return
        self.timer_ticks += 1
        # Disk space changes slowly: look about every 5 seconds (the timer ticks twice a second).
        if self.timer_ticks % (limits.DISK_CHECK_SECONDS * 2) == 0 or self.timer_ticks == 1:
            self.free_bytes = shutil.disk_usage(VIDEO_DIR).free
        reason = limits.stop_reason(recorded_seconds, self.settings["max_minutes"], self.free_bytes)
        if reason == "time":
            self.notify(tr("stopped_time"), "")
            self.stop_recording()
        elif reason == "disk":
            self.notify(tr("stopped_disk"), tr("stopped_disk_hint"))
            self.stop_recording()

    def notify(self, title, body):
        notification = Gio.Notification.new(title)
        if body:
            notification.set_body(body)
        self.send_notification(None, notification)
