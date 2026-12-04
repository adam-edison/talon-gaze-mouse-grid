# Gaze-only mode: plan for issue #3

Branch: `3-discussion-add-a-gaze-only-mode-for-users`

## What the issue asks for

knausj85 opened #3 for an acquaintance who can't use noises. The request is an Optikey-style toolbar for picking an action, plus dwell selection: look at a toolbar button or a grid square for about 1.5 s, watch a subtle blue fill animate, and the action commits when the fill completes. Their prototype screenshot shows the toolbar docked beside the existing grid.

Adam's reply on the issue sets the shape: no sound required, a `soundless` toggle in the settings file, and drag flagged as the hard part because it needs a source and a destination.

knausj85 has a fork (`knausj85/talon-gaze-mouse-grid`). This session can't read repositories outside this one, and the screenshot attachment needs a GitHub browser login, so neither was reviewed. Worth asking whether the prototype code is in that fork before building, since some of the canvas work below may already exist there.

## How a soundless click goes

1. The launch button sits at the top of the screen. The user looks at it for 2 s; its fill rises and the toolbar opens.
2. The user dwells on an action in the toolbar (1.5 s). The button turns blue to show it's armed.
3. The user looks at the target. When the gaze holds still there for 600 ms, the grid opens centred on that point.
4. Each 1 s dwell on a grid cell narrows into it and highlights it.
5. Dwelling on the armed toolbar button again fires the action at the highlighted cell. The grid and toolbar close and everything returns to idle, with only the launch button showing.

The cursor follows the gaze the whole time soundless mode is on. Cancel is on the toolbar at every step.

## The problems to solve

### 1. Nothing can open the grid

Today the grid opens on the `kuh` sound or the "gaze grid" voice command. A soundless user has neither, so soundless mode draws a launch button that is always on screen. Dwelling on it opens the toolbar, and every flow starts there.

The launch button is the only thing that reacts to gaze while idle, and only after a long dwell (2 s default), so normal reading and looking around never opens anything. Defaults:

- Top edge of the screen, flush with it.
- Horizontally centred on the fifth of eight equal strips across the screen width, which is 56.25% of the way across (on a 1920 px screen, centred at x = 1080).
- 200 px tall and 200 px wide. One eighth of a 1920 px screen is 240 px, so it fits inside its strip.

Position and size are all settings (below), so a user can put it anywhere and make it any size. The layout function clamps it onto the screen whatever values it gets.

### 2. Where the toolbar goes

The toolbar opens in the same top strip, as a horizontal row centred on the launch button's position and clamped to the screen. It replaces the launch button while it's open. Keeping it at the top means it stays clear of the grid: at the default display ratio of 0.5 the grid is centred and leaves the top quarter of the screen free (270 px on a 1080 px screen). The toolbar button size is a setting; the layout tests check that the default toolbar fits above the default grid.

The toolbar stays visible while the grid is open, because that's where the user commits, backs out a narrow, or cancels.

### 3. The user is looking at the toolbar, not the target

`show()` reads the gaze position and narrows around it. In soundless mode the user's gaze is on the toolbar at the moment they pick an action, so opening the grid right then would zoom into the toolbar.

Fix: after a toolbar action is armed, wait for the next *fixation* outside the toolbar (gaze held within a small radius for 600 ms) and open the grid centred there.

### 4. Commit target is the highlighted cell, not the cursor

`cursor_to_target()` maps the live cursor position on the drawn grid to the real screen. That works with parrot sounds because the user is looking at the target when they make the sound. With dwell, the user commits by looking at a toolbar button, so the cursor is on the toolbar.

Fix: in soundless mode the target is the centre of the last selected cell. `narrow_at_cursor()` already computes this as `_hint_pos` in real-screen coordinates, so commit uses `_hint_pos` instead of the cursor.

### 5. Dwell must not run away

Dwelling on a cell narrows the grid. The new grid appears under the same gaze point, which now sits on a different cell, and the dwell timer would immediately start filling it. Without a guard the grid zooms itself to one pixel.

