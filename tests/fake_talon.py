"""FakeTalon: a stand-in for TalonAdapter in unit tests.

It keeps the state a user would see: modes, eye tracking, zoom cancels, the grid canvas,
the soundless overlay and the area of its animation canvas, the mouse, whether the cursor is visible, clicks and notices.
While control mouse or control1 is on, the cursor follows `gaze`, as the eye tracker
moves the real cursor. `inputs` records every mouse move, click, key, drag step and
control mouse change in order. `now` is the fake clock in milliseconds.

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
    "user.gaze_grid_soundless": False,
    "user.gaze_grid_launch_dwell_time": "2000ms",
    "user.gaze_grid_fixation_time": "1500ms",
    "user.gaze_grid_action_pause": "800ms",
    "user.gaze_grid_toolbar_dwell_time": "1500ms",
    "user.gaze_grid_cell_dwell_time": "1000ms",
    "user.gaze_grid_dwell_radius": 60,
    "user.gaze_grid_launch_x": 0.5,
    "user.gaze_grid_launch_y": 1.0,
    "user.gaze_grid_launch_width": 70,
    "user.gaze_grid_launch_height": 70,
    "user.gaze_grid_toolbar_button_size": 120,
}

CLOSED_CANVAS = {"open": False, "drawing": False, "hidden": False}
CLOSED_OVERLAY = {"open": False, "hidden": False}


class FakeTalon:
    def __init__(self, modes=("command",), tracking=None):
        self.screen = Rect(0, 0, 1920, 1080)
        self.visible_screen = self.screen
        self.settings = dict(DEFAULT_SETTINGS)
        self.modes = set(modes)
        self.tracking = tracking or NO_TRACKING
        self.gaze = (960, 540)
        self.mouse = (0, 0)
        self.cursor_visible = True
        self.zoom_cancels = 0
        self.canvas = dict(CLOSED_CANVAS)
        self.overlay = dict(CLOSED_OVERLAY)
        self.overlay_redraws = 0
        self.animation_area = None
        self.overlay_hidden_during_captures = []
        self.clicks = []
        self.inputs = []
        self.notices = []
        self.captures = []
        self.timers = []
        self.frame_callback = None
        self.now = 0
        self.mac = True

    def run_timers(self):
        """Run every scheduled callback in order, including ones scheduled while running."""
        while self.timers:
            callback = self.timers.pop(0)
            callback()

    def main_screen_rect(self):
        return self.screen

    def main_screen_visible_rect(self):
        return self.visible_screen

    def setting(self, name):
        return self.settings[name]

    def after(self, delay, callback):
        self.timers.append(callback)

    def mouse_pos(self):
        if self.tracking.control or self.tracking.control1:
            return self.gaze

        return self.mouse

    def run_frame(self, gaze, now):
        """Move the gaze, set the clock, and run one frame of the soundless loop."""
        self.gaze = gaze
        self.now = now
        self.frame_callback()

    def now_ms(self):
        return self.now

    def is_mac(self):
        return self.mac

    def start_frame_loop(self, callback):
        self.frame_callback = callback

    def stop_frame_loop(self):
        self.frame_callback = None

    def mouse_move(self, x, y):
        self.mouse = (x, y)
        self.inputs.append(("move", (x, y)))

    def mouse_click(self, button):
        self.clicks.append((button, self.mouse_pos()))
        self.inputs.append(("click", button, self.mouse_pos()))

    def mouse_drag(self, button):
        self.inputs.append(("press", button, self.mouse_pos()))

    def mouse_release(self, button):
        self.inputs.append(("release", button, self.mouse_pos()))

    def key(self, name):
        self.inputs.append(("key", name))

    def sleep(self, duration):
        pass

    def open_overlay(self):
        self.overlay = {"open": True, "hidden": False}

    def close_overlay(self):
        self.overlay = dict(CLOSED_OVERLAY)

    def redraw_overlay(self):
        self.overlay_redraws += 1

    def redraw_animation(self, area):
        self.animation_area = area

    def hide_overlay(self):
        self.overlay["hidden"] = True

    def show_overlay(self):
        self.overlay["hidden"] = False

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
        self.overlay_hidden_during_captures.append(self.overlay["hidden"])
        return f"screenshot of {rect}"

    def tracking_state(self):
        return self.tracking

    def cancel_zoom(self):
        self.zoom_cancels += 1

    def set_zoom_mouse(self, on):
        self.tracking = self.tracking._replace(zoom=on)

    def set_control_mouse(self, on):
        self.tracking = self.tracking._replace(control=on)
        self.inputs.append(("control mouse", on))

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
