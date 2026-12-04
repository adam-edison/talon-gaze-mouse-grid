# Gaze-only mode: plan for issue #3

Branch: `3-discussion-add-a-gaze-only-mode-for-users`

## What the issue asks for

Issue #3 asks for a mode for a user who can't make parrot sounds. The user will pick an action from an Optikey-style toolbar. Looking at a toolbar button or a grid cell for a set time, called a dwell, will select it. A blue fill will rise inside the button or cell while the dwell runs. The action will happen when the fill completes.

The mode will be called soundless mode. A `user.gaze_grid_soundless` setting will turn it on. Soundless mode will be off by default, and parrot users will see no change.

## How a soundless click will go

1. A launch button will always be on screen. The user will look at it for 2 s, and it will turn blue.
2. The user will look at the target. When the gaze holds still there for 600 ms, the grid will open zoomed around that point.
3. Toolbar buttons will appear on all four sides of the grid. Zoom will be selected.
4. Each 1 s dwell on a grid cell will zoom into that cell.
5. The user will dwell 1.5 s on an action button, such as Left. That button will turn blue.
6. The user will dwell 1 s on the target inside the grid. The action will happen at the exact gaze point.
7. The grid will close, and only the launch button will be left.

The cursor will follow the gaze the whole time soundless mode is on. Back and Cancel will be on screen whenever the grid is open.

## The problems to solve

### 1. Nothing can open the grid

Currently, the grid opens on the `kuh` sound or the "gaze grid" voice command. A soundless user has neither. Soundless mode will draw a launch button that is always on screen.

The launch button will be the only thing that reacts to gaze while the grid is closed. It will need a 2 s dwell, so normal reading will not open anything. The defaults will be:

- The top edge of the button will be flush with the top of the screen.
- The button will be centred at 56.25% of the screen width. That is the middle of the fifth of eight equal strips, at x = 1080 on a 1920 px screen.
- The button will be 200 px wide and 200 px tall.

Settings will control the position and size. The layout function will clamp the button onto the screen for any setting values.

### 2. The user is looking at the launch button, not the target

Currently, `show()` reads the gaze position and zooms around it. In soundless mode, the gaze is on the launch button when the launch dwell completes. Opening the grid at that moment would zoom into the launch button.

After the launch dwell, the launch button will stay blue and wait for a fixation. A fixation is the gaze held within `user.gaze_grid_dwell_radius` pixels for `user.gaze_grid_fixation_time` (600 ms by default). The grid will open zoomed around the first fixation outside the launch button. Dwelling on the launch button again while it is blue will cancel the wait.

### 3. Where the toolbar goes

The toolbar will have 13 buttons on macOS and 12 on Windows and Linux. The buttons will sit on all four sides of the grid:

| Side | Buttons |
|---|---|
| Top | Zoom, Left, Right, Middle, Double, Triple |
| Bottom | Cmd-click (macOS only), Shift-click, Ctrl-click, Drag start, Drag end |
| Left | Back |
| Right | Cancel |

```
1920 x 1080, display ratio 0.5, buttons 120 px

+------------------------------------------------------+
|      [Zoom][Left][Right][Mid][2x][3x]                |  780 px
|                                                      |
|           +----------------------------+             |
|           |                            |             |
|  [Back]   |        zoomed grid         |  [Cancel]   |
|           |                            |             |
|           +----------------------------+             |
|                                                      |
|      [Cmd][Shift][Ctrl][Grab][Drop]                  |  648 px
+------------------------------------------------------+
```

The top and bottom rows will be centred on the grid horizontally. Back and Cancel will be centred on the grid vertically. The launch button will be hidden while the grid is open.

Buttons will be square, with a default size of 120 px. Gaze targets need about 3 degrees of visual angle. At 60 cm from a 24" 1920 px monitor, 3 degrees is about 110 px. Users on screens with denser pixels can raise the size setting.

Buttons will never shrink below the size setting. In soundless mode, the grid will be drawn inside the area that is left inside the toolbar. `user.gaze_grid_display_ratio` will become a maximum. At the default ratio of 0.5, the grid will not need to shrink on these screens:

| Screen | Space above and below the grid | Space left and right of the grid |
|---|---|---|
| 1920 x 1080 | 270 px | 480 px |
| 1512 x 982 | 245 px | 378 px |
| 1280 x 720 | 180 px | 320 px |
| 1080 x 1920 | 480 px | 270 px |

### 4. How an action is committed

