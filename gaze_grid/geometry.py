"""Grid geometry for the gaze mouse grid.

Nothing in the gaze_grid folder imports Talon, so the unit tests in tests/ run it with plain Python.
Functions accept any rect with x, y, width and height attributes, and return Rect.
"""

import math
from typing import NamedTuple


class Rect(NamedTuple):
    x: float
    y: float
    width: float
    height: float


class Cell(NamedTuple):
    col: int
    row: int


def clamp(value, low, high):
    """Limit value to the range from low to high."""
    return max(low, min(high, value))


def rect_contains(rect, x, y):
    """Report whether the point (x, y) lies inside rect, edges included."""
    inside_x = rect.x <= x <= rect.x + rect.width
    inside_y = rect.y <= y <= rect.y + rect.height
    return inside_x and inside_y


def covering_pixel_rect(rects):
    """Return the smallest rect with edges on whole pixels that covers every rect in rects."""
    left = math.floor(min(rect.x for rect in rects))
    top = math.floor(min(rect.y for rect in rects))
    right = math.ceil(max(rect.x + rect.width for rect in rects))
    bottom = math.ceil(max(rect.y + rect.height for rect in rects))
    return Rect(left, top, right - left, bottom - top)


def _draw_size(screen_rect, aspect, ratio):
    """Return the drawn grid's width and height at the given aspect.

    A wide or square grid takes ratio of the screen width. A tall grid takes ratio of the screen height.
    """
    if aspect >= 1:
        width = screen_rect.width * ratio
        return width, width / aspect

    height = screen_rect.height * ratio
    return height * aspect, height


def calc_draw_rect(screen_rect, target_rect, ratio):
    """Return the area where the zoomed grid is drawn: centred on the screen, with the aspect of target_rect."""
    aspect = target_rect.width / target_rect.height
    width, height = _draw_size(screen_rect, aspect, ratio)
    x = screen_rect.x + (screen_rect.width - width) / 2
    y = screen_rect.y + (screen_rect.height - height) / 2
    return Rect(x, y, width, height)


def fraction_in_rect(rect, x, y):
    """Return where (x, y) sits in rect as fractions of its width and height, each limited to 0..1."""
    fraction_x = clamp((x - rect.x) / rect.width, 0, 1)
    fraction_y = clamp((y - rect.y) / rect.height, 0, 1)
    return fraction_x, fraction_y


def map_to_target(draw_rect, target_rect, x, y):
    """Map a point on the drawn grid to the matching real-screen point in target_rect."""
    fraction_x, fraction_y = fraction_in_rect(draw_rect, x, y)
    target_x = target_rect.x + fraction_x * target_rect.width
    target_y = target_rect.y + fraction_y * target_rect.height
    return target_x, target_y


def cell_at(rect, grid_size, x, y):
    """Return the grid cell of rect under (x, y). A point outside rect gets the nearest edge cell."""
    fraction_x, fraction_y = fraction_in_rect(rect, x, y)
    col = clamp(int(fraction_x * grid_size), 0, grid_size - 1)
    row = clamp(int(fraction_y * grid_size), 0, grid_size - 1)
    return Cell(col, row)


def cell_rect(rect, grid_size, cell):
    """Return the area of one grid cell of rect."""
    cell_width = rect.width / grid_size
    cell_height = rect.height / grid_size
    x = rect.x + cell.col * cell_width
    y = rect.y + cell.row * cell_height
    return Rect(x, y, cell_width, cell_height)


def cell_center(rect, grid_size, cell):
    """Return the centre point of one grid cell of rect."""
    area = cell_rect(rect, grid_size, cell)
    center_x = area.x + area.width / 2
    center_y = area.y + area.height / 2
    return center_x, center_y


def recenter(target_rect, screen_rect, x, y):
    """Return target_rect moved so (x, y) is its centre, kept inside screen_rect, at the same size."""
    width = target_rect.width
    height = target_rect.height
    left = clamp(x - width / 2, screen_rect.x, screen_rect.x + screen_rect.width - width)
    top = clamp(y - height / 2, screen_rect.y, screen_rect.y + screen_rect.height - height)
    return Rect(left, top, width, height)


def narrow_to_cell(target_rect, screen_rect, grid_size, padding, cell):
    """Return the area of cell plus padding cells on each side, kept inside target_rect.

    When that area would be narrower or shorter than one pixel, the result is
    target_rect re-centred on the cell centre at the same size.
    """
    span = 1 + 2 * padding
    cell_width = target_rect.width / grid_size
    cell_height = target_rect.height / grid_size
    width = span * cell_width
    height = span * cell_height

    if width < 1 or height < 1:
        center_x, center_y = cell_center(target_rect, grid_size, cell)
        return recenter(target_rect, screen_rect, center_x, center_y)

    left_cell = clamp(cell.col - padding, 0, grid_size - span)
    top_cell = clamp(cell.row - padding, 0, grid_size - span)
    x = target_rect.x + left_cell * cell_width
    y = target_rect.y + top_cell * cell_height
    return Rect(x, y, width, height)


def narrow_centered_on(target_rect, screen_rect, x, y, factor):
    """Return target_rect shrunk by factor around (x, y), kept inside target_rect.

    When the result would be narrower or shorter than one pixel, the result is
    target_rect re-centred on (x, y) at the same size.
    """
    width = target_rect.width / factor
    height = target_rect.height / factor

    if width < 1 or height < 1:
        return recenter(target_rect, screen_rect, x, y)

    left = clamp(x - width / 2, target_rect.x, target_rect.x + target_rect.width - width)
    top = clamp(y - height / 2, target_rect.y, target_rect.y + target_rect.height - height)
    return Rect(left, top, width, height)


def drag_path(source, destination, steps):
    """Return steps + 1 evenly spaced points on the straight line from source to destination, both included."""
    delta_x = destination[0] - source[0]
    delta_y = destination[1] - source[1]
    fractions = [step / steps for step in range(steps + 1)]
    return [(source[0] + fraction * delta_x, source[1] + fraction * delta_y) for fraction in fractions]
