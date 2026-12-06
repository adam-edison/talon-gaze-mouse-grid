"""Unit tests for gaze_grid.dwell. Run from the repository root: python3 -m unittest discover tests

Every test passes made-up timestamps in milliseconds. No test reads a clock or sleeps.

Talon loads every .py file in the user folder, including this one. Inside Talon the
import below is skipped, so the test classes are defined but never run.
"""

import sys
import unittest

RUNNING_IN_TALON = "talon" in sys.modules

if not RUNNING_IN_TALON:
    from gaze_grid.dwell import (
        DwellState,
        DwellTracker,
        FixationTracker,
        Target,
        cell_targets,
        fill_rect,
        hit_target,
    )
    from gaze_grid.geometry import Rect

GRACE_MS = 150
REFRACTORY_MS = 400
CELL_DWELL_MS = 1000
FIXATION_RADIUS = 60
FIXATION_MS = 600
FULL_GRID = (480, 270, 960, 540)


def new_tracker():
    return DwellTracker(GRACE_MS, REFRACTORY_MS)


def look(tracker, target_id, times, dwell_ms=CELL_DWELL_MS):
    """Feed the tracker the same target at each time, and return the state after the last one."""
    states = [tracker.update(target_id, dwell_ms, now_ms) for now_ms in times]
    return states[-1]


def fire_on_cell_a(tracker):
    """Hold the gaze on cell "a" until the dwell fires at 1150 ms."""
    return look(tracker, "a", [0, 1150])


class DwellProgressTest(unittest.TestCase):
    def test_shows_no_fill_during_the_grace_period(self):
        state = look(new_tracker(), "a", [0, GRACE_MS])
        self.assertEqual(state, DwellState("a", 0.0, False))

    def test_fills_halfway_after_the_grace_period_and_half_the_dwell_time(self):
        state = look(new_tracker(), "a", [0, 650])
        self.assertEqual(state, DwellState("a", 0.5, False))

    def test_fires_when_the_fill_is_full(self):
        state = fire_on_cell_a(new_tracker())
        self.assertEqual(state, DwellState("a", 1.0, True))

    def test_uses_the_dwell_time_passed_with_each_update(self):
        state = look(new_tracker(), "launch", [0, 1150], dwell_ms=2000)
        self.assertEqual(state, DwellState("launch", 0.5, False))

    def test_eyes_passing_over_cells_never_start_a_fill(self):
        tracker = new_tracker()
        passes = [("a", 0), ("b", 100), ("c", 200), ("d", 300)]
        states = [tracker.update(target_id, CELL_DWELL_MS, now_ms) for target_id, now_ms in passes]
        progress = [state.progress for state in states]
        self.assertEqual(progress, [0.0, 0.0, 0.0, 0.0])


class DwellResetTest(unittest.TestCase):
    def test_a_new_target_starts_an_empty_fill(self):
        tracker = new_tracker()
        look(tracker, "a", [0, 650])
        state = look(tracker, "b", [700, 1350])
        self.assertEqual(state, DwellState("b", 0.5, False))

    def test_looking_away_from_every_target_empties_the_fill(self):
        tracker = new_tracker()
        look(tracker, "a", [0, 650])
        state = tracker.update(None, CELL_DWELL_MS, 700)
        self.assertEqual(state, DwellState(None, 0.0, False))

    def test_looking_back_after_looking_away_starts_an_empty_fill(self):
        tracker = new_tracker()
        look(tracker, "a", [0, 650])
        tracker.update(None, CELL_DWELL_MS, 700)
        state = look(tracker, "a", [750, 1400])
        self.assertEqual(state, DwellState("a", 0.5, False))


class DwellRefractoryTest(unittest.TestCase):
    def test_fires_only_once_when_the_fill_is_full(self):
        tracker = new_tracker()
        fire_on_cell_a(tracker)
        state = tracker.update("a", CELL_DWELL_MS, 1166)
        self.assertEqual(state, DwellState("a", 0.0, False))

    def test_a_new_cell_under_the_gaze_after_a_zoom_does_not_fire_at_once(self):
        tracker = new_tracker()
        fire_on_cell_a(tracker)
        frames = range(1166, 2700, 16)
        states = [tracker.update("b", CELL_DWELL_MS, now_ms) for now_ms in frames]
        fired = [state for state in states if state.fired]
        self.assertEqual(fired, [])

    def test_a_new_cell_starts_filling_after_the_refractory_and_grace_periods(self):
        tracker = new_tracker()
        fire_on_cell_a(tracker)
        state = look(tracker, "b", [1166, 2200])
        self.assertEqual(state, DwellState("b", 0.5, False))

    def test_holding_the_gaze_on_the_same_target_fires_again_after_a_full_dwell(self):
        tracker = new_tracker()
        fire_on_cell_a(tracker)
        state = look(tracker, "a", [1166, 2700])
        self.assertEqual(state, DwellState("a", 1.0, True))


