"""Record a PipeWire video stream (plus sound) into an MP4 file with GStreamer."""

import threading
import time

import gi

gi.require_version("Gst", "1.0")
from gi.repository import GLib, Gst

from shareet import encoders, voice
from shareet.key_overlay import KeyOverlay

Gst.init(None)


# Measures the microphone only. Its name tells it apart from the level of the mix.
MIC_METER = "! level name=miclevel post-messages=true interval=100000000 "


def make_even(number):
    return int(number) // 2 * 2


class Recorder:
    """One recording. Call start(), then pause()/resume(), then stop().

    video_source  GStreamer text for the video input, for example
                  "pipewiresrc fd=12 path=45" (a test can use videotestsrc).
    system_sound  PulseAudio source for system sound, or None.
    microphone    PulseAudio source for the microphone, or None.
    crop          None, or (x, y, width, height) in logical pixels, plus the
                  logical size of the whole stream: ((x, y, w, h), (w, h)).
    mic_cleanup   GStreamer text that cleans the microphone (see voice.py), or "" for none.
    key_display   None, or an object with current() that gives the shortcut text to draw.
    window_size   None, or (width, height): scale the video to a fixed size.
                  A window can be resized while recording; the encoder cannot.
    """

    def __init__(self, path, video_source, fps, quality, encoder, system_sound=None,
                 microphone=None, crop=None, window_size=None, mic_cleanup=None, key_display=None,
                 system_level=100):
        self.path = path
        self.video_source = video_source
        self.fps = fps
        self.quality = quality
        self.encoder = encoder
        self.system_sound = system_sound
        self.system_level = system_level  # percent of the system sound that is recorded
        self.microphone = microphone
        self.crop = crop
        self.window_size = window_size
        self.key_display = key_display
        # None: the best chain we have. "": no clean-up (used by tests).
        self.mic_cleanup = voice.best_chain() if mic_cleanup is None else mic_cleanup
        self.on_finished = None  # called with the file path after a clean stop
        self.on_error = None     # called with a message if GStreamer fails
        self.on_mic_level = None  # called with the microphone peak (dB) about 10 times a second
        self.paused = False
        self._paused_total = 0.0   # seconds cut out of the video by pauses so far
        self._paused_since = None
        self.loudest_db = -200.0  # loudest sound heard so far (peak, in dB)
        self._pipeline = None
        self._stop_timeout = None
        self._nudge_timeout = None

    @property
    def heard_nothing(self):
        """True if sound was requested but only silence arrived."""
        wants_sound = bool(self.system_sound or self.microphone)
        return wants_sound and self.loudest_db < -80

    # --- building the pipeline -------------------------------------------

    def _video_part(self):
        parts = [
            self.video_source,
            # The screen sends a frame only when something changes. videorate
            # repeats frames so the video has a steady frame rate.
            "videorate",
            "video/x-raw,framerate=%d/1" % self.fps,
            "queue max-size-buffers=8 leaky=downstream",
            "videoconvert",
        ]
        if self.key_display:
            # Drawn before the crop, so the position fits the whole screen picture.
            parts += ["cairooverlay name=keys", "videoconvert"]
        parts.append("videocrop name=crop")
        if self.window_size:
            width, height = self.window_size
            parts.append("videoscale add-borders=true")
            parts.append("video/x-raw,width=%d,height=%d" % (make_even(width), make_even(height)))
        parts += [
            "videoconvert",
            "identity name=videogate",  # pause drops frames here
            "video/x-raw,format=%s" % encoders.input_format(self.encoder),
            encoders.encoder_description(self.encoder, self.quality, self.fps),
            "h264parse",
            "queue",
            "mux.",
        ]
        return " ! ".join(parts)

    def _audio_part(self):
        devices = [d for d in (self.system_sound, self.microphone) if d]
        if not devices:
            return ""
        text = (
            "audiomixer name=mix ! audioconvert ! audioresample "
            "! audio/x-raw,rate=48000,channels=2 "
            "! identity name=audiogate "  # pause drops sound here
            # "level" only measures the volume, so we can tell if nothing was heard.
            "! level post-messages=true interval=500000000 "
            "! avenc_aac bitrate=160000 "
            "! aacparse ! queue ! mux. "
        )
        if self.system_sound:
            text += self._source_text(self.system_sound, self._system_volume())
        if self.microphone:
            # The meter sits after the clean-up, so it shows what is really recorded.
            text += self._source_text(self.microphone, self.mic_cleanup, MIC_METER)
        return text

    def _system_volume(self):
        """A volume step for the system sound, or nothing at 100%."""
        if self.system_level >= 100:
            return ""
        return "! volume volume=%.2f " % (max(0, self.system_level) / 100)

    @staticmethod
    def _source_text(device, cleanup, meter=""):
        """One PulseAudio source, with an optional clean-up chain, into the mixer."""
        return (
            'pulsesrc device="%s" %s'
            "! audioconvert ! audioresample ! audio/x-raw,rate=48000,channels=2 "
            "%s! queue ! mix. " % (device, cleanup, meter)
        )

    def _description(self):
        return "mp4mux name=mux ! filesink location=\"%s\" %s %s" % (
            self.path, self._video_part(), self._audio_part())

    # --- cropping to an area -------------------------------------------

    def _watch_crop_caps(self):
        """Set the crop when the real frame size is known.

        The area is picked in logical pixels, but the frames can be bigger
        (for example on a screen scaled to 200%), so we scale the numbers.
        """
        if not self.crop:
            return
        crop_element = self._pipeline.get_by_name("crop")
        pad = crop_element.get_static_pad("sink")

        def on_event(pad, info):
            event = info.get_event()
            if event.type == Gst.EventType.CAPS:
                structure = event.parse_caps().get_structure(0)
                self._apply_crop(crop_element, structure.get_value("width"),
                                 structure.get_value("height"))
            return Gst.PadProbeReturn.OK

        pad.add_probe(Gst.PadProbeType.EVENT_DOWNSTREAM, on_event)

    def _apply_crop(self, crop_element, frame_width, frame_height):
        (x, y, width, height), (logical_width, logical_height) = self.crop
        scale_x = frame_width / logical_width
        scale_y = frame_height / logical_height
        left = make_even(x * scale_x)
        top = make_even(y * scale_y)
        wanted_width = make_even(width * scale_x)
        wanted_height = make_even(height * scale_y)
        crop_element.set_property("left", left)
        crop_element.set_property("top", top)
        crop_element.set_property("right", max(0, frame_width - left - wanted_width))
        crop_element.set_property("bottom", max(0, frame_height - top - wanted_height))

    # --- control ---------------------------------------------------------

    def start(self):
        print("Recording pipeline:", self._description())
        self._pipeline = Gst.parse_launch(self._description())
        self._watch_crop_caps()
        self._watch_pause_gates()
        if self.key_display:
            KeyOverlay(self.key_display).connect(self._pipeline.get_by_name("keys"))
        bus = self._pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self._on_message)
        self._pipeline.set_state(Gst.State.PLAYING)

    def pause(self):
        """Pause by dropping frames and sound. The pipeline keeps running: pausing the
        real PipeWire source (state PAUSED) hangs the app when the recording is stopped."""
        self._paused_since = time.monotonic()
        self.paused = True

    def resume(self):
        self._paused_total += time.monotonic() - self._paused_since
        self._paused_since = None
        self.paused = False

    def _watch_pause_gates(self):
        for name in ("videogate", "audiogate"):
            gate = self._pipeline.get_by_name(name)
            if gate:
                gate.get_static_pad("src").add_probe(Gst.PadProbeType.BUFFER, self._gate)

    def _gate(self, _pad, info):
        """Drop buffers while paused; after a pause, move the time stamps back so the video has no gap."""
        if self.paused:
            return Gst.PadProbeReturn.DROP
        if self._paused_total:
            buffer = info.get_buffer()
            shift = int(self._paused_total * Gst.SECOND)
            if buffer.pts != Gst.CLOCK_TIME_NONE:
                buffer.pts -= shift
            if buffer.dts != Gst.CLOCK_TIME_NONE:
                buffer.dts -= shift
        return Gst.PadProbeReturn.OK

    def stop(self):
        """Ask the pipeline to finish. on_finished is called when the file is closed."""
        if self.paused:
            self.resume()
        self._pipeline.send_event(Gst.Event.new_eos())
        # If a source does not pass the EOS on, push it into the chains ourselves.
        self._nudge_timeout = GLib.timeout_add_seconds(2, self._nudge_eos)
        # If it still does not finish, give up after a few seconds.
        self._stop_timeout = GLib.timeout_add_seconds(8, self._force_stop)

    def _nudge_eos(self):
        self._nudge_timeout = None
        if self._pipeline:
            print("Stop: no EOS after 2 s, sending it into the chains")
            for name in ("videogate", "audiogate"):
                gate = self._pipeline.get_by_name(name)
                if gate:
                    gate.get_static_pad("sink").send_event(Gst.Event.new_eos())
        return False

    def _force_stop(self):
        print("Stop: the pipeline did not finish in 8 s, closing it")
        pipeline = self._pipeline
        self._stop_timeout = None
        self._pipeline = None
        if pipeline:
            # A stuck element can block set_state: do it away from the window thread.
            threading.Thread(target=pipeline.set_state, args=(Gst.State.NULL,), daemon=True).start()
        if self.on_error:
            self.on_error("The recording did not close cleanly.")
        return False

    def _close(self):
        for timer in ("_stop_timeout", "_nudge_timeout"):
            if getattr(self, timer):
                GLib.source_remove(getattr(self, timer))
                setattr(self, timer, None)
        if self._pipeline:
            self._pipeline.get_bus().remove_signal_watch()
            self._pipeline.set_state(Gst.State.NULL)
            self._pipeline = None

    def _on_message(self, bus, message):
        if message.type == Gst.MessageType.EOS:
            self._close()
            if self.on_finished:
                self.on_finished(self.path)
        elif message.type == Gst.MessageType.ELEMENT:
            structure = message.get_structure()
            if structure.get_name() != "level":
                return
            peak = max(structure.get_value("peak"))
            if message.src.get_name() == "miclevel":
                if self.on_mic_level:
                    self.on_mic_level(peak)
            else:
                self.loudest_db = max(self.loudest_db, peak)
        elif message.type == Gst.MessageType.ERROR:
            error, _debug = message.parse_error()
            self._close()
            if self.on_error:
                self.on_error(error.message)
