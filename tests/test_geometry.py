"""Unit tests for gaze_grid.geometry. Run from the repository root: python3 -m unittest discover tests

Talon loads every .py file in the user folder, including this one. Inside Talon the
import below is skipped, so the test classes are defined but never run.
"""

import sys
import unittest

RUNNING_IN_TALON = "talon" in sys.modules

if not RUNNING_IN_TALON:
    from gaze_grid.geometry import (
        Cell,
        Rect,
        calc_draw_rect,
        cell_at,
        cell_center,
        cell_rect,
        clamp,
        covering_pixel_rect,
        drag_path,
        map_to_target,
        narrow_centered_on,
        narrow_to_cell,
        recenter,
        rect_contains,
    )

SCREEN = (0, 0, 1920, 1080)
FULL_GRID = (480, 270, 960, 540)


class ClampTest(unittest.TestCase):
    def test_keeps_a_value_inside_the_range(self):
        self.assertEqual(clamp(5, 0, 10), 5)

    def test_raises_a_value_below_the_range_to_the_low_end(self):
        self.assertEqual(clamp(-3, 0, 10), 0)

    def test_lowers_a_value_above_the_range_to_the_high_end(self):
        self.assertEqual(clamp(12, 0, 10), 10)


class RectContainsTest(unittest.TestCase):
    def test_includes_a_point_inside(self):
        self.assertTrue(rect_contains(Rect(*FULL_GRID), 960, 540))

    def test_includes_points_on_the_edges(self):
        rect = Rect(*FULL_GRID)
        corners = [
            rect_contains(rect, 480, 270),
            rect_contains(rect, 1440, 810),
        ]
        self.assertEqual(corners, [True, True])

    def test_excludes_a_point_just_outside(self):
        self.assertFalse(rect_contains(Rect(*FULL_GRID), 479, 540))


class CoveringPixelRectTest(unittest.TestCase):
    def test_covers_every_rect(self):
        rect = covering_pixel_rect([Rect(100, 100, 50, 50), Rect(120, 80, 100, 40)])
        self.assertEqual(rect, Rect(100, 80, 120, 70))

    def test_rounds_out_to_whole_pixels(self):
        rect = covering_pixel_rect([Rect(10.5, 20.25, 30.5, 40.5)])
        self.assertEqual(rect, Rect(10, 20, 31, 41))


class CalcDrawRectTest(unittest.TestCase):
    def test_centres_a_wide_target_at_ratio_of_the_screen_width(self):
        target = Rect(0, 0, 960, 540)
        self.assertEqual(calc_draw_rect(Rect(*SCREEN), target, 0.5), Rect(*FULL_GRID))

    def test_centres_a_tall_target_at_ratio_of_the_screen_height(self):
        target = Rect(0, 0, 300, 600)
        self.assertEqual(calc_draw_rect(Rect(*SCREEN), target, 0.5), Rect(825, 270, 270, 540))

    def test_offsets_the_grid_on_a_second_screen(self):
        screen = Rect(1920, 0, 1920, 1080)
        target = Rect(1920, 0, 960, 540)
        self.assertEqual(calc_draw_rect(screen, target, 0.5), Rect(2400, 270, 960, 540))


class MapToTargetTest(unittest.TestCase):
    def test_maps_the_grid_centre_to_the_target_centre(self):
        target = Rect(100, 200, 400, 300)
        self.assertEqual(map_to_target(Rect(*FULL_GRID), target, 960, 540), (300, 350))

    def test_maps_the_grid_corner_to_the_target_corner(self):
        target = Rect(100, 200, 400, 300)
        self.assertEqual(map_to_target(Rect(*FULL_GRID), target, 1440, 810), (500, 500))

    def test_clamps_a_point_outside_the_grid_to_the_target_edge(self):
        target = Rect(100, 200, 400, 300)
        self.assertEqual(map_to_target(Rect(*FULL_GRID), target, 0, 540), (100, 350))


class CellAtTest(unittest.TestCase):
    def test_finds_the_cell_under_an_inside_point(self):
        rect = Rect(0, 0, 800, 400)
        self.assertEqual(cell_at(rect, 4, 450, 150), Cell(2, 1))

    def test_puts_a_point_on_a_grid_line_in_the_next_cell(self):
        rect = Rect(0, 0, 800, 400)
        self.assertEqual(cell_at(rect, 4, 200, 100), Cell(1, 1))

    def test_puts_the_top_left_corner_in_the_first_cell(self):
        rect = Rect(0, 0, 800, 400)
        self.assertEqual(cell_at(rect, 4, 0, 0), Cell(0, 0))

    def test_puts_the_bottom_right_corner_in_the_last_cell(self):
        rect = Rect(0, 0, 800, 400)
        self.assertEqual(cell_at(rect, 4, 800, 400), Cell(3, 3))

    def test_snaps_a_point_outside_to_the_nearest_edge_cell(self):
        rect = Rect(100, 100, 800, 400)
        self.assertEqual(cell_at(rect, 4, 2000, 0), Cell(3, 0))


