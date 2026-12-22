"""Shareet's own microphone level, relative to the system input volume.

While recording, the source volume is set to  system volume x Shareet level.
Example: system 100%, Shareet 50% -> the source runs at 50%. This is done at the
source (PipeWire/Pulse), so it also helps when a hot input would clip: the
sound is made quieter before it is converted, not after.

The system volume is put back when the recording ends. The original value is
also written to a small file, so it is restored even after a crash (the next
start of Shareet reads the file).
"""

import json
import os
import re
import subprocess

from shareet import settings

RESTORE_FILE = os.path.join(settings.CONFIG_DIR, "mic_restore.json")
FULL_SCALE = 65536  # Pulse volume value for 100%
TOLERANCE = 64      # the sound server rounds volumes a little


def _pactl(*args):
    try:
        return subprocess.run(["pactl", *args], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def read_volume(device):
    """Raw volume of each channel, for example [12079, 12079]. Empty if unknown."""
    text = _pactl("get-source-volume", device)
    return [int(raw) for raw in re.findall(r"(\d+)\s*/\s*\d+%", text)]


def write_volume(device, raw_volumes):
    subprocess.run(["pactl", "set-source-volume", device, *[str(v) for v in raw_volumes]],
                   capture_output=True, timeout=5)


def percent(raw_volumes):
    """The loudest channel as a percentage."""
    return round(max(raw_volumes) * 100 / FULL_SCALE) if raw_volumes else None


def effective_percent(system_percent, shareet_level):
    return round(system_percent * shareet_level / 100)


def _close_enough(first, second):
    return len(first) == len(second) and all(abs(a - b) <= TOLERANCE for a, b in zip(first, second))


class MicLevel:
    """Lowers the source volume for one recording and puts it back afterwards."""

    def __init__(self, device, shareet_level):
        self.device = device
        self.shareet_level = shareet_level
        self.original = []  # the system volume before we touched it
        self.applied = []   # what we set
        self.active = False

    def apply(self):
        if self.shareet_level >= 100:
            return  # nothing to change
        self.original = read_volume(self.device)
        if not self.original:
            return
        self.applied = [round(v * self.shareet_level / 100) for v in self.original]
        # Write the restore file first: if we die right after, nothing is lost.
        with open(RESTORE_FILE, "w") as f:
            json.dump({"device": self.device, "original": self.original, "applied": self.applied}, f)
        write_volume(self.device, self.applied)
        self.active = True

    def system_percent(self):
        """The system volume (before our change), for the label next to the slider."""
        return percent(self.original) if self.active else None

    def restore(self):
        if not self.active:
            return
        self.active = False
        _restore(self.device, self.original, self.applied)


def _restore(device, original, applied):
    # If the user moved the system slider while recording, keep their value.
    if _close_enough(read_volume(device), applied):
        write_volume(device, original)
    if os.path.exists(RESTORE_FILE):
        os.remove(RESTORE_FILE)


def restore_after_crash():
    """Called at start-up: if a recording died before it could restore the volume, do it now."""
    try:
        with open(RESTORE_FILE) as f:
            saved = json.load(f)
    except (OSError, ValueError):
        return False
    _restore(saved["device"], saved["original"], saved["applied"])
    return True
