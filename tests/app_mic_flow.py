"""The App's microphone-level handling, with the real system volume (changed for a few seconds
and put back): lowered while "recording", restored on quit, on SIGTERM, and after a crash
(SIGKILL) at the next start. No screen capture is used, so it works with a locked screen.
Usage: python3 tests/app_mic_flow.py"""

import os
import signal
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["SHAREET_APP_ID"] = "io.github.shareet.test"       # never touch a Shareet you are using
os.environ["SHAREET_CONFIG_DIR"] = "/tmp/shareet_test_config_mic"
os.makedirs(os.environ["SHAREET_CONFIG_DIR"], exist_ok=True)

from shareet import audio, mic_level

device = audio.default_microphone()


def volume():
    return mic_level.percent(mic_level.read_volume(device))


def child(mode):
    """Runs the real App; after a second it pretends a recording started."""
    from gi.repository import GLib
    from shareet.app import App

    app = App()

    def pretend_recording():
        app.settings["mic_level"] = 30
        app.start_mic_level(device)
        print("  in the app: source %s%%, label base (system) %s%%" % (volume(), app.system_mic_percent()), flush=True)
        if mode == "crash":
            os.kill(os.getpid(), signal.SIGKILL)
        elif mode == "term":
            os.kill(os.getpid(), signal.SIGTERM)
        else:
            app.quit_app()
        return False

    GLib.timeout_add(1500, pretend_recording)
    app.run([])


if len(sys.argv) > 1:
    child(sys.argv[1])
    sys.exit(0)

start = mic_level.read_volume(device)
print("system volume at start: %s%%" % mic_level.percent(start))
for mode in ("quit", "term", "crash"):
    print("scenario:", mode)
    result = subprocess.run([sys.executable, "-I", __file__, mode], capture_output=True, text=True, timeout=60)
    print(result.stdout.rstrip())
    print("  after the app ended: %s%%, restore file left: %s"
          % (volume(), os.path.exists(mic_level.RESTORE_FILE)))
    if mode == "crash":
        subprocess.run([sys.executable, "-I", __file__, "quit"], capture_output=True, text=True, timeout=60)
        print("  next start of the app -> %s%%, restore file left: %s" % (volume(), os.path.exists(mic_level.RESTORE_FILE)))
mic_level.write_volume(device, start)  # safety: always end where we began
print("system volume at the end: %s%%" % volume())