def fixate(tracker, samples):
    """Feed the fixation tracker (point, time) samples, and return the result for the last one."""
    results = [tracker.update(point, now_ms) for point, now_ms in samples]
    return results[-1]


def new_fixation_tracker():
    return FixationTracker(FIXATION_RADIUS, FIXATION_MS)


class FixationTest(unittest.TestCase):
    def test_reports_nothing_before_the_fixation_time(self):
        samples = [((100, 100), 0), ((100, 100), 599)]
        self.assertIsNone(fixate(new_fixation_tracker(), samples))

    def test_jitter_inside_the_radius_completes_at_the_average_point(self):
        samples = [((100, 100), 0), ((130, 100), 300), ((100, 130), 600)]
        self.assertEqual(fixate(new_fixation_tracker(), samples), (110.0, 110.0))

    def test_a_jump_past_the_radius_restarts_the_fixation_at_the_new_point(self):
        tracker = new_fixation_tracker()
        fixate(tracker, [((100, 100), 0), ((200, 100), 300)])
        results = [
            tracker.update((200, 100), 800),
            tracker.update((200, 100), 900),
        ]
        self.assertEqual(results, [None, (200.0, 100.0)])

    def test_a_missing_sample_restarts_the_fixation(self):
        tracker = new_fixation_tracker()
        fixate(tracker, [((100, 100), 0), (None, 300)])
        results = [
            tracker.update((100, 100), 600),
            tracker.update((100, 100), 1200),
        ]
        self.assertEqual(results, [None, (100.0, 100.0)])

    def test_completes_once_and_then_starts_a_new_fixation(self):
        tracker = new_fixation_tracker()
        fixate(tracker, [((100, 100), 0), ((100, 100), 600)])
        self.assertIsNone(tracker.update((100, 100), 616))

    def test_progress_counts_from_the_anchor_and_is_zero_without_an_anchor(self):
        tracker = new_fixation_tracker()
        before_any_sample = tracker.progress(0)
        fixate(tracker, [((100, 100), 1000), ((110, 100), 1150)])
        result = {"before any sample": before_any_sample, "a quarter in": tracker.progress(1150)}
        self.assertEqual(result, {"before any sample": 0.0, "a quarter in": 0.25})


class FillRectTest(unittest.TestCase):
    def test_an_empty_fill_has_no_height_and_sits_on_the_bottom_edge(self):
        self.assertEqual(fill_rect(Rect(100, 200, 80, 60), 0), Rect(100, 260, 80, 0))

    def test_a_half_fill_covers_the_bottom_half(self):
        self.assertEqual(fill_rect(Rect(100, 200, 80, 60), 0.5), Rect(100, 230, 80, 30))

    def test_a_full_fill_covers_the_whole_rect(self):
        self.assertEqual(fill_rect(Rect(100, 200, 80, 60), 1), Rect(100, 200, 80, 60))


class HitTargetTest(unittest.TestCase):
    def test_returns_the_target_under_the_point(self):
        left = Target("left", Rect(0, 0, 120, 120), 1500)
        right = Target("right", Rect(120, 0, 120, 120), 1500)
        self.assertEqual(hit_target([left, right], 180, 60), right)

    def test_returns_none_when_no_target_is_under_the_point(self):
        left = Target("left", Rect(0, 0, 120, 120), 1500)
        self.assertIsNone(hit_target([left], 300, 60))

    def test_finds_the_grid_cell_under_the_point(self):
        targets = cell_targets(Rect(*FULL_GRID), 6, CELL_DWELL_MS)
        expected = Target(("cell", 1, 2), Rect(640, 450, 160, 90), CELL_DWELL_MS)
        self.assertEqual(hit_target(targets, 700, 500), expected)

    def test_makes_one_target_per_grid_cell(self):
        targets = cell_targets(Rect(*FULL_GRID), 6, CELL_DWELL_MS)
        self.assertEqual(len(targets), 36)


if __name__ == "__main__":
    unittest.main()
