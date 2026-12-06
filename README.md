# Gaze Mouse Grid

A gaze-based mouse targeting tool for [Talon](https://talonvoice.com/) that uses eye tracking and parrot sounds to quickly navigate and click anywhere on screen.

Built by [Adam Edison](https://adamedison.com/).

## Quick Start Tutorial

[![Watch the Gaze Mouse Grid demo video on YouTube](https://img.youtube.com/vi/0RdPpYgEkDo/hqdefault.jpg)](https://youtu.be/0RdPpYgEkDo)

[Watch the demo video on YouTube](https://youtu.be/0RdPpYgEkDo)


## Why I built this

1. **Existing mouse grids are slow** — too many steps to narrow down to a target
2. **Eye trackers lose accuracy on large monitors** — especially in the corners on screens bigger than 27"
3. **The eye tracking cursor is distracting** — it jumps around while you're trying to read, triggering hover tooltips and other UI noise
4. **Voice commands wear out your voice** — I wanted a fully voiceless workflow using only parrot sounds

Gaze Mouse Grid solves all four: it starts the grid where you're already looking, reaches any corner fast, keeps eye tracking off until you need it, and the entire interaction is parrot sounds.

## Installation

```
cd ~/.talon/user
git clone https://github.com/adam-edison/talon-gaze-mouse-grid.git
```

## Requirements

- [Talon](https://talonvoice.com/) beta (requires a [subscription](https://www.patreon.com/lunixbochs) — needed for parrot sound integration)
- An eye tracker (e.g., [Tobii Eye Tracker 5](https://gaming.tobii.com/product/eye-tracker-5/))
- Eye tracking **"Always on"** must be enabled in Talon's eye tracking preferences (the grid needs continuous gaze data even when eye tracking mouse control is off)
- A parrot model with at least 3 sounds — train one with [parrot.py](https://github.com/chaosparrot/parrot.py) (defaults use `kuh`, `tih`, and `clop` but all sounds are customizable)

## How it works

1. Say **"gaze grid"** (or make the `kuh` sound) — the grid reads your gaze position, narrows to that region, takes a screenshot, and displays it as a zoomed-in grid overlay
2. Look at the cell containing your target, then make the `tih` sound — the grid narrows further into that cell and re-captures the screenshot
3. Repeat step 2 until your target is easy to hit
4. Make the `clop` sound — the grid closes, moves the mouse to the corresponding real-screen position, and clicks

You can close the grid without clicking by saying **"gaze grid"** or **"gaze grid close"**, or by making the `kuh` sound again.

## Soundless mode

Soundless mode is for users who can't make parrot sounds. Every step is done by looking. Looking at a button or a grid cell for a set time, called a dwell, selects it. A blue fill rises inside the button or cell while the dwell runs, and the action happens when the fill is full.

Say **"gaze grid soundless"** to turn soundless mode on or off.

To have soundless mode on whenever Talon starts, change this line in `gaze_mouse_grid_settings.talon`:

```talon
    user.gaze_grid_soundless = true
```

The setting turns soundless mode on or off when Talon starts and whenever the setting changes. A setting change takes effect within half a second, without a restart. The voice command works at any time, whatever the setting is.

While soundless mode is on, control mouse stays on and the cursor follows your gaze. Turning soundless mode off closes the overlay and puts control mouse back the way it was.

### How a soundless click goes

1. A launch button with a crosshair icon is always on screen, in the middle of the bottom edge by default. Look at it for 2 seconds. It turns blue, and the prompt "Look at your target and hold still" appears in the middle of the screen.
2. Look at your target and hold your gaze still. Holding your gaze on the prompt does not count. For a target under the prompt, look just above or below the prompt: the grid opens over a large area around that point, so the target is inside the grid. A blue ring appears around your gaze and shrinks while your gaze stays within 60 pixels. When the ring is gone, after 1.5 seconds, the grid opens zoomed around that point. Moving your gaze farther restarts the ring at the new point. To stop waiting instead, look at the blue launch button for 2 seconds again.
3. The toolbar appears on all four sides of the grid, with Zoom selected.
4. Look at a grid cell for 1 second to zoom into it. Repeat until the target is easy to hit.
5. Look at an action button, such as Left, for 1.5 seconds. That button turns blue.
6. Look at the target inside the grid for 1 second. The action happens at that exact point.
7. The grid closes. The cursor stays at the target for 800 ms while a blue ring shrinks around the target, so you can see where the action happened. Then the cursor follows your gaze again, and the launch button is left on screen.

After each action, the selection goes back to Zoom.

### Toolbar

| Side | Buttons |
|---|---|
| Top | Zoom, Left click, Right click, Middle click, Double click, Triple click |
| Bottom | Cmd-click (macOS only), Shift-click, Ctrl-click, Drag from, Drag to |
| Left | Back: undo the last zoom |
| Right | Cancel: close the grid, forget the drag source, and select Zoom |

The modifier clicks hold the key down, left click, and release the key.

### Dragging

1. Select **Drag from** and dwell on the source. A blue dot marks the source, and the grid closes. No mouse button goes down yet.
2. Open the grid again from the launch button, zoom to the destination, select **Drag to**, and dwell on the destination.
3. The drag then runs in one go: press at the source, move to the destination in 10 steps, and release.

Drag to is dimmed and does nothing until a source is marked.

Opening the grid with a voice command or a parrot sound while soundless mode is on pauses the soundless toolbar until that grid closes.

## Command reference

### Voice commands (always available)

- **gaze grid** — toggle grid open/closed
- **gaze grid close** — close the grid without clicking
- **gaze grid soundless** — turn soundless mode on or off

### Parrot sounds (always available)

- **kuh** — toggle grid open/closed

### Parrot sounds (while grid is open)

- **tih** — narrow into the cell under your cursor
- **clop** — click at the target location and close the grid

### Drag actions (no default binding)

- `user.gaze_grid_drag_start()` — mark the target under the cursor as the drag source and close the grid, without pressing a mouse button
- `user.gaze_grid_drag_end()` — close the grid and drag from the marked source to the target under the cursor

To use them, bind them to sounds in your own `.talon` file for the grid mode:

```talon
mode: user.gaze_mouse_grid
-
parrot(pop): user.gaze_grid_drag_start()
parrot(hiss): user.gaze_grid_drag_end()
```

## Configuration

All settings have sensible defaults. Override any setting by creating a `.talon` file with a `settings():` block. See `gaze_mouse_grid_settings.talon` for the full list with explanations.

### Soundless mode settings

| Setting | Default | What it does |
|---|---|---|
| `user.gaze_grid_soundless` | `false` | Turns soundless mode on or off when Talon starts and whenever the setting changes |
| `user.gaze_grid_launch_dwell_time` | `"2000ms"` | How long to look at the launch button to start a click |
| `user.gaze_grid_fixation_time` | `"1500ms"` | How long the gaze must hold still on the target before the grid opens there |
| `user.gaze_grid_toolbar_dwell_time` | `"1500ms"` | How long to look at a toolbar button to select it |
| `user.gaze_grid_cell_dwell_time` | `"1000ms"` | How long to look at a grid cell to zoom into it or to perform the selected action |
| `user.gaze_grid_action_pause` | `"800ms"` | How long the cursor stays still at the target after an action, while a blue ring shrinks around the target |
| `user.gaze_grid_dwell_radius` | `60` | How far in pixels the gaze may move during a fixation |
| `user.gaze_grid_dwell_fill_color` | `"3399ff66"` | Dwell fill color in RRGGBBAA hex format |
| `user.gaze_grid_launch_x` | `0.5` | Horizontal centre of the launch button, as a fraction of the screen width from the left edge |
| `user.gaze_grid_launch_y` | `1.0` | Vertical centre of the launch button, as a fraction of the screen height from the top edge |
| `user.gaze_grid_launch_width` | `70` | Launch button width in pixels |
| `user.gaze_grid_launch_height` | `70` | Launch button height in pixels |
| `user.gaze_grid_toolbar_button_size` | `120` | Width and height of each toolbar button in pixels |

The launch button always stays on screen, above the Dock and below the menu bar, whatever the position and size settings are. The default position is the middle of the bottom edge. In soundless mode, `user.gaze_grid_display_ratio` is the largest share of the screen the grid takes. The grid shrinks when needed so the toolbar fits around it.

### Customizing sounds

To use different parrot sounds, edit the `.talon` files and replace the sound names. For example, to use `pop` instead of `kuh` for toggling:

```talon
# in gaze_mouse_grid.talon
parrot(pop): user.gaze_grid_toggle()
```

Any sound your parrot model recognizes can be used.

## Known limitations

- **Talon menu dropdown** — the grid cannot reliably target items inside the Talon menu bar dropdown.
- **Drags cannot hover** — a drag presses, moves and releases in one go. Dragging to a screen edge to autoscroll, or holding over a tab to switch to it, does not work.
- **Other Talon mouse features** — the grid is not designed to work with zoom mouse. Opening the grid turns zoom mouse off and turns it back on after the grid closes.

## Troubleshooting

- **Grid opens but cursor isn't near your target**
  - Increase `user.gaze_grid_settle_delay` (e.g., `"400ms"`) to give your eye tracker more time to update
- **Grid cells are too small/large**
  - Adjust `user.gaze_grid_size` — lower = fewer, larger cells; higher = more, smaller cells
- **Grid overlay is too small/large on screen**
  - Adjust `user.gaze_grid_display_ratio` — 0.3 = 30% of screen, 0.7 = 70%
- **Initial zoom is too tight/loose**
  - Adjust `user.gaze_grid_initial_narrow_factor` — 1 = no initial zoom, 3 = one-third of screen
- **Target disappears after narrowing**
  - Increase `user.gaze_grid_narrow_padding` — default is 1 (3x3 cell region), higher values show more surrounding cells per narrow

## Running the tests

The unit tests cover everything in the `gaze_grid/` folder: the grid math, the grid behaviour, and soundless mode's dwell, layout and flow. The grid reaches Talon only through `TalonAdapter` in `talon_adapter.py`, and the tests swap in `FakeTalon` from `tests/fake_talon.py`. The tests need Python 3 and nothing else. Run all of them from the repository root:

```
python3 -m unittest discover tests
```

Talon loads every `.py` file in the user folder, including the test files. Inside Talon, the test files skip their imports, so they define the test classes and run nothing.

## Rendering the icons

Each button's face is a PNG file in `icons/`, rendered by `tools/render-icons.js` with Playwright. A toolbar face is an icon with a word label under it. In the mouse icons, the mouse button in use is filled in amber. The script is JavaScript because Talon runs every `.py` file in the user folder. To render the icons again, run these commands from the `tools/` folder. They need Node.js:

```
npm install
npm run render-icons
```

## Credits

The mouse icons are drawn by `tools/render-icons.js`. The other icons are from [Phosphor Icons](https://phosphoricons.com) (MIT licence). The licence is in `icons/LICENSE-phosphor-icons`.

