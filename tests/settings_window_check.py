"""The Settings window: every control writes its setting, texts follow the language, one window only."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["SHAREET_CONFIG_DIR"] = "/tmp/shareet_test_config_settings_window"

from shareet import i18n, settings as settings_file
from shareet.settings_window import SettingsWindow

settings = dict(settings_file.DEFAULTS)
window = SettingsWindow(settings)
changes = []
window.on_setting_changed = lambda: changes.append(1)
actions = []
window.on_language = lambda: actions.append("language")
window.on_open_folder = lambda: actions.append("folder")
window.on_quit = lambda: actions.append("quit")
window.show_all()

before = dict(settings)
print("opening changes nothing:", settings == before, "| no change signal:", changes == [])

window.quality_combo.set_active_id("small")
window.fps_combo.set_active_id("30")
window.countdown_combo.set_active_id("5")
window.limit_combo.set_active_id("15")
print("quality, fps, countdown, limit:", settings["quality"], settings["fps"], settings["countdown"],
      settings["max_minutes"])

window.pointer_switch.set_active(False)
window.camera_switch.set_active(True)
window.keys_switch.set_active(True)
window.position_switch.set_active(True)
print("switches:", settings["pointer"], settings["camera"], settings["show_keys"], settings["xwayland"])

window.mic_scale.set_value(40)
print("microphone level:", settings["mic_level"], "| label:", window.mic_level_label.get_text())
window.mic_combo.set_active_id("")
print("microphone off ->", repr(settings["microphone"]), "| level slider greyed:", not window.mic_scale.get_sensitive())
window.mic_combo.set_active_id("default")
print("microphone default ->", settings["microphone"], "| remembered:", settings["microphone_last"])

window.language_button.clicked()
window.folder_button.clicked()
window.quit_button.clicked()
print("buttons:", actions)

i18n.set_language("ar")
window.apply_texts()
print("Arabic title:", window.get_title(), "| language button:", window.language_button.get_label())
i18n.set_language("en")
window.apply_texts()
print("English title:", window.get_title())

window.emit("delete-event", None)
print("closing only hides the window:", not window.get_visible())
print("changes reported:", len(changes) > 5)
