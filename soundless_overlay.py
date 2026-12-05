"""Drawing for the soundless mode overlay: the launch button, the toolbar, the dwell fill and the drag source marker.

SoundlessMode in gaze_grid/soundless.py decides what to show. This file only draws that view on a Talon canvas.
"""

from pathlib import Path

from talon import settings
from talon.skia import Image, Paint, Rect

from .gaze_grid.layout import icon_rect
from .talon_adapter import skia_rect

ICONS_DIR = Path(__file__).parent / "icons"
ICON_SHARE = 0.6
SMALL_ICON_LIMIT = 32
BUTTON_COLOR = "202020cc"
SELECTED_BUTTON_COLOR = "1f6fd1ee"
DIMMED_COVER_COLOR = "202020aa"
LABEL_COLOR = "ffffffff"
LABEL_TEXT_SIZE = 18
MARKER_COLOR = "1f6fd1ff"
MARKER_RADIUS = 12

LABELS = {
    "launch": "Start",
    "zoom": "Zoom",
    "left": "Left",
    "right": "Right",
    "middle": "Middle",
    "double": "Double",
    "triple": "Triple",
    "cmd": "Cmd",
    "shift": "Shift",
    "ctrl": "Ctrl",
    "drag_start": "Grab",
    "drag_end": "Drop",
    "back": "Back",
    "cancel": "Cancel",
}

_loaded_icons = {}


def draw_overlay_view(c, view):
    """Draw every button in the view, then the dwell fill, then the drag source marker."""
    for button in view.buttons:
        draw_button(c, button)

    draw_fill(c, view.fill)
    draw_drag_marker(c, view.drag_marker)


def draw_button(c, button):
    """Draw one button: a dark square, blue when selected, with its icon, dimmed when not available."""
    background = SELECTED_BUTTON_COLOR if button.selected else BUTTON_COLOR
    fill_area(c, button.rect, background)
    draw_icon_or_label(c, button)
    draw_dimmed_cover(c, button)


def fill_area(c, rect, color):
    """Fill rect with color."""
    paint = c.paint
    paint.color = color
    paint.style = Paint.Style.FILL
    c.draw_rect(skia_rect(rect))


def draw_icon_or_label(c, button):
    """Draw the button's icon. When the icon file could not be loaded, draw a text label instead."""
    area = icon_rect(button.rect, ICON_SHARE)
    image = load_icon(button.button_id, icon_file_size(area))
    if image is None:
        draw_label(c, button)
        return

    source = Rect(0, 0, image.width, image.height)
    c.draw_image_rect(image, source, skia_rect(area))


def icon_file_size(area):
    """Return 64 for small icons and 128 for larger icons, so icons stay sharp on HiDPI screens."""
    if area.width <= SMALL_ICON_LIMIT:
        return 64

    return 128


def load_icon(button_id, size):
    """Return the icon image for a button, loading the PNG file once. Return None when the file cannot be loaded."""
    key = (button_id, size)
    if key not in _loaded_icons:
        _loaded_icons[key] = read_icon_file(ICONS_DIR / f"{button_id}-{size}.png")

    return _loaded_icons[key]


def read_icon_file(path):
    """Load a PNG file as a skia image, or return None when loading fails."""
    try:
        return Image.from_file(str(path))
    except Exception:
        return None


def draw_label(c, button):
    """Draw the button's text label centred in the button."""
    text = LABELS.get(button.button_id, button.button_id)
    paint = c.paint
    paint.color = LABEL_COLOR
    paint.style = Paint.Style.FILL
    paint.textsize = LABEL_TEXT_SIZE
    text_rect = paint.measure_text(text)[1]
    center_x = button.rect.x + button.rect.width / 2
    center_y = button.rect.y + button.rect.height / 2
    c.draw_text(text, center_x - text_rect.center.x, center_y - text_rect.center.y)


def draw_dimmed_cover(c, button):
    """Cover a button that is not available yet with a translucent dark square."""
    if not button.dimmed:
        return

    fill_area(c, button.rect, DIMMED_COVER_COLOR)


def draw_fill(c, fill):
    """Draw the dwell fill in the fill color setting."""
    if fill is None:
        return

    fill_area(c, fill, settings.get("user.gaze_grid_dwell_fill_color"))


def draw_drag_marker(c, point):
    """Draw a dot at the marked drag source."""
    if point is None:
        return

    paint = c.paint
    paint.color = MARKER_COLOR
    paint.style = Paint.Style.FILL
    c.draw_circle(point[0], point[1], MARKER_RADIUS)
