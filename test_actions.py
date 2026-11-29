import sys
import time
from engine import (
    DIR_UP,
    DIR_DOWN,
    DIR_LEFT,
    DIR_RIGHT,
    DIR_NONE,
    STATE_MENU,
    STATE_PLAYING,
    STATE_PAUSED,
    STATE_VICTORY,
    GameEngine,
)
from generator import (
    MazeGenerator,
    WALL,
    FLOOR,
    START,
    EXIT,
    DOOR,
    KEY,
    COIN,
    TRAP,
    bfs_shortest_path,
    bfs_reachable,
)

def step_along_path(engine, path):
    for i in range(len(path) - 1):
        r1, c1 = path[i]
        r2, c2 = path[i+1]
        dr = r2 - r1
        dc = c2 - c1
        if dr == -1 and dc == 0:
            d = DIR_UP
        elif dr == 1 and dc == 0:
            d = DIR_DOWN
        elif dr == 0 and dc == -1:
            d = DIR_LEFT
        elif dr == 0 and dc == 1:
            d = DIR_RIGHT
        else:
            raise ValueError(f"Invalid path step from {(r1, c1)} to {(r2, c2)}")
        
        engine.move(d)

def test_initial_state():
    print("[*] Testing initial state...")
    engine = GameEngine()
    assert engine.state == STATE_PLAYING, f"Expected state PLAYING, got {engine.state}"
    assert engine.player_row == 1, f"Expected start row 1, got {engine.player_row}"
    assert engine.player_col == 1, f"Expected start col 1, got {engine.player_col}"
    assert engine.moves == 0, f"Expected 0 moves, got {engine.moves}"
    assert engine.coins == 0, f"Expected 0 coins, got {engine.coins}"
    assert not engine.has_key, "Expected has_key to be False"
    print("[+] Initial state test passed.")

def test_maze_loading():
    print("[*] Testing maze loading for Small, Medium, Large sizes...")
    gen = MazeGenerator()
    engine = GameEngine()

    sizes = [
        ("Small (15x15)", 15, 15),
        ("Medium (21x21)", 21, 21),
        ("Large (31x31)", 31, 31),
    ]

    for label, r, c in sizes:
        maze_data = gen.generate(rows=r, cols=c, seed=123)
        ok = engine.load_maze(maze_data['rows'], maze_data['cols'], maze_data['grid_str'], maze_data['start'][0], maze_data['start'][1])
        assert ok, f"Failed to load {label} maze"
        assert engine.rows == maze_data['rows']
        assert engine.cols == maze_data['cols']
        assert engine.player_row == maze_data['start'][0]
        assert engine.player_col == maze_data['start'][1]
        assert engine.state == STATE_PLAYING
        print(f"    - {label} loaded successfully ({engine.rows}x{engine.cols})")
    print("[+] Maze loading test passed.")

