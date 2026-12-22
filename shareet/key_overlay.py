"""Draws the pressed shortcut as a pill at the bottom of each video frame (GStreamer cairooverlay)."""

import math

import cairo


class KeyOverlay:
    def __init__(self, key_display):
        self.key_display = key_display  # anything with current() -> text or None
        self.width = 0
        self.height = 0

    def connect(self, overlay_element):
        overlay_element.connect("caps-changed", self._caps_changed)
        overlay_element.connect("draw", self._draw)

    def _caps_changed(self, _overlay, caps):
        structure = caps.get_structure(0)
        self.width = structure.get_value("width")
        self.height = structure.get_value("height")

    def _draw(self, _overlay, cr, _timestamp, _duration):
        text = self.key_display.current()
        if not text:
            return
        font_size = self.height / 22
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(font_size)
        extents = cr.text_extents(text)
        pad_x, pad_y = font_size * 0.8, font_size * 0.45
        box_width = extents.width + 2 * pad_x
        box_height = font_size + 2 * pad_y
        x = (self.width - box_width) / 2
        y = self.height - box_height - self.height * 0.05

        radius = box_height / 2
        cr.new_sub_path()
        cr.arc(x + radius, y + radius, radius, math.pi / 2, 3 * math.pi / 2)
        cr.arc(x + box_width - radius, y + radius, radius, -math.pi / 2, math.pi / 2)
        cr.close_path()
        cr.set_source_rgba(0.09, 0.1, 0.12, 0.85)
        cr.fill()

        cr.set_source_rgb(1, 1, 1)
        cr.move_to(x + pad_x - extents.x_bearing, y + pad_y + font_size * 0.8)
        cr.show_text(text)
