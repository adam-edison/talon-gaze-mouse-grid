# Gaze-only mode: plan for issue #3

Branch: `3-discussion-add-a-gaze-only-mode-for-users`

## What the issue asks for

knausj85 opened #3 for an acquaintance who can't use noises. The request is an Optikey-style toolbar for picking an action, plus dwell selection: look at a toolbar button or a grid square for about 1.5 s, watch a subtle blue fill animate, and the action commits when the fill completes. Their prototype screenshot shows the toolbar docked beside the existing grid.

Adam's reply on the issue sets the shape: no sound required, a `soundless` toggle in the settings file, and drag flagged as the hard part because it needs a source and a destination.

knausj85 has a fork (`knausj85/talon-gaze-mouse-grid`). This session can't read repositories outside this one, and the screenshot attachment needs a GitHub browser login, so neither was reviewed. Worth asking whether the prototype code is in that fork before building, since some of the canvas work below may already exist there.

## The problems to solve

### 1. Nothing can open the grid

Today the grid opens on the `kuh` sound or the "gaze grid" voice command. A soundless user has neither. So soundless mode needs a toolbar that is always on screen, docked to a screen edge, from which every flow starts.

### 2. The user is looking at the toolbar, not the target

`show()` reads the gaze position and narrows around it. In soundless mode the user's gaze is on the toolbar at the moment they pick an action, so opening the grid right then would zoom into the toolbar.

Fix: after a toolbar action is armed, wait for the next *fixation* outside the toolbar (gaze held within a small radius for a short dwell, say 600 ms) and open the grid centred there. The toolbar shows the armed button highlighted while it waits, and a Cancel button disarms it.

### 3. Commit target is the highlighted cell, not the cursor

`cursor_to_target()` maps the live cursor position on the drawn grid to the real screen. That works with parrot sounds because the user is looking at the target when they make the sound. With dwell, the user commits by looking at a toolbar button, so the cursor is on the toolbar.

Fix: in soundless mode the target is the centre of the last selected cell. `narrow_at_cursor()` already computes this as `_hint_pos` in real-screen coordinates, so commit uses `_hint_pos` instead of the cursor.

### 4. Dwell must not run away

Dwelling on a cell narrows the grid. The new grid appears under the same gaze point, which now sits on a different cell, and the dwell timer would immediately start filling it. Without a guard the grid zooms itself to one pixel.

Fix: after any dwell fires, enter a refractory period (around 400 ms) and require the gaze to settle on a target afresh before a new fill starts. The fill only begins once the gaze has stayed on one target for a short grace period (around 150 ms), which also stops fills flickering on as the eyes pass over cells.

### 5. Reading gaze continuously

Dwell needs a gaze sample every frame. The current code only reads gaze once, by switching on control1 briefly, and keeps eye tracking off otherwise (one of the reasons the project exists).

Plan: put gaze reading behind a small `GazeSource` interface. First implementation turns on control mouse while soundless mode is active and reads `ctrl.mouse_pos()`, which is what Optikey users expect anyway. If Talon 1.0 exposes a raw gaze stream that doesn't move the cursor, swap it in later without touching the dwell code. This needs checking against the Talon 1.0 docs on your machine; the docs site wasn't reachable from this session.

### 6. The grid canvas is frozen

The grid canvas is drawn once and frozen after each screenshot. An animated fill needs ~30 redraws per second.

Fix: a second, unfrozen overlay canvas on top that draws only the toolbar and the dwell fill, driven by a `cron.interval("16ms")` loop that runs only while soundless mode is on. `update_screenshot()` must hide this overlay too, or the toolbar and fill end up baked into the next grid screenshot.

### 7. A mistaken narrow is expensive

With sounds, a bad narrow is fixed by closing and reopening. Without sounds that costs two more dwells plus a fixation. Add a Back button that pops the previous grid rect off a stack. Cheap to build, and the stack is pure Python.

## How the fill works

The dwell engine is a pure-Python state machine with no Talon imports:

```
DwellTracker(dwell_ms, grace_ms, refractory_ms)
    update(target_id, now_ms) -> DwellState(target_id, progress 0..1, fired: bool)
```

Each frame the overlay loop hit-tests the gaze point against the current targets (toolbar buttons, grid cells) to get a `target_id`, then calls `update()`. Same target as last frame: progress grows. Different target or none: progress resets. Progress reaches 1: `fired` is true once, then the refractory period starts.

