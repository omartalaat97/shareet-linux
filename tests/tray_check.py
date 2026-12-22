"""Start the tray on the session bus, read its menu over D-Bus and click items."""
import os
import subprocess
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import shareet  # noqa: F401  (sets up the environment first)
from gi.repository import GLib

from shareet.tray import Tray

clicked = []
names = ["show", "record", "pause", "folder", "settings", "language", "quit"]
callbacks = [lambda n=n: clicked.append(n) for n in names]
tray = Tray(*callbacks)
loop = GLib.MainLoop()
results = {}


def gdbus(*args):
    result = subprocess.run(["gdbus", "call", "--session", *args], capture_output=True, text=True)
    return (result.stdout + result.stderr).strip()


def probe():
    name = tray.service_name
    results["registered"] = tray.registered
    results["host"] = tray.available
    watcher = gdbus("--dest", "org.kde.StatusNotifierWatcher", "--object-path", "/StatusNotifierWatcher",
                    "--method", "org.freedesktop.DBus.Properties.Get",
                    "org.kde.StatusNotifierWatcher", "RegisteredStatusNotifierItems")
    print("watcher lists us:", name in watcher)
    print("icon:", gdbus("--dest", name, "--object-path", "/StatusNotifierItem", "--method",
                         "org.freedesktop.DBus.Properties.Get", "org.kde.StatusNotifierItem", "IconName"))
    print("layout:", gdbus("--dest", name, "--object-path", "/MenuBar", "--method",
                           "com.canonical.dbusmenu.GetLayout", "0", "5", "[]")[:400])
    gdbus("--dest", name, "--object-path", "/MenuBar", "--method", "com.canonical.dbusmenu.Event",
          "2", "clicked", "<0>", "0")
    tray.update(True, False)
    print("recording layout:", gdbus("--dest", name, "--object-path", "/MenuBar", "--method",
                                      "com.canonical.dbusmenu.GetLayout", "0", "5", "[]")[:700])
    print("icon while recording:", gdbus("--dest", name, "--object-path", "/StatusNotifierItem", "--method",
                                        "org.freedesktop.DBus.Properties.Get", "org.kde.StatusNotifierItem", "IconName"))
    GLib.idle_add(loop.quit)


threading.Timer(1.5, probe).start()  # gdbus blocks, so it runs beside the main loop
GLib.timeout_add(8000, loop.quit)
loop.run()
print("host found:", results.get("host"), "registered:", results.get("registered"))
print("clicked:", clicked)
