"""Unit tests for gaze_grid.frame_timing. Run from the repository root: python3 -m unittest discover tests

The tests check what is recorded, not how long anything took, so no test depends on the clock.

Talon loads every .py file in the user folder, including this one. Inside Talon the
import below is skipped, so the test classes are defined but never run.
"""

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

RUNNING_IN_TALON = "talon" in sys.modules

if not RUNNING_IN_TALON:
    from gaze_grid.frame_timing import FrameTiming, peak_memory_text


def add(first, second):
    return first + second


def recorded_counts(timing):
    """Return how many calls, frames and overlay draws were recorded, as one object to compare."""
    return {
        "calls": {name: stats.count for name, stats in timing.calls.items()},
        "ticks": timing.ticks.count,
        "overlay draws": timing.overlay_draws.count,
    }


def run_each_wrapper(timing):
    """Run one wrapped call, one wrapped frame and one wrapped overlay draw, and return the call's result."""
    result = timing.time_call("add", add)(2, 3)
    timing.time_tick(lambda: None)()
    timing.time_overlay_draw(lambda c: None)("canvas")
    return result


class FrameTimingTest(unittest.TestCase):
    def test_while_off_each_wrapped_function_runs_and_nothing_is_recorded(self):
        timing = FrameTiming()
        result = run_each_wrapper(timing)
        self.assertEqual(
            {"result": result, "recorded": recorded_counts(timing)},
            {"result": 5, "recorded": {"calls": {}, "ticks": 0, "overlay draws": 0}},
        )

    def test_while_on_each_wrapped_function_runs_and_is_recorded(self):
        timing = FrameTiming()
        timing.set_enabled(True)
        result = run_each_wrapper(timing)
        self.assertEqual(
            {"result": result, "recorded": recorded_counts(timing)},
            {"result": 5, "recorded": {"calls": {"add": 1}, "ticks": 1, "overlay draws": 1}},
        )

    def test_peak_memory_is_unknown_without_the_resource_module(self):
        with patch("gaze_grid.frame_timing.resource", None):
            self.assertEqual(peak_memory_text(), "unknown")

    def test_peak_memory_counts_linux_kilobytes(self):
        linux_resource = SimpleNamespace(
            RUSAGE_SELF=0,
            getrusage=lambda who: SimpleNamespace(ru_maxrss=600 * 1024),
        )
        with patch("gaze_grid.frame_timing.resource", linux_resource), patch("gaze_grid.frame_timing.sys.platform", "linux"):
            self.assertEqual(peak_memory_text(), "600MB")

    def test_turning_timing_off_and_on_again_starts_a_fresh_report(self):
        timing = FrameTiming()
        timing.set_enabled(True)
        run_each_wrapper(timing)
        timing.set_enabled(False)
        timing.set_enabled(True)
        self.assertEqual(recorded_counts(timing), {"calls": {}, "ticks": 0, "overlay draws": 0})


if __name__ == "__main__":
    unittest.main()
