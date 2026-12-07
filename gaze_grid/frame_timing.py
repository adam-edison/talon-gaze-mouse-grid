"""Timing diagnostics for the gaze mouse grid, turned on by the user.gaze_grid_debug_timing setting.

While timing is on and soundless mode is running, one line is printed to talon.log every 2 seconds.
Each line reports, for the last 2 seconds:
- ticks: how long each soundless frame took to run
- gaps: the time between the starts of two frames, which is 16 ms when the frame loop keeps up.
  The gap that contains the print of the report line is left out.
- overlay draws, animation draws and grid draws: how long each canvas draw took
- calls: the TalonAdapter calls that took 5 ms or more at least once, plus the two redraw calls
- previous print: how long printing the previous report line took
- peak memory: the most memory Talon has used since it started

While timing is off, each wrapped function runs without being timed. Nothing here imports Talon.
"""

import sys
import time

try:
    import resource
except ImportError:
    resource = None

REPORT_INTERVAL_MS = 2000
SLOW_CALL_MS = 5
ALWAYS_REPORTED_CALLS = ("redraw_overlay", "redraw_animation")
BYTES_PER_MB = 1024 * 1024


def now_ms():
    return time.perf_counter() * 1000


def peak_memory_text():
    """Describe the most memory Talon has used since it started. Windows has no resource module, so the figure is unknown there."""
    if resource is None:
        return "unknown"

    peak_mb = peak_memory_bytes() / BYTES_PER_MB
    return f"{peak_mb:.0f}MB"


def peak_memory_bytes():
    """Return the most memory Talon has used since it started, in bytes. macOS reports bytes, and Linux reports kilobytes."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "darwin":
        return peak

    return peak * 1024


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


def is_reported_call(name, stats):
    return name in ALWAYS_REPORTED_CALLS or stats.max_ms >= SLOW_CALL_MS


class FrameTiming:
    def __init__(self):
        self.enabled = False
        self.last_tick_start = None
        self.previous_print_ms = 0.0
        self.start_report()

    def set_enabled(self, enabled):
        """Turn timing on or off. Turning timing on starts a fresh report."""
        if enabled == self.enabled:
            return

        self.enabled = enabled
        self.last_tick_start = None
        self.start_report()

    def start_report(self):
        """Clear the durations for the next report."""
        self.ticks = Stats()
        self.gaps = Stats()
        self.overlay_draws = Stats()
        self.animation_draws = Stats()
        self.grid_draws = Stats()
        self.calls = {}
        self.report_start = now_ms()

    def time_tick(self, tick):
        """Return the frame callback wrapped so each frame's duration and the gap since the last frame are recorded.

        The frame loop calls this once each time it starts, so the first gap after a restart is not recorded.
        """
        self.last_tick_start = None

        def timed_tick():
            if not self.enabled:
                tick()
                return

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

    def time_animation_draw(self, draw):
        return self.timed_draw(draw, lambda: self.animation_draws)

    def time_grid_draw(self, draw):
        return self.timed_draw(draw, lambda: self.grid_draws)

    def timed_draw(self, draw, current_stats):
        """Return the draw callback wrapped so each draw's duration is added to the stats current_stats returns."""

        def draw_with_timing(c):
            if not self.enabled:
                draw(c)
                return

            start = now_ms()
            draw(c)
            current_stats().add(now_ms() - start)

        return draw_with_timing

    def time_call(self, name, method):
        """Return method wrapped so each call's duration is recorded under name."""

        def timed_method(*args, **kwargs):
            if not self.enabled:
                return method(*args, **kwargs)

            start = now_ms()
            try:
                return method(*args, **kwargs)
            finally:
                self.call_stats(name).add(now_ms() - start)

        return timed_method

    def call_stats(self, name):
        return self.calls.setdefault(name, Stats())

    def report_when_due(self):
        """Print a report and start the next one, when the report interval has passed.

        The next gap is not recorded, so the time spent printing does not count as a gap.
        """
        if now_ms() - self.report_start < REPORT_INTERVAL_MS:
            return

        self.print_report()
        self.last_tick_start = None

    def print_report(self):
        """Print the report line, start the next report, and record how long printing took."""
        start = now_ms()
        print(self.report())
        self.start_report()
        self.previous_print_ms = now_ms() - start

    def report(self):
        return (
            f"gaze grid timing: ticks {self.ticks.describe()}"
            f" | gaps {self.gaps.describe()}"
            f" | overlay draws {self.overlay_draws.describe()}"
            f" | animation draws {self.animation_draws.describe()}"
            f" | grid draws {self.grid_draws.describe()}"
            f" | calls {self.calls_report()}"
            f" | previous print {self.previous_print_ms:.1f}ms"
            f" | peak memory {peak_memory_text()}"
        )

    def calls_report(self):
        """Describe each reported call, in name order."""
        reported = [(name, stats) for name, stats in sorted(self.calls.items()) if is_reported_call(name, stats)]
        return ", ".join(f"{name} {stats.describe()}" for name, stats in reported)


frame_timing = FrameTiming()


def public_method_names(cls):
    return [name for name, value in vars(cls).items() if callable(value) and not name.startswith("_")]


def time_calls(cls):
    """Class decorator: record the duration of every call to each public method of cls while timing is on."""
    for name in public_method_names(cls):
        setattr(cls, name, frame_timing.time_call(name, getattr(cls, name)))

    return cls
