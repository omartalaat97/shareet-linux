"""Show shortcuts (like Ctrl+Alt+R) at the bottom of the video.

Wayland does not let a normal app see keys pressed in other apps. The only way is
to read the keyboard from /dev/input, which needs the user to be in the "input"
group. Without that, this feature reports "not available" and does nothing.

Privacy: only combinations that hold Ctrl, Alt or Super are shown. Plain typing
(passwords!) is never read into the picture.
"""

import glob
import os
import struct
import time

from gi.repository import GLib

EVENT_FORMAT = "llHHi"  # seconds, microseconds, type, code, value
EVENT_SIZE = struct.calcsize(EVENT_FORMAT)
EV_KEY = 1
KEY_PRESS = 1
SHOW_SECONDS = 1.6

MODIFIERS = {
    29: "Ctrl", 97: "Ctrl",
    56: "Alt", 100: "Alt",
    42: "Shift", 54: "Shift",
    125: "Super", 126: "Super",
}
MODIFIER_ORDER = ["Ctrl", "Alt", "Shift", "Super"]

# Key codes from linux/input-event-codes.h
KEY_NAMES = {
    1: "Esc", 14: "Backspace", 15: "Tab", 28: "Enter", 57: "Space", 99: "PrtSc",
    102: "Home", 103: "Up", 104: "PgUp", 105: "Left", 106: "Right", 107: "End",
    108: "Down", 109: "PgDn", 110: "Insert", 111: "Delete",
    12: "-", 13: "=", 26: "[", 27: "]", 39: ";", 40: "'", 41: "`", 43: "\\",
    51: ",", 52: ".", 53: "/",
}
for number, code in enumerate(range(2, 11), start=1):
    KEY_NAMES[code] = str(number)  # keys 1 to 9
KEY_NAMES[11] = "0"
for code, letter in zip(range(16, 26), "QWERTYUIOP"):
    KEY_NAMES[code] = letter
for code, letter in zip(range(30, 39), "ASDFGHJKL"):
    KEY_NAMES[code] = letter
for code, letter in zip(range(44, 51), "ZXCVBNM"):
    KEY_NAMES[code] = letter
for number, code in enumerate(range(59, 69), start=1):
    KEY_NAMES[code] = "F%d" % number
KEY_NAMES[87] = "F11"
KEY_NAMES[88] = "F12"


def is_available():
    """True if at least one keyboard device can be read by this user."""
    for path in glob.glob("/dev/input/event*"):
        if os.access(path, os.R_OK):
            return True
    return False


class ShortcutTracker:
    """Follows which modifiers are held and turns a key press into text like "Ctrl + Alt + R"."""

    def __init__(self):
        self.held = set()  # key codes of the modifiers held now

    def feed(self, code, value):
        """value: 1 press, 0 release, 2 repeat. Returns the shortcut text, or None."""
        if code in MODIFIERS:
            if value == 0:
                self.held.discard(code)
            else:
                self.held.add(code)
            return None
        if value != KEY_PRESS or code not in KEY_NAMES:
            return None
        names = {MODIFIERS[c] for c in self.held}
        if not names & {"Ctrl", "Alt", "Super"}:
            return None  # plain typing or Shift+letter: never shown
        parts = [name for name in MODIFIER_ORDER if name in names]
        parts.append(KEY_NAMES[code])
        return " + ".join(parts)


class KeyDisplay:
    def __init__(self):
        self.tracker = ShortcutTracker()
        self.text = None
        self.shown_at = 0.0
        self._files = []
        self._watches = []

    def start(self):
        """Open the keyboards. Returns False if the user may not read them."""
        for path in glob.glob("/dev/input/event*"):
            try:
                handle = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except OSError:
                continue
            self._files.append(handle)
            self._watches.append(GLib.io_add_watch(handle, GLib.PRIORITY_DEFAULT, GLib.IO_IN, self._readable))
        return bool(self._files)

    def stop(self):
        for watch in self._watches:
            GLib.source_remove(watch)
        for handle in self._files:
            os.close(handle)
        self._files, self._watches = [], []
        self.tracker = ShortcutTracker()

    def _readable(self, handle, _condition):
        try:
            data = os.read(handle, EVENT_SIZE * 32)
        except OSError:
            return False  # the device went away
        for start in range(0, len(data) - EVENT_SIZE + 1, EVENT_SIZE):
            _sec, _usec, kind, code, value = struct.unpack(EVENT_FORMAT, data[start:start + EVENT_SIZE])
            if kind == EV_KEY:
                self._key(code, value)
        return True

    def _key(self, code, value):
        text = self.tracker.feed(code, value)
        if text:
            self.text = text
            self.shown_at = time.monotonic()

    def current(self):
        """The shortcut to draw now, or None."""
        if self.text and time.monotonic() - self.shown_at < SHOW_SECONDS:
            return self.text
        return None
