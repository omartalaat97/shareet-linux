"""The result card on a test video: picture, length, trim and GIF buttons. Saves /tmp/shareet_card.png"""
import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shareet  # noqa: F401
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from shareet import i18n
from shareet.result_card import ResultCard

work = "/tmp/shareet_card_test"
shutil.rmtree(work, ignore_errors=True)
os.makedirs(work)
path = work + "/Recording test.mp4"
shutil.copy("/tmp/shareet_media_test.mp4", path)  # a copy: the real videos are never touched


def pump(seconds):
    loop = GLib.MainLoop()
    GLib.timeout_add(int(seconds * 1000), loop.quit)
    loop.run()


for language in ("en", "ar"):
    i18n.set_language(language)
    direction = Gtk.TextDirection.RTL if language == "ar" else Gtk.TextDirection.LTR
    Gtk.Widget.set_default_direction(direction)
    card = ResultCard(path)
    offscreen = Gtk.OffscreenWindow()
    box = card.get_child()
    card.remove(box)
    offscreen.add(box)
    offscreen.show_all()
    for _ in range(40):  # the picture loads in a thread
        pump(0.25)
        if card.seconds:
            break
    print(language, "length:", card.length_label.get_text(), "end spin:", card.end_spin.get_value())
    if language == "en":
        card.start_spin.set_value(3.5)
        card.end_spin.set_value(9)
        card._trim()
        pump(3)
        print("after trim:", card.status_label.get_text())
        card._gif()
        pump(4)
        print("after gif:", card.status_label.get_text())
        card._copy_path()
        print("clipboard status:", card.status_label.get_text())
    offscreen.get_pixbuf().savev("/tmp/shareet_card_%s.png" % language, "png", [], [])
print(sorted(os.listdir(work)))
