"""Cut a recording or turn it into a GIF. Both use the ffmpeg program.

GStreamer cannot do these two jobs well (its MP4 writer breaks when the input is
cut, and it has no GIF encoder), so ffmpeg is needed for them. The rest of the
app works without it.
"""

import os
import shutil
import subprocess

GIF_WIDTH = 480
GIF_FPS = 10

# The Flatpak puts ffmpeg in /app/bin, which is on PATH. The other folders are
# common places for a program the user installed by hand.
EXTRA_FOLDERS = ["~/bin", "~/.local/bin"]


def find_ffmpeg():
    """Full path of ffmpeg, or None."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    for folder in EXTRA_FOLDERS:
        candidate = os.path.join(os.path.expanduser(folder), "ffmpeg")
        if os.access(candidate, os.X_OK):
            return candidate
    return None


def _run(arguments):
    """Run ffmpeg. Returns an error text, or None when it worked."""
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        return "ffmpeg is not installed."
    result = subprocess.run([ffmpeg, "-y", "-loglevel", "error"] + arguments,
                            capture_output=True, text=True)
    if result.returncode != 0:
        return result.stderr.strip() or "ffmpeg failed."
    return None


def trim(source, target, start_seconds, end_seconds):
    """Copy the part from start to end into target, without re-encoding (fast, no quality loss).

    Without re-encoding, the cut can only begin at a key frame. A recording has
    one about every 2 seconds, so the start can be up to that much earlier.
    """
    return _run(["-ss", "%.3f" % start_seconds, "-i", source,
                 "-t", "%.3f" % (end_seconds - start_seconds),
                 "-c", "copy", "-avoid_negative_ts", "make_zero", target])


def make_gif(source, target, start_seconds=0.0, end_seconds=None):
    """Make a GIF (480 px wide, 10 pictures a second) with a good colour palette."""
    arguments = ["-ss", "%.3f" % start_seconds]
    if end_seconds is not None:
        arguments += ["-t", "%.3f" % (end_seconds - start_seconds)]
    picture = ("fps=%d,scale=%d:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse"
               % (GIF_FPS, GIF_WIDTH))
    return _run(arguments + ["-i", source, "-vf", picture, "-loop", "0", target])


def free_name(path):
    """A file name that does not exist yet: 'x (trimmed).mp4', 'x (trimmed 2).mp4', ..."""
    base, extension = os.path.splitext(path)
    candidate = path
    number = 1
    while os.path.exists(candidate):
        number += 1
        candidate = "%s %d%s" % (base, number, extension)
    return candidate
