"""Soundless mode: open the grid, zoom and click by dwelling with the eyes alone.

SoundlessMode runs once per frame while the user.gaze_grid_soundless setting is on. Each
frame reads the gaze, updates the dwell on the target under the gaze, passes each fired
dwell to SoundlessFlow, runs the commands the flow returns, and updates the view that
the overlay canvas draws. Every Talon call goes through the adapter, so the unit tests
pass FakeTalon in place of TalonAdapter.
"""

from dataclasses import dataclass

from .durations import duration_ms
from .dwell import DwellState, DwellTracker, FixationTracker, Target, cell_targets, fill_rect, hit_target
from .flow import (
    DRAG_END,
    GRID_OPEN,
    WAITING_FOR_FIXATION,
    Back,
    Click,
    Close,
    Drag,
    Narrow,
    OpenGridAt,
    SoundlessFlow,
)
from .geometry import drag_path, rect_contains
from .layout import launch_rect, toolbar_targets

GRACE_MS = 150
REFRACTORY_MS = 400
DRAG_STEPS = 10
DRAG_STEP_DELAY = "10ms"
LAUNCH_BUTTON = "launch"
NO_DWELL = DwellState(None, 0.0, False)


@dataclass(frozen=True)
class ButtonView:
    button_id: str
    rect: tuple
    selected: bool
    dimmed: bool


@dataclass(frozen=True)
class OverlayView:
    buttons: tuple
    fill: tuple
    drag_marker: tuple


EMPTY_VIEW = OverlayView(buttons=(), fill=None, drag_marker=None)


def is_cell(target_id):
    """Report whether a target id belongs to a grid cell rather than a button."""
    return isinstance(target_id, tuple) and target_id[0] == "cell"


