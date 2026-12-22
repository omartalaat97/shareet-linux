"""Check what the desktop portal offers. Run: python3 tests/portal_probe.py
The shortcut and screen dialogs need a person at the screen to answer them."""

import os
import sys
import threading

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from gi.repository import GLib

from shareet import portal

loop = GLib.MainLoop()
threading.Thread(target=loop.run, daemon=True).start()  # the portal signals need a main loop

screencast = portal.ScreenCast()
print("ScreenCast cursor modes:", screencast.available_cursor_modes(),
      "source types:", screencast.get_property(screencast.INTERFACE, "AvailableSourceTypes"))

shortcuts = portal.GlobalShortcuts(lambda shortcut_id: print("shortcut pressed:", shortcut_id))
print("GlobalShortcuts interface:", shortcuts.is_available())


def try_bind():
    try:
        shortcuts.bind([("toggle-record", "Start or stop", "CTRL+ALT+r")])
        print("GlobalShortcuts bind: OK")
    except Exception as error:
        print("GlobalShortcuts bind failed:", repr(error))


worker = threading.Thread(target=try_bind, daemon=True)
worker.start()
worker.join(20)
if worker.is_alive():
    print("GlobalShortcuts bind: still waiting after 20 s (a dialog may be open)")
