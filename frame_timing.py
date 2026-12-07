"""Temporary timing for diagnosing slow soundless frames. Prints one line to talon.log every 2 seconds.

Each line reports, for the last 2 seconds:
- ticks: how long each soundless frame took to run
- gaps: the time between the starts of two frames, which is 16 ms when the frame loop keeps up
- overlay draws and grid draws: how long each canvas draw took
- peak memory: the most memory Talon has used since it started
"""

import resource
import time

REPORT_INTERVAL_MS = 2000


def now_ms():
    return time.perf_counter() * 1000


def peak_memory_mb():
    """Return the most memory Talon has used since it started, in megabytes. macOS reports the value in bytes."""
    peak_bytes = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak_bytes / (1024 * 1024)


class Stats:
    """The count, the total and the largest of a series of durations in milliseconds."""

    def __init__(self):
        self.count = 0
        self.total_ms = 0.0
        self.max_ms = 0.0

    def add(self, duration_ms):
        self.count += 1
        self.total_ms += duration_ms
        self.max_ms = max(self.max_ms, duration_ms)

    def describe(self):
        if self.count == 0:
            return "none"

        average_ms = self.total_ms / self.count
        return f"n={self.count} avg={average_ms:.1f}ms max={self.max_ms:.1f}ms"


class FrameTiming:
    def __init__(self):
        self.last_tick_start = None
        self.start_report()

    def start_report(self):
        """Clear the durations for the next report."""
        self.ticks = Stats()
        self.gaps = Stats()
        self.overlay_draws = Stats()
        self.grid_draws = Stats()
        self.report_start = now_ms()

    def time_tick(self, tick):
        """Return the frame callback wrapped so each frame's duration and the gap since the last frame are recorded.

        The frame loop calls this once each time it starts, so the first gap after a restart is not recorded.
        """
        self.last_tick_start = None

        def timed_tick():
            start = now_ms()
            self.record_gap(start)
            tick()
            self.ticks.add(now_ms() - start)
            self.report_when_due()

        return timed_tick

    def record_gap(self, start):
        """Record the time since the previous frame started."""
        if self.last_tick_start is not None:
            self.gaps.add(start - self.last_tick_start)

        self.last_tick_start = start

    def time_overlay_draw(self, draw):
        return self.timed_draw(draw, lambda: self.overlay_draws)

    def time_grid_draw(self, draw):
        return self.timed_draw(draw, lambda: self.grid_draws)

    def timed_draw(self, draw, current_stats):
        """Return the draw callback wrapped so each draw's duration is added to the stats current_stats returns."""

        def draw_with_timing(c):
            start = now_ms()
            draw(c)
            current_stats().add(now_ms() - start)

        return draw_with_timing

    def report_when_due(self):
        """Print a report and start the next one, when the report interval has passed."""
        if now_ms() - self.report_start < REPORT_INTERVAL_MS:
            return

        print(self.report())
        self.start_report()

    def report(self):
        return (
            f"gaze grid timing: ticks {self.ticks.describe()}"
            f" | gaps {self.gaps.describe()}"
            f" | overlay draws {self.overlay_draws.describe()}"
            f" | grid draws {self.grid_draws.describe()}"
            f" | peak memory {peak_memory_mb():.0f}MB"
        )


frame_timing = FrameTiming()
