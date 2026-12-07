"""Unit tests for gaze_grid.controller, run against FakeTalon.

Run from the repository root: python3 -m unittest discover tests

Talon loads every .py file in the user folder, including this one. Inside Talon the
imports below are skipped, so the test classes are defined but never run.
"""

import sys
import unittest

RUNNING_IN_TALON = "talon" in sys.modules

if not RUNNING_IN_TALON:
    from fake_talon import CLOSED_CANVAS, FakeTalon
    from gaze_grid.controller import GRID_MODE, OFF_GRID_NOTICE, GazeMouseGrid, TrackingState
    from gaze_grid.geometry import Rect

SHOWN_CANVAS = {"open": True, "drawing": True, "hidden": False}


def open_grid(talon, gaze=(960, 540)):
    """Open a grid with the gaze at the given point, and run the settle and screenshot timers."""
    grid = GazeMouseGrid(talon)
    talon.gaze = gaze
    grid.activate()
    talon.run_timers()
    return grid


def narrow_at(talon, grid, gaze):
    """Look at the given point and narrow, then run the screenshot timer."""
    talon.gaze = gaze
    grid.narrow_at_cursor()
    talon.run_timers()


class OpenTest(unittest.TestCase):
    def test_zooms_to_half_the_screen_around_the_gaze(self):
        grid = open_grid(FakeTalon(), gaze=(960, 540))
        self.assertEqual(grid.rect, Rect(480, 270, 960, 540))

    def test_keeps_the_zoomed_area_on_screen_near_a_corner(self):
        grid = open_grid(FakeTalon(), gaze=(100, 100))
        self.assertEqual(grid.rect, Rect(0, 0, 960, 540))

    def test_shows_the_grid_over_a_screenshot_of_the_zoomed_area(self):
        talon = FakeTalon()
        open_grid(talon)
        self.assertEqual((talon.canvas, talon.captures), (SHOWN_CANVAS, [Rect(480, 270, 960, 540)]))

    def test_switches_from_command_and_dictation_to_grid_mode(self):
        talon = FakeTalon(modes=("command", "dictation"))
        open_grid(talon)
        self.assertEqual(talon.modes, {GRID_MODE})

    def test_leaves_control_mouse_on_and_control1_off(self):
        talon = FakeTalon()
        open_grid(talon)
        self.assertEqual(talon.tracking, TrackingState(zoom=False, control=True, control1=False))

    def test_turns_zoom_mouse_off(self):
        talon = FakeTalon(tracking=TrackingState(zoom=True, control=False, control1=False))
        open_grid(talon)
        self.assertEqual(talon.tracking, TrackingState(zoom=False, control=True, control1=False))

    def test_opening_again_while_open_keeps_the_zoomed_area(self):
        talon = FakeTalon()
        grid = open_grid(talon, gaze=(960, 540))
        talon.gaze = (100, 100)
        grid.activate()
        talon.run_timers()
        self.assertEqual(grid.rect, Rect(480, 270, 960, 540))


class NarrowTest(unittest.TestCase):
    def test_zooms_into_the_cell_under_the_gaze_and_highlights_it(self):
        talon = FakeTalon()
        grid = open_grid(talon)
        narrow_at(talon, grid, (500, 290))
        self.assertEqual((grid.rect, grid.hint_pos), (Rect(480, 270, 480, 270), (560, 315)))

    def test_takes_a_new_screenshot_of_the_narrowed_area(self):
        talon = FakeTalon()
        grid = open_grid(talon)
        narrow_at(talon, grid, (500, 290))
        self.assertEqual(talon.captures, [Rect(480, 270, 960, 540), Rect(480, 270, 480, 270)])

    def test_does_nothing_while_the_grid_is_closed(self):
        talon = FakeTalon()
        grid = GazeMouseGrid(talon)
        grid.narrow_at_cursor()
        self.assertEqual(talon.captures, [])

    def test_closing_before_the_screenshot_is_due_takes_no_screenshot_and_shows_the_overlay_again(self):
        talon = FakeTalon()
        grid = open_grid(talon)
        talon.gaze = (500, 290)
        grid.narrow_at_cursor()
        grid.deactivate()
        talon.run_timers()
        self.assertEqual({"captures": len(talon.captures), "overlay hidden": talon.overlay["hidden"]}, {
            "captures": 1,
            "overlay hidden": False,
        })


