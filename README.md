# Dungeon Maze - Procedural Maze Escape Deluxe

A high-performance, retro browser-based dungeon crawler game featuring **Procedural Random Maze Generation**, powered by a C game engine compiled to a shared library (`game.dll`), bridged via Python `ctypes` (`engine.py`), and streamed to modern web browsers with **ZERO page reloads**, **ZERO JavaScript**, and **100% C engine authority** (`app.py`).

---

## Architecture Overview

```
                                    +--------------------------------+
                                    |        HTML5 & CSS3 UI         |
                                    |  (/, /css/style.css, /stream)  |
                                    +--------------------------------+
                                                   ^
                                                   | Multipart Stream (/stream)
                                                   | HTTP 204 Actions (/action)
                                                   v
+-----------------------------+     +--------------------------------+
|    Direct WASD Listener     | --> |    Python Stream Server        |
|  (Windows GetAsyncKeyState) |     |            (app.py)            |
+-----------------------------+     +--------------------------------+
                                                   |
                                                   | Python ctypes bridge
                                                   v
                                    +--------------------------------+
                                    |          engine.py             |
                                    |    ctypes Binding Interface    |
                                    +--------------------------------+
                                                   |
                                                   | C ABI & Generator (generator.py)
                                                   v
                                    +--------------------------------+
                                    |     C Game Engine (game.dll)   |
                                    |      src/game.c / game.h       |
                                    |   100% Deterministic Engine    |
                                    +--------------------------------+
```

### Components

1. **Core C Engine (`src/game.c`, `include/game.h`):**
   - Implements full game logic supporting dynamic maze grids, player state, coin collection, key pickup, door locking/unlocking, hazard teleportation, moves counting, and victory evaluation.
   - Exposes `game_load_maze` for dynamically loading procedurally generated maze arrays into native memory.
   - 100% deterministic authority: all collisions, boundaries, moves, and state changes are evaluated inside native C code.
   - Compiled with GCC as a shared library (`game.dll`) with `-O2 -shared`.

2. **Procedural Generator & BFS Validator (`generator.py`, `test_mazes.py`):**
   - **Recursive Backtracking Algorithm**: Generates complex, randomized mazes across 3 selectable sizes: Small (`15x15`), Medium (`21x21`), and Large (`31x31`).
   - **BFS Path Validation**: Automatically runs Breadth-First Search validation on every generated layout to guarantee reachability from start to exit before loading into the C engine.
   - **Automated Validation Suite (`test_mazes.py`)**: Tests 120 randomized seeds across all maze dimensions to ensure 100% solvability and robustness.

3. **Python Ctypes Bridge (`engine.py`):**
   - Loads `game.dll` via `ctypes.CDLL`.
   - Maps the C `Game` struct and exports high-level Python methods (`move`, `reset`, `pause`, `resume`, `new_maze`, `set_size`, `serialize`, `deserialize`).
   - Thread-safe state synchronization with locks.

4. **Zero-Reload Multipart Stream Server (`app.py`):**
   - High-performance HTTP server providing zero-reload streaming to browsers.
   - Endpoints:
     - `/`: Delivers semantic HTML5 app shell with gothic theme and ornate frame (`html/index.html`).
     - `/stream`: Continuous `multipart/x-mixed-replace; boundary=frame` MJPEG-style bitmap stream rendering the maze, HUD, coins, key, door, and player avatar at 30 FPS.
     - `/action`: Lightweight HTTP 204 (No Content) action handler for UI buttons, D-Pad forms, size selection, and new maze generation.
     - `/css/style.css` & `/css/animations.css`: Dark fantasy styling and CSS animations.
   - Native Windows Background Keyboard Listener: Uses `GetAsyncKeyState` to capture `W`, `A`, `S`, `D`, Arrow keys, `N` (New Maze), `1`/`2`/`3` (Size), `P` (Pause), and `R` (Restart) directly without needing browser focus forms or Enter keys.

5. **Pure HTML5 & CSS3 Frontend (`html/index.html`, `css/style.css`, `css/animations.css`):**
   - **Zero JavaScript**: Absolutely no client-side scripts, frameworks, or WebSockets.
   - The game display is an `<img>` tag connected to `/stream`.
   - Interactive mouse controls use semantic HTML `<form>` elements targeting `/action` which respond with HTTP 204 (No Content), so the browser never reloads or navigates away.

---

## Maze Sizes & Procedural Generation

