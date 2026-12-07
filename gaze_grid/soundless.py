"""Soundless mode: open the grid, zoom and click by dwelling with the eyes alone.

The user.gaze_grid_soundless setting turns soundless mode on or off when Talon starts and
whenever the setting changes. The "gaze grid soundless" voice command turns it on or off at
any time. While soundless mode is on, SoundlessMode runs once per frame. Each frame reads the gaze, updates the dwell on the target under the gaze, passes each fired
dwell to SoundlessFlow, and runs the commands the flow returns.

Two canvases show soundless mode. The full-screen overlay canvas draws the buttons and the drag
marker, and redraws only when one of them changes. The small animation canvas covers only the
button or cell being filled, or the action feedback ring, and redraws every frame while the
fill grows or the ring shrinks.

Every Talon call goes through the adapter, so the unit tests pass FakeTalon in place of TalonAdapter.
"""

from dataclasses import dataclass

from .durations import duration_ms
from .dwell import DwellState, DwellTracker, Target, cell_targets, fill_rect, hit_target
from .flow import (
    DRAG_END,
    GRID_OPEN,
    ActionFeedback,
    Back,
    Click,
    Close,
    Drag,
    Narrow,
    OpenWholeScreen,
    SoundlessFlow,
)
from .geometry import Rect, clamp, covering_pixel_rect
from .layout import launch_rect, toolbar_targets
from .pointer import click_at, drag_between

GRACE_MS = 150
REFRACTORY_MS = 400
LAUNCH_BUTTON = "launch"
NO_DWELL = DwellState(None, 0.0, False)
RING_RADIUS = 60
RING_WIDTH = 4


@dataclass(frozen=True)
class ButtonView:
    button_id: str
    rect: tuple
    selected: bool
    dimmed: bool


@dataclass(frozen=True)
class Ring:
    center: tuple
    radius: float


@dataclass(frozen=True)
class FeedbackPause:
    """The action feedback in progress: the action point, when the pause ends, and how long the pause lasts."""

    point: tuple
    end_ms: float
    duration_ms: float


@dataclass(frozen=True)
class OverlayView:
    """What the full-screen overlay canvas draws. It changes only when a button or the drag marker changes."""

    buttons: tuple
    drag_marker: tuple


@dataclass(frozen=True)
class AnimationView:
    """What the animation canvas draws every frame: the dwell fill and the ring, inside area, the screen area the canvas covers."""

    area: tuple
    fill: tuple = None
    ring: Ring = None


EMPTY_VIEW = OverlayView(buttons=(), drag_marker=None)


def is_cell(target_id):
    """Report whether a target id belongs to a grid cell rather than a button."""
    return isinstance(target_id, tuple) and target_id[0] == "cell"


