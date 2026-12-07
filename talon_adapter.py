"""The Talon side of the gaze mouse grid: every Talon call GazeMouseGrid makes.

Each method is a thin pass-through, so the grid logic in gaze_grid/ can be unit
tested with FakeTalon from tests/fake_talon.py in place of this class.
"""

import time
from datetime import datetime
from pathlib import Path

from talon import actions, app, canvas, cron, ctrl, scope, screen, settings, ui
from talon.skia import Rect

from .frame_timing import frame_timing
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


FRAME_INTERVAL = "16ms"


class TalonAdapter:
    def __init__(self, draw, draw_overlay):
        """draw draws the grid canvas, and draw_overlay draws the soundless overlay. Each receives a skia canvas."""
        self.draw = draw
        self.draw_overlay = draw_overlay
        self.canvas = None
        self.overlay = None
        self.overlay_hidden = False
        self.frame_job = None

    def main_screen_rect(self):
        rect = ui.screens()[0].rect
        return GridRect(rect.x, rect.y, rect.width, rect.height)

    def main_screen_visible_rect(self):
        """Return the main screen area without the menu bar and the Dock."""
        rect = ui.screens()[0].visible_rect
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

    def mouse_drag(self, button):
        actions.mouse_drag(button)

    def mouse_release(self, button):
        actions.mouse_release(button)

    def key(self, name):
        actions.key(name)

    def sleep(self, duration):
        actions.sleep(duration)

    def now_ms(self):
        return time.perf_counter() * 1000

    def is_mac(self):
        return app.platform == "mac"

    def start_frame_loop(self, callback):
        self.frame_job = cron.interval(FRAME_INTERVAL, frame_timing.time_tick(callback))

    def stop_frame_loop(self):
        cron.cancel(self.frame_job)
        self.frame_job = None

    def open_overlay(self):
        self.overlay = canvas.Canvas.from_screen(ui.screens()[0])
        self.overlay.register("draw", self.draw_overlay)
        self.overlay_hidden = False
        self.overlay.freeze()

    def close_overlay(self):
        self.overlay.unregister("draw", self.draw_overlay)
        self.overlay.close()
        self.overlay = None

    def redraw_overlay(self):
        """Draw the overlay again, unless the overlay is closed or hidden for a grid screenshot."""
        if self.overlay is None or self.overlay_hidden:
            return

        self.overlay.freeze()

    def hide_overlay(self):
        if self.overlay is None:
            return

        self.overlay_hidden = True
        self.overlay.hide()

    def show_overlay(self):
        """Show the overlay again and draw it, which puts it on top of the grid canvas."""
        if self.overlay is None:
            return

        self.overlay_hidden = False
        self.overlay.show()
        self.overlay.freeze()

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
        zoomed_img.save(f"{prefix}-zoomed.png")
        full_img.save(f"{prefix}-full.png")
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
