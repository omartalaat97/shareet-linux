"""The recording dot must change over time while recording, and stay put when idle."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib
from shareet.window import RecordDot

dot = RecordDot()
loop = GLib.MainLoop()
for mode in ("recording", "idle"):
    dot.mode = mode
    start = dot.phase
    GLib.timeout_add(600, loop.quit)
    loop.run()
    print(mode, "phase moved:", round(dot.phase - start, 2))
