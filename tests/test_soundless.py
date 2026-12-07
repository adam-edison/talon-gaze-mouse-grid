"""Unit tests for gaze_grid.soundless. Run from the repository root: python3 -m unittest discover tests

Each test drives soundless mode frame by frame through FakeTalon, with made-up gaze
points and timestamps. The screen is 1920 x 1080 with the default settings, so the
launch button is at (925, 1010, 70, 70). A grid opened around TARGET is drawn at
(480, 270, 960, 540), with the toolbar buttons laid out around it.

Talon loads every .py file in the user folder, including this one. Inside Talon the
import below is skipped, so the test classes are defined but never run.
"""

import sys
import unittest

RUNNING_IN_TALON = "talon" in sys.modules

if not RUNNING_IN_TALON:
    from fake_talon import FakeTalon
    from gaze_grid.controller import GRID_MODE, GazeMouseGrid
    from gaze_grid.dwell import fill_rect
    from gaze_grid.flow import GRID_OPEN, IDLE, WAITING_FOR_FIXATION
    from gaze_grid.geometry import Rect
    from gaze_grid.soundless import EMPTY_VIEW, AnimationView, ButtonView, OverlayView, Ring, SoundlessMode

FRAME_MS = 16
WAIT_AFTER_A_DWELL_MS = 400 + 150
LAUNCH_DWELL_MS = 2000
TOOLBAR_DWELL_MS = 1500
CELL_DWELL_MS = 1000
FIXATION_MS = 1500
ACTION_PAUSE_MS = 800

LAUNCH = (960, 1045)
PROMPT = (960, 540)
TARGET = (700, 600)
OPENED_RECT = (220, 330, 960, 540)
MIDDLE_CELL = (880, 495)
MIDDLE_CELL_TARGET = (620, 555)
ZOOMED_RECT = (380, 420, 480, 270)
BUTTON_CENTRES = {
    "zoom": (660, 210),
    "left": (780, 210),
    "right": (900, 210),
    "double": (1140, 210),
    "cmd": (720, 870),
    "drag_start": (1080, 870),
    "drag_end": (1200, 870),
    "back": (420, 540),
    "cancel": (1500, 540),
}
TOOLBAR_IDS = [
    "zoom", "left", "right", "middle", "double", "triple",
    "cmd", "shift", "ctrl", "drag_start", "drag_end",
    "back", "cancel",
]


def start_soundless(**settings):
    """Turn the soundless setting on with command and dictation modes on, and start soundless mode."""
    talon = FakeTalon(modes=("command", "dictation"))
    talon.settings["user.gaze_grid_soundless"] = True
    talon.settings.update(settings)
    grid = GazeMouseGrid(talon)
    soundless = SoundlessMode(talon, grid)
    soundless.sync_with_setting()
    return talon, grid, soundless


def run_frames(talon, frames):
    """Run one soundless frame for each (gaze point, time) pair."""
    for point, now in frames:
        talon.run_frame(point, now)


def look_at(talon, point, dwell_ms):
    """Look at point long enough for a dwell of dwell_ms to fire, even right after another dwell fired."""
    start = talon.now + FRAME_MS
    talon.run_frame(point, start)
    talon.run_frame(point, start + WAIT_AFTER_A_DWELL_MS + dwell_ms)
    talon.run_timers()


def fixate(talon, point):
    """Hold the gaze on point for the fixation time."""
    start = talon.now + FRAME_MS
    talon.run_frame(point, start)
    talon.run_frame(point, start + FIXATION_MS)
    talon.run_timers()


def open_grid(talon):
    """Dwell on the launch button, then fixate on TARGET, so the grid opens around TARGET."""
    look_at(talon, LAUNCH, LAUNCH_DWELL_MS)
    fixate(talon, TARGET)


def select(talon, button):
    look_at(talon, BUTTON_CENTRES[button], TOOLBAR_DWELL_MS)


def dwell_on_middle_cell(talon):
    look_at(talon, MIDDLE_CELL, CELL_DWELL_MS)


def wait_out_action_pause(talon):
    """Run one frame after the action feedback pause has ended."""
    talon.run_frame(TARGET, talon.now + ACTION_PAUSE_MS)


def summary(talon, grid, soundless):
    """Return what the user would see, as one object to compare."""
    return {
        "grid open": grid.is_open(),
        "step": soundless.flow.state,
        "modes": talon.modes,
        "control mouse": talon.tracking.control,
    }


