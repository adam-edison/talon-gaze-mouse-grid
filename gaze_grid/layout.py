"""Screen layout for soundless mode: the launch button, the toolbar around the grid, and the Back stack.

Nothing here imports Talon. Every function takes plain rects and numbers.
"""

from .dwell import Target
from .geometry import Rect, calc_draw_rect, clamp

TOP_BUTTONS = ("zoom", "left", "right", "middle", "double", "triple")
MAC_ONLY_BUTTONS = ("cmd",)
BOTTOM_BUTTONS = ("cmd", "shift", "ctrl", "drag_start", "drag_end")
LEFT_BUTTON = "back"
RIGHT_BUTTON = "cancel"


def launch_rect(screen_rect, center_x_fraction, center_y_fraction, width, height):
    """Return the launch button area, kept inside screen_rect for any setting values.

    center_x_fraction places the button's centre as a fraction of the screen width, from the left edge.
    center_y_fraction places the button's centre as a fraction of the screen height, from the top edge.
    """
    width = clamp(width, 0, screen_rect.width)
    height = clamp(height, 0, screen_rect.height)
    left = screen_rect.x + center_x_fraction * screen_rect.width - width / 2
    top = screen_rect.y + center_y_fraction * screen_rect.height - height / 2
    left = clamp(left, screen_rect.x, screen_rect.x + screen_rect.width - width)
    top = clamp(top, screen_rect.y, screen_rect.y + screen_rect.height - height)
    return Rect(left, top, width, height)


def prompt_rect(screen_rect, launch, width, height, gap):
    """Return the area of the prompt shown while soundless mode waits for a fixation.

    The prompt is centred under the launch button, gap pixels away, and kept inside screen_rect.
    """
    centre_x = launch.x + launch.width / 2
    left = clamp(centre_x - width / 2, screen_rect.x, screen_rect.x + screen_rect.width - width)
    top = prompt_top(screen_rect, launch, height, gap)
    return Rect(left, top, width, height)


def prompt_top(screen_rect, launch, height, gap):
    """Return the prompt's top edge: under the launch button, or above the button when there is no room under it."""
    below = launch.y + launch.height + gap
    if below + height <= screen_rect.y + screen_rect.height:
        return below

    return launch.y - gap - height


def fit_grid(screen_rect, target_rect, ratio, button_size):
    """Return the drawn grid area, shrunk when needed so a row of buttons fits on each side.

    The grid is centred on the screen. The display ratio is the largest share of the screen the grid takes.
    """
    largest = calc_draw_rect(screen_rect, target_rect, ratio)
    room_width = screen_rect.width - 2 * button_size
    room_height = screen_rect.height - 2 * button_size
    scale = min(1, room_width / largest.width, room_height / largest.height)
    width = largest.width * scale
    height = largest.height * scale
    left = screen_rect.x + (screen_rect.width - width) / 2
    top = screen_rect.y + (screen_rect.height - height) / 2
    return Rect(left, top, width, height)


def bottom_buttons(is_mac):
    """Return the bottom row buttons. Cmd-click is only on macOS."""
    if is_mac:
        return BOTTOM_BUTTONS

    return tuple(name for name in BOTTOM_BUTTONS if name not in MAC_ONLY_BUTTONS)


def toolbar_targets(grid_rect, button_size, dwell_ms, is_mac):
    """Return the toolbar buttons around grid_rect as targets.

    The top and bottom rows touch the grid and are centred on the grid horizontally.
    Back touches the grid's left edge, and Cancel touches the right edge. Both are centred on the grid vertically.
    """
    center_x = grid_rect.x + grid_rect.width / 2
    center_y = grid_rect.y + grid_rect.height / 2
    above = grid_rect.y - button_size
    below = grid_rect.y + grid_rect.height
    left_of = grid_rect.x - button_size
    right_of = grid_rect.x + grid_rect.width
    middle = center_y - button_size / 2

    top_row = centred_row(TOP_BUTTONS, center_x, above, button_size, dwell_ms)
    bottom_row = centred_row(bottom_buttons(is_mac), center_x, below, button_size, dwell_ms)
    back = Target(LEFT_BUTTON, Rect(left_of, middle, button_size, button_size), dwell_ms)
    cancel = Target(RIGHT_BUTTON, Rect(right_of, middle, button_size, button_size), dwell_ms)
    return top_row + bottom_row + [back, cancel]


def centred_row(names, center_x, top, button_size, dwell_ms):
    """Return one square button per name, side by side, with the row centred on center_x."""
    row_left = center_x - len(names) * button_size / 2
    lefts = [row_left + index * button_size for index in range(len(names))]
    rects = [Rect(left, top, button_size, button_size) for left in lefts]
    return [Target(name, rect, dwell_ms) for name, rect in zip(names, rects)]


def icon_rect(button_rect, share):
    """Return a square for a button's icon: share of the button's shorter side, centred in the button."""
    side = min(button_rect.width, button_rect.height) * share
    left = button_rect.x + (button_rect.width - side) / 2
    top = button_rect.y + (button_rect.height - side) / 2
    return Rect(left, top, side, side)


class GridHistory:
    """The Back stack: each zoom saves the grid area it replaced, and Back returns the latest saved area."""

    def __init__(self):
        self.rects = []

    def push(self, rect):
        """Save the grid area that a zoom is about to replace."""
        self.rects.append(rect)

    def back(self, current_rect):
        """Return the area before the latest zoom, or current_rect at the first grid."""
        if not self.rects:
            return current_rect

        return self.rects.pop()

    def clear(self):
        """Drop every saved area."""
        self.rects = []
