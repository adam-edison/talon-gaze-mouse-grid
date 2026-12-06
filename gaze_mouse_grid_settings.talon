# Default settings for gaze mouse grid.
# To override, create your own .talon file with a more specific context
# (e.g., matching your OS) and a settings(): block with your values.
settings():
    # Number of grid subdivisions (NxN). Higher = more precision per narrow,
    # but smaller cells are harder to target with gaze.
    user.gaze_grid_size = 6

    # How much the initial gaze-based narrow zooms in.
    # 2 = start with half the screen; 3 = start with a third, etc.
    user.gaze_grid_initial_narrow_factor = 2

    # Cells of padding around the selected cell when narrowing.
    # 0 = no padding, zoom exactly to the selected cell.
    # 1 = show a 3x3 region (selected cell + 1 neighbor on each side).
    # 2 = show a 5x5 region.
    user.gaze_grid_narrow_padding = 1

    # Delay after enabling control1 (head-snap) before reading cursor position.
    # Increase if your eye tracker needs more time to settle.
    user.gaze_grid_settle_delay = "200ms"

    # Grid line color in RRGGBBAA hex format.
    user.gaze_grid_line_color = "ff0000ff"

    # Hint highlight color in RRGGBBAA hex format.
    # The highlight shows which cell your gaze landed in.
    user.gaze_grid_hint_color = "ff000044"

    # Grid line stroke width in pixels.
    user.gaze_grid_line_width = 1

    # Fraction of screen used for the drawn grid.
    # 0.5 = grid occupies half the screen width/height.
    user.gaze_grid_display_ratio = 0.5

    # Save each grid screenshot, a matching full-screen screenshot, and the
    # capture rect to ~/.talon/gaze_grid_debug for diagnosing click offsets.
    user.gaze_grid_debug_capture = false

    # Soundless mode: open the grid, zoom and click by looking alone.
    # Soundless mode shows a launch button, a toolbar around the grid, and dwell fills,
    # and keeps control mouse on so the cursor follows your gaze.
    # This setting turns soundless mode on or off when Talon starts and whenever the setting changes.
    # Say "gaze grid soundless" to turn soundless mode on or off at any time.
    user.gaze_grid_soundless = false

    # How long to look at the launch button to start a click.
    user.gaze_grid_launch_dwell_time = "2000ms"

    # How long the gaze must hold still on the target before the grid opens there.
    # A blue ring around the gaze shrinks while the gaze holds still.
    user.gaze_grid_fixation_time = "1500ms"

    # How long to look at a toolbar button to select it.
    user.gaze_grid_toolbar_dwell_time = "1500ms"

    # How long to look at a grid cell to zoom into it or to perform the selected action.
    user.gaze_grid_cell_dwell_time = "1000ms"

    # How long the cursor stays still at the target after an action, while a blue ring shrinks around the target.
    # Control mouse comes back on when the ring is gone.
    user.gaze_grid_action_pause = "800ms"

    # How far in pixels the gaze may move during a fixation.
    user.gaze_grid_dwell_radius = 60

    # Dwell fill color in RRGGBBAA hex format.
    user.gaze_grid_dwell_fill_color = "3399ff66"

    # Position of the launch button's centre, as fractions of the screen from the top-left corner.
    # The button always stays on screen, above the Dock and below the menu bar.
    # 0.5 and 1.0 put the button in the middle of the bottom edge.
    # 0.5 and 0.0 put the button in the middle of the top edge.
    user.gaze_grid_launch_x = 0.5
    user.gaze_grid_launch_y = 1.0

    # Launch button size in pixels.
    user.gaze_grid_launch_width = 70
    user.gaze_grid_launch_height = 70

    # Width and height of each toolbar button in pixels.
    user.gaze_grid_toolbar_button_size = 120