Fix: after any dwell fires, enter a refractory period (around 400 ms) and require the gaze to settle on a target afresh before a new fill starts. The fill only begins once the gaze has stayed on one target for a short grace period (around 150 ms), which also stops fills flickering on as the eyes pass over cells.

### 6. Reading gaze continuously

Dwell needs a gaze sample every frame. Soundless mode turns on control mouse for as long as it's enabled, so the cursor follows the gaze and `ctrl.mouse_pos()` is the gaze sample. The parrot flow keeps today's behaviour of leaving eye tracking off until the grid opens. Gaze reading still goes behind a small `GazeSource` function, so the dwell code never calls Talon directly and the tests can feed it fake points.

### 7. The grid canvas is frozen

The grid canvas is drawn once and frozen after each screenshot. An animated fill needs ~30 redraws per second.

Fix: a second, unfrozen overlay canvas on top that draws the launch button, the toolbar and the dwell fill, driven by a `cron.interval("16ms")` loop that runs only while soundless mode is on. `update_screenshot()` must hide this overlay too, or the toolbar and fill end up baked into the next grid screenshot.

### 8. A mistaken narrow is expensive

With sounds, a bad narrow is fixed by closing and reopening. Without sounds that costs two more dwells plus a fixation. Add a Back button that pops the previous grid rect off a stack. Cheap to build, and the stack is pure Python.

## How the fill works

The dwell engine is a pure-Python state machine with no Talon imports:

```
DwellTracker(grace_ms, refractory_ms)
    update(target_id, dwell_ms, now_ms) -> DwellState(target_id, progress 0..1, fired: bool)
```

Each frame the overlay loop hit-tests the gaze point against the current targets (launch button, toolbar buttons, grid cells) to get a `target_id` and the dwell time for that kind of target, then calls `update()`. Same target as last frame: progress grows. Different target or none: progress resets. Progress reaches 1: `fired` is true once, then the refractory period starts. Passing the dwell time per call is what lets the launch button, toolbar and cells each use their own setting.

For free-space fixations (problem 3) the target is a circle that follows the gaze: a `FixationTracker` keeps an anchor point and resets when the gaze moves more than `dwell_radius` pixels from it.

Drawing is a pure function too:

```
fill_rect(cell_rect, progress) -> (x, y, w, h)
```

The fill rises from the bottom of the cell or button: same x and width, height = `progress * cell.height`, y anchored to the bottom edge. Colour comes from a new `gaze_grid_dwell_fill_color` setting, default a translucent blue (`3399ff66`) to match the prototype. A rising fill reads clearly on grid cells, toolbar buttons and the launch button alike, and it needs no clipping or arc drawing, so it doesn't depend on any skia API we haven't already used (`draw_rect` with a fill paint).

## How drag works

Drag start only *marks* the source. Nothing is pressed until drag end.

1. Dwell **Drag start**, fixate the source, narrow, dwell **Drag start** again to commit. The source point is stored and a small marker is drawn at it on the overlay. No mouse button goes down. The toolbar closes and the launch button shows, with the marker still on screen.
2. Open the toolbar from the launch button, dwell **Drag end**, fixate the destination, narrow, commit.
3. Only now: move to source, press (`actions.mouse_drag(0)`), move to the destination in ~10 interpolated steps with a few ms between each, release (`actions.mouse_release(0)`). Then back to idle.

Pressing at step 1 and holding would be closer to a physical drag, but it breaks here. The cursor follows the gaze in soundless mode, so with the button held the underlying app would see a drag that wanders wherever you look: text selections growing, files hovering over folders, windows snapping. The grid screenshot for the destination would also be taken mid-drag. Doing the whole press-move-release at the end avoids all of that, and the interpolated path is what most apps (file managers, sliders, browser tabs) need to register a drag instead of a click.

What we lose: drags that need hovering mid-drag, such as dragging to a screen edge to autoscroll, or holding over a tab to switch to it. Fine for a first version.

Cancel while a source is marked clears it. The interpolation is a pure function, `drag_path(src, dst, steps) -> [points]`, so it's unit tested.