class ClickTest(unittest.TestCase):
    def test_left_clicks_the_real_point_under_the_gaze(self):
        talon = FakeTalon()
        grid = open_grid(talon)
        narrow_at(talon, grid, (500, 290))
        talon.gaze = (720, 405)
        grid.click()
        self.assertEqual(talon.clicks, [(0, (600, 337.5))])

    def test_closes_the_grid(self):
        talon = FakeTalon()
        grid = open_grid(talon)
        grid.click()
        self.assertEqual((talon.canvas, grid.active), (CLOSED_CANVAS, False))

    def test_switches_back_to_command_and_dictation(self):
        talon = FakeTalon(modes=("command", "dictation"))
        grid = open_grid(talon)
        grid.click()
        self.assertEqual(talon.modes, {"command", "dictation"})

    def test_turns_zoom_mouse_back_on(self):
        talon = FakeTalon(tracking=zoom_only())
        grid = open_grid(talon)
        grid.click()
        self.assertEqual(talon.tracking, zoom_only())

    def test_turns_control1_back_on(self):
        control1_only = TrackingState(zoom=False, control=False, control1=True)
        talon = FakeTalon(tracking=control1_only)
        grid = open_grid(talon)
        grid.click()
        self.assertEqual(talon.tracking, control1_only)

    def test_clicks_the_target_with_control_mouse_paused_when_control_mouse_was_on_before_opening(self):
        talon = FakeTalon(tracking=TrackingState(zoom=False, control=True, control1=False))
        grid = open_grid(talon)
        narrow_at(talon, grid, (500, 290))
        talon.gaze = (720, 405)
        grid.click()
        self.assertEqual({"clicks": talon.clicks, "control mouse": talon.tracking.control}, {
            "clicks": [(0, (600, 337.5))],
            "control mouse": True,
        })

    def test_a_click_before_the_grid_shows_does_nothing_and_the_grid_still_opens_in_grid_mode(self):
        talon = FakeTalon(modes=("command", "dictation"))
        grid = GazeMouseGrid(talon)
        grid.activate()
        grid.click()
        talon.run_timers()
        self.assertEqual({"clicks": talon.clicks, "grid shown": grid.active, "modes": talon.modes}, {
            "clicks": [],
            "grid shown": True,
            "modes": {GRID_MODE},
        })

    def test_refuses_to_click_when_the_gaze_is_outside_the_grid(self):
        talon = FakeTalon()
        grid = open_grid(talon)
        talon.gaze = (100, 100)
        grid.click()
        self.assertEqual((talon.notices, talon.clicks, grid.active), (["Cursor is outside the grid"], [], True))


