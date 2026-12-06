"""Unit tests for gaze_grid.layout. Run from the repository root: python3 -m unittest discover tests

Talon loads every .py file in the user folder, including this one. Inside Talon the
import below is skipped, so the test classes are defined but never run.
"""

import sys
import unittest

RUNNING_IN_TALON = "talon" in sys.modules

if not RUNNING_IN_TALON:
    from gaze_grid.dwell import hit_target
    from gaze_grid.geometry import Rect, calc_draw_rect
    from gaze_grid.layout import (
        GridHistory,
        fit_grid,
        icon_rect,
        launch_rect,
        prompt_rect,
        toolbar_targets,
    )

BUTTON_SIZE = 120
TOOLBAR_DWELL_MS = 1500
DEFAULT_RATIO = 0.5
SCREEN_SIZES = [(1920, 1080), (1512, 982), (1280, 720), (1080, 1920)]


def screen(width, height):
    return Rect(0, 0, width, height)


def rounded(rect):
    """Round each field of rect to 2 decimals, so float results compare exactly."""
    return Rect(*[round(value, 2) for value in rect])


def first_grid(screen_rect):
    """Return the drawn grid for the whole screen at the default display ratio."""
    return fit_grid(screen_rect, screen_rect, DEFAULT_RATIO, BUTTON_SIZE)


def toolbar_for(screen_rect, is_mac=True):
    grid = first_grid(screen_rect)
    return toolbar_targets(grid, BUTTON_SIZE, TOOLBAR_DWELL_MS, is_mac)


def is_inside(inner, outer):
    """Report whether inner lies inside outer, edges included."""
    fits_x = outer.x <= inner.x and inner.x + inner.width <= outer.x + outer.width
    fits_y = outer.y <= inner.y and inner.y + inner.height <= outer.y + outer.height
    return fits_x and fits_y


def overlaps(a, b):
    """Report whether a and b share any area. Rects that only touch at an edge do not overlap."""
    apart_x = a.x + a.width <= b.x or b.x + b.width <= a.x
    apart_y = a.y + a.height <= b.y or b.y + b.height <= a.y
    return not (apart_x or apart_y)


class LaunchRectTest(unittest.TestCase):
    def test_default_is_flush_with_the_bottom_in_the_middle_at_1920(self):
        rect = launch_rect(screen(1920, 1080), 0.5, 1.0, 70, 70)
        self.assertEqual(rect, Rect(925, 1010, 70, 70))

    def test_default_is_flush_with_the_bottom_in_the_middle_at_2560(self):
        rect = launch_rect(screen(2560, 1440), 0.5, 1.0, 70, 70)
        self.assertEqual(rect, Rect(1245, 1370, 70, 70))

    def test_the_fractions_place_the_centre_of_the_button(self):
        rect = launch_rect(screen(1920, 1080), 0.25, 0.5, 70, 70)
        self.assertEqual(rect, Rect(445, 505, 70, 70))

    def test_the_button_stays_inside_a_screen_area_that_leaves_out_the_menu_bar_and_the_dock(self):
        rect = launch_rect(Rect(0, 25, 1920, 975), 0.5, 1.0, 70, 70)
        self.assertEqual(rect, Rect(925, 930, 70, 70))

    def test_positions_past_the_bottom_right_are_kept_on_screen(self):
        rect = launch_rect(screen(1920, 1080), 1.2, 1.5, 70, 70)
        self.assertEqual(rect, Rect(1850, 1010, 70, 70))

    def test_positions_past_the_top_left_are_kept_on_screen(self):
        rect = launch_rect(screen(1920, 1080), -0.5, -0.5, 70, 70)
        self.assertEqual(rect, Rect(0, 0, 70, 70))

    def test_a_button_larger_than_the_screen_is_shrunk_to_the_screen(self):
        rect = launch_rect(screen(1920, 1080), 0.5625, 0.0, 3000, 2000)
        self.assertEqual(rect, Rect(0, 0, 1920, 1080))


class PromptRectTest(unittest.TestCase):
    def test_the_prompt_is_centred_under_the_launch_button(self):
        rect = prompt_rect(screen(1920, 1080), Rect(1045, 0, 70, 70), 440, 48, 10)
        self.assertEqual(rect, Rect(860, 80, 440, 48))

    def test_the_prompt_goes_above_a_launch_button_at_the_bottom_of_the_screen(self):
        rect = prompt_rect(screen(1920, 1080), Rect(1045, 1010, 70, 70), 440, 48, 10)
        self.assertEqual(rect, Rect(860, 952, 440, 48))

    def test_the_prompt_stays_on_screen_beside_a_launch_button_in_a_corner(self):
        rect = prompt_rect(screen(1920, 1080), Rect(1850, 0, 70, 70), 440, 48, 10)
        self.assertEqual(rect, Rect(1480, 80, 440, 48))