For free-space fixations (problem 2) the target is a circle that follows the gaze: a `FixationTracker` keeps an anchor point and resets when the gaze moves more than `dwell_radius` pixels from it.

Drawing is a pure function too:

```
fill_rect(cell_rect, progress) -> (x, y, w, h)
```

The fill rises from the bottom of the cell or button: same x and width, height = `progress * cell.height`, y anchored to the bottom edge. Colour comes from a new `gaze_grid_dwell_fill_color` setting, default a translucent blue (`3399ff66`) to match the prototype. A rising fill reads clearly on both grid cells and toolbar buttons, and it needs no clipping or arc drawing, so it doesn't depend on any skia API we haven't already used (`draw_rect` with a fill paint).

## How drag works

I'd go with your drag start / drag end idea, with one change: drag start only *marks* the source. Nothing is pressed until drag end.

1. Dwell **Drag start**, fixate the source, narrow, dwell **Drag start** again to commit. The source point is stored and a small marker is drawn at it on the overlay. No mouse button goes down.
2. Dwell **Drag end**, fixate the destination, narrow, commit.
3. Only now: move to source, press (`actions.mouse_drag(0)`), move to the destination in ~10 interpolated steps with a few ms between each, release (`actions.mouse_release(0)`).

Pressing at step 1 and holding would be closer to a physical drag, but it breaks here. Control mouse moves the cursor with your gaze while the grid is open, so with the button held the underlying app would see a drag that wanders wherever you look: text selections growing, files hovering over folders, windows snapping. The grid screenshot for the destination would also be taken mid-drag. Doing the whole press-move-release at the end avoids all of that, and the interpolated path is what most apps (file managers, sliders, browser tabs) need to register a drag instead of a click.

What we lose: drags that need hovering mid-drag, such as dragging to a screen edge to autoscroll, or holding over a tab to switch to it. Fine for a first version.

Cancel while a source is marked clears it. The interpolation is a pure function, `drag_path(src, dst, steps) -> [points]`, so it's unit tested.

This drag works in parrot mode too. Add `gaze_grid_drag_start()` / `gaze_grid_drag_end()` actions; parrot users bind them to sounds in their own `.talon` file, and in parrot mode the target is the cursor position as today.

## Toolbar actions and icons