class CloseTest(unittest.TestCase):
    def test_closes_without_clicking_and_leaves_the_mouse_on_the_target(self):
        talon = FakeTalon()
        grid = open_grid(talon)
        talon.gaze = (720, 405)
        grid.deactivate()
        self.assertEqual((talon.clicks, talon.mouse, talon.canvas), ([], (720, 405), CLOSED_CANVAS))

    def test_switches_back_to_the_saved_modes(self):
        talon = FakeTalon(modes=("command",))
        grid = open_grid(talon)
        grid.deactivate()
        self.assertEqual(talon.modes, {"command"})

    def test_switches_back_to_the_saved_modes_after_opening_twice(self):
        talon = FakeTalon(modes=("command",))
        grid = open_grid(talon)
        grid.activate()
        talon.run_timers()
        grid.deactivate()
        self.assertEqual(talon.modes, {"command"})

    def test_restores_eye_tracking_after_opening_twice_before_the_gaze_settles(self):
        talon = FakeTalon()
        grid = GazeMouseGrid(talon)
        grid.activate()
        grid.activate()
        talon.run_timers()
        grid.deactivate()
        self.assertEqual(talon.tracking, TrackingState(zoom=False, control=False, control1=False))

    def test_toggle_opens_a_closed_grid_and_closes_an_open_one(self):
        talon = FakeTalon()
        grid = GazeMouseGrid(talon)
        grid.toggle()
        talon.run_timers()
        opened = grid.active
        grid.toggle()
        self.assertEqual((opened, grid.active), (True, False))

    def test_toggle_before_the_gaze_settles_stops_the_grid_from_showing(self):
        talon = FakeTalon()
        grid = GazeMouseGrid(talon)
        grid.toggle()
        grid.toggle()
        talon.run_timers()
        self.assertEqual((grid.active, talon.canvas, talon.captures), (False, CLOSED_CANVAS, []))

    def test_toggle_before_the_gaze_settles_restores_modes_and_eye_tracking(self):
        control1_only = TrackingState(zoom=False, control=False, control1=True)
        talon = FakeTalon(modes=("command",), tracking=control1_only)
        grid = GazeMouseGrid(talon)
        grid.toggle()
        grid.toggle()
        talon.run_timers()
        self.assertEqual((talon.modes, talon.tracking), ({"command"}, control1_only))

    def test_toggle_opens_again_after_closing_before_the_gaze_settles(self):
        talon = FakeTalon()
        grid = GazeMouseGrid(talon)
        grid.toggle()
        grid.toggle()
        grid.toggle()
        talon.run_timers()
        self.assertEqual((grid.active, talon.canvas), (True, SHOWN_CANVAS))


def zoom_only():
    """Eye tracking with only zoom mouse on."""
    return TrackingState(zoom=True, control=False, control1=False)


class ZoomMouseTest(unittest.TestCase):
    def test_ends_the_zoom_and_turns_zoom_mouse_off_before_the_gaze_settles(self):
        talon = FakeTalon(tracking=zoom_only())
        grid = GazeMouseGrid(talon)
        grid.activate()
        self.assertEqual((talon.zoom_cancels, talon.tracking.zoom), (1, False))

    def test_does_not_end_a_zoom_when_zoom_mouse_is_off(self):
        talon = FakeTalon()
        open_grid(talon)
        self.assertEqual(talon.zoom_cancels, 0)

    def test_turns_zoom_mouse_back_on_after_closing_before_the_gaze_settles(self):
        talon = FakeTalon(tracking=zoom_only())
        grid = GazeMouseGrid(talon)
        grid.toggle()
        grid.toggle()
        talon.run_timers()
        self.assertEqual(talon.tracking, zoom_only())


class CursorTest(unittest.TestCase):
    def test_shows_the_cursor_after_closing(self):
        talon = FakeTalon(tracking=zoom_only())
        grid = open_grid(talon)
        talon.cursor_visible = False
        grid.deactivate()
        self.assertTrue(talon.cursor_visible)

    def test_shows_the_cursor_after_clicking(self):
        talon = FakeTalon(tracking=zoom_only())
        grid = open_grid(talon)
        talon.cursor_visible = False
        grid.click()
        self.assertTrue(talon.cursor_visible)

    def test_shows_the_cursor_after_closing_before_the_gaze_settles(self):
        talon = FakeTalon(tracking=zoom_only())
        grid = GazeMouseGrid(talon)
        grid.activate()
        talon.cursor_visible = False
        grid.deactivate()
        self.assertTrue(talon.cursor_visible)


def fail(*args):
    """Stand in for a Talon call that raises an error."""
    raise RuntimeError("simulated Talon failure")


