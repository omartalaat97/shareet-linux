"""Old settings files (no version) must get the microphone turned on once."""
import json, os, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from shareet import settings

folder = tempfile.mkdtemp()
settings.CONFIG_FILE = os.path.join(folder, "settings.json")
print("no file       ->", settings.load()["microphone"])
json.dump({"microphone": "", "fps": 30}, open(settings.CONFIG_FILE, "w"))
print("old file, off ->", repr(settings.load()["microphone"]), "fps", settings.load()["fps"])
json.dump({"version": 2, "microphone": ""}, open(settings.CONFIG_FILE, "w"))
print("new file, off ->", repr(settings.load()["microphone"]), "(the user's choice is kept)")
