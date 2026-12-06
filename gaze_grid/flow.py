"""The soundless mode flow: which step of a click the user is on, and what Talon must do next.

Each event method takes one dwell result and returns a list of commands. The Talon side
only runs the commands. Every point is a real-screen point. Nothing here imports Talon.
"""

from dataclasses import dataclass

IDLE = "idle"
WAITING_FOR_FIXATION = "waiting_for_fixation"
GRID_OPEN = "grid_open"

ZOOM = "zoom"
BACK = "back"
CANCEL = "cancel"
DRAG_START = "drag_start"
DRAG_END = "drag_end"

LEFT_BUTTON = 0
RIGHT_BUTTON = 1
MIDDLE_BUTTON = 2


@dataclass(frozen=True)
class ClickAction:
    button: int
    count: int
    modifiers: tuple


CLICK_ACTIONS = {
    "left": ClickAction(LEFT_BUTTON, 1, ()),
    "right": ClickAction(RIGHT_BUTTON, 1, ()),
    "middle": ClickAction(MIDDLE_BUTTON, 1, ()),
    "double": ClickAction(LEFT_BUTTON, 2, ()),
    "triple": ClickAction(LEFT_BUTTON, 3, ()),
    "cmd": ClickAction(LEFT_BUTTON, 1, ("cmd",)),
    "shift": ClickAction(LEFT_BUTTON, 1, ("shift",)),
    "ctrl": ClickAction(LEFT_BUTTON, 1, ("ctrl",)),
}


@dataclass(frozen=True)
class OpenGridAt:
    point: tuple


@dataclass(frozen=True)
class Narrow:
    point: tuple


@dataclass(frozen=True)
class Back:
    pass


@dataclass(frozen=True)
class Close:
    pass


@dataclass(frozen=True)
class ActionFeedback:
    """Keep the cursor still at point for a moment and show a shrinking ring there, so the user sees where the action happened."""

    point: tuple


@dataclass(frozen=True)
class Click:
    action: ClickAction
    point: tuple


@dataclass(frozen=True)
class Drag:
    source: tuple
    destination: tuple


class SoundlessFlow:
    """Track the step of a soundless click, the selected toolbar action, and the marked drag source."""

    def __init__(self):
        self.state = IDLE
        self.selected = ZOOM
        self.drag_source = None

    def launch_fired(self):
        """Start waiting for a fixation when idle, or stop waiting when already waiting."""
        if self.state == GRID_OPEN:
            return []

        if self.state == WAITING_FOR_FIXATION:
            self.state = IDLE
            return []

        self.state = WAITING_FOR_FIXATION
        return []

    def fixation_fired(self, point):
        """Open the grid around point with Zoom selected, when waiting for a fixation."""
        if self.state != WAITING_FOR_FIXATION:
            return []

        self.state = GRID_OPEN
        self.selected = ZOOM
        return [OpenGridAt(point)]

    def toolbar_fired(self, button):
        """Run Back or Cancel, or select any other toolbar action, while the grid is open."""
        if self.state != GRID_OPEN:
            return []

        if button == BACK:
            return [Back()]

        if button == CANCEL:
            return self.cancel()

        if button == DRAG_END and self.drag_source is None:
            return []

        self.selected = button
        return []

    def cell_fired(self, point):
        """Zoom at point with Zoom selected, or perform the selected action at point and return to idle."""
        if self.state != GRID_OPEN:
            return []

        if self.selected == ZOOM:
            return [Narrow(point)]

        commands = self.perform_selected_action(point)
        self.state = IDLE
        self.selected = ZOOM
        return commands

    def perform_selected_action(self, point):
        """Return the commands for the selected action at point."""
        if self.selected == DRAG_START:
            return self.mark_drag_source(point)

        if self.selected == DRAG_END:
            return self.drag_to(point)

        action = CLICK_ACTIONS[self.selected]
        return [Close(), ActionFeedback(point), Click(action, point)]

    def mark_drag_source(self, point):
        """Store point as the drag source, close the grid, and show the action feedback at point. No mouse button goes down yet."""
        self.drag_source = point
        return [Close(), ActionFeedback(point)]

    def drag_to(self, point):
        """Close the grid, show the action feedback at point, drag from the marked source to point, and forget the source."""
        source = self.drag_source
        self.drag_source = None
        return [Close(), ActionFeedback(point), Drag(source, point)]

    def grid_closed(self):
        """Return to idle with Zoom selected after the grid closed without a flow command. The drag source stays."""
        if self.state != GRID_OPEN:
            return

        self.state = IDLE
        self.selected = ZOOM

    def cancel(self):
        """Return to idle with Zoom selected and no drag source, closing the grid when it is open."""
        grid_was_open = self.state == GRID_OPEN
        self.state = IDLE
        self.selected = ZOOM
        self.drag_source = None
        if not grid_was_open:
            return []

        return [Close()]