class StartStopTest(unittest.TestCase):
    def test_turning_the_setting_on_shows_the_launch_button_and_turns_control_mouse_on(self):
        talon, grid, soundless = start_soundless()
        talon.run_frame((0, 1000), 0)
        expected_view = OverlayView(
            buttons=(ButtonView("launch", Rect(925, 1010, 70, 70), False, False),),
            drag_marker=None,
        )
        result = {
            "overlay": talon.overlay,
            "control mouse": talon.tracking.control,
            "view": soundless.view,
        }
        expected = {
            "overlay": {"open": True, "hidden": False},
            "control mouse": True,
            "view": expected_view,
        }
        self.assertEqual(result, expected)

    def test_turning_the_setting_off_closes_the_grid_and_restores_control_mouse_and_modes(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        talon.settings["user.gaze_grid_soundless"] = False
        soundless.sync_with_setting()
        result = {
            "overlay": talon.overlay,
            "frame loop running": talon.frame_callback is not None,
            "summary": summary(talon, grid, soundless),
        }
        expected = {
            "overlay": {"open": False, "hidden": False},
            "frame loop running": False,
            "summary": {
                "grid open": False,
                "step": IDLE,
                "modes": {"command", "dictation"},
                "control mouse": False,
            },
        }
        self.assertEqual(result, expected)

    def test_syncing_again_with_the_same_setting_changes_nothing(self):
        talon, grid, soundless = start_soundless()
        talon.inputs = []
        soundless.sync_with_setting()
        self.assertEqual(talon.inputs, [])


def soundless_with_setting_off():
    """Check the soundless setting while it is off, so soundless mode stays off."""
    talon = FakeTalon(modes=("command", "dictation"))
    grid = GazeMouseGrid(talon)
    soundless = SoundlessMode(talon, grid)
    soundless.sync_with_setting()
    return talon, grid, soundless


def on_or_off(talon, soundless):
    """Return whether soundless mode is running and whether its overlay is open, as one object to compare."""
    return {"running": soundless.running, "overlay open": talon.overlay["open"]}


class VoiceToggleTest(unittest.TestCase):
    def test_the_voice_command_turns_soundless_mode_on_while_the_setting_is_off(self):
        talon, grid, soundless = soundless_with_setting_off()
        soundless.toggle()
        soundless.sync_with_setting()
        self.assertEqual(on_or_off(talon, soundless), {"running": True, "overlay open": True})

    def test_the_voice_command_turns_soundless_mode_off_while_the_setting_is_on(self):
        talon, grid, soundless = start_soundless()
        soundless.toggle()
        soundless.sync_with_setting()
        self.assertEqual(on_or_off(talon, soundless), {"running": False, "overlay open": False})

    def test_a_setting_change_after_the_voice_command_applies_the_new_setting(self):
        talon, grid, soundless = soundless_with_setting_off()
        soundless.toggle()
        talon.settings["user.gaze_grid_soundless"] = True
        soundless.sync_with_setting()
        talon.settings["user.gaze_grid_soundless"] = False
        soundless.sync_with_setting()
        self.assertEqual(on_or_off(talon, soundless), {"running": False, "overlay open": False})


class LaunchTest(unittest.TestCase):
    def test_glancing_at_the_launch_button_for_under_the_dwell_time_does_nothing(self):
        talon, grid, soundless = start_soundless()
        talon.run_frame(LAUNCH, 0)
        talon.run_frame(LAUNCH, 1900)
        self.assertEqual(soundless.flow.state, IDLE)

    def test_the_launch_button_fills_from_the_bottom_on_an_animation_canvas_over_the_button(self):
        talon, grid, soundless = start_soundless()
        talon.run_frame(LAUNCH, 0)
        talon.run_frame(LAUNCH, 1150)
        launch_rect = Rect(925, 1010, 70, 70)
        result = {"animation": soundless.animation, "animation canvas area": talon.animation_area}
        expected = {
            "animation": AnimationView(launch_rect, fill_rect(launch_rect, 0.5), None),
            "animation canvas area": launch_rect,
        }
        self.assertEqual(result, expected)

    def test_a_growing_fill_does_not_redraw_the_overlay(self):
        talon, grid, soundless = start_soundless()
        talon.run_frame(LAUNCH, 0)
        redraws_before_the_fill = talon.overlay_redraws
        run_frames(talon, [(LAUNCH, now) for now in range(FRAME_MS, 1500, FRAME_MS)])
        self.assertEqual(talon.overlay_redraws, redraws_before_the_fill)

    def test_a_full_launch_dwell_turns_the_launch_button_blue_and_waits_for_a_fixation(self):
        talon, grid, soundless = start_soundless()
        look_at(talon, LAUNCH, LAUNCH_DWELL_MS)
        result = {"step": soundless.flow.state, "buttons": soundless.view.buttons}
        expected = {
            "step": WAITING_FOR_FIXATION,
            "buttons": (ButtonView("launch", Rect(925, 1010, 70, 70), True, False),),
        }
        self.assertEqual(result, expected)

    def test_reading_without_holding_on_the_launch_button_opens_nothing(self):
        talon, grid, soundless = start_soundless()
        reading_points = [(200 + 300 * (index % 5), 400 + 40 * (index % 9)) for index in range(100)]
        times = [index * 100 for index in range(100)]
        run_frames(talon, zip(reading_points, times))
        self.assertEqual(summary(talon, grid, soundless), {
            "grid open": False,
            "step": IDLE,
            "modes": {"command", "dictation"},
            "control mouse": True,
        })

    def test_waiting_for_a_fixation_shows_the_prompt_in_the_middle_of_the_screen(self):
        talon, grid, soundless = start_soundless()
        look_at(talon, LAUNCH, LAUNCH_DWELL_MS)
        self.assertEqual(soundless.view.prompt, Rect(740, 516, 440, 48))

    def test_the_launch_button_sits_above_the_dock(self):
        talon, grid, soundless = start_soundless()
        talon.visible_screen = Rect(0, 25, 1920, 975)
        talon.run_frame((0, 500), 0)
        self.assertEqual(soundless.view.buttons, (ButtonView("launch", Rect(925, 930, 70, 70), False, False),))

    def test_the_fixation_ring_shrinks_around_the_gaze_while_the_gaze_holds_still(self):
        talon, grid, soundless = start_soundless()
        look_at(talon, LAUNCH, LAUNCH_DWELL_MS)
        start = talon.now + FRAME_MS
        talon.run_frame(TARGET, start)
        talon.run_frame(TARGET, start + FIXATION_MS / 2)
        self.assertEqual(soundless.animation, AnimationView(Rect(636, 536, 128, 128), None, Ring(TARGET, 30.0)))

    def test_glancing_at_the_target_for_under_the_fixation_time_opens_nothing(self):
        talon, grid, soundless = start_soundless()
        look_at(talon, LAUNCH, LAUNCH_DWELL_MS)
        start = talon.now + FRAME_MS
        talon.run_frame(TARGET, start)
        talon.run_frame(TARGET, start + FIXATION_MS - 100)
        talon.run_frame((1500, 900), start + FIXATION_MS)
        result = {"grid open": grid.is_open(), "step": soundless.flow.state}
        self.assertEqual(result, {"grid open": False, "step": WAITING_FOR_FIXATION})

    def test_holding_the_gaze_on_the_prompt_opens_the_grid_there(self):
        talon, grid, soundless = start_soundless()
        look_at(talon, LAUNCH, LAUNCH_DWELL_MS)
        fixate(talon, PROMPT)
        result = {"grid open": grid.is_open(), "hint": grid.hint_pos}
        self.assertEqual(result, {"grid open": True, "hint": (960.0, 540.0)})

    def test_the_prompt_hides_once_the_gaze_holds_still(self):
        talon, grid, soundless = start_soundless()
        look_at(talon, LAUNCH, LAUNCH_DWELL_MS)
        start = talon.now + FRAME_MS
        talon.run_frame(PROMPT, start)
        talon.run_frame(PROMPT, start + 400)
        self.assertIsNone(soundless.view.prompt)

    def test_reading_across_the_prompt_keeps_the_prompt_on_screen(self):
        talon, grid, soundless = start_soundless()
        look_at(talon, LAUNCH, LAUNCH_DWELL_MS)
        start = talon.now + FRAME_MS
        words = [(800, 540), (900, 540), (1000, 540), (1100, 540)]
        run_frames(talon, [(word, start + 250 * index) for index, word in enumerate(words)])
        self.assertEqual(soundless.view.prompt, Rect(740, 516, 440, 48))

    def test_a_second_launch_dwell_stops_waiting(self):
        talon, grid, soundless = start_soundless()
        look_at(talon, LAUNCH, LAUNCH_DWELL_MS)
        look_at(talon, LAUNCH, LAUNCH_DWELL_MS)
        self.assertEqual(soundless.flow.state, IDLE)


class OpenTest(unittest.TestCase):
    def test_a_fixation_after_the_launch_dwell_opens_the_grid_around_the_fixation(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        result = {"rect": grid.rect, "summary": summary(talon, grid, soundless)}
        expected = {
            "rect": Rect(*OPENED_RECT),
            "summary": {
                "grid open": True,
                "step": GRID_OPEN,
                "modes": {GRID_MODE},
                "control mouse": True,
            },
        }
        self.assertEqual(result, expected)

    def test_the_open_grid_shows_the_toolbar_with_zoom_selected_and_drag_end_dimmed(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        buttons = {button.button_id: (button.selected, button.dimmed) for button in soundless.view.buttons}
        expected = {button_id: (False, False) for button_id in TOOLBAR_IDS}
        expected["zoom"] = (True, False)
        expected["drag_end"] = (False, True)
        self.assertEqual(buttons, expected)

    def test_a_large_display_ratio_shrinks_the_grid_to_fit_inside_the_toolbar(self):
        talon, grid, soundless = start_soundless(**{"user.gaze_grid_display_ratio": 0.8})
        open_grid(talon)
        draw_rect = Rect(*[round(value, 2) for value in grid.calc_draw_rect()])
        self.assertEqual(draw_rect, Rect(213.33, 120, 1493.33, 840))

    def test_the_toolbar_has_no_cmd_click_on_windows_and_linux(self):
        talon = FakeTalon()
        talon.mac = False
        talon.settings["user.gaze_grid_soundless"] = True
        grid = GazeMouseGrid(talon)
        soundless = SoundlessMode(talon, grid)
        soundless.sync_with_setting()
        open_grid(talon)
        button_ids = [button.button_id for button in soundless.view.buttons]
        self.assertNotIn("cmd", button_ids)

    def test_the_overlay_is_hidden_during_each_grid_screenshot_and_shown_after(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        dwell_on_middle_cell(talon)
        result = {"hidden during captures": talon.overlay_hidden_during_captures, "overlay": talon.overlay}
        expected = {"hidden during captures": [True, True], "overlay": {"open": True, "hidden": False}}
        self.assertEqual(result, expected)


class ZoomTest(unittest.TestCase):
    def test_a_cell_dwell_with_zoom_selected_zooms_into_the_cell(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        dwell_on_middle_cell(talon)
        self.assertEqual(grid.rect, Rect(*ZOOMED_RECT))

    def test_holding_the_gaze_after_a_zoom_does_not_zoom_again_before_a_full_dwell(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        dwell_on_middle_cell(talon)
        fired_at = talon.now
        times = range(fired_at + FRAME_MS, fired_at + 1500, FRAME_MS)
        run_frames(talon, [(MIDDLE_CELL, now) for now in times])
        self.assertEqual(grid.rect, Rect(*ZOOMED_RECT))

    def test_back_undoes_a_zoom(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        dwell_on_middle_cell(talon)
        select(talon, "back")
        self.assertEqual(grid.rect, Rect(*OPENED_RECT))

    def test_back_at_the_first_grid_changes_nothing(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        select(talon, "back")
        result = {"rect": grid.rect, "captures": len(talon.captures)}
        self.assertEqual(result, {"rect": Rect(*OPENED_RECT), "captures": 1})


class ClickTest(unittest.TestCase):
    def test_left_click_pauses_control_mouse_and_clicks_at_the_gaze_point(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        select(talon, "left")
        talon.inputs = []
        dwell_on_middle_cell(talon)
        clicks = talon.inputs[-3:]
        expected = [
            ("control mouse", False),
            ("move", MIDDLE_CELL_TARGET),
            ("click", 0, MIDDLE_CELL_TARGET),
        ]
        self.assertEqual(clicks, expected)

    def test_after_a_click_a_ring_shrinks_around_the_target_while_the_cursor_stays_still(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        select(talon, "left")
        dwell_on_middle_cell(talon)
        talon.inputs = []
        talon.run_frame(LAUNCH, talon.now + ACTION_PAUSE_MS / 2)
        result = {"animation": soundless.animation, "inputs": talon.inputs}
        expected = {
            "animation": AnimationView(Rect(556, 491, 128, 128), None, Ring(MIDDLE_CELL_TARGET, 30.0)),
            "inputs": [],
        }
        self.assertEqual(result, expected)

    def test_control_mouse_comes_back_on_when_the_action_ring_is_gone(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        select(talon, "left")
        dwell_on_middle_cell(talon)
        wait_out_action_pause(talon)
        result = {"animation": soundless.animation, "control mouse": talon.tracking.control}
        self.assertEqual(result, {"animation": None, "control mouse": True})

    def test_a_click_closes_the_grid_restores_the_modes_and_shows_the_launch_button(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        select(talon, "right")
        dwell_on_middle_cell(talon)
        wait_out_action_pause(talon)
        result = {
            "summary": summary(talon, grid, soundless),
            "buttons": [button.button_id for button in soundless.view.buttons],
        }
        expected = {
            "summary": {
                "grid open": False,
                "step": IDLE,
                "modes": {"command", "dictation"},
                "control mouse": True,
            },
            "buttons": ["launch"],
        }
        self.assertEqual(result, expected)

    def test_double_click_clicks_twice(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        select(talon, "double")
        dwell_on_middle_cell(talon)
        self.assertEqual(talon.clicks[-2:], [(0, MIDDLE_CELL_TARGET), (0, MIDDLE_CELL_TARGET)])

    def test_cmd_click_holds_cmd_down_around_the_click(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        select(talon, "cmd")
        dwell_on_middle_cell(talon)
        keys_and_clicks = talon.inputs[-3:]
        expected = [("key", "cmd:down"), ("click", 0, MIDDLE_CELL_TARGET), ("key", "cmd:up")]
        self.assertEqual(keys_and_clicks, expected)

    def test_a_click_that_raises_still_releases_the_keys_and_resumes_control_mouse(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        select(talon, "cmd")
        talon.mouse_click = fail
        with self.assertRaises(RuntimeError):
            dwell_on_middle_cell(talon)
        wait_out_action_pause(talon)
        self.assertEqual(talon.inputs[-2:], [("key", "cmd:up"), ("control mouse", True)])


class CancelTest(unittest.TestCase):
    def test_cancel_closes_the_grid_and_restores_the_modes(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        select(talon, "cancel")
        self.assertEqual(summary(talon, grid, soundless), {
            "grid open": False,
            "step": IDLE,
            "modes": {"command", "dictation"},
            "control mouse": True,
        })

    def test_closing_the_grid_by_voice_returns_soundless_mode_to_the_launch_button(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        grid.deactivate()
        talon.run_frame(TARGET, talon.now + FRAME_MS)
        result = {"step": soundless.flow.state, "buttons": [button.button_id for button in soundless.view.buttons]}
        self.assertEqual(result, {"step": IDLE, "buttons": ["launch"]})

    def test_a_grid_opened_by_voice_hides_the_overlay_buttons_and_ignores_dwells(self):
        talon, grid, soundless = start_soundless()
        grid.activate()
        talon.run_timers()
        look_at(talon, LAUNCH, LAUNCH_DWELL_MS)
        result = {"step": soundless.flow.state, "view": soundless.view}
        self.assertEqual(result, {"step": IDLE, "view": EMPTY_VIEW})


class DragTest(unittest.TestCase):
    def test_drag_start_marks_the_source_and_closes_the_grid_without_pressing(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        select(talon, "drag_start")
        dwell_on_middle_cell(talon)
        presses = [event for event in talon.inputs if event[0] == "press"]
        result = {"grid open": grid.is_open(), "marker": soundless.view.drag_marker, "presses": presses}
        self.assertEqual(result, {"grid open": False, "marker": MIDDLE_CELL_TARGET, "presses": []})

    def test_drag_end_presses_at_the_source_moves_in_steps_and_releases_at_the_destination(self):
        talon, grid, soundless = start_soundless()
        open_grid(talon)
        select(talon, "drag_start")
        dwell_on_middle_cell(talon)
        wait_out_action_pause(talon)
        open_grid(talon)
        select(talon, "drag_end")
        talon.inputs = []
        look_at(talon, (1200, 500), CELL_DWELL_MS)
        drag_inputs = [event for event in talon.inputs if event[0] in ("press", "release")]
        moves = [event for event in talon.inputs if event[0] == "move"]
        result = {"press and release": drag_inputs, "moves after closing": len(moves) - 1}
        expected = {
            "press and release": [("press", 0, MIDDLE_CELL_TARGET), ("release", 0, (940.0, 560.0))],
            "moves after closing": 11,
        }
        self.assertEqual(result, expected)


def fail(*args):
    raise RuntimeError("fake Talon failure")


if __name__ == "__main__":
    unittest.main()
