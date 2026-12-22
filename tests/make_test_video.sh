#!/bin/bash
# Makes the 12 s test video used by media_check.py (key frame every 2 s, with sound).
ffmpeg=$(command -v ffmpeg || echo ~/bin/ffmpeg)
"$ffmpeg" -y -loglevel error -f lavfi -i "testsrc=size=640x360:rate=30:duration=12" \
    -f lavfi -i "sine=frequency=440:duration=12" \
    -c:v libx264 -g 60 -pix_fmt yuv420p -c:a aac -shortest /tmp/shareet_media_test.mp4
