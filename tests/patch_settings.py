"""Set options in the saved settings file: python3 patch_settings.py key=value ... (values are JSON)."""
import json
import os
import sys

path = os.path.expanduser("~/.config/shareet/settings.json")
settings = json.load(open(path))
for pair in sys.argv[1:]:
    key, value = pair.split("=", 1)
    settings[key] = json.loads(value)
json.dump(settings, open(path, "w"), indent=2)
