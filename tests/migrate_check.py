"""Check the one-time Laqta -> Shareet folder move in a fake home folder."""
import json
import os
import subprocess
import sys
import tempfile

home = tempfile.mkdtemp(prefix="shareet_home_")
os.makedirs(home + "/.config/laqta")
os.makedirs(home + "/.local/share/laqta/ladspa")
os.makedirs(home + "/.local/share/applications")
open(home + "/.local/share/laqta/ladspa/plugin.so", "w").close()
open(home + "/.local/share/applications/io.github.laqta_linux.desktop", "w").close()
open(home + "/.config/laqta/mic_restore.json", "w").write("{}")
json.dump({"language": "ar", "restore_tokens": {"screen": "x"}}, open(home + "/.config/laqta/settings.json", "w"))

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
env = dict(os.environ, HOME=home)
env.pop("SHAREET_CONFIG_DIR", None)
for round_number in (1, 2):  # the second run must change nothing
    subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, %r); import shareet" % here], env=env, check=True)

settings = json.load(open(home + "/.config/shareet/settings.json"))
assert settings["language"] == "ar", settings
assert settings["restore_tokens"] == {}, settings
assert os.path.exists(home + "/.config/shareet/mic_restore.json")
assert os.path.exists(home + "/.local/share/shareet/ladspa/plugin.so")
assert not os.path.exists(home + "/.config/laqta")
assert not os.path.exists(home + "/.local/share/laqta")
assert not os.path.exists(home + "/.local/share/applications/io.github.laqta_linux.desktop")
print("migration OK")
