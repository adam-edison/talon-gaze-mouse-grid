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
from .flow import CLICK_ACTIONS
from .layout import GridHistory, fit_grid
from .pointer import click_at, drag_between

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
        self.leaves_room_for_toolbar = False
        self.saved_tracking = NO_TRACKING
        self.saved_modes = None
        self.history = GridHistory()
        self.drag_source = None

    def set_toolbar_room(self, leaves_room):
        """Shrink the drawn grid so the soundless toolbar fits around it, or stop shrinking it. Soundless mode calls this when it starts and stops."""
        self.leaves_room_for_toolbar = leaves_room
        self._draw_rect_cache = None

    def set_saved_control_mouse(self, on):
        """Change the control mouse state that the grid turns back on or off when it closes."""
        self.saved_tracking = self.saved_tracking._replace(control=on)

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

    def open_whole_screen(self):
        """Switch to grid mode and open the grid over the whole screen, unless the grid is already open.

        Soundless mode uses this after the launch dwell. The grid does not wait for the gaze to settle.
        """
        if self.is_open():
            return

        self.switch_to_grid_mode()
        self.switch_back_if_failing(self.start_opening_whole_screen)

    def start_opening_whole_screen(self):
        """Open the canvas when it is closed, save the eye tracking state, and show the whole screen with no highlighted cell."""
        if not self.canvas_open:
            self.setup()

        self.save_eye_tracking_state()
        self.turn_off_zoom_mouse()
        self.hint_pos = None
        self.show_grid()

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
        """Click at the target and close the grid, unless the grid is not showing yet or the cursor is outside the drawn grid."""
        if not self.active:
            return

        if self.is_cursor_off_grid():
            self.talon.notify(OFF_GRID_NOTICE)
            return

        self.switch_back_from_grid_mode()
        self.click_target()

    def drag_start(self):
        """Store the target under the cursor as the drag source and close the grid. No mouse button goes down yet."""
        if not self.active:
            return

        if self.is_cursor_off_grid():
            self.talon.notify(OFF_GRID_NOTICE)
            return

        self.drag_source = self.cursor_to_target()
        self.deactivate()

    def drag_end(self):
        """Close the grid and drag from the stored drag source to the target under the cursor."""
        if not self.active or self.drag_source is None:
            return

        if self.is_cursor_off_grid():
            self.talon.notify(OFF_GRID_NOTICE)
            return

        source = self.drag_source
        destination = self.cursor_to_target()
        self.drag_source = None
        self.deactivate()
        drag_between(self.talon, source, destination)

    def setup(self):
        """Open the canvas and reset the target area to the whole main screen."""
        self.screen_rect = self.talon.main_screen_rect()
        self.rect = self.screen_rect
        self._draw_rect_cache = None
        self.image = None
        self.history.clear()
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
        """Read the gaze position and show the grid zoomed around that position."""
        gaze_x, gaze_y = self.talon.mouse_pos()
        self.show_grid_at(gaze_x, gaze_y)

    def show_grid_at(self, x, y):
        """Zoom around (x, y), highlight the cell at (x, y), and show the grid."""
        self.auto_narrow_to_cursor(x, y)
        self.hint_pos = (x, y)
        self.show_grid()

    def show_grid(self):
        """Switch from control1 to control mouse, draw the grid, and capture the target area as the grid background."""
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

        self.restore_eye_tracking_state()
        self.talon.mouse_move(*target)
        self.talon.show_cursor()

    def cancel_opening(self):
        """Stop a grid that is waiting for the gaze to settle, restore eye tracking, and show the cursor."""
        self.waiting_for_gaze = False
        self.talon.close_canvas()
        self.canvas_open = False
        self.restore_eye_tracking_state()
        self.talon.show_cursor()

    def cursor_to_target(self):
        """Map the cursor's exact position on the drawn grid to the real target point."""
        cursor = self.talon.mouse_pos()
        target = self.target_at(*cursor)
        self.talon.log_debug_click(cursor, self.calc_draw_rect(), self.rect, target)
        return target

    def target_at(self, x, y):
        """Map the point (x, y) on the drawn grid to the matching real-screen point."""
        return map_to_target(self.calc_draw_rect(), self.rect, x, y)

    def is_cursor_off_grid(self):
        """Report whether the cursor is outside the drawn grid while the grid is open."""
        if not self.active:
            return False

        x, y = self.talon.mouse_pos()
        return not rect_contains(self.calc_draw_rect(), x, y)

    def calc_draw_rect(self):
        """Return the on-screen area of the drawn grid, and keep it until the target area changes."""
        if self._draw_rect_cache is not None:
            return self._draw_rect_cache

        self._draw_rect_cache = self.compute_draw_rect()
        return self._draw_rect_cache

    def compute_draw_rect(self):
        """Return the drawn grid area: the display ratio of the screen, shrunk while soundless mode runs to fit inside the toolbar."""
        ratio = self.talon.setting("user.gaze_grid_display_ratio")
        if not self.leaves_room_for_toolbar:
            return calc_draw_rect(self.screen_rect, self.rect, ratio)

        button_size = self.talon.setting("user.gaze_grid_toolbar_button_size")
        return fit_grid(self.screen_rect, self.rect, ratio, button_size)

    def narrow_at_cursor(self):
        """Narrow to the cell under the cursor plus the padding cells around it."""
        if not self.active:
            return

        x, y = self.talon.mouse_pos()
        grid_size = self.talon.setting("user.gaze_grid_size")
        cell = cell_at(self.calc_draw_rect(), grid_size, x, y)
        self.narrow_to(cell)

    def narrow_at(self, x, y):
        """Narrow to the cell that contains the real-screen point (x, y), plus the padding cells around it."""
        if not self.active:
            return

        grid_size = self.talon.setting("user.gaze_grid_size")
        cell = cell_at(self.rect, grid_size, x, y)
        self.narrow_to(cell)

    def narrow_to(self, cell):
        """Save the current target area for Back, then zoom into cell plus the padding cells around it."""
        grid_size = self.talon.setting("user.gaze_grid_size")
        padding = self.talon.setting("user.gaze_grid_narrow_padding")

        self.hint_pos = cell_center(self.rect, grid_size, cell)
        narrowed = narrow_to_cell(self.rect, self.screen_rect, grid_size, padding, cell)
        self.history.push(self.rect)
        self.set_target_rect(narrowed)
        self.update_screenshot()

    def back(self):
        """Return to the target area before the latest zoom. At the first grid, nothing changes."""
        if not self.active:
            return

        previous = self.history.back(self.rect)
        if previous == self.rect:
            return

        self.hint_pos = None
        self.set_target_rect(previous)
        self.update_screenshot()

    def click_target(self):
        """Close the grid, then left click at the target with control mouse paused, so the eye tracker cannot move the cursor first."""
        if not self.active:
            return

        target = self.cursor_to_target()
        self.close()
        click_at(self.talon, CLICK_ACTIONS["left"], target)

    def update_screenshot(self):
        """Hide the grid and the soundless overlay, then capture the target area as the grid background."""
        self.talon.hide_canvas()
        self.talon.hide_overlay()
        self.talon.after(SCREENSHOT_DELAY, self.finish_capture)

    def finish_capture(self):
        """Capture the target area, show the grid again, then show the soundless overlay on top of the grid.

        When the grid closed before the screenshot was due, only show the soundless overlay again.
        """
        if not self.active:
            self.talon.show_overlay()
            return

        self.image = self.talon.capture(self.rect)
        self.talon.save_debug_capture(self.image, self.rect, self.screen_rect)
        self.talon.freeze_canvas()
        self.talon.show_overlay()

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

    def restore_eye_tracking_state(self):
        """Turn each eye tracking mode on or off to match its state before the grid opened."""
        saved = self.saved_tracking
        current = self.talon.tracking_state()
        if current.control != saved.control:
            self.talon.set_control_mouse(saved.control)

        if current.control1 != saved.control1:
            self.talon.set_control1_mouse(saved.control1)

        if current.zoom != saved.zoom:
            self.talon.set_zoom_mouse(saved.zoom)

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
