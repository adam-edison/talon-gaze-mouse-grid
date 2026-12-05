"""Grid behaviour for the gaze mouse grid.

Every Talon call goes through the adapter passed to GazeMouseGrid. Inside Talon the
adapter is TalonAdapter in talon_adapter.py. The unit tests pass FakeTalon instead.
"""

from typing import NamedTuple

from .geometry import (
    calc_draw_rect,
    cell_at,
    cell_center,
    map_to_target,
    narrow_centered_on,
    narrow_to_cell,
    rect_contains,
)

GRID_MODE = "user.gaze_mouse_grid"
RESTORABLE_MODES = ("command", "dictation")
SCREENSHOT_DELAY = "16ms"
OFF_GRID_NOTICE = "Cursor is outside the grid"


class TrackingState(NamedTuple):
    zoom: bool
    control: bool
    control1: bool


NO_TRACKING = TrackingState(zoom=False, control=False, control1=False)


class GazeMouseGrid:
    def __init__(self, talon):
        self.talon = talon
        self.screen_rect = None
        self.rect = None
        self.image = None
        self.canvas_open = False
        self.active = False
        self.waiting_for_gaze = False
        self.hint_pos = None
        self._draw_rect_cache = None
        self.saved_tracking = NO_TRACKING
        self.saved_modes = None

    def activate(self):
        """Switch to grid mode and open the grid where the user is looking, unless the grid is already open."""
        if self.is_open():
            return

        self.switch_to_grid_mode()
        self.switch_back_if_failing(self.start_opening)

    def start_opening(self):
        """Open the canvas when it is closed, then wait for the gaze to settle."""
        if not self.canvas_open:
            self.setup()

        self.show()

    def switch_back_if_failing(self, opening_step):
        """Run one step of opening the grid, and switch back to the saved modes when the step raises an error."""
        try:
            opening_step()
        except Exception:
            self.switch_back_from_grid_mode()
            raise

    def deactivate(self):
        """Switch back to the saved modes, then close the grid without clicking."""
        self.switch_back_from_grid_mode()
        self.close()

    def toggle(self):
        """Close the grid when it is open, and open it when it is closed."""
        if self.is_open():
            self.deactivate()
            return

        self.activate()

    def is_open(self):
        """Report whether the grid is showing or is waiting for the gaze to settle before showing."""
        return self.active or self.waiting_for_gaze

    def click(self):
        """Click at the target and close the grid, unless the cursor is outside the drawn grid."""
        if self.is_cursor_off_grid():
            self.talon.notify(OFF_GRID_NOTICE)
            return

        self.switch_back_from_grid_mode()
        self.click_target()

    def setup(self):
        """Open the canvas and reset the target area to the whole main screen."""
        self.screen_rect = self.talon.main_screen_rect()
        self.rect = self.screen_rect
        self._draw_rect_cache = None
        self.image = None
        self.talon.open_canvas()
        self.canvas_open = True

    def show(self):
        """Save the eye tracking state, turn zoom mouse off, snap the cursor to the gaze with control1, then show the grid."""
        if self.active:
            return

        self.save_eye_tracking_state()
        self.turn_off_zoom_mouse()
        self.talon.set_control1_mouse(True)
        self.waiting_for_gaze = True
        settle_delay = self.talon.setting("user.gaze_grid_settle_delay")
        self.talon.after(settle_delay, self.show_after_gaze_settle)

    def show_after_gaze_settle(self):
        """Show the grid, unless the grid was closed while waiting for the gaze to settle."""
        if not self.waiting_for_gaze:
            return

        self.waiting_for_gaze = False
        self.switch_back_if_failing(self.show_at_gaze)

    def show_at_gaze(self):
        """Read the gaze position, zoom around it, switch to control mouse and draw the grid."""
        gaze_x, gaze_y = self.talon.mouse_pos()
        self.auto_narrow_to_cursor(gaze_x, gaze_y)
        self.hint_pos = (gaze_x, gaze_y)
        self.talon.set_control1_mouse(False)
        self.enable_control_mouse()

        self.talon.start_drawing()
        self.active = True
        self.update_screenshot()

    def auto_narrow_to_cursor(self, x, y):
        """Narrow the target area around (x, y) by the initial narrow factor."""
        factor = self.talon.setting("user.gaze_grid_initial_narrow_factor")
        narrowed = narrow_centered_on(self.rect, self.screen_rect, x, y, factor)
        self.set_target_rect(narrowed)

    def set_target_rect(self, rect):
        """Replace the real-screen area the grid shows, and drop the cached draw rect."""
        self._draw_rect_cache = None
        self.rect = rect

    def close(self):
        """Hide the grid, restore eye tracking, move the mouse to the target under the cursor, and show the cursor."""
        if self.waiting_for_gaze:
            self.cancel_opening()
            return

        if not self.active:
            return

        target = self.cursor_to_target()

        self.talon.stop_drawing()
        self.talon.close_canvas()
        self.canvas_open = False
        self.image = None
        self.active = False

        self.disable_control_mouse()
        self.restore_eye_tracking_state()
        self.talon.mouse_move(*target)
        self.talon.show_cursor()

    def cancel_opening(self):
        """Stop a grid that is waiting for the gaze to settle, restore eye tracking, and show the cursor."""
        self.waiting_for_gaze = False
        self.talon.close_canvas()
        self.canvas_open = False
        self.talon.set_control1_mouse(False)
        self.restore_eye_tracking_state()
        self.talon.show_cursor()

    def cursor_to_target(self):
        """Map the cursor's exact position on the drawn grid to the real target point."""
        draw_rect = self.calc_draw_rect()
        cursor = self.talon.mouse_pos()
        target = map_to_target(draw_rect, self.rect, *cursor)
        self.talon.log_debug_click(cursor, draw_rect, self.rect, target)
        return target

    def is_cursor_off_grid(self):
        """Report whether the cursor is outside the drawn grid while the grid is open."""
        if not self.active:
            return False

        x, y = self.talon.mouse_pos()
        return not rect_contains(self.calc_draw_rect(), x, y)

    def calc_draw_rect(self):
        """Return the on-screen area of the drawn grid, scaled by the display ratio setting."""
        if self._draw_rect_cache is not None:
            return self._draw_rect_cache

        ratio = self.talon.setting("user.gaze_grid_display_ratio")
        self._draw_rect_cache = calc_draw_rect(self.screen_rect, self.rect, ratio)
        return self._draw_rect_cache

    def narrow_at_cursor(self):
        """Narrow to the cell under the cursor plus the padding cells around it."""
        if not self.active:
            return

        draw_rect = self.calc_draw_rect()
        x, y = self.talon.mouse_pos()
        grid_size = self.talon.setting("user.gaze_grid_size")
        padding = self.talon.setting("user.gaze_grid_narrow_padding")

        cell = cell_at(draw_rect, grid_size, x, y)
        self.hint_pos = cell_center(self.rect, grid_size, cell)
        narrowed = narrow_to_cell(self.rect, self.screen_rect, grid_size, padding, cell)
        self.set_target_rect(narrowed)
        self.update_screenshot()

    def click_target(self):
        """Close the grid, which moves the mouse to the target, then left click."""
        if not self.active:
            return

        self.close()
        self.talon.mouse_click(0)

    def update_screenshot(self):
        """Hide the canvas, then capture the target area as the grid background."""
        self.talon.hide_canvas()
        self.talon.after(SCREENSHOT_DELAY, self.finish_capture)

    def finish_capture(self):
        """Capture the target area and show the canvas again."""
        self.image = self.talon.capture(self.rect)
        self.talon.save_debug_capture(self.image, self.rect, self.screen_rect)
        self.talon.freeze_canvas()

    def save_eye_tracking_state(self):
        """Record which eye tracking modes are on."""
        self.saved_tracking = self.talon.tracking_state()

    def turn_off_zoom_mouse(self):
        """End any zoom in progress and turn zoom mouse off, when zoom mouse was on."""
        if not self.saved_tracking.zoom:
            return

        self.talon.cancel_zoom()
        self.talon.set_zoom_mouse(False)

    def enable_control_mouse(self):
        """Turn control mouse on."""
        if not self.talon.tracking_state().control:
            self.talon.set_control_mouse(True)

    def disable_control_mouse(self):
        """Turn control mouse off."""
        if self.talon.tracking_state().control:
            self.talon.set_control_mouse(False)

    def restore_eye_tracking_state(self):
        """Turn each eye tracking mode back on when it was on before the grid opened."""
        if self.saved_tracking.control and not self.talon.tracking_state().control:
            self.talon.set_control_mouse(True)

        if self.saved_tracking.control1 and not self.talon.tracking_state().control1:
            self.talon.set_control1_mouse(True)

        if self.saved_tracking.zoom and not self.talon.tracking_state().zoom:
            self.talon.set_zoom_mouse(True)

        self.saved_tracking = NO_TRACKING

    def switch_to_grid_mode(self):
        """Save which of command and dictation modes are on, turn both off, and turn on grid mode."""
        active_modes = self.talon.active_modes()
        self.saved_modes = {mode for mode in RESTORABLE_MODES if mode in active_modes}
        self.talon.disable_mode("command")
        self.talon.disable_mode("dictation")
        self.talon.enable_mode(GRID_MODE)

    def switch_back_from_grid_mode(self):
        """Turn off grid mode and turn the saved modes back on, when the grid switched modes."""
        if self.saved_modes is None:
            return

        saved_modes = self.saved_modes
        self.saved_modes = None
        self.talon.disable_mode(GRID_MODE)
        for mode in saved_modes:
            self.talon.enable_mode(mode)