Dwelling on a toolbar action button will select that action. The selected action will stay selected until a cell dwell performs it. After each action, the selection will return to Zoom.

Dwelling on a grid cell will perform the selected action:

- With Zoom selected, the grid will zoom into the cell, as `tih` does today.
- With any other action selected, the action will happen at the gaze point at the moment the dwell completes. The point will be mapped to the real screen by `cursor_to_target()`, the same function `clop` uses today.

The click actions will be:

| Button | What it does |
|---|---|
| Left | One left click |
| Right | One right click |
| Middle | One middle click |
| Double | Two left clicks |
| Triple | Three left clicks |
| Cmd-click, Shift-click, Ctrl-click | Hold the key down, left click, release the key |

### 5. Dwell must not run away

Dwelling on a cell with Zoom selected zooms the grid. The new grid appears under the same gaze point, which now sits on a different cell. Without a guard, the dwell timer would start filling that cell at once, and the grid would zoom itself to one pixel.

After any dwell fires, a refractory period of about 400 ms will block new dwells. A new fill will start only after the gaze has stayed on one target for a grace period of about 150 ms. The grace period also stops fills from flickering on while the eyes pass over cells.

### 6. Reading gaze continuously

Dwell needs a gaze sample every frame. Soundless mode will keep control mouse on for as long as the setting is on. The cursor will follow the gaze, and `ctrl.mouse_pos()` will be the gaze sample. With soundless mode off, eye tracking will stay off until the grid opens, as it does today.

Gaze reading will go through a small `GazeSource` function. The dwell code will never call Talon directly, and the tests will feed it fake points.

### 7. The grid canvas is frozen

Currently, the grid canvas is drawn once and frozen after each screenshot. An animated fill needs about 30 redraws per second.

A second, unfrozen overlay canvas will sit on top of the grid canvas. The overlay will draw the launch button, the toolbar, the dwell fill and the drag source marker. A `cron.interval("16ms")` loop will drive the overlay only while soundless mode is on. `update_screenshot()` will hide the overlay too, so the toolbar and fill never appear in a grid screenshot.

### 8. Undoing a zoom and getting out

Back will undo the last zoom. Each zoom will push the previous grid area onto a stack, and Back will pop it. At the first grid, Back will do nothing. [new]

Cancel will close the grid, clear any marked drag source, and reset the selected action to Zoom. The launch button will then show again.

## How the fill works

The dwell engine will be a pure-Python state machine with no Talon imports:

```
DwellTracker(grace_ms, refractory_ms)
    update(target_id, dwell_ms, now_ms) -> DwellState(target_id, progress 0..1, fired: bool)
```

Each frame, the overlay loop will hit-test the gaze point against the current targets: the launch button, the toolbar buttons and the grid cells. The hit test will return a `target_id` and the dwell time for that kind of target. The loop will then call `update()`.

- When the target matches the last frame, progress will grow.
- When the target changes or is missing, progress will reset.
- When progress reaches 1, `fired` will be true once, and the refractory period will start.

Each call passes its own dwell time, so the launch button, toolbar and cells can each use their own setting.

A `FixationTracker` will handle the fixation after the launch dwell. It will keep an anchor point. It will reset when the gaze moves more than `dwell_radius` pixels from the anchor.

Drawing will be a pure function too:

```
fill_rect(cell_rect, progress) -> (x, y, w, h)
```

The fill will rise from the bottom of the cell or button. It will keep the cell's x and width. Its height will be `progress * cell.height`, and its bottom edge will stay on the cell's bottom edge. The colour will come from `user.gaze_grid_dwell_fill_color`, with a translucent blue default of `3399ff66`. The fill needs only `draw_rect` with a fill paint, which the grid already uses.

## How drag will work

Drag start will only mark the source. No mouse button will go down until Drag end.

1. Select **Drag start** and dwell on the source cell. The source point will be stored, and a small marker will be drawn on the overlay at that point. The grid will close, and the marker will stay on screen.
2. Open the grid from the launch button. Zoom to the destination, select **Drag end**, and dwell on the destination cell.
3. The drag will then run in one sequence: move to the source, press (`actions.mouse_drag(0)`), move to the destination in about 10 interpolated steps with a few ms between each, and release (`actions.mouse_release(0)`). Then everything returns to the launch button.

Drag end will do nothing until a source is marked, and it will be drawn dimmed until then. [new]

