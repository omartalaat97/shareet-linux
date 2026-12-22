"""Watch the microphone level while no recording runs (for the live meter in the bar).

The microphone is only opened while this runs, so the "microphone in use" mark of
the desktop shows only while the meter is visible.
"""

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst

Gst.init(None)

LOWEST_DB = -60.0  # the meter is empty at this level


def db_to_fraction(db):
    """Map a level in dB to 0..1 for drawing the meter."""
    if db <= LOWEST_DB:
        return 0.0
    if db >= 0:
        return 1.0
    return 1.0 - db / LOWEST_DB


class MicMeter:
    def __init__(self, device, on_level, source=None):
        """device: PulseAudio source name. on_level(db) is called about 10 times a second.

        source: GStreamer text for the input; a test can pass audiotestsrc.
        """
        self.device = device
        self.on_level = on_level
        self.source = source or 'pulsesrc device="%s"' % device
        self._pipeline = None

    def start(self):
        text = "%s ! audioconvert ! level post-messages=true interval=100000000 ! fakesink sync=false" % self.source
        self._pipeline = Gst.parse_launch(text)
        bus = self._pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self._on_message)
        self._pipeline.set_state(Gst.State.PLAYING)

    def stop(self):
        if self._pipeline:
            self._pipeline.get_bus().remove_signal_watch()
            self._pipeline.set_state(Gst.State.NULL)
            self._pipeline = None

    def _on_message(self, _bus, message):
        if message.type == Gst.MessageType.ELEMENT:
            structure = message.get_structure()
            if structure.get_name() == "level":
                self.on_level(max(structure.get_value("peak")))
        elif message.type == Gst.MessageType.ERROR:
            self.stop()  # the device is gone: the meter just stays still