class SoundlessMode:
    def __init__(self, talon, grid):
        self.talon = talon
        self.grid = grid
        self.running = False
        self.setting_value = None
        self.saved_control = False
        self.flow = SoundlessFlow()
        self.dwell = DwellTracker(GRACE_MS, REFRACTORY_MS)
        self.dwell_state = NO_DWELL
        self.dwell_target = None
        self.feedback = None
        self.voice_grid_was_open = False
        self.view = EMPTY_VIEW
        self.animation = None

    def sync_with_setting(self):
        """Turn soundless mode on or off to match the user.gaze_grid_soundless setting, when the setting changed since the last check."""
        value = self.talon.setting("user.gaze_grid_soundless")
        if value == self.setting_value:
            return

        self.setting_value = value
        self.set_running(value)

    def toggle(self):
        """Turn soundless mode off when it is on, and on when it is off."""
        self.set_running(not self.running)

    def set_running(self, wanted):
        """Start or stop soundless mode, unless it is already in the wanted state."""
        if wanted == self.running:
            return

        if wanted:
            self.start()
            return

        self.stop()

    def start(self):
        """Turn control mouse on, make room for the toolbar around the grid, show the launch button, and start the frame loop."""
        self.running = True
        self.feedback = None
        self.voice_grid_was_open = False
        self.flow = SoundlessFlow()
        self.dwell = DwellTracker(GRACE_MS, REFRACTORY_MS)
        self.saved_control = self.talon.tracking_state().control
        self.talon.set_control_mouse(True)
        self.grid.set_toolbar_room(True)
        self.talon.open_overlay()
        self.talon.start_frame_loop(self.tick)

    def stop(self):
        """Stop the frame loop, close a grid that soundless mode opened, hide the overlay, stop making room for the toolbar, and restore control mouse."""
        self.running = False
        self.feedback = None
        self.talon.stop_frame_loop()
        self.run(self.flow.cancel())
        self.talon.close_overlay()
        self.view = EMPTY_VIEW
        self.animation = None
        self.grid.set_toolbar_room(False)
        self.restore_control_mouse()

    def restore_control_mouse(self):
        """Put control mouse back the way it was before soundless mode started.

        While a grid opened by voice or parrot is open, that grid needs control mouse on to point.
        So the grid turns control mouse back to the saved state when it closes.
        """
        if self.grid.is_open():
            self.grid.set_saved_control_mouse(self.saved_control)
            return

        self.talon.set_control_mouse(self.saved_control)

    def tick(self):
        """Run one frame: end the action feedback when its time is up, handle the gaze, then redraw each canvas that changed."""
        now_ms = self.talon.now_ms()
        self.finish_feedback(now_ms)
        self.follow_voice_grid_closing()
        self.handle_frame(now_ms)
        self.show_view(self.current_view())
        self.show_animation(self.current_animation(now_ms))

    def finish_feedback(self, now_ms):
        """Drop the action feedback and turn control mouse back on, when the feedback pause is over."""
        if self.feedback is None or now_ms < self.feedback.end_ms:
            return

        self.feedback = None
        self.talon.set_control_mouse(True)

    def follow_voice_grid_closing(self):
        """Turn control mouse back on when a grid opened by voice or parrot has closed.

        That grid turns control mouse back to the state it saved when it opened. The saved state
        is off when the grid opened during the action feedback pause. During the pause,
        finish_feedback turns control mouse on when the pause ends instead.
        """
        voice_grid_open = self.is_grid_opened_by_voice()
        voice_grid_closed = self.voice_grid_was_open and not voice_grid_open
        self.voice_grid_was_open = voice_grid_open
        if not voice_grid_closed or self.feedback is not None:
            return

        self.talon.set_control_mouse(True)

    def handle_frame(self, now_ms):
        """Read the gaze, update the dwell, and run the commands for any dwell that fired. Skip the gaze during the action feedback."""
        if self.feedback is not None:
            return

        x, y = self.talon.mouse_pos()
        self.follow_grid_closing()
        commands = self.handle_gaze(x, y, now_ms)
        self.run(commands)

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

        return self.dwell_on_launch(x, y, now_ms)

    def dwell_on_launch(self, x, y, now_ms):
        """Dwell on the launch button. When the dwell fires, open the grid over the whole screen."""
        state = self.update_dwell([self.launch_target()], x, y, now_ms)
        if not state.fired:
            return []

        return self.flow.launch_fired()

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
        """Return the launch button target, placed by the launch settings inside the screen area without the menu bar and the Dock."""
        rect = launch_rect(
            self.talon.main_screen_visible_rect(),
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
            OpenWholeScreen: self.open_grid,
            Narrow: self.narrow,
            Back: self.back,
            Close: self.close_grid,
            ActionFeedback: self.show_feedback,
            Click: self.click,
            Drag: self.drag,
        }
        handlers[type(command)](command)

    def open_grid(self, command):
        self.grid.open_whole_screen()

    def narrow(self, command):
        self.grid.narrow_at(*command.point)

    def back(self, command):
        self.grid.back()

    def close_grid(self, command):
        self.grid.deactivate()

    def show_feedback(self, command):
        """Turn control mouse off so the cursor stays at the action point, and start the action feedback pause."""
        self.talon.set_control_mouse(False)
        self.dwell_state = NO_DWELL
        pause_ms = duration_ms(self.talon.setting("user.gaze_grid_action_pause"))
        end_ms = self.talon.now_ms() + pause_ms
        self.feedback = FeedbackPause(command.point, end_ms, pause_ms)

    def click(self, command):
        click_at(self.talon, command.action, command.point)

    def drag(self, command):
        drag_between(self.talon, command.source, command.destination)

    def current_view(self):
        """Return what the overlay should draw for the current step of the flow."""
        if self.is_grid_opened_by_voice():
            return EMPTY_VIEW

        return OverlayView(buttons=self.visible_buttons(), drag_marker=self.flow.drag_source)

    def current_animation(self, now_ms):
        """Return the dwell fill and the ring with the screen area that covers both, or None when neither is showing."""
        if self.is_grid_opened_by_voice():
            return None

        fill = self.current_fill()
        ring = self.feedback_ring(now_ms)
        areas = [area for area in (self.fill_area(fill), ring_area(ring)) if area is not None]
        if not areas:
            return None

        return AnimationView(covering_pixel_rect(areas), fill, ring)

    def fill_area(self, fill):
        """Return the area of the target being filled, so the animation canvas does not move while the fill grows."""
        if fill is None:
            return None

        return self.dwell_target.rect

    def feedback_ring(self, now_ms):
        """Return a ring around the action point that shrinks to nothing during the feedback pause, or None when there is no feedback pause."""
        if self.feedback is None:
            return None

        return Ring(self.feedback.point, RING_RADIUS * self.feedback_remaining(now_ms))

    def feedback_remaining(self, now_ms):
        """Return the share of the feedback pause still to run, from 1 at the start to 0 at the end."""
        if self.feedback.duration_ms <= 0:
            return 0.0

        remaining_ms = self.feedback.end_ms - now_ms
        return clamp(remaining_ms / self.feedback.duration_ms, 0, 1)

    def visible_buttons(self):
        """Return the toolbar while the grid is open, and the launch button otherwise."""
        if self.flow.state == GRID_OPEN:
            return tuple(self.toolbar_button(target) for target in self.toolbar())

        return (ButtonView(LAUNCH_BUTTON, self.launch_target().rect, False, False),)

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

    def show_animation(self, animation):
        """Redraw the animation canvas when the fill or the ring changed."""
        if animation == self.animation:
            return

        self.animation = animation
        self.talon.redraw_animation(animation_area(animation))


def ring_area(ring):
    """Return the area of the ring at its largest size, so the animation canvas does not move while the ring shrinks. Return None when there is no ring."""
    if ring is None:
        return None

    reach = RING_RADIUS + RING_WIDTH
    center_x, center_y = ring.center
    return Rect(center_x - reach, center_y - reach, 2 * reach, 2 * reach)


def animation_area(animation):
    """Return the screen area the animation canvas covers, or None when there is no fill or ring to draw."""
    if animation is None:
        return None

    return animation.area
