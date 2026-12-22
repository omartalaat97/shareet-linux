"""Camera toggle in the App: bubble opens with the setting, closes when it is off."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["SHAREET_APP_ID"] = "io.github.shareet.test"
os.environ["SHAREET_CONFIG_DIR"] = "/tmp/shareet_test_config_camera"

from shareet import app as app_module
from shareet import settings as settings_file
from shareet.window import Capsule

app = app_module.App()
app.settings = dict(settings_file.DEFAULTS)
app.bar = Capsule(app.settings)
app.bar.on_setting_changed = app.setting_changed
app.show_settings()
app.notify = lambda title, body: print("notify:", title)

app.settings_window.camera_switch.set_active(True)
print("bubble open:", app.camera_bubble is not None, "setting:", app.settings["camera"])
app.settings_window.camera_switch.set_active(False)
print("bubble closed:", app.camera_bubble is None, "setting:", app.settings["camera"])

# no camera: the toggle goes back off and the user is told
app_module.CameraBubble.start = lambda self: False
app.settings_window.camera_switch.set_active(True)
print("no camera -> bubble:", app.camera_bubble, "toggle:", app.settings_window.camera_switch.get_active())
