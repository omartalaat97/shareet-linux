"""Find the PulseAudio / PipeWire devices to record from."""

import os
import subprocess


def _pactl(*args):
    try:
        return subprocess.run(["pactl", *args], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def snap_blocks_microphone():
    """True when Shareet runs as a snap and its audio-record interface is not connected."""
    if not os.environ.get("SNAP"):
        return False
    try:
        return subprocess.run(["snapctl", "is-connected", "audio-record"], timeout=5).returncode != 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def default_sink_monitor():
    """Source name that carries everything the speakers play (system sound)."""
    sink = _pactl("get-default-sink").strip()
    return sink + ".monitor" if sink else None


def default_microphone():
    name = _pactl("get-default-source").strip()
    return name or None


def list_microphones():
    """Return [(device_name, description)] for real inputs (monitors left out)."""
    microphones = []
    description = None
    name = None
    for line in _pactl("list", "sources").splitlines():
        line = line.strip()
        if line.startswith("Name:"):
            name = line.split(":", 1)[1].strip()
        elif line.startswith("Description:"):
            description = line.split(":", 1)[1].strip()
            if name and not name.endswith(".monitor"):
                microphones.append((name, description))
    return microphones


def microphone_volume_percent(device):
    """Input volume of a microphone as a number like 100, or None if unknown."""
    for word in _pactl("get-source-volume", device).split():
        if word.endswith("%"):
            return int(word[:-1])
    return None
