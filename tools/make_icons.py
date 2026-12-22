"""Render the logo SVG to PNG sizes and install the icon files into the hicolor theme."""
import os
import shutil

import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf

APP_ID = "io.github.shareet"
SIZES = [16, 22, 24, 32, 48, 64, 128, 256, 512]
HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "..", "data", "icons")
THEME = os.path.join(os.path.expanduser("~"), ".local", "share", "icons", "hicolor")


def install(src, folder, name):
    target_dir = os.path.join(THEME, folder, "apps")
    os.makedirs(target_dir, exist_ok=True)
    shutil.copy(src, os.path.join(target_dir, name))


def main():
    svg = os.path.join(SOURCE, APP_ID + ".svg")
    for size in SIZES:
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_size(svg, size, size)
        png = os.path.join(THEME, "%dx%d" % (size, size), "apps", APP_ID + ".png")
        os.makedirs(os.path.dirname(png), exist_ok=True)
        pixbuf.savev(png, "png", [], [])
    install(svg, "scalable", APP_ID + ".svg")
    install(os.path.join(SOURCE, APP_ID + "-symbolic.svg"), "symbolic", APP_ID + "-symbolic.svg")
    print("Icons installed in", THEME)


main()
