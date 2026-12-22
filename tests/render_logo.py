"""Draw the logo at several sizes on a light and a dark background: /tmp/shareet_logo_preview.png"""
import cairo
import gi
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf

SIZES = [16, 24, 32, 48, 64, 128]
SVG = "data/icons/io.github.shareet.svg"
SYMBOLIC = "data/icons/io.github.shareet-symbolic.svg"

width = sum(SIZES) + 20 * (len(SIZES) + 1)
surface = cairo.ImageSurface(cairo.FORMAT_RGB24, width, 360)
cr = cairo.Context(surface)
for row, (background, y) in enumerate([((1, 1, 1), 0), ((0.17, 0.17, 0.17), 180)]):
    cr.set_source_rgb(*background)
    cr.rectangle(0, y, width, 180)
    cr.fill()
    x = 20
    for size in SIZES:
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_size(SVG, size, size)
        Gdk.cairo_set_source_pixbuf(cr, pixbuf, x, y + 20)
        cr.paint()
        x += size + 20
    # symbolic icon, painted in the theme text colour
    pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_size(SYMBOLIC, 32, 32)
    Gdk.cairo_set_source_pixbuf(cr, pixbuf, 20, y + 150 - 32)
    cr.paint()
surface.write_to_png("/tmp/shareet_logo_preview.png")
print("ok")
