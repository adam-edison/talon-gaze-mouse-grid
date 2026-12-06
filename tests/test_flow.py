"""Unit tests for gaze_grid.flow. Run from the repository root: python3 -m unittest discover tests

Each test compares one result: the commands an event returned, plus the flow's step,
selected action and drag source after the event.

Talon loads every .py file in the user folder, including this one. Inside Talon the
import below is skipped, so the test classes are defined but never run.
"""

import sys
import unittest

RUNNING_IN_TALON = "talon" in sys.modules

if not RUNNING_IN_TALON:
    from gaze_grid.flow import (
        CLICK_ACTIONS,
        GRID_OPEN,
        IDLE,
        WAITING_FOR_FIXATION,
        ZOOM,
        ActionFeedback,
        Back,
        ClickAction,
        Click,
        Close,
        Drag,
        Narrow,
        OpenGridAt,
        SoundlessFlow,
    )

FIXATION_POINT = (700, 400)
CELL_POINT = (712, 405)
SOURCE_POINT = (300, 200)
DESTINATION_POINT = (1500, 900)


def result(flow, commands):
    """Return the commands and the flow's state after an event, as one object to compare."""
    return {
        "commands": commands,
        "state": flow.state,
        "selected": flow.selected,
        "drag_source": flow.drag_source,
    }


def expected(commands, state, selected=None, drag_source=None):
    return {
        "commands": commands,
        "state": state,
        "selected": selected or ZOOM,
        "drag_source": drag_source,
    }


def open_grid(flow):
    """Dwell on the launch button, then fixate on the target, so the grid opens."""
    flow.launch_fired()
    return flow.fixation_fired(FIXATION_POINT)


def click_with(button):
    """Open the grid, select button, dwell on a cell, and return the result of the cell dwell."""
    flow = SoundlessFlow()
    open_grid(flow)
    flow.toolbar_fired(button)
    commands = flow.cell_fired(CELL_POINT)
    return result(flow, commands)


def flow_with_drag_source():
    """Return a flow that has marked SOURCE_POINT as the drag source and is idle again."""
    flow = SoundlessFlow()
    open_grid(flow)
    flow.toolbar_fired("drag_start")
    flow.cell_fired(SOURCE_POINT)
    return flow


class LaunchTest(unittest.TestCase):
    def test_starts_idle_with_zoom_selected(self):
        flow = SoundlessFlow()
        self.assertEqual(result(flow, []), expected([], IDLE))

    def test_the_launch_dwell_starts_waiting_for_a_fixation(self):
        flow = SoundlessFlow()
        commands = flow.launch_fired()
        self.assertEqual(result(flow, commands), expected([], WAITING_FOR_FIXATION))

    def test_a_second_launch_dwell_stops_waiting(self):
        flow = SoundlessFlow()
        flow.launch_fired()
        commands = flow.launch_fired()
        self.assertEqual(result(flow, commands), expected([], IDLE))

    def test_a_fixation_while_idle_does_nothing(self):
        flow = SoundlessFlow()
        commands = flow.fixation_fired(FIXATION_POINT)
        self.assertEqual(result(flow, commands), expected([], IDLE))

    def test_a_fixation_while_waiting_opens_the_grid_there_with_zoom_selected(self):
        flow = SoundlessFlow()
        commands = open_grid(flow)
        self.assertEqual(result(flow, commands), expected([OpenGridAt(FIXATION_POINT)], GRID_OPEN))

    def test_a_launch_dwell_while_the_grid_is_open_does_nothing(self):
        flow = SoundlessFlow()
        open_grid(flow)
        commands = flow.launch_fired()
        self.assertEqual(result(flow, commands), expected([], GRID_OPEN))


class ZoomTest(unittest.TestCase):
    def test_a_cell_dwell_with_zoom_selected_zooms_at_the_point(self):
        flow = SoundlessFlow()
        open_grid(flow)
        commands = flow.cell_fired(CELL_POINT)
        self.assertEqual(result(flow, commands), expected([Narrow(CELL_POINT)], GRID_OPEN))

    def test_back_undoes_a_zoom_and_keeps_the_selected_action(self):
        flow = SoundlessFlow()
        open_grid(flow)
        flow.toolbar_fired("right")
        commands = flow.toolbar_fired("back")
        self.assertEqual(result(flow, commands), expected([Back()], GRID_OPEN, selected="right"))

    def test_toolbar_and_cell_dwells_while_the_grid_is_closed_do_nothing(self):
        flow = SoundlessFlow()
        flow.launch_fired()
        commands = flow.toolbar_fired("left") + flow.cell_fired(CELL_POINT)
        self.assertEqual(result(flow, commands), expected([], WAITING_FOR_FIXATION))


