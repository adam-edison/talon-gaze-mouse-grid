"""The Talon side of the gaze mouse grid: every Talon call GazeMouseGrid makes.

Each method is a thin pass-through, so the grid logic in gaze_grid/ can be unit
tested with FakeTalon from tests/fake_talon.py in place of this class.
"""

from datetime import datetime
from pathlib import Path

from talon import actions, canvas, cron, ctrl, scope, screen, settings, ui
from talon.skia import Rect

from .gaze_grid.controller import TrackingState
from .gaze_grid.geometry import Rect as GridRect

DEBUG_DIR = Path.home() / ".talon" / "gaze_grid_debug"
_debug_capture_count = 0


def skia_rect(rect):
    """Convert a gaze_grid rect to a Talon skia Rect."""
    return Rect(rect.x, rect.y, rect.width, rect.height)


def _is_debug_capture_enabled() -> bool:
    return settings.get("user.gaze_grid_debug_capture")


def _next_debug_prefix() -> Path:
    global _debug_capture_count
    _debug_capture_count += 1
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return DEBUG_DIR / f"{timestamp}-{_debug_capture_count:03d}"


def _append_debug_log(line: str):
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    log_path = DEBUG_DIR / "log.txt"
    with log_path.open("a") as log_file:
        log_file.write(line + "\n")


class TalonAdapter:
    def __init__(self, draw):
        """draw is the canvas draw callback. It receives a skia canvas."""
        self.draw = draw
        self.canvas = None

    def main_screen_rect(self):
        rect = ui.screens()[0].rect
        return GridRect(rect.x, rect.y, rect.width, rect.height)

    def setting(self, name):
        return settings.get(name)

    def after(self, delay, callback):
        cron.after(delay, callback)

    def mouse_pos(self):
        return ctrl.mouse_pos()

    def mouse_move(self, x, y):
        ctrl.mouse_move(x, y)

    def mouse_click(self, button):
        actions.mouse_click(button)

    def show_cursor(self):
        ctrl.cursor_visible(True)

    def notify(self, text):
        actions.app.notify(text)

    def open_canvas(self):
        self.canvas = canvas.Canvas.from_screen(ui.screens()[0])

    def close_canvas(self):
        self.canvas.close()
        self.canvas = None

    def start_drawing(self):
        self.canvas.register("draw", self.draw)

    def stop_drawing(self):
        self.canvas.unregister("draw", self.draw)

    def hide_canvas(self):
        self.canvas.hide()

    def freeze_canvas(self):
        self.canvas.freeze()

    def capture(self, rect):
        return screen.capture_rect(skia_rect(rect))

    def tracking_state(self):
        return TrackingState(
            zoom=actions.tracking.control_zoom_enabled(),
            control=actions.tracking.control_enabled(),
            control1=actions.tracking.control1_enabled(),
        )

    def cancel_zoom(self):
        actions.tracking.zoom_cancel()

    def set_zoom_mouse(self, on):
        actions.tracking.control_zoom_toggle(on)

    def set_control_mouse(self, on):
        actions.tracking.control_toggle(on)

    def set_control1_mouse(self, on):
        actions.tracking.control1_toggle(on)

    def active_modes(self):
        return scope.get("mode", set())

    def enable_mode(self, mode):
        actions.mode.enable(mode)

    def disable_mode(self, mode):
        actions.mode.disable(mode)

    def save_debug_capture(self, zoomed_img, rect, screen_rect):
        """Save the grid screenshot, a full-screen screenshot, and the capture rect."""
        if not _is_debug_capture_enabled():
            return

        DEBUG_DIR.mkdir(parents=True, exist_ok=True)
        prefix = _next_debug_prefix()
        full_img = screen.capture_rect(skia_rect(screen_rect))
        zoomed_img.write_file(f"{prefix}-zoomed.png")
        full_img.write_file(f"{prefix}-full.png")
        _append_debug_log(
            f"{prefix.name} capture rect={rect} zoomed_img={zoomed_img.width}x{zoomed_img.height} "
            f"screen_rect={screen_rect} full_img={full_img.width}x{full_img.height}"
        )

    def log_debug_click(self, cursor, draw_rect, rect, target):
        """Record where the cursor was on the grid and where the click was sent."""
        if not _is_debug_capture_enabled():
            return

        _append_debug_log(
            f"click cursor={cursor} draw_rect={draw_rect} rect={rect} target={target}"
        )