- **Small (`15x15`)**: Fast-paced, compact dungeon layout (Size ID: `1`).
- **Medium (`21x21`)**: Balanced exploration and challenge (Size ID: `2`, Default).
- **Large (`31x31`)**: Expansive, labyrinthine dungeon requiring strategic pathfinding (Size ID: `3`).

Each generated maze is validated via BFS to guarantee that a valid solution path exists from the entrance to the exit before updating the C engine state via `game_load_maze`.

---

## Directory Structure

```text
PPS Mini project/
├── build.bat               # Compiles game.dll and backup server.exe
├── run.bat                 # Launches build check, default browser, and Python server
├── README.md               # Full architecture and operational documentation
├── app.py                  # Zero-reload multipart stream server & WASD listener
├── engine.py               # Python ctypes bridge to game.dll
├── generator.py            # Procedural maze generator & BFS validator
├── test_mazes.py           # 120-seed automated maze validation test suite
├── game.dll                # Compiled C game engine shared library
├── include/
│   └── game.h              # C game engine headers and struct definitions
├── src/
│   └── game.c              # Core game mechanics, collision, and load_maze logic
├── server/
│   └── server.c            # Standalone C HTTP server (backup)
├── html/
│   └── index.html          # HTML5 UI shell (100% zero JS)
└── css/
    ├── style.css           # Dark fantasy styling, gothic typography, HUD panels
    └── animations.css      # Keyframe glow, pulse, and scanline effects
```

---

## How to Build and Run

### Prerequisites
- **GCC compiler** (MinGW / MinGW-w64 / MSYS2) available in `PATH` (optional: `engine.py` will attempt auto-compilation if `game.dll` is missing).
- **Python 3.8+** available in `PATH`.
- **Windows OS** (for direct native WASD `GetAsyncKeyState` keyboard capture).

### Launching with Python (Recommended)
Run the game directly from any directory using Python:
```cmd
python run.py
```
Or:
```cmd
python app.py
```
*(This will automatically compile `game.dll` if needed, bind an open port starting at 8080, print the server URL, and open your web browser automatically!)*

### Launching with Batch Script
Simply double-click or run:
```cmd
run.bat
```

---

## How Direct Controls & Procedural Generation Work

1. **Direct Keyboard Input (No Enter, No Browser Reload):**
   - The native background listener in `app.py` polls `GetAsyncKeyState` for `W`, `A`, `S`, `D`, Arrow keys, `N`, `1`/`2`/`3`, `P`, and `R`.
   - When the browser window is active, key presses trigger corresponding C engine movements or procedural generation immediately.
   - Because input is handled at the OS level, no text inputs, forms, or page reloads are needed.

2. **Real-time Video/Canvas Stream (`/stream`):**
   - The browser connects to `/stream` via a standard HTML `<img src="/stream">` tag.
   - The server pushes standard multipart replacement frames (`multipart/x-mixed-replace; boundary=frame`) directly to the image element whenever state changes.
   - The page remains completely stationary: no flickering, no white flashes, and zero page reloads.

3. **Zero JavaScript Guarantee:**
   - No `<script>` tags, no JavaScript files, no client-side eval, and no external JS libraries.
   - Fully compliant with strict No-Script / security-hardened environments.

4. **100% C Engine Authority & C Integration:**
   - Every movement, coin count, key verification, and collision test is evaluated by compiled C code in `game.dll`.
   - `game_load_maze` allows the C engine to dynamically accept newly generated 2D grid arrays.

---

## Game Rules & Legend

| Symbol | Entity | Description |
| :---: | :--- | :--- |
| `@` | **Player** | Adventurer avatar controlled via WASD / Arrows |
| `#` | **Wall** | Impassable obsidian dungeon walls |
| `.` | **Floor** | Open corridors to traverse |
| `$` | **Coin** | Collectible gold currency (+1 score) |
| `K` | **Key** | Required to unlock the dungeon door |
| `D` | **Door** | Impassable until Key is collected; opens permanently once unlocked |
| `X` | **Trap** | Spike hazard that teleports the player back to entrance |
| `E` | **Exit** | The final portal; reach it to achieve victory |

### Controls
- **Move:** `W` (Up), `A` (Left), `S` (Down), `D` (Right) or Arrow keys.
- **New Procedural Maze:** `N` key.
- **Switch Maze Size:** `1` (Small 15x15), `2` (Medium 21x21), `3` (Large 31x31).
- **Pause / Resume:** `P` key.
- **Reset Current Maze:** `R` key.
- **Mouse Controls:** Click on-screen D-Pad, size selector, or action buttons.