def test_movement_and_actions():
    print("[*] Testing movement directions, wall collisions, coin picking, key, door, traps, and victory...")
    gen = MazeGenerator()
    engine = GameEngine()

    maze_data = gen.generate(rows=15, cols=15, seed=42)
    ok = engine.load_maze(maze_data['rows'], maze_data['cols'], maze_data['grid_str'], maze_data['start'][0], maze_data['start'][1])
    assert ok

    grid = maze_data['grid']
    start = maze_data['start']
    key_pos = maze_data['key']
    door_pos = maze_data['door']
    exit_pos = maze_data['exit']

    traps_set = set(maze_data['traps'])

    # 1. Test wall collision (bonk)
    wall_dirs = []
    for d, (dr, dc) in [(DIR_UP, (-1, 0)), (DIR_DOWN, (1, 0)), (DIR_LEFT, (0, -1)), (DIR_RIGHT, (0, 1))]:
        nr, nc = start[0] + dr, start[1] + dc
        if grid[nr][nc] == WALL:
            wall_dirs.append(d)
    
    if wall_dirs:
        wd = wall_dirs[0]
        moved = engine.move(wd)
        assert not moved, "Moving into wall should return False"
        assert engine.last_move == "wall"
        assert "wall" in engine.last_message.lower() or "bonk" in engine.last_message.lower()
        print("    - Wall collision (bonk) tested successfully.")

    # 2. Test path to key (avoiding door and traps)
    key_path = bfs_shortest_path(start, key_pos, grid, blocked={door_pos} | traps_set)
    assert key_path is not None, "Path to key must exist"
    
    step_along_path(engine, key_path)
    assert engine.has_key, "Player should have picked up the key"
    print("    - Key picking tested successfully.")

    # 3. Test door unlocking (avoiding traps)
    curr_pos = (engine.player_row, engine.player_col)
    door_path = bfs_shortest_path(curr_pos, door_pos, grid, blocked=traps_set)
    assert door_path is not None, "Path to door must exist"
    
    step_along_path(engine, door_path)
    print(f"    - Player pos after door path: {(engine.player_row, engine.player_col)}, Door pos: {door_pos}")
    assert (engine.player_row, engine.player_col) == door_pos, f"Player at {(engine.player_row, engine.player_col)}, expected {door_pos}"
    print("    - Door unlocking tested successfully.")

    # 4. Test path to exit and victory (avoiding traps)
    curr_pos = (engine.player_row, engine.player_col)
    exit_path = bfs_shortest_path(curr_pos, exit_pos, grid, blocked=traps_set)
    assert exit_path is not None, "Path to exit must exist"

    step_along_path(engine, exit_path)
    assert engine.state == STATE_VICTORY, f"Expected state STATE_VICTORY, got {engine.state}"
    assert "VICTORY" in engine.last_message, f"Expected victory message, got {engine.last_message}"
    print("    - Victory condition tested successfully.")

    # 5. Test trap reset mechanism
    engine.reset()
    if maze_data['traps']:
        trap_pos = maze_data['traps'][0]
        trap_path = bfs_shortest_path(start, trap_pos, grid, blocked={door_pos})
        if trap_path:
            step_along_path(engine, trap_path)
            assert engine.player_row == start[0] and engine.player_col == start[1], "Trap should reset player to start"
            assert "TRAP" in engine.last_message.upper() or "sent back" in engine.last_message.lower()
            print("    - Trap reset tested successfully.")

    print("[+] Movement and actions test passed.")

def test_state_machine_and_reset():
    print("[*] Testing pause/resume state machine and reset functionality...")
    engine = GameEngine()
    assert engine.state == STATE_PLAYING

    # Test Pause
    engine.pause()
    assert engine.state == STATE_PAUSED, f"Expected PAUSED, got {engine.state}"

    # Verify movement is blocked while paused
    moved_while_paused = engine.move(DIR_RIGHT)
    assert not moved_while_paused, "Movement should be blocked while paused"

    # Test Resume
    engine.resume()
    assert engine.state == STATE_PLAYING, f"Expected PLAYING after resume, got {engine.state}"

    # Test Reset
    engine.reset()
    assert (engine._game is not None and engine.player_row == engine._game.startRow) or engine.player_row == 1
    assert (engine._game is not None and engine.player_col == engine._game.startCol) or engine.player_col == 1
    assert engine.moves == 0
    assert engine.coins == 0
    assert not engine.has_key
    assert engine.state == STATE_PLAYING
    print("[+] State machine and reset test passed.")

def main():
    print("=" * 70)
    print("      PROGRAMMATIC GAME ACTIONS & ENGINE TEST SUITE")
    print("=" * 70)
    
    start_time = time.perf_counter()
    try:
        test_initial_state()
        test_maze_loading()
        test_movement_and_actions()
        test_state_machine_and_reset()
        
        elapsed = time.perf_counter() - start_time
        print("=" * 70)
        print(f"ALL TESTS PASSED SUCCESSFULLY in {elapsed:.3f} seconds!")
        print("=" * 70)
        return 0
    except AssertionError as e:
        print(f"\n[x] TEST FAILED: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1
    except Exception as e:
        print(f"\n[x] UNEXPECTED ERROR: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())