class SoundlessMode:
    def __init__(self, talon, grid):
        self.talon = talon
        self.grid = grid
        self.running = False
        self.saved_control = False
        self.flow = SoundlessFlow()
        self.dwell = DwellTracker(GRACE_MS, REFRACTORY_MS)
        self.fixation = None
        self.dwell_state = NO_DWELL
        self.dwell_target = None
        self.view = EMPTY_VIEW

    def sync_with_setting(self):
        """Start or stop soundless mode to match the user.gaze_grid_soundless setting."""
        wanted = self.talon.setting("user.gaze_grid_soundless")
        if wanted == self.running:
            return

        if wanted:
            self.start()
            return

        self.stop()

    def start(self):
        """Turn control mouse on, show the launch button, and start the frame loop."""
        self.running = True
        self.flow = SoundlessFlow()
        self.dwell = DwellTracker(GRACE_MS, REFRACTORY_MS)
        self.saved_control = self.talon.tracking_state().control
        self.talon.set_control_mouse(True)
        self.talon.open_overlay()
        self.talon.start_frame_loop(self.tick)

    def stop(self):
        """Stop the frame loop, close a grid that soundless mode opened, hide the overlay, and restore control mouse."""
        self.running = False
        self.talon.stop_frame_loop()
        self.run(self.flow.cancel())
        self.talon.close_overlay()
        self.view = EMPTY_VIEW
        self.talon.set_control_mouse(self.saved_control)

    def tick(self):
        """Run one frame: read the gaze, update the dwell, run any commands, and redraw the overlay when it changed."""
        now_ms = self.talon.now_ms()
        x, y = self.talon.mouse_pos()
        self.follow_grid_closing()
        commands = self.handle_gaze(x, y, now_ms)
        self.run(commands)
        self.show_view(self.current_view())

    def follow_grid_closing(self):
        """Return the flow to idle when the grid closed without a flow command, such as by the "gaze grid close" voice command."""
        if self.flow.state == GRID_OPEN and not self.grid.is_open():
            self.flow.grid_closed()

    def is_grid_opened_by_voice(self):
        """Report whether the grid is open without soundless mode, after a voice command or a parrot sound."""
        return self.grid.is_open() and self.flow.state != GRID_OPEN

    def handle_gaze(self, x, y, now_ms):
        """Update the dwell for the current step of the flow, and return the commands for any dwell that fired."""
        if self.is_grid_opened_by_voice():
            self.dwell_state = NO_DWELL
            return []

        if self.flow.state == GRID_OPEN:
            return self.dwell_on_grid(x, y, now_ms)

        if self.flow.state == WAITING_FOR_FIXATION:
            return self.wait_for_fixation(x, y, now_ms)

        return self.dwell_on_launch(x, y, now_ms)

    def dwell_on_launch(self, x, y, now_ms):
        """Dwell on the launch button. When the dwell fires, start waiting for a fixation."""
        state = self.update_dwell([self.launch_target()], x, y, now_ms)
        if not state.fired:
            return []

        radius = self.talon.setting("user.gaze_grid_dwell_radius")
        fixation_ms = duration_ms(self.talon.setting("user.gaze_grid_fixation_time"))
        self.fixation = FixationTracker(radius, fixation_ms)
        return self.flow.launch_fired()

    def wait_for_fixation(self, x, y, now_ms):
        """Open the grid at the first fixation outside the launch button. A second launch dwell stops waiting."""
        launch = self.launch_target()
        state = self.update_dwell([launch], x, y, now_ms)
        if state.fired:
            return self.flow.launch_fired()

        sample = self.fixation_sample(launch, x, y)
        fixation_point = self.fixation.update(sample, now_ms)
        if fixation_point is None:
            return []

        return self.flow.fixation_fired(fixation_point)

    def fixation_sample(self, launch, x, y):
        """Return the gaze point for the fixation tracker, or None while the gaze is on the launch button."""
        if rect_contains(launch.rect, x, y):
            return None

        return (x, y)

    def dwell_on_grid(self, x, y, now_ms):
        """Dwell on the toolbar and the grid cells. A fired cell passes its real-screen point to the flow."""
        state = self.update_dwell(self.grid_targets(), x, y, now_ms)
        if not state.fired:
            return []

        if is_cell(state.target_id):
            return self.flow.cell_fired(self.grid.target_at(x, y))

        return self.flow.toolbar_fired(state.target_id)

    def update_dwell(self, targets, x, y, now_ms):
        """Find the target under (x, y), update the dwell for that target, and return the dwell state."""
        target = hit_target(targets, x, y)
        self.dwell_target = target
        self.dwell_state = self.dwell_for(target, now_ms)
        return self.dwell_state

    def dwell_for(self, target, now_ms):
        """Update the dwell tracker with target, or with no target when the gaze is on nothing."""
        if target is None:
            return self.dwell.update(None, 0, now_ms)

        return self.dwell.update(target.target_id, target.dwell_ms, now_ms)

    def launch_target(self):
        """Return the launch button target, placed by the launch settings."""
        rect = launch_rect(
            self.talon.main_screen_rect(),
            self.talon.setting("user.gaze_grid_launch_x"),
            self.talon.setting("user.gaze_grid_launch_y"),
            self.talon.setting("user.gaze_grid_launch_width"),
            self.talon.setting("user.gaze_grid_launch_height"),
        )
        dwell_ms = duration_ms(self.talon.setting("user.gaze_grid_launch_dwell_time"))
        return Target(LAUNCH_BUTTON, rect, dwell_ms)

    def toolbar(self):
        """Return the toolbar button targets around the drawn grid."""
        button_size = self.talon.setting("user.gaze_grid_toolbar_button_size")
        dwell_ms = duration_ms(self.talon.setting("user.gaze_grid_toolbar_dwell_time"))
        return toolbar_targets(self.grid.calc_draw_rect(), button_size, dwell_ms, self.talon.is_mac())

    def grid_targets(self):
        """Return the toolbar buttons followed by the grid cells."""
        grid_size = self.talon.setting("user.gaze_grid_size")
        dwell_ms = duration_ms(self.talon.setting("user.gaze_grid_cell_dwell_time"))
        cells = cell_targets(self.grid.calc_draw_rect(), grid_size, dwell_ms)
        return self.toolbar() + cells

    def run(self, commands):
        """Run each flow command in order."""
        for command in commands:
            self.run_command(command)

    def run_command(self, command):
        """Run one flow command."""
        handlers = {
            OpenGridAt: self.open_grid,
            Narrow: self.narrow,
            Back: self.back,
            Close: self.close_grid,
            Click: self.click,
            Drag: self.drag,
        }
        handlers[type(command)](command)

    def open_grid(self, command):
        self.grid.open_at(*command.point)

    def narrow(self, command):
        self.grid.narrow_at(*command.point)

    def back(self, command):
        self.grid.back()

    def close_grid(self, command):
        self.grid.deactivate()

    def click(self, command):
        """Pause control mouse, move to the point, and click there with the action's modifiers and count."""
        self.talon.set_control_mouse(False)
        try:
            self.talon.mouse_move(*command.point)
            self.click_with_modifiers(command.action)
        finally:
            self.talon.set_control_mouse(True)

    def click_with_modifiers(self, action):
        """Hold the action's modifier keys down, click the action's button count times, and release the keys."""
        self.press_keys(action.modifiers, "down")
        try:
            self.click_times(action.button, action.count)
        finally:
            self.press_keys(action.modifiers, "up")

    def press_keys(self, modifiers, direction):
        """Press each modifier key down or let each key up."""
        for modifier in modifiers:
            self.talon.key(f"{modifier}:{direction}")

    def click_times(self, button, count):
        """Click button count times."""
        for _ in range(count):
            self.talon.mouse_click(button)

    def drag(self, command):
        """Pause control mouse, then press at the source, move to the destination in steps, and release."""
        self.talon.set_control_mouse(False)
        try:
            self.drag_along(drag_path(command.source, command.destination, DRAG_STEPS))
        finally:
            self.talon.set_control_mouse(True)

    def drag_along(self, path):
        """Press the left button at the first point, move through the other points, and release the button."""
        self.talon.mouse_move(*path[0])
        self.talon.mouse_drag(0)
        try:
            self.move_through(path[1:])
        finally:
            self.talon.mouse_release(0)

    def move_through(self, points):
        """Move the mouse to each point in turn, with a short delay before each move."""
        for point in points:
            self.talon.sleep(DRAG_STEP_DELAY)
            self.talon.mouse_move(*point)

    def current_view(self):
        """Return what the overlay should draw for the current step of the flow."""
        if self.is_grid_opened_by_voice():
            return EMPTY_VIEW

        return OverlayView(
            buttons=self.visible_buttons(),
            fill=self.current_fill(),
            drag_marker=self.flow.drag_source,
        )

    def visible_buttons(self):
        """Return the toolbar while the grid is open, and the launch button otherwise."""
        if self.flow.state == GRID_OPEN:
            return tuple(self.toolbar_button(target) for target in self.toolbar())

        armed = self.flow.state == WAITING_FOR_FIXATION
        return (ButtonView(LAUNCH_BUTTON, self.launch_target().rect, armed, False),)

    def toolbar_button(self, target):
        """Return how one toolbar button looks: blue when selected, dimmed when it is Drag end without a drag source."""
        selected = target.target_id == self.flow.selected
        dimmed = target.target_id == DRAG_END and self.flow.drag_source is None
        return ButtonView(target.target_id, target.rect, selected, dimmed)

    def current_fill(self):
        """Return the dwell fill rect, or None when no fill is in progress."""
        if self.dwell_state.fired or self.dwell_state.progress <= 0:
            return None

        return fill_rect(self.dwell_target.rect, self.dwell_state.progress)

    def show_view(self, view):
        """Redraw the overlay when the view changed."""
        if view == self.view:
            return

        self.view = view
        self.talon.redraw_overlay()
