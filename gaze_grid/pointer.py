"""Mouse input sequences for clicks and drags at an exact point.

Control mouse is paused during each sequence, so the eye tracker cannot move the cursor
between the move and the click, or in the middle of a drag. Every Talon call goes
through the adapter.
"""

from .geometry import drag_path

DRAG_STEPS = 10
DRAG_STEP_DELAY = "10ms"


def click_at(talon, action, point):
    """Move to point and click with the action's button, count and modifier keys, with control mouse paused."""
    control_was_on = pause_control_mouse(talon)
    try:
        talon.mouse_move(*point)
        click_with_modifiers(talon, action)
    finally:
        resume_control_mouse(talon, control_was_on)


def drag_between(talon, source, destination):
    """Press the left button at source, move to destination in steps, and release, with control mouse paused."""
    control_was_on = pause_control_mouse(talon)
    try:
        drag_along(talon, drag_path(source, destination, DRAG_STEPS))
    finally:
        resume_control_mouse(talon, control_was_on)


def pause_control_mouse(talon):
    """Turn control mouse off, and report whether it was on."""
    control_was_on = talon.tracking_state().control
    if control_was_on:
        talon.set_control_mouse(False)

    return control_was_on


def resume_control_mouse(talon, control_was_on):
    """Turn control mouse back on when it was on before the pause."""
    if control_was_on:
        talon.set_control_mouse(True)


def click_with_modifiers(talon, action):
    """Hold the action's modifier keys down, click the action's button count times, and release the keys."""
    press_keys(talon, action.modifiers, "down")
    try:
        click_times(talon, action.button, action.count)
    finally:
        press_keys(talon, action.modifiers, "up")


def press_keys(talon, modifiers, direction):
    """Press each modifier key down or let each key up."""
    for modifier in modifiers:
        talon.key(f"{modifier}:{direction}")


def click_times(talon, button, count):
    """Click button count times."""
    for _ in range(count):
        talon.mouse_click(button)


def drag_along(talon, path):
    """Press the left button at the first point, move through the other points, and release the button."""
    talon.mouse_move(*path[0])
    talon.mouse_drag(0)
    try:
        move_through(talon, path[1:])
    finally:
        talon.mouse_release(0)


def move_through(talon, points):
    """Move the mouse to each point in turn, with a short delay before each move."""
    for point in points:
        talon.sleep(DRAG_STEP_DELAY)
        talon.mouse_move(*point)
