"""FakeTalon: a stand-in for TalonAdapter in unit tests.

It keeps the state a user would see: modes, eye tracking, zoom cancels, the canvas,
the mouse, whether the cursor is visible, clicks and notices. While control mouse or control1 is on, the cursor follows
`gaze`, as the eye tracker moves the real cursor.

Talon loads every .py file in the user folder, including this one. Inside Talon the
import below is skipped, so FakeTalon is defined but never used.
"""

import sys

RUNNING_IN_TALON = "talon" in sys.modules

if not RUNNING_IN_TALON:
    from gaze_grid.controller import NO_TRACKING
    from gaze_grid.geometry import Rect

DEFAULT_SETTINGS = {
    "user.gaze_grid_size": 6,
    "user.gaze_grid_initial_narrow_factor": 2,
    "user.gaze_grid_narrow_padding": 1,
    "user.gaze_grid_settle_delay": "200ms",
    "user.gaze_grid_display_ratio": 0.5,
}

CLOSED_CANVAS = {"open": False, "drawing": False, "hidden": False}


class FakeTalon:
    def __init__(self, modes=("command",), tracking=None):
        self.screen = Rect(0, 0, 1920, 1080)
        self.settings = dict(DEFAULT_SETTINGS)
        self.modes = set(modes)
        self.tracking = tracking or NO_TRACKING
        self.gaze = (960, 540)
        self.mouse = (0, 0)
        self.cursor_visible = True
        self.zoom_cancels = 0
        self.canvas = dict(CLOSED_CANVAS)
        self.clicks = []
        self.notices = []
        self.captures = []
        self.timers = []

    def run_timers(self):
        """Run every scheduled callback in order, including ones scheduled while running."""
        while self.timers:
            callback = self.timers.pop(0)
            callback()

    def main_screen_rect(self):
        return self.screen

    def setting(self, name):
        return self.settings[name]

    def after(self, delay, callback):
        self.timers.append(callback)

    def mouse_pos(self):
        if self.tracking.control or self.tracking.control1:
            return self.gaze

        return self.mouse

    def mouse_move(self, x, y):
        self.mouse = (x, y)

    def mouse_click(self, button):
        self.clicks.append((button, self.mouse_pos()))

    def show_cursor(self):
        self.cursor_visible = True

    def notify(self, text):
        self.notices.append(text)

    def open_canvas(self):
        self.canvas = {"open": True, "drawing": False, "hidden": False}

    def close_canvas(self):
        self.canvas = dict(CLOSED_CANVAS)

    def start_drawing(self):
        self.canvas["drawing"] = True

    def stop_drawing(self):
        self.canvas["drawing"] = False

    def hide_canvas(self):
        self.canvas["hidden"] = True

    def freeze_canvas(self):
        self.canvas["hidden"] = False

    def capture(self, rect):
        self.captures.append(rect)
        return f"screenshot of {rect}"

    def tracking_state(self):
        return self.tracking

    def cancel_zoom(self):
        self.zoom_cancels += 1

    def set_zoom_mouse(self, on):
        self.tracking = self.tracking._replace(zoom=on)

    def set_control_mouse(self, on):
        self.tracking = self.tracking._replace(control=on)

    def set_control1_mouse(self, on):
        self.tracking = self.tracking._replace(control1=on)

    def active_modes(self):
        return set(self.modes)

    def enable_mode(self, mode):
        self.modes.add(mode)

    def disable_mode(self, mode):
        self.modes.discard(mode)

    def save_debug_capture(self, zoomed_img, rect, screen_rect):
        pass

    def log_debug_click(self, cursor, draw_rect, rect, target):
        pass
