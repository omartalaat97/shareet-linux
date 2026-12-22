"""Compare the voice chains on a controlled sound: a voice with steady noise and a second
person talking in the background. No microphone needed.

Input (made with ffmpeg from two text-to-speech clips): 0-4 s only noise (and maybe a background
talker), from 4 s the voice joins. We measure the level of the first part (should go to silence)
and of the voice part (should stay loud).
Usage: python3 tests/voice_offline.py voice.wav talker.wav"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst

from shareet import voice

Gst.init(None)
FFMPEG = os.path.expanduser("~/bin/ffmpeg")
voice_wav, talker_wav = sys.argv[1], sys.argv[2]
mix = "/tmp/shareet_voice_mix.wav"


def make_mix(talker_db):
    """Voice from 4 s, steady pink noise, and a person talking quietly in the background."""
    subprocess.run([
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", voice_wav, "-i", talker_wav,
        "-f", "lavfi", "-i", "anoisesrc=color=pink:amplitude=0.03:sample_rate=48000:duration=12",
        "-filter_complex",
        "[0]atrim=0:8,adelay=4000,volume=-14dB[v];"
        "[1]aloop=loop=2:size=500000,atrim=0:12,volume=%ddB[t];"
        "[v][t][2]amix=inputs=3:duration=first:normalize=0,aformat=sample_rates=48000:channel_layouts=mono"
        % talker_db, "-t", "12", mix], check=True)


def level(path, start, length):
    report = subprocess.run([FFMPEG, "-hide_banner", "-ss", str(start), "-t", str(length), "-i", path,
                             "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float([l for l in report.splitlines() if "mean_volume" in l][0].split(":")[1].split()[0])


def run_chain(name, chain):
    out = "/tmp/shareet_voice_%s.wav" % name
    description = ("filesrc location=%s ! wavparse ! audioconvert ! audioresample %s"
                   "! audioconvert ! wavenc ! filesink location=%s" % (mix, chain, out))
    pipeline = Gst.parse_launch(description)
    pipeline.set_state(Gst.State.PLAYING)
    pipeline.get_bus().timed_pop_filtered(60 * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR)
    pipeline.set_state(Gst.State.NULL)
    return out


chains = {"input": None, "basic": voice.BASIC_CHAIN}
if voice.has_rnnoise():
    chains["strong"] = voice.STRONG_CHAIN
for title, talker_db in (("steady noise only", -90), ("steady noise + a person talking nearby", -24)):
    make_mix(talker_db)
    print("==", title)
    print("%-8s %-22s %-18s %s" % ("chain", "before voice (dB)", "voice part (dB)", "gap (dB, bigger is cleaner)"))
    for name, chain in chains.items():
        path = mix if chain is None else run_chain(name, chain)
        noise, speech = level(path, 0.5, 3), level(path, 5, 5)
        print("%-8s %-22.1f %-18.1f %.1f" % (name, noise, speech, speech - noise))