class CellGeometryTest(unittest.TestCase):
    def test_cell_rect_returns_the_area_of_one_cell(self):
        rect = Rect(100, 100, 800, 400)
        self.assertEqual(cell_rect(rect, 4, Cell(2, 1)), Rect(500, 200, 200, 100))

    def test_cell_center_returns_the_middle_of_one_cell(self):
        rect = Rect(100, 100, 800, 400)
        self.assertEqual(cell_center(rect, 4, Cell(2, 1)), (600, 250))


class NarrowToCellTest(unittest.TestCase):
    def test_zooms_to_the_cell_and_one_neighbour_on_each_side(self):
        target = Rect(0, 0, 1920, 1080)
        result = narrow_to_cell(target, Rect(*SCREEN), 6, 1, Cell(2, 3))
        self.assertEqual(result, Rect(320, 360, 960, 540))

    def test_keeps_a_top_left_cell_region_inside_the_target(self):
        target = Rect(0, 0, 1920, 1080)
        result = narrow_to_cell(target, Rect(*SCREEN), 6, 1, Cell(0, 0))
        self.assertEqual(result, Rect(0, 0, 960, 540))

    def test_keeps_a_bottom_right_cell_region_inside_the_target(self):
        target = Rect(0, 0, 1920, 1080)
        result = narrow_to_cell(target, Rect(*SCREEN), 6, 1, Cell(5, 5))
        self.assertEqual(result, Rect(960, 540, 960, 540))

    def test_zooms_to_exactly_the_cell_with_no_padding(self):
        target = Rect(0, 0, 1920, 1080)
        result = narrow_to_cell(target, Rect(*SCREEN), 6, 0, Cell(2, 3))
        self.assertEqual(result, Rect(640, 540, 320, 180))

    def test_recentres_instead_of_zooming_below_one_pixel(self):
        target = Rect(100, 100, 1.5, 1.5)
        result = narrow_to_cell(target, Rect(*SCREEN), 6, 1, Cell(5, 5))
        self.assertEqual(result, Rect(100.625, 100.625, 1.5, 1.5))


class NarrowCenteredOnTest(unittest.TestCase):
    def test_shrinks_the_target_around_the_point(self):
        target = Rect(0, 0, 1920, 1080)
        result = narrow_centered_on(target, Rect(*SCREEN), 960, 540, 2)
        self.assertEqual(result, Rect(480, 270, 960, 540))

    def test_keeps_the_result_inside_the_target_near_an_edge(self):
        target = Rect(0, 0, 1920, 1080)
        result = narrow_centered_on(target, Rect(*SCREEN), 10, 1070, 2)
        self.assertEqual(result, Rect(0, 540, 960, 540))

    def test_recentres_instead_of_zooming_below_one_pixel(self):
        target = Rect(100, 100, 1.5, 1.5)
        result = narrow_centered_on(target, Rect(*SCREEN), 200, 200, 2)
        self.assertEqual(result, Rect(199.25, 199.25, 1.5, 1.5))


class RecenterTest(unittest.TestCase):
    def test_moves_the_target_to_centre_on_the_point(self):
        target = Rect(0, 0, 400, 200)
        self.assertEqual(recenter(target, Rect(*SCREEN), 960, 540), Rect(760, 440, 400, 200))

    def test_keeps_the_target_on_screen_at_the_top_left(self):
        target = Rect(500, 500, 400, 200)
        self.assertEqual(recenter(target, Rect(*SCREEN), 10, 10), Rect(0, 0, 400, 200))

    def test_keeps_the_target_on_screen_at_the_bottom_right(self):
        target = Rect(0, 0, 400, 200)
        self.assertEqual(recenter(target, Rect(*SCREEN), 1910, 1070), Rect(1520, 880, 400, 200))


class DragPathTest(unittest.TestCase):
    def test_starts_at_the_source_ends_at_the_destination_with_even_steps(self):
        path = drag_path((100, 200), (500, 0), 4)
        expected = [(100, 200), (200, 150), (300, 100), (400, 50), (500, 0)]
        self.assertEqual(path, expected)

    def test_has_one_point_more_than_the_requested_step_count(self):
        self.assertEqual(len(drag_path((0, 0), (1000, 1000), 10)), 11)


if __name__ == "__main__":
    unittest.main()
