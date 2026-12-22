"""Shortcut text from key events, privacy rule, and a keyboard reader on a fake device file."""
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shareet  # noqa: F401
from shareet import keys

tracker = keys.ShortcutTracker()
LCTRL, LSHIFT, LALT, KEY_R, KEY_A, KEY_P = 29, 42, 56, 19, 30, 25


def combo(modifiers, code):
    for modifier in modifiers:
        tracker.feed(modifier, 1)
    text = tracker.feed(code, 1)
    tracker.feed(code, 0)
    for modifier in modifiers:
        tracker.feed(modifier, 0)
    return text


print("Ctrl+Alt+R:", combo([LCTRL, LALT], KEY_R))
print("Ctrl+Shift+P:", combo([LCTRL, LSHIFT], KEY_P))
print("plain a (must be None):", combo([], KEY_A))
print("Shift+A (must be None):", combo([LSHIFT], KEY_A))
tracker.feed(LCTRL, 1)
print("repeat while held (must be None):", tracker.feed(KEY_R, 2))
tracker.feed(LCTRL, 0)
print("after release, plain r (must be None):", tracker.feed(KEY_R, 1))

# The reader: feed bytes through a pipe in place of /dev/input/eventN
read_end, write_end = os.pipe()
os.set_blocking(read_end, False)
display = keys.KeyDisplay()
events = b""
for code, value in ((LCTRL, 1), (KEY_R, 1), (KEY_R, 0), (LCTRL, 0)):
    events += struct.pack(keys.EVENT_FORMAT, 0, 0, keys.EV_KEY, code, value)
os.write(write_end, events)
display._readable(read_end, None)
print("reader shows:", display.current())
print("no devices readable here ->", "available" if keys.KeyDisplay().start() else "not available (user is not in the input group)")
