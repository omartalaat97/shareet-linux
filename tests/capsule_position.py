"""Remembering where the capsule is. GNOME on Wayland cannot do it; XWayland can.
Run on the real desktop: shows what the capsule can do on each backend."""

import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["SHAREET_CONFIG_DIR"] = "/tmp/shareet_test_config_position"


def check():
    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk

    from shareet import settings as settings_file
    from shareet.window import Capsule

    settings = dict(settings_file.DEFAULTS, position=[300, 200])
    bar = Capsule(settings)
    bar.on_setting_changed = lambda: None
    bar.show_all()

    def pump(milliseconds):
        loop = GLib.MainLoop()
        GLib.timeout_add(milliseconds, loop.quit)
        loop.run()

    pump(700)
    print("backend:", type(bar.get_display()).__name__)
    print("restored at the saved place:", bar.get_position() == (300, 200), bar.get_position())
    bar.move(520, 340)
    pump(1200)
    print("moved, new place saved:", settings["position"])


if len(sys.argv) > 1:
    check()
    sys.exit(0)

for backend in ("wayland", "x11"):
    if backend == "x11" and not os.environ.get("DISPLAY"):
        print("no X display: skipped")
        continue
    result = subprocess.run([sys.executable, "-I", __file__, backend], capture_output=True, text=True,
                            env=dict(os.environ, GDK_BACKEND=backend), timeout=60)
    print("== GDK_BACKEND=" + backend)
    print("\n".join(line for line in result.stdout.splitlines() if line))
    if result.returncode:
        print(result.stderr[-300:])