Icons come from [Phosphor Icons](https://phosphoricons.com) (MIT licence, npm package `@phosphor-icons/core` 2.1.1). It's the only set checked that covers left, right and middle mouse buttons, scroll, grab and release in one consistent style. Lucide (ISC), Tabler (MIT) and Material Symbols (Apache 2.0) were also checked and each was missing something (no middle click in Lucide or Tabler, mixed styles in Material).

| Button | Phosphor icon (bold weight) |
|---|---|
| Left click | `mouse-left-click` |
| Right click | `mouse-right-click` |
| Double click | `cursor-click` plus a drawn "2×" badge |
| Middle click | `mouse-middle-click` |
| Drag start | `hand-grabbing` |
| Drag end | `hand-palm` |
| Back (un-narrow) | `arrow-u-up-left` |
| Cancel | `x-circle` |
| Pause dwell | `eye-slash` |

`docs/gaze-only-icon-preview.png` shows them in bold and fill weights on dark and blue backgrounds. Use the bold weight for every state and show the armed state with the blue button background. The fill weights of the mouse icons invert which button looks pressed, which is confusing.

Scroll (`mouse-scroll`) is in the preview but left out of the first version: dwell scrolling is its own design problem.

### Loading them in Talon

Ship PNGs, not SVGs. The existing code already draws skia images with `c.draw_image_rect()` (the grid screenshot), so PNG drawing is proven. I couldn't confirm that Talon's skia parses SVG.

- Render each icon once to white PNGs at 64 px and 128 px (for HiDPI) and commit them under `icons/`, along with Phosphor's licence file.
- The render step is a small Node script using the preinstalled Playwright Chromium (ImageMagick here has no SVG support). It lives in `tools/` as `.js`, because Talon executes every `.py` file under the user directory.
- Load with `talon.skia.Image`. Talon 1.0 added a new skia module, and there are reports that `Image.load()` replaces `Image.from_file()`, so the loader tries `Image.load` first and falls back to `Image.from_file`. If both fail, the button draws a text label instead, so a missing icon never breaks the toolbar.

## Settings to add

All in `gaze_mouse_grid_settings.talon`, defaults off so parrot users see no change:

- `user.gaze_grid_soundless` (bool, default `false`): turns on the toolbar, dwell and fixation-open.
- `user.gaze_grid_dwell_time` (`"1500ms"`, from the prototype)
- `user.gaze_grid_fixation_time` (`"600ms"`): how long to look at a target before the grid opens there
- `user.gaze_grid_dwell_radius` (int px, `60`): fixation tolerance
- `user.gaze_grid_dwell_fill_color` (`"3399ff66"`)
- `user.gaze_grid_toolbar_edge` (`"left"`; also `right`, `top`, `bottom`)
- `user.gaze_grid_toolbar_button_size` (int px, `96`): large by default because small targets are hard to hold gaze on

## Building it in one branch

Each step is a commit that leaves the grid working.

1. **Split out pure logic.** Move the math out of `gaze_mouse_grid.py` into `gaze_grid_core.py` with no Talon imports: `clamp`, rect contains, cell-from-point, narrow rect, recentre, cursor-to-target mapping, draw-rect sizing. Use a plain `Rect` named tuple there and convert at the Talon boundary. Parrot behaviour doesn't change. Add tests for all of it, so the refactor is checked against the current behaviour.
2. **Dwell engine.** `DwellTracker`, `FixationTracker`, `fill_rect`, hit-testing. Tests drive them with fake timestamps, so no real clock or sleeping.
3. **Toolbar layout and grid history.** Pure functions that lay out N buttons along a chosen edge for a given screen rect and button size, plus the Back stack. Tests.
4. **Flow state machine.** Idle → armed(action) → waiting for fixation → grid open → committed, plus drag-source-marked. Pure: it takes events (`toolbar_fired`, `fixation_fired`, `cell_fired`, `cancel`) and returns commands (`open_grid_at`, `narrow`, `click(button, count, point)`, `drag(src, dst)`). The Talon side just executes commands. This is where most of the bugs would hide, so it's worth having it fully under test.
5. **Talon wiring.** Overlay canvas, the 16 ms loop, icon loading, `GazeSource`, settings, hiding the overlay during screenshots, commit via `_hint_pos`.
6. **Drag execution.** `drag_path`, the press-move-release sequence, the source marker, the new actions.
7. **Docs.** README section for soundless mode, settings file, icon credit.

## Testing

### Unit tests (pure Python, stdlib `unittest`, no Talon)

Run with `python3 -m unittest discover tests` from the repo root. Coverage:

- cell-from-point at edges, corners and exactly on grid lines
- narrow rect with padding against every screen edge, and the sub-pixel fallback
- cursor-to-target and highlighted-cell-to-target mapping
- dwell: progress over time, reset on target change, fires once, grace period, refractory blocks the runaway narrow
- fixation: jitter inside the radius keeps the anchor, a jump past it resets
- `fill_rect` at 0, 0.5 and 1
- toolbar layout on each edge, hit-testing buttons
- Back stack
- state machine: every action end to end, cancel from every state, drag source survives a grid close, drag end with no source does nothing
- `drag_path` starts at the source, ends at the destination, has the requested step count

One catch: Talon loads every `.py` under `~/.talon/user`, including `tests/`. Test files will import only the standard library and `gaze_grid_core`, so loading them inside Talon defines some classes and does nothing else. Check on your machine that this doesn't log import errors; if it does, the test files can skip their definitions when `talon` is importable.

### Manual tests (on your machine, with the eye tracker)

1. Soundless off: open, narrow and click with parrot sounds exactly as before.
2. Soundless on: toolbar appears on the chosen edge; icons render (or labels, if loading failed).
3. Fill animates smoothly and resets when you look away early.
4. Left, right, double and middle click each land on the highlighted cell.
5. Repeated dwell on cells: one narrow per dwell, no runaway.
6. Back undoes a narrow; Cancel works in every state.
7. Toolbar and fill never show up inside a grid screenshot.
8. Drag a file into a folder, drag a window by its title bar, drag a slider.
9. Reading normally with soundless on and nothing armed: the grid never opens by itself.
10. Pause dwell stops all dwell activity until un-paused.

## Questions before building

- Is knausj85's prototype code in their fork? Reusing their toolbar drawing could save a step.
- With soundless on, should the cursor follow gaze all the time (simplest), or do we hold out for a raw gaze stream that leaves the cursor alone?
- Should an action stay armed after it fires (Optikey's "sticky" mode) for runs of clicks, or return to idle? I'd start with return-to-idle and add sticky as a setting.
- Is 1.5 s dwell right for cells as well as the toolbar? Cells are hit far more often per click, so a shorter cell dwell (around 1 s) might feel better. Separate settings are cheap.
