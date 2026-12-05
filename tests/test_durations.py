"""Unit tests for gaze_grid.durations. Run from the repository root: python3 -m unittest discover tests

Talon loads every .py file in the user folder, including this one. Inside Talon the
import below is skipped, so the test classes are defined but never run.
"""

import sys
import unittest

RUNNING_IN_TALON = "talon" in sys.modules

if not RUNNING_IN_TALON:
    from gaze_grid.durations import duration_ms


class DurationTest(unittest.TestCase):
    def test_reads_milliseconds_and_seconds(self):
        durations = [duration_ms("2000ms"), duration_ms("1.5s"), duration_ms(" 600ms ")]
        self.assertEqual(durations, [2000, 1500, 600])

    def test_rejects_a_duration_without_a_unit(self):
        with self.assertRaises(ValueError):
            duration_ms("2000")


if __name__ == "__main__":
    unittest.main()