class ModeSafetyTest(unittest.TestCase):
    def test_switches_to_grid_mode_before_the_gaze_settles(self):
        talon = FakeTalon(modes=("command", "dictation"))
        grid = GazeMouseGrid(talon)
        grid.activate()
        self.assertEqual(talon.modes, {GRID_MODE})

    def test_switches_back_to_the_saved_modes_when_opening_the_canvas_fails(self):
        talon = FakeTalon(modes=("command", "dictation"))
        talon.open_canvas = fail
        grid = GazeMouseGrid(talon)
        self.assertRaises(RuntimeError, grid.activate)
        self.assertEqual(talon.modes, {"command", "dictation"})

    def test_switches_back_to_the_saved_modes_when_showing_the_grid_fails(self):
        talon = FakeTalon(modes=("command", "dictation"))
        talon.start_drawing = fail
        grid = GazeMouseGrid(talon)
        grid.activate()
        self.assertRaises(RuntimeError, talon.run_timers)
        self.assertEqual(talon.modes, {"command", "dictation"})

    def test_opens_after_an_earlier_opening_failed(self):
        talon = FakeTalon(modes=("command", "dictation"))
        talon.start_drawing = fail
        grid = GazeMouseGrid(talon)
        grid.activate()
        self.assertRaises(RuntimeError, talon.run_timers)
        del talon.start_drawing
        grid.activate()
        talon.run_timers()
        self.assertEqual((grid.active, talon.modes), (True, {GRID_MODE}))

    def test_switches_back_to_the_saved_modes_when_closing_fails(self):
        talon = FakeTalon(modes=("command",))
        grid = open_grid(talon)
        talon.close_canvas = fail
        self.assertRaises(RuntimeError, grid.deactivate)
        self.assertEqual(talon.modes, {"command"})

    def test_switches_back_to_the_saved_modes_when_clicking_fails(self):
        talon = FakeTalon(modes=("command",))
        grid = open_grid(talon)
        talon.mouse_click = fail
        self.assertRaises(RuntimeError, grid.click)
        self.assertEqual(talon.modes, {"command"})

    def test_cancelling_before_the_gaze_settles_does_not_turn_on_modes_saved_by_an_earlier_grid(self):
        talon = FakeTalon(modes=("command", "dictation"))
        grid = open_grid(talon)
        grid.deactivate()
        talon.modes = {"command"}
        grid.toggle()
        grid.toggle()
        talon.run_timers()
        self.assertEqual(talon.modes, {"command"})


def mark_drag_source(talon, gaze):
    """Open a grid, look at gaze, and mark the target under the gaze as the drag source."""
    grid = open_grid(talon)
    talon.gaze = gaze
    grid.drag_start()
    return grid


class ParrotDragTest(unittest.TestCase):
    def test_drag_start_stores_the_source_and_closes_the_grid_without_pressing(self):
        talon = FakeTalon(modes=("command",))
        grid = mark_drag_source(talon, (600, 300))
        presses = [event for event in talon.inputs if event[0] == "press"]
        result = {"source": grid.drag_source, "grid open": grid.is_open(), "modes": talon.modes, "presses": presses}
        self.assertEqual(result, {"source": (600, 300), "grid open": False, "modes": {"command"}, "presses": []})

    def test_drag_end_presses_at_the_source_moves_in_steps_and_releases_at_the_destination(self):
        talon = FakeTalon()
        grid = mark_drag_source(talon, (600, 300))
        talon.gaze = (960, 540)
        grid.activate()
        talon.run_timers()
        talon.inputs = []
        talon.gaze = (1000, 700)
        grid.drag_end()
        presses = [event for event in talon.inputs if event[0] in ("press", "release")]
        moves = [event for event in talon.inputs if event[0] == "move"]
        result = {"press and release": presses, "moves": len(moves), "control mouse": talon.tracking.control}
        expected = {
            "press and release": [("press", 0, (600, 300)), ("release", 0, (1000, 700))],
            "moves": 12,
            "control mouse": False,
        }
        self.assertEqual(result, expected)

    def test_drag_end_without_a_source_keeps_the_grid_open(self):
        talon = FakeTalon()
        grid = open_grid(talon)
        grid.drag_end()
        self.assertEqual((grid.is_open(), talon.inputs.count(("press", 0, (960, 540)))), (True, 0))

    def test_drag_start_refuses_when_the_gaze_is_outside_the_grid(self):
        talon = FakeTalon()
        grid = mark_drag_source(talon, (100, 100))
        self.assertEqual((grid.drag_source, grid.is_open(), talon.notices), (None, True, [OFF_GRID_NOTICE]))


if __name__ == "__main__":
    unittest.main()
