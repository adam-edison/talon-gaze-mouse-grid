"""Dwell selection for soundless mode.

Looking at one target for a set time, called a dwell, selects that target. A fill
rises inside the target while the dwell runs. Nothing here imports Talon, and every
function takes the time in milliseconds, so the unit tests use made-up timestamps.
"""

import math
from typing import NamedTuple

from .geometry import Cell, Rect, cell_rect, clamp, rect_contains


class DwellState(NamedTuple):
    target_id: object
    progress: float
    fired: bool


class Target(NamedTuple):
    target_id: object
    rect: Rect
    dwell_ms: float


class DwellTracker:
    """Track how long the gaze has stayed on one target, and fire once when the dwell completes.

    The fill starts after the gaze has stayed on one target for grace_ms. The fill then
    takes the dwell time to reach full. After a target fires, no fill starts for
    refractory_ms, so a new target that appears under the gaze does not fire at once.
    """

    def __init__(self, grace_ms, refractory_ms):
        self.grace_ms = grace_ms
        self.refractory_ms = refractory_ms
        self.target_id = None
        self.start_ms = 0
        self.ready_ms = 0

    def update(self, target_id, dwell_ms, now_ms):
        """Record the target under the gaze at now_ms, and return the dwell progress for that target."""
        if target_id != self.target_id:
            self.start_target(target_id, now_ms)

        if target_id is None:
            return DwellState(None, 0.0, False)

        progress = self.progress(dwell_ms, now_ms)
        if progress < 1:
            return DwellState(target_id, progress, False)

        self.fire(now_ms)
        return DwellState(target_id, 1.0, True)

    def start_target(self, target_id, now_ms):
        """Start the dwell clock for a new target, no earlier than the end of the refractory period."""
        self.target_id = target_id
        self.start_ms = max(now_ms, self.ready_ms)

    def progress(self, dwell_ms, now_ms):
        """Return how full the fill is, from 0 to 1, counting from the end of the grace period."""
        filling_ms = now_ms - self.start_ms - self.grace_ms
        return clamp(filling_ms / dwell_ms, 0, 1)

    def fire(self, now_ms):
        """Start the refractory period, and restart the dwell clock at the end of that period."""
        self.ready_ms = now_ms + self.refractory_ms
        self.start_ms = self.ready_ms


class FixationTracker:
    """Detect a fixation: the gaze staying within radius pixels of an anchor point for fixation_ms.

    The first gaze sample becomes the anchor. A sample farther than radius from the anchor
    becomes the new anchor. A missing sample clears the anchor.
    """

    def __init__(self, radius, fixation_ms):
        self.radius = radius
        self.fixation_ms = fixation_ms
        self.anchor = None
        self.anchor_ms = 0
        self.points = []

    def update(self, point, now_ms):
        """Record a gaze sample, and return the fixation point when the fixation completes, else None."""
        if point is None:
            self.clear()
            return None

        if not self.is_near_anchor(point):
            self.start_anchor(point, now_ms)

        self.points.append(point)
        if now_ms - self.anchor_ms < self.fixation_ms:
            return None

        fixation_point = self.mean_point()
        self.clear()
        return fixation_point

    def progress(self, now_ms):
        """Return how far the current fixation has run, from 0 to 1. Return 0 when there is no anchor."""
        return clamp(self.held_ms(now_ms) / self.fixation_ms, 0, 1)

    def held_ms(self, now_ms):
        """Return how long the gaze has stayed near the current anchor. Return 0 when there is no anchor."""
        if self.anchor is None:
            return 0

        return now_ms - self.anchor_ms

    def is_near_anchor(self, point):
        """Report whether point lies within radius of the anchor."""
        if self.anchor is None:
            return False

        distance = math.hypot(point[0] - self.anchor[0], point[1] - self.anchor[1])
        return distance <= self.radius

    def start_anchor(self, point, now_ms):
        """Make point the new anchor, and drop the samples recorded around the old anchor."""
        self.anchor = point
        self.anchor_ms = now_ms
        self.points = []

    def mean_point(self):
        """Return the average of the samples recorded around the anchor."""
        count = len(self.points)
        mean_x = sum(point[0] for point in self.points) / count
        mean_y = sum(point[1] for point in self.points) / count
        return mean_x, mean_y

    def clear(self):
        """Drop the anchor and its samples."""
        self.anchor = None
        self.points = []


def fill_rect(rect, progress):
    """Return the dwell fill for rect: the full width, progress of the height, resting on the bottom edge."""
    height = rect.height * progress
    top = rect.y + rect.height - height
    return Rect(rect.x, top, rect.width, height)


def cell_targets(draw_rect, grid_size, dwell_ms):
    """Return one target per grid cell of draw_rect. Each cell's target id is ("cell", col, row)."""
    cells = [Cell(col, row) for row in range(grid_size) for col in range(grid_size)]
    return [cell_target(draw_rect, grid_size, dwell_ms, cell) for cell in cells]


def cell_target(draw_rect, grid_size, dwell_ms, cell):
    """Return the target for one grid cell of draw_rect."""
    target_id = ("cell", cell.col, cell.row)
    area = cell_rect(draw_rect, grid_size, cell)
    return Target(target_id, area, dwell_ms)


def hit_target(targets, x, y):
    """Return the first target that contains (x, y), or None when no target does."""
    hits = (target for target in targets if rect_contains(target.rect, x, y))
    return next(hits, None)
