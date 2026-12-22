"""Voice clean-up for the microphone: GStreamer text for the processing chain.

Two chains, best first:

  strong  RNNoise (a small neural network that tells voice from noise), then
          WebRTC audio processing for level. Needs the RNNoise LADSPA plugin,
          see tools/install_rnnoise.sh. It is built from source, no sudo needed.
  basic   WebRTC audio processing alone (ships with GStreamer "plugins-bad").
          Removes steady noise (fans, hiss) but lets background sounds through.

Both chains work on mono audio at 48 kHz and return to the pipeline as text.
"""


import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst

Gst.init(None)

RNNOISE_ELEMENT = "ladspa-librnnoise-ladspa-so-noise-suppressor-mono"

# Steps shared by both chains.
_TO_MONO = ("! audioconvert ! audioresample "
            "! audio/x-raw,format=F32LE,rate=48000,channels=1 ")
_HIGH_PASS = "! audiocheblimit mode=high-pass cutoff=90 poles=4 "  # cuts rumble and desk thumps
_TO_S16 = "! audioconvert ! audio/x-raw,format=S16LE "
_TO_F32 = "! audioconvert ! audio/x-raw,format=F32LE "

# Level control: automatic gain lifts a quiet voice, the limiter stops clipping.
_LEVEL = ("! webrtcdsp echo-cancel=false high-pass-filter=false noise-suppression=true "
          "noise-suppression-level=%s gain-control=true compression-gain-db=30 "
          "target-level-dbfs=3 limiter=true ")

# RNNoise comes after the level control, because it hears a voice better at a
# normal level than at the low level of a quiet microphone. Sound that is not
# voice is muted. The threshold is how sure it must be that it hears a voice (in
# percent); the grace period keeps the end of each word.
_RNNOISE = ("! " + RNNOISE_ELEMENT +
            " vad-threshold=70 vad-grace-period=200 retroactive-vad-grace=0 ")

BASIC_CHAIN = _TO_MONO + _HIGH_PASS + _TO_S16 + (_LEVEL % "very-high")
STRONG_CHAIN = _TO_MONO + _HIGH_PASS + _TO_S16 + (_LEVEL % "moderate") + _TO_F32 + _RNNOISE


def has_rnnoise():
    return Gst.ElementFactory.find(RNNOISE_ELEMENT) is not None


def has_webrtcdsp():
    return Gst.ElementFactory.find("webrtcdsp") is not None


def best_chain():
    if not has_webrtcdsp():
        # Some distributions ship no webrtcdsp (Ubuntu 24.04): without this the microphone
        # fails with 'no element "webrtcdsp"'. Keep the high-pass filter and RNNoise,
        # go without WebRTC noise suppression and automatic gain.
        return _TO_MONO + _HIGH_PASS + (_TO_F32 + _RNNOISE if has_rnnoise() else "")
    return STRONG_CHAIN if has_rnnoise() else BASIC_CHAIN