This drag works in parrot mode too. Add `gaze_grid_drag_start()` / `gaze_grid_drag_end()` actions; parrot users bind them to sounds in their own `.talon` file, and in parrot mode the target is the cursor position as today.

## Launch button, toolbar and icons

Icons come from [Phosphor Icons](https://phosphoricons.com) (MIT licence, npm package `@phosphor-icons/core` 2.1.1). It's the only set checked that covers left, right and middle mouse buttons, scroll, grab and release in one consistent style. Lucide (ISC), Tabler (MIT) and Material Symbols (Apache 2.0) were also checked and each was missing something (no middle click in Lucide or Tabler, mixed styles in Material).

| Button | Phosphor icon (bold weight) |
|---|---|
| Launch button | `crosshair` |
| Left click | `mouse-left-click` |
| Right click | `mouse-right-click` |
| Double click | `cursor-click` plus a drawn "2×" badge |
| Middle click | `mouse-middle-click` |
| Drag start | `hand-grabbing` |
| Drag end | `hand-palm` |
| Back (un-narrow) | `arrow-u-up-left` |
| Cancel | `x-circle` |

`docs/gaze-only-icon-preview.png` shows them in bold and fill weights on dark and blue backgrounds. Use the bold weight for every state and show the armed state with the blue button background. The fill weights of the mouse icons invert which button looks pressed, which is confusing.

Scroll (`mouse-scroll`) is in the preview but left out of the first version: dwell scrolling is its own design problem.

### Loading them in Talon

Ship PNGs, not SVGs. The existing code already draws skia images with `c.draw_image_rect()` (the grid screenshot), so PNG drawing is proven. I couldn't confirm that Talon's skia parses SVG.

- Render each icon once to white PNGs at 64 px and 128 px (for HiDPI) and commit them under `icons/`, along with Phosphor's licence file. Icons are scaled into whatever button size the settings give, so the 200 px launch button uses the 128 px PNG.
- The render step is a small Node script using the preinstalled Playwright Chromium (ImageMagick here has no SVG support). It lives in `tools/` as `.js`, because Talon executes every `.py` file under the user directory.
- Load with `talon.skia.Image`. Talon 1.0 added a new skia module, and there are reports that `Image.load()` replaces `Image.from_file()`, so the loader tries `Image.load` first and falls back to `Image.from_file`. If both fail, the button draws a text label instead, so a missing icon never breaks the toolbar.

## Settings to add

All in `gaze_mouse_grid_settings.talon`, with soundless off by default so parrot users see no change:

- `user.gaze_grid_soundless` (bool, `false`): turns on the launch button, toolbar, dwell and the gaze-following cursor.
- `user.gaze_grid_launch_dwell_time` (`"2000ms"`): look at the launch button this long to open the toolbar.
- `user.gaze_grid_toolbar_dwell_time` (`"1500ms"`, from the prototype)
- `user.gaze_grid_cell_dwell_time` (`"1000ms"`): shorter than the toolbar because cells get hit several times per click.
- `user.gaze_grid_fixation_time` (`"600ms"`): how long to look at a target before the grid opens there.
- `user.gaze_grid_dwell_radius` (int px, `60`): fixation tolerance.
- `user.gaze_grid_dwell_fill_color` (`"3399ff66"`)
- `user.gaze_grid_launch_x` (float, `0.5625`): horizontal centre of the launch button as a fraction of screen width. The default is the middle of the fifth of eight strips.
- `user.gaze_grid_launch_y` (float, `0.0`): top edge of the launch button as a fraction of screen height. `0.0` is flush with the top.
- `user.gaze_grid_launch_width` (int px, `200`)
- `user.gaze_grid_launch_height` (int px, `200`)
- `user.gaze_grid_toolbar_button_size` (int px, `120`): toolbar buttons are square. Eight buttons at 120 px make a 960 px row, which fits a 1920 px screen with room for gaps.

Fractions for position keep the default right on any monitor size; sizes are in pixels because what matters for gaze is how big the target is on screen.

## Building it in one branch

Each step is a commit that leaves the grid working.

1. **Split out pure logic.** Move the math out of `gaze_mouse_grid.py` into `gaze_grid_core.py` with no Talon imports: `clamp`, rect contains, cell-from-point, narrow rect, recentre, cursor-to-target mapping, draw-rect sizing. Use a plain `Rect` named tuple there and convert at the Talon boundary. Parrot behaviour doesn't change. Add tests for all of it, so the refactor is checked against the current behaviour.
2. **Dwell engine.** `DwellTracker`, `FixationTracker`, `fill_rect`, hit-testing. Tests drive them with fake timestamps, so no real clock or sleeping.
3. **Layout and grid history.** Pure functions that place the launch button from the position and size settings, lay out the toolbar row under it, and clamp both onto the screen, plus the Back stack. Tests.
4. **Flow state machine.** Idle (launch button) → toolbar open → armed(action) → waiting for fixation → grid open → fired → idle, plus drag-source-marked. Pure: it takes events (`launch_fired`, `toolbar_fired`, `fixation_fired`, `cell_fired`, `cancel`) and returns commands (`show_toolbar`, `open_grid_at`, `narrow`, `click(button, count, point)`, `drag(src, dst)`). The Talon side just executes commands. This is where most of the bugs would hide, so it's worth having it fully under test.
5. **Talon wiring.** Overlay canvas, the 16 ms loop, icon loading, `GazeSource`, control mouse on while soundless is enabled, settings, hiding the overlay during screenshots, commit via `_hint_pos`.
6. **Drag execution.** `drag_path`, the press-move-release sequence, the source marker, the new actions.
7. **Docs.** README section for soundless mode, settings file, icon credit.

## Testing

### Unit tests (pure Python, stdlib `unittest`, no Talon)

Run with `python3 -m unittest discover tests` from the repo root. Coverage:

- cell-from-point at edges, corners and exactly on grid lines
- narrow rect with padding against every screen edge, and the sub-pixel fallback
- cursor-to-target and highlighted-cell-to-target mapping
- dwell: progress over time, reset on target change, fires once, grace period, refractory blocks the runaway narrow, different dwell times for launch, toolbar and cells
- fixation: jitter inside the radius keeps the anchor, a jump past it resets
- `fill_rect` at 0, 0.5 and 1
- launch button: default lands centred at 56.25% across and flush with the top on 1920×1080 and 2560×1440; off-screen or oversized settings get clamped onto the screen
- toolbar layout centred on the launch button, clamped at the screen edges, clear of the default grid; hit-testing buttons
- Back stack
- state machine: every action end to end and back to idle, cancel from every state, drag source survives the toolbar closing, drag end with no source does nothing
- `drag_path` starts at the source, ends at the destination, has the requested step count

One catch: Talon loads every `.py` under `~/.talon/user`, including `tests/`. Test files will import only the standard library and `gaze_grid_core`, so loading them inside Talon defines some classes and does nothing else. Check on your machine that this doesn't log import errors; if it does, the test files can skip their definitions when `talon` is importable.

### Manual tests (on your machine, with the eye tracker)

1. Soundless off: open, narrow and click with parrot sounds exactly as before, and the cursor doesn't follow gaze outside the grid.
2. Soundless on: the cursor follows gaze, and the launch button shows at the top, centred on the fifth eighth, 200 px tall.
3. Change the launch position and size settings; the button moves and resizes without a restart.
4. Glancing at the launch button for under 2 s does nothing; holding for 2 s opens the toolbar, and icons render (or labels, if loading failed).
5. Fill animates smoothly on the launch button, toolbar and cells, and resets when you look away early. Cells fill faster than toolbar buttons.
6. Left, right, double and middle click each land on the highlighted cell, then the toolbar closes and only the launch button is left.
7. Repeated dwell on cells: one narrow per dwell, no runaway.
8. Back undoes a narrow; Cancel works in every state.
9. The launch button, toolbar and fill never show up inside a grid screenshot.
10. Drag a file into a folder, drag a window by its title bar, drag a slider.
11. Reading normally with soundless on: nothing opens unless you hold your gaze on the launch button.

## Questions before building

- Is knausj85's prototype code in their fork? Reusing their toolbar drawing could save a step.
