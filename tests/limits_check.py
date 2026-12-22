"""Auto-stop: the rule itself, then the App's timer check with a fake disk."""
import collections
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["SHAREET_APP_ID"] = "io.github.shareet.test"
os.environ["SHAREET_CONFIG_DIR"] = "/tmp/shareet_test_config_limits"

from shareet import app as app_module
from shareet import limits, settings as settings_file
from shareet.window import ControlBar

GB = 1024 ** 3
print("no limit, lots of space:", limits.stop_reason(9999, 0, 50 * GB))
print("limit 5 min, at 4:59:", limits.stop_reason(299, 5, 50 * GB))
print("limit 5 min, at 5:00:", limits.stop_reason(300, 5, 50 * GB))
print("disk 100 MB free:", limits.stop_reason(10, 0, 100 * 1024 * 1024))

app = app_module.App()
app.settings = dict(settings_file.DEFAULTS, max_minutes=5)
app.bar = ControlBar(app.settings)
notes, stops = [], []
app.notify = lambda title, body: notes.append(title)
app.stop_recording = lambda: stops.append(True)

Usage = collections.namedtuple("Usage", "total used free")
app_module.shutil.disk_usage = lambda path: Usage(100 * GB, 50 * GB, 50 * GB)
app.check_limits(10)
print("normal: stops:", stops)
app.check_limits(301)
print("after 5 min: stops:", len(stops), notes)

stops.clear(); notes.clear()
app.timer_ticks = 0
app_module.shutil.disk_usage = lambda path: Usage(100 * GB, 99 * GB, 200 * 1024 * 1024)
app.check_limits(10)
print("disk nearly full: stops:", len(stops), notes)
