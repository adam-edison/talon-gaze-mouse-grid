from talon import Module, settings
from talon.skia import Paint, Rect

from .gaze_grid.controller import GazeMouseGrid
from .gaze_grid.geometry import cell_at, cell_rect
from .talon_adapter import TalonAdapter, skia_rect

mod = Module()
mod.mode(
    "gaze_mouse_grid",
    desc="Gaze mouse grid is active — parrot sounds control the grid",
)

mod.setting(
    "gaze_grid_size",
    type=int,
    default=6,
    desc="Grid subdivision count (NxN cells)",
)
mod.setting(
    "gaze_grid_initial_narrow_factor",
    type=int,
    default=2,
    desc="How much the initial gaze-based narrow zooms in (2 = half screen)",
)
mod.setting(
    "gaze_grid_narrow_padding",
    type=int,
    default=1,
    desc="Cells of padding around the selected cell when narrowing (1 = 3x3 region)",
)
mod.setting(
    "gaze_grid_settle_delay",
    type=str,
    default="200ms",
    desc="Delay for eye tracker to update cursor position before reading gaze",
)
mod.setting(
    "gaze_grid_line_color",
    type=str,
    default="ff0000ff",
    desc="Grid line color in RRGGBBAA hex format",
)
mod.setting(
    "gaze_grid_hint_color",
    type=str,
    default="ff000044",
    desc="Hint highlight color in RRGGBBAA hex format",
)
mod.setting(
    "gaze_grid_line_width",
    type=int,
    default=1,
    desc="Grid line stroke width in pixels",
)
mod.setting(
    "gaze_grid_display_ratio",
    type=float,
    default=0.5,
    desc="Fraction of screen used for the drawn grid (0.5 = half screen)",
)
mod.setting(
    "gaze_grid_debug_capture",
    type=bool,
    default=False,
    desc="Save each grid screenshot, a matching full-screen screenshot, and the capture rect to ~/.talon/gaze_grid_debug",
)


def draw_grid(c):
    """Draw the centered grid with screenshot background and hint highlight."""
    draw_rect = gaze_grid.calc_draw_rect()

    draw_screenshot(c, draw_rect)
    draw_hint_highlight(c, draw_rect)
    draw_grid_lines(c, draw_rect)


def draw_screenshot(c, draw_rect):
    """Draw the captured screenshot as the grid background."""
    image = gaze_grid.image
    if not image:
        return

    source = Rect(0, 0, image.width, image.height)
    c.draw_image_rect(image, source, skia_rect(draw_rect))


def draw_hint_highlight(c, draw_rect):
    """Draw a faint highlight on the grid cell that holds the hint position."""
    if gaze_grid.hint_pos is None:
        return

    grid_size = settings.get("user.gaze_grid_size")
    cell = cell_at(gaze_grid.rect, grid_size, *gaze_grid.hint_pos)
    highlight = cell_rect(draw_rect, grid_size, cell)

    paint = c.paint
    paint.color = settings.get("user.gaze_grid_hint_color")
    paint.style = Paint.Style.FILL
    c.draw_rect(skia_rect(highlight))


def draw_grid_lines(c, draw_rect):
    """Draw grid lines over the draw rect."""
    grid_size = settings.get("user.gaze_grid_size")

    paint = c.paint
    paint.color = settings.get("user.gaze_grid_line_color")
    paint.stroke_width = settings.get("user.gaze_grid_line_width")
    paint.style = Paint.Style.STROKE

    x, y, w, h = draw_rect.x, draw_rect.y, draw_rect.width, draw_rect.height

    for i in range(1, grid_size):
        c.draw_line(x + i * w / grid_size, y, x + i * w / grid_size, y + h)
        c.draw_line(x, y + i * h / grid_size, x + w, y + i * h / grid_size)


gaze_grid = GazeMouseGrid(TalonAdapter(draw_grid))


@mod.action_class
class GazeGridActions:
    def gaze_grid_activate():
        """Show the gaze mouse grid"""
        gaze_grid.activate()

    def gaze_grid_close():
        """Close the gaze mouse grid"""
        gaze_grid.deactivate()

    def gaze_grid_toggle():
        """Toggle the gaze mouse grid open/closed"""
        gaze_grid.toggle()

    def gaze_grid_narrow_at_cursor():
        """Select the grid cell under the cursor"""
        gaze_grid.narrow_at_cursor()

    def gaze_grid_click():
        """Click at the target location and close the grid"""
        gaze_grid.click()