class FitGridTest(unittest.TestCase):
    def test_the_default_ratio_leaves_room_for_the_toolbar_on_every_screen(self):
        screens = [screen(*size) for size in SCREEN_SIZES]
        shrunk = [first_grid(rect) != calc_draw_rect(rect, rect, DEFAULT_RATIO) for rect in screens]
        self.assertEqual(shrunk, [False, False, False, False])

    def test_a_large_ratio_shrinks_the_grid_to_fit_inside_the_toolbar(self):
        screen_rect = screen(1920, 1080)
        grid = fit_grid(screen_rect, screen_rect, 0.8, BUTTON_SIZE)
        self.assertEqual(rounded(grid), Rect(213.33, 120, 1493.33, 840))


class ToolbarTest(unittest.TestCase):
    def test_places_every_button_around_the_grid_at_1920(self):
        buttons = {target.target_id: target.rect for target in toolbar_for(screen(1920, 1080))}
        expected = {
            "zoom": Rect(600, 150, 120, 120),
            "left": Rect(720, 150, 120, 120),
            "right": Rect(840, 150, 120, 120),
            "middle": Rect(960, 150, 120, 120),
            "double": Rect(1080, 150, 120, 120),
            "triple": Rect(1200, 150, 120, 120),
            "cmd": Rect(660, 810, 120, 120),
            "shift": Rect(780, 810, 120, 120),
            "ctrl": Rect(900, 810, 120, 120),
            "drag_start": Rect(1020, 810, 120, 120),
            "drag_end": Rect(1140, 810, 120, 120),
            "back": Rect(360, 480, 120, 120),
            "cancel": Rect(1440, 480, 120, 120),
        }
        self.assertEqual(buttons, expected)

    def test_every_button_is_on_screen(self):
        screens = [screen(*size) for size in SCREEN_SIZES]
        off_screen = [
            (rect.width, target.target_id)
            for rect in screens
            for target in toolbar_for(rect)
            if not is_inside(target.rect, rect)
        ]
        self.assertEqual(off_screen, [])

    def test_no_button_overlaps_the_grid(self):
        screens = [screen(*size) for size in SCREEN_SIZES]
        on_grid = [
            (rect.width, target.target_id)
            for rect in screens
            for target in toolbar_for(rect)
            if overlaps(target.rect, first_grid(rect))
        ]
        self.assertEqual(on_grid, [])

    def test_no_two_buttons_overlap(self):
        targets = toolbar_for(screen(1080, 1920))
        pairs = [
            (a.target_id, b.target_id)
            for index, a in enumerate(targets)
            for b in targets[index + 1:]
            if overlaps(a.rect, b.rect)
        ]
        self.assertEqual(pairs, [])

    def test_leaves_out_cmd_click_on_windows_and_linux(self):
        names = [target.target_id for target in toolbar_for(screen(1920, 1080), is_mac=False)]
        expected = [
            "zoom", "left", "right", "middle", "double", "triple",
            "shift", "ctrl", "drag_start", "drag_end",
            "back", "cancel",
        ]
        self.assertEqual(names, expected)

    def test_hit_testing_finds_the_button_under_the_gaze(self):
        target = hit_target(toolbar_for(screen(1920, 1080)), 1500, 540)
        self.assertEqual(target.target_id, "cancel")

    def test_hit_testing_finds_no_button_inside_the_grid(self):
        self.assertIsNone(hit_target(toolbar_for(screen(1920, 1080)), 960, 540))


class IconRectTest(unittest.TestCase):
    def test_centres_a_square_of_the_given_share_of_the_shorter_side(self):
        self.assertEqual(icon_rect(Rect(100, 50, 200, 100), 0.6), Rect(170, 70, 60, 60))


class GridHistoryTest(unittest.TestCase):
    def test_back_at_the_first_grid_keeps_the_current_area(self):
        current = Rect(0, 0, 1920, 1080)
        self.assertEqual(GridHistory().back(current), current)

    def test_back_returns_each_earlier_area_in_reverse_order(self):
        history = GridHistory()
        whole = Rect(0, 0, 1920, 1080)
        half = Rect(480, 270, 960, 540)
        quarter = Rect(720, 405, 480, 270)
        history.push(whole)
        history.push(half)
        areas = [history.back(quarter), history.back(half), history.back(whole)]
        self.assertEqual(areas, [half, whole, whole])

    def test_clear_drops_every_saved_area(self):
        history = GridHistory()
        history.push(Rect(0, 0, 1920, 1080))
        history.clear()
        current = Rect(480, 270, 960, 540)
        self.assertEqual(history.back(current), current)


if __name__ == "__main__":
    unittest.main()
