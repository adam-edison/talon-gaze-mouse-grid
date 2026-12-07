from talon import Module, app, cron, settings
from talon.skia import Paint, Rect

from .gaze_grid.controller import GazeMouseGrid
from .gaze_grid.frame_timing import frame_timing
from .gaze_grid.geometry import cell_at, cell_rect
from .gaze_grid.soundless import SoundlessMode
from .soundless_overlay import draw_animation_view, draw_overlay_view
from .talon_adapter import TalonAdapter, skia_rect

SETTING_CHECK_INTERVAL = "500ms"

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
mod.setting(
    "gaze_grid_debug_timing",
    type=bool,
    default=False,
    desc="While soundless mode runs, print frame, draw and Talon call timings to talon.log every 2 seconds",
)

# Soundless mode settings
mod.setting(
    "gaze_grid_soundless",
    type=bool,
    default=False,
    desc="Turn soundless mode on when Talon starts or when this setting changes. The \"gaze grid soundless\" voice command also turns soundless mode on and off",
)
mod.setting(
    "gaze_grid_launch_dwell_time",
    type=str,
    default="2000ms",
    desc="How long to look at the launch button to open the grid over the whole screen",
)
mod.setting(
    "gaze_grid_toolbar_dwell_time",
    type=str,
    default="1500ms",
    desc="How long to look at a toolbar button to select it",
)
mod.setting(
    "gaze_grid_cell_dwell_time",
    type=str,
    default="1000ms",
    desc="How long to look at a grid cell to perform the selected action",
)
mod.setting(
    "gaze_grid_action_pause",
    type=str,
    default="800ms",
    desc="How long the cursor stays still at the target after an action, while a blue ring shrinks around the target",
)
mod.setting(
    "gaze_grid_dwell_fill_color",
    type=str,
    default="3399ff66",
    desc="Dwell fill color in RRGGBBAA hex format",
)
mod.setting(
    "gaze_grid_launch_x",
    type=float,
    default=0.5,
    desc="Horizontal centre of the launch button, as a fraction of the screen width from the left edge (0.5 = middle)",
)
mod.setting(
    "gaze_grid_launch_y",
    type=float,
    default=1.0,
    desc="Vertical centre of the launch button, as a fraction of the screen height from the top edge (1.0 = flush with the bottom)",
)
mod.setting(
    "gaze_grid_launch_width",
    type=int,
    default=70,
    desc="Launch button width in pixels",
)
mod.setting(
    "gaze_grid_launch_height",
    type=int,
    default=70,
    desc="Launch button height in pixels",
)
mod.setting(
    "gaze_grid_toolbar_button_size",
    type=int,
    default=120,
    desc="Width and height of each toolbar button in pixels",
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


def draw_overlay(c):
    """Draw the soundless overlay for the current soundless view."""
    draw_overlay_view(c, soundless.view)


def draw_animation(c):
    """Draw the dwell fill and the ring for the current soundless animation."""
    draw_animation_view(c, soundless.animation)


talon_adapter = TalonAdapter(
    frame_timing.time_grid_draw(draw_grid),
    frame_timing.time_overlay_draw(draw_overlay),
    frame_timing.time_animation_draw(draw_animation),
)
gaze_grid = GazeMouseGrid(talon_adapter)
soundless = SoundlessMode(talon_adapter, gaze_grid)


def sync_timing_with_setting():
    """Turn timing on or off to match the user.gaze_grid_debug_timing setting."""
    frame_timing.set_enabled(settings.get("user.gaze_grid_debug_timing"))


SETTING_CHECKS = (soundless.sync_with_setting, sync_timing_with_setting)


def check_settings():
    """Run each setting check."""
    for setting_check in SETTING_CHECKS:
        setting_check()


def start_setting_checks():
    """Run each setting check now, then every 500 ms."""
    check_settings()
    cron.interval(SETTING_CHECK_INTERVAL, check_settings)


app.register("ready", start_setting_checks)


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

    def gaze_grid_soundless_toggle():
        """Turn soundless mode off when it is on, and on when it is off"""
        soundless.toggle()

    def gaze_grid_drag_start():
        """Mark the target location as the drag source and close the grid, without pressing a mouse button"""
        gaze_grid.drag_start()

    def gaze_grid_drag_end():
        """Close the grid and drag from the marked drag source to the target location"""
        gaze_grid.drag_end()
