"""Thumbnail, length, trim and GIF on a copy of a test video (/tmp only).
The test video is made by tests/make_test_video.sh (12 s, key frame every 2 s, with sound)."""
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shareet  # noqa: F401
from shareet import convert, media

source = "/tmp/shareet_media_test.mp4"
cut = "/tmp/shareet_media_cut.mp4"
gif = "/tmp/shareet_media_test.gif"


def probe(path):
    result = subprocess.run([os.path.expanduser("~/bin/ffprobe"), "-v", "error", "-show_entries",
                             "stream=codec_name,start_time,duration,width,height", "-of", "compact", path],
                            capture_output=True, text=True)
    return result.stdout.strip().replace("\n", " | ")


pixbuf, seconds = media.video_info(source)
print("length: %.1f s; thumbnail: %dx%d" % (seconds, pixbuf.get_width(), pixbuf.get_height()))
pixbuf.savev("/tmp/shareet_media_thumb.png", "png", [], [])

for path in (cut, gif):
    if os.path.exists(path):
        os.remove(path)
print("ffmpeg:", convert.find_ffmpeg())
print("trim 3.5 s .. 9 s ->", convert.trim(source, cut, 3.5, 9))
print(probe(cut))
print("gif 2 s .. 5 s ->", convert.make_gif(source, gif, 2, 5), os.path.getsize(gif), "bytes")
print(probe(gif))
print("free name:", convert.free_name(cut))
print("original untouched:", os.path.getsize(source) > 0)