class ClickTest(unittest.TestCase):
    def test_each_click_action_closes_the_grid_shows_the_feedback_and_clicks_at_the_point(self):
        results = {button: click_with(button) for button in CLICK_ACTIONS}
        expected_results = {
            button: expected([Close(), ActionFeedback(CELL_POINT), Click(action, CELL_POINT)], IDLE)
            for button, action in CLICK_ACTIONS.items()
        }
        self.assertEqual(results, expected_results)

    def test_the_click_actions_match_the_toolbar_buttons(self):
        expected_actions = {
            "left": ClickAction(0, 1, ()),
            "right": ClickAction(1, 1, ()),
            "middle": ClickAction(2, 1, ()),
            "double": ClickAction(0, 2, ()),
            "triple": ClickAction(0, 3, ()),
            "cmd": ClickAction(0, 1, ("cmd",)),
            "shift": ClickAction(0, 1, ("shift",)),
            "ctrl": ClickAction(0, 1, ("ctrl",)),
        }
        self.assertEqual(CLICK_ACTIONS, expected_actions)

    def test_a_selected_action_stays_selected_through_zooms(self):
        flow = SoundlessFlow()
        open_grid(flow)
        flow.toolbar_fired("double")
        flow.toolbar_fired("zoom")
        flow.cell_fired(CELL_POINT)
        flow.toolbar_fired("left")
        commands = flow.toolbar_fired("back")
        self.assertEqual(result(flow, commands), expected([Back()], GRID_OPEN, selected="left"))

    def test_the_next_grid_after_a_click_opens_with_zoom_selected(self):
        flow = SoundlessFlow()
        open_grid(flow)
        flow.toolbar_fired("right")
        flow.cell_fired(CELL_POINT)
        commands = open_grid(flow)
        self.assertEqual(result(flow, commands), expected([OpenGridAt(FIXATION_POINT)], GRID_OPEN))


class CancelTest(unittest.TestCase):
    def test_the_cancel_button_closes_the_grid_and_clears_the_selection_and_drag_source(self):
        flow = flow_with_drag_source()
        open_grid(flow)
        flow.toolbar_fired("drag_end")
        commands = flow.toolbar_fired("cancel")
        self.assertEqual(result(flow, commands), expected([Close()], IDLE))

    def test_cancel_while_waiting_for_a_fixation_returns_to_idle(self):
        flow = SoundlessFlow()
        flow.launch_fired()
        commands = flow.cancel()
        self.assertEqual(result(flow, commands), expected([], IDLE))

    def test_cancel_while_idle_clears_the_drag_source(self):
        flow = flow_with_drag_source()
        commands = flow.cancel()
        self.assertEqual(result(flow, commands), expected([], IDLE))


class GridClosedTest(unittest.TestCase):
    def test_a_grid_closed_by_voice_returns_to_idle_with_zoom_selected_and_keeps_the_drag_source(self):
        flow = flow_with_drag_source()
        open_grid(flow)
        flow.toolbar_fired("drag_end")
        flow.grid_closed()
        self.assertEqual(result(flow, []), expected([], IDLE, drag_source=SOURCE_POINT))

    def test_a_grid_closed_while_waiting_for_a_fixation_keeps_waiting(self):
        flow = SoundlessFlow()
        flow.launch_fired()
        flow.grid_closed()
        self.assertEqual(result(flow, []), expected([], WAITING_FOR_FIXATION))


class DragTest(unittest.TestCase):
    def test_drag_start_marks_the_source_closes_the_grid_and_shows_the_feedback_without_pressing(self):
        flow = SoundlessFlow()
        open_grid(flow)
        flow.toolbar_fired("drag_start")
        commands = flow.cell_fired(SOURCE_POINT)
        self.assertEqual(
            result(flow, commands),
            expected([Close(), ActionFeedback(SOURCE_POINT)], IDLE, drag_source=SOURCE_POINT),
        )

    def test_the_drag_source_survives_opening_the_grid_again(self):
        flow = flow_with_drag_source()
        commands = open_grid(flow)
        self.assertEqual(
            result(flow, commands),
            expected([OpenGridAt(FIXATION_POINT)], GRID_OPEN, drag_source=SOURCE_POINT),
        )

    def test_drag_end_drags_from_the_source_to_the_point_and_forgets_the_source(self):
        flow = flow_with_drag_source()
        open_grid(flow)
        flow.toolbar_fired("drag_end")
        commands = flow.cell_fired(DESTINATION_POINT)
        self.assertEqual(
            result(flow, commands),
            expected([Close(), ActionFeedback(DESTINATION_POINT), Drag(SOURCE_POINT, DESTINATION_POINT)], IDLE),
        )

    def test_drag_end_without_a_source_keeps_zoom_selected(self):
        flow = SoundlessFlow()
        open_grid(flow)
        flow.toolbar_fired("drag_end")
        commands = flow.cell_fired(CELL_POINT)
        self.assertEqual(result(flow, commands), expected([Narrow(CELL_POINT)], GRID_OPEN))


if __name__ == "__main__":
    unittest.main()