Pressing at Drag start and holding would break in soundless mode. The cursor follows the gaze, so the underlying app would see a drag that wanders wherever the user looks. Text selections would grow, files would hover over folders, and windows would snap. The screenshot for the destination grid would also be taken mid-drag. Doing the whole press, move and release at the end avoids all of that. The interpolated path lets file managers, sliders and browser tabs register a drag instead of a click.

This drag cannot hover mid-drag. Dragging to a screen edge to autoscroll, or holding over a tab to switch to it, will not work in the first version.

The interpolation will be a pure function, `drag_path(src, dst, steps) -> [points]`, with unit tests.

Parrot mode will get the same drag through new `gaze_grid_drag_start()` and `gaze_grid_drag_end()` actions. Parrot users can bind them to sounds in their own `.talon` file. In parrot mode, the target will be the cursor position, as it is today.

## Icons

Icons will come from [Phosphor Icons](https://phosphoricons.com), MIT licence, npm package `@phosphor-icons/core` 2.1.1. Every button will use the bold weight. The armed or selected state will show as a blue button background.

| Button | Phosphor icon (bold weight) |
|---|---|
| Launch button | `crosshair` |
| Zoom | `magnifying-glass-plus` |
| Left click | `mouse-left-click` |
| Right click | `mouse-right-click` |
| Middle click | `mouse-middle-click` |
| Double click | `cursor-click` with a drawn "2×" badge |
| Triple click | `cursor-click` with a drawn "3×" badge |
| Cmd-click | `command` |
| Shift-click | `arrow-fat-up` |
| Ctrl-click | `control` |
| Drag start | `hand-grabbing` |
| Drag end | `hand-palm` |
| Back | `arrow-u-up-left` |
| Cancel | `x-circle` |

`docs/gaze-only-icon-preview.png` shows most of these icons in bold and fill weights on dark and blue backgrounds. The fill weights of the mouse icons invert which button looks pressed, so the toolbar will not use them.

### Loading them in Talon

The repository will ship PNGs instead of SVGs. The grid already draws skia images with `c.draw_image_rect()`, so PNG drawing works in Talon.

- Each icon will be rendered once to white PNGs at 64 px and 128 px for HiDPI screens. The PNGs and Phosphor's licence file will be committed under `icons/`. Icons will be scaled to the button size setting.
- A small Node script will render the PNGs with Playwright's Chromium. The script will live in `tools/` as a `.js` file, because Talon runs every `.py` file under the user directory.
- Icons will load with `talon.skia.Image`. The loader will try `Image.load` first and fall back to `Image.from_file`. If both fail, the button will draw a text label instead, so a missing icon never breaks the toolbar.

## Settings to add

All new settings will go in `gaze_mouse_grid_settings.talon`:

- `user.gaze_grid_soundless` (bool, `false`): turns on the launch button, toolbar, dwell and the gaze-following cursor.
- `user.gaze_grid_launch_dwell_time` (`"2000ms"`): how long to look at the launch button to start a click.
- `user.gaze_grid_fixation_time` (`"600ms"`): how long the gaze must hold still on the target before the grid opens there.
- `user.gaze_grid_toolbar_dwell_time` (`"1500ms"`): how long to look at a toolbar button to select it.
- `user.gaze_grid_cell_dwell_time` (`"1000ms"`): how long to look at a grid cell to perform the selected action. It is shorter than the toolbar dwell because cells get hit several times per click.
- `user.gaze_grid_dwell_radius` (int px, `60`): how far the gaze may move during a fixation.
- `user.gaze_grid_dwell_fill_color` (`"3399ff66"`)
- `user.gaze_grid_launch_x` (float, `0.5625`): the horizontal centre of the launch button, as a fraction of screen width.
- `user.gaze_grid_launch_y` (float, `0.0`): the top edge of the launch button, as a fraction of screen height. `0.0` is flush with the top.
- `user.gaze_grid_launch_width` (int px, `200`)
- `user.gaze_grid_launch_height` (int px, `200`)
- `user.gaze_grid_toolbar_button_size` (int px, `120`): the width and height of each toolbar button.

Positions are fractions, so the default stays in the same place on any monitor size. Sizes are pixels, because gaze accuracy depends on how big the target is on screen.

## Building it in one branch

Each step will be a commit that leaves the grid working.

1. **Split out pure logic.** Move the math out of `gaze_mouse_grid.py` into `gaze_grid_core.py`, with no Talon imports. This covers `clamp`, rect contains, cell from point, narrow rect, recentre, cursor-to-target mapping and draw rect sizing. Use a plain `Rect` named tuple there and convert at the Talon boundary. Parrot behaviour will not change. Tests will check the moved code against the current behaviour.
2. **Dwell engine.** Add `DwellTracker`, `FixationTracker`, `fill_rect` and hit testing. Tests will drive them with fake timestamps, with no real clock or sleeping.
3. **Layout and grid history.** Add pure functions that place the launch button, lay out the four toolbar sides around the grid, and fit the grid inside the toolbar. Add the Back stack. Tests.
4. **Flow state machine.** The states will be idle, waiting for fixation, and grid open with a selected action, plus a marked drag source. The machine will take events such as `launch_fired`, `fixation_fired`, `toolbar_fired(button)`, `cell_fired(point)` and `cancel`. It will return commands such as `open_grid_at`, `narrow`, `back`, `click(button, count, modifiers, point)`, `mark_drag_source`, `drag(src, dst)` and `close`. The Talon side will only execute commands. Most of the bugs would hide here, so the tests will cover every path.
5. **Icons.** Add the render script in `tools/`, the PNGs and the Phosphor licence under `icons/`.
6. **Talon wiring.** Add the overlay canvas, the 16 ms loop, icon loading, `GazeSource`, control mouse while soundless mode is on, the settings, and overlay hiding during screenshots.
7. **Drag execution.** Add `drag_path`, the press, move and release sequence, the source marker, and the new parrot actions.
8. **Docs.** Add a README section for soundless mode, the new settings, and the icon credit.

## Testing

### Unit tests (pure Python, stdlib `unittest`, no Talon)

Run `python3 -m unittest discover tests` from the repository root. The tests will cover:

- cell from point at edges, at corners and exactly on grid lines
- narrow rect with padding against every screen edge, and the sub-pixel fallback
- cursor-to-target mapping
- dwell progress over time, reset on target change, firing once, the grace period, the refractory period blocking a runaway zoom, and separate dwell times for the launch button, toolbar and cells
- fixation: jitter inside the radius keeps the anchor, and a jump past it resets
- `fill_rect` at 0, 0.5 and 1
- launch button placement: the default lands centred at 56.25% and flush with the top on 1920 x 1080 and 2560 x 1440, and off-screen or oversized settings get clamped onto the screen
- toolbar layout on 1920 x 1080, 1512 x 982, 1280 x 720 and 1080 x 1920: every button is on screen, no button overlaps the grid, and Cmd-click appears only on macOS
- the grid shrinking to fit inside the toolbar at display ratio 0.8
- hit testing toolbar buttons
- the Back stack
- the state machine: every action end to end and back to idle, Cancel from every state, the selection returning to Zoom after each action, the drag source surviving the grid closing, and Drag end with no source doing nothing
- `drag_path` starting at the source, ending at the destination, and having the requested step count

Talon loads every `.py` file under `~/.talon/user`, including `tests/`. Test files will import only the standard library and `gaze_grid_core`. After the first test file is added, `~/.talon/talon.log` will be checked for import errors. If Talon logs errors, the test files will skip their definitions when `talon` is importable.

### Checks in Talon before handover

- `~/.talon/talon.log` shows no errors after each Talon wiring commit.
- With soundless mode on and no eye tracker, mouse moves from the Talon REPL (`~/.talon/bin/repl`) drive the whole flow. Screenshots confirm the launch button, the toolbar, the fill and a click landing on its target.

### Manual tests with the eye tracker

1. Soundless off: open, zoom and click with parrot sounds exactly as before. The cursor does not follow gaze outside the grid.
2. Soundless on: the cursor follows gaze. The launch button shows at the top, centred on the fifth eighth, 200 px tall.
3. Changing the launch position and size settings moves and resizes the button without a restart.
4. Glancing at the launch button for under 2 s does nothing. Holding for 2 s turns it blue, and a 600 ms fixation opens the grid there.
5. The toolbar shows on all four sides of the grid, with icons, or with labels if loading failed.
6. The fill animates smoothly on the launch button, toolbar and cells, and resets when the gaze leaves early. Cells fill faster than toolbar buttons.
7. Each click action lands on the gaze point, then the grid closes and only the launch button is left.
8. Repeated dwells on cells with Zoom selected zoom once per dwell, with no runaway.
9. Back undoes a zoom. Cancel works in every state.
10. The launch button, toolbar and fill never show up inside a grid screenshot.
11. Drag a file into a folder, drag a window by its title bar, and drag a slider.
12. Reading normally with soundless on opens nothing unless the gaze holds on the launch button.
