"""Drawing for soundless mode: the buttons, the drag source marker and the prompt on the overlay canvas, and the dwell fill and the ring on the animation canvas.

SoundlessMode in gaze_grid/soundless.py decides what to show. This file only draws those views on Talon canvases.
"""

from pathlib import Path

from talon import settings
from talon.skia import Image, Paint, Rect

from .gaze_grid.soundless import RING_WIDTH
from .talon_adapter import skia_rect

ICONS_DIR = Path(__file__).parent / "icons"
SMALL_FACE_LIMIT = 64
BUTTON_COLOR = "202020cc"
SELECTED_BUTTON_COLOR = "1f6fd1ee"
DIMMED_COVER_COLOR = "202020aa"
LABEL_COLOR = "ffffffff"
LABEL_TEXT_SIZE = 18
MARKER_COLOR = "1f6fd1ff"
MARKER_RADIUS = 12
PROMPT_TEXT = "Look at your target and hold still"
PROMPT_TEXT_SIZE = 22
RING_COLOR = "1f6fd1ff"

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
    "drag_start": "Drag from",
    "drag_end": "Drag to",
    "back": "Back",
    "cancel": "Cancel",
}

_loaded_faces = {}


def draw_overlay_view(c, view):
    """Draw every button in the view, then the drag source marker and the prompt."""
    for button in view.buttons:
        draw_button(c, button)

    draw_drag_marker(c, view.drag_marker)
    draw_prompt(c, view.prompt)


def draw_animation_view(c, animation):
    """Draw the dwell fill and the ring. Draw nothing when there is no animation."""
    if animation is None:
        return

    draw_fill(c, animation.fill)
    draw_ring(c, animation.ring)


def draw_button(c, button):
    """Draw one button: a dark square, blue when selected, with its face, dimmed when not available."""
    background = SELECTED_BUTTON_COLOR if button.selected else BUTTON_COLOR
    fill_area(c, button.rect, background)
    draw_face_or_label(c, button)
    draw_dimmed_cover(c, button)


def fill_area(c, rect, color):
    """Fill rect with color."""
    paint = c.paint
    paint.color = color
    paint.style = Paint.Style.FILL
    c.draw_rect(skia_rect(rect))


def draw_face_or_label(c, button):
    """Draw the button's face, the icon with its word label, over the whole button.

    When the face file could not be loaded, draw a text label instead.
    """
    image = load_face(button.button_id, face_file_size(button.rect))
    if image is None:
        draw_label(c, button)
        return

    source = Rect(0, 0, image.width, image.height)
    c.draw_image_rect(image, source, skia_rect(button.rect))


def face_file_size(area):
    """Return 128 for buttons up to 64 px wide and 256 for larger buttons, so faces stay sharp on HiDPI screens."""
    if area.width <= SMALL_FACE_LIMIT:
        return 128

    return 256


def load_face(button_id, size):
    """Return the face image for a button, loading the PNG file once. Return None when the file cannot be loaded."""
    key = (button_id, size)
    if key not in _loaded_faces:
        _loaded_faces[key] = read_face_file(ICONS_DIR / f"{button_id}-{size}.png")

    return _loaded_faces[key]


def read_face_file(path):
    """Load a PNG file as a skia image, or return None when loading fails."""
    try:
        return Image.load(str(path))
    except Exception:
        return None


def draw_label(c, button):
    """Draw the button's text label centred in the button."""
    text = LABELS.get(button.button_id, button.button_id)
    draw_centred_text(c, text, LABEL_TEXT_SIZE, button.rect)


def draw_centred_text(c, text, text_size, rect):
    """Draw text in the label color, centred in rect."""
    paint = c.paint
    paint.color = LABEL_COLOR
    paint.style = Paint.Style.FILL
    paint.textsize = text_size
    text_rect = paint.measure_text(text)[1]
    center_x = rect.x + rect.width / 2
    center_y = rect.y + rect.height / 2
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


def draw_prompt(c, area):
    """Draw the prompt that tells the user to look at the target: white text on a dark box."""
    if area is None:
        return

    fill_area(c, area, BUTTON_COLOR)
    draw_centred_text(c, PROMPT_TEXT, PROMPT_TEXT_SIZE, area)


def draw_ring(c, ring):
    """Draw the fixation ring or the action feedback ring as a blue circle outline."""
    if ring is None or ring.radius <= 0:
        return

    paint = c.paint
    paint.color = RING_COLOR
    paint.style = Paint.Style.STROKE
    paint.stroke_width = RING_WIDTH
    c.draw_circle(ring.center[0], ring.center[1], ring.radius)
