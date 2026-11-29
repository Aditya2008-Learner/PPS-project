import time
from collections import deque
from typing import Dict, List, Optional, Set, Tuple

from engine import (
    DIR_DOWN,
    DIR_LEFT,
    DIR_RIGHT,
    DIR_UP,
    STATE_PLAYING,
    GameEngine,
)
from generator import COIN, DOOR, EXIT, FLOOR, KEY, START, TRAP, WALL, MazeGenerator

DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]
ENGINE_DIRS = [DIR_UP, DIR_DOWN, DIR_LEFT, DIR_RIGHT]


def bfs_reach(
    start: Tuple[int, int],
    grid: List[List[str]],
    blocked: Optional[Set[Tuple[int, int]]] = None
) -> Dict[Tuple[int, int], int]:
    rows, cols = len(grid), len(grid[0])
    blocked = blocked or set()
    if start in blocked or grid[start[0]][start[1]] == WALL:
        return {}

    dist = {start: 0}
    q = deque([start])
    while q:
        r, c = q.popleft()
        d = dist[(r, c)]
        for dr, dc in DIRECTIONS:
            nr, nc = r + dr, c + dc
            pos = (nr, nc)
            if 0 <= nr < rows and 0 <= nc < cols:
                if grid[nr][nc] != WALL and pos not in blocked and pos not in dist:
                    dist[pos] = d + 1
                    q.append(pos)
    return dist


def verify_maze_properties(maze_data: dict, engine: GameEngine) -> Tuple[bool, List[str]]:
    errors = []
    grid = maze_data['grid']
    rows, cols = maze_data['rows'], maze_data['cols']
    start = maze_data['start']
    exit_pos = maze_data['exit']
    key_pos = maze_data['key']
    door_pos = maze_data['door']
    coins = maze_data['coins']
    traps = maze_data['traps']

    # 1. Outer boundaries check: all 4 outer edges are 100% solid walls
    for c in range(cols):
        if grid[0][c] != WALL:
            errors.append(f"Top boundary wall breach at (0, {c}): found '{grid[0][c]}'")
        if grid[rows - 1][c] != WALL:
            errors.append(f"Bottom boundary wall breach at ({rows - 1}, {c}): found '{grid[rows - 1][c]}'")
    for r in range(rows):
        if grid[r][0] != WALL:
            errors.append(f"Left boundary wall breach at ({r}, 0): found '{grid[r][0]}'")
        if grid[r][cols - 1] != WALL:
            errors.append(f"Right boundary wall breach at ({r}, {cols - 1}): found '{grid[r][cols - 1]}'")

    # 2. Player start is on valid floor
    sr, sc = start
    if not (0 <= sr < rows and 0 <= sc < cols):
        errors.append(f"Start position {start} is out of bounds.")
    elif grid[sr][sc] != FLOOR:
        errors.append(f"Start tile at {start} is '{grid[sr][sc]}', expected floor '{FLOOR}'.")

    # 3. No object overlaps (distinct tiles)
    all_named_objects = [
        ("Start", start),
        ("Exit", exit_pos),
        ("Key", key_pos),
        ("Door", door_pos),
    ]
    for idx, c_pos in enumerate(coins):
        all_named_objects.append((f"Coin_{idx}", c_pos))
    for idx, t_pos in enumerate(traps):
        all_named_objects.append((f"Trap_{idx}", t_pos))

    seen_positions: Dict[Tuple[int, int], str] = {}
    for name, pos in all_named_objects:
        if pos in seen_positions:
            errors.append(f"Overlap detected: {name} and {seen_positions[pos]} both occupy {pos}.")
        else:
            seen_positions[pos] = name

    # 4. No objects inside walls (all objects are placed on valid floor tiles)
    for name, (r, c) in all_named_objects:
        if not (0 <= r < rows and 0 <= c < cols):
            errors.append(f"Object {name} at {(r, c)} is out of grid bounds.")
        elif grid[r][c] == WALL:
            errors.append(f"Object {name} at {(r, c)} is placed inside a wall.")

    # 5. Solvability: Start to Key, Key to Door, Door to Exit
    # Start -> Key without passing locked Door
    reach_before_door = bfs_reach(start, grid, blocked={door_pos})
    if key_pos not in reach_before_door:
        errors.append("Key is unreachable from Start without passing through Door.")

    # Door is not passable before getting Key, so Exit must not be reached before Door
    if exit_pos in reach_before_door:
        errors.append("Exit is accessible before unlocking Door (Door is bypassed).")

    # Key -> Door
    reach_from_key = bfs_reach(key_pos, grid, blocked=set())
    if door_pos not in reach_from_key:
        errors.append("Door is unreachable from Key.")

    # Door -> Exit (once Door is unlocked)
    reach_from_door = bfs_reach(door_pos, grid, blocked=set())
    if exit_pos not in reach_from_door:
        errors.append("Exit is unreachable from Door.")

    # 6. All coins are reachable
    full_reach = bfs_reach(start, grid, blocked=set())
    for idx, c_pos in enumerate(coins):
        if c_pos not in full_reach:
            errors.append(f"Coin at {c_pos} is unreachable from floor network.")

    # 7. C game engine test: load procedural maze and test taking a step
    load_ok = engine.load_maze(rows, cols, maze_data['grid_str'], start[0], start[1])
    if not load_ok:
        errors.append("C game engine failed to load procedural maze via GameEngine.load_maze.")
    else:
        if engine.player_row != start[0] or engine.player_col != start[1]:
            errors.append(
                f"Engine player pos ({engine.player_row}, {engine.player_col}) != start {start}."
            )
        if engine.state != STATE_PLAYING:
            errors.append(f"Engine state is {engine.state}, expected STATE_PLAYING.")

        # Test movement with engine.move(DIR_...) in all 4 directions
        # At least one direction should be a valid floor/passage step or wall bonk without crashing
        moves_attempted = 0
        valid_step_taken = False
        initial_pos = (engine.player_row, engine.player_col)

        for dir_code in ENGINE_DIRS:
            moved = engine.move(dir_code)
            moves_attempted += 1
            if moved:
                valid_step_taken = True
                break

        if moves_attempted == 0:
            errors.append("Failed to execute any move in C engine.")

        # If a move succeeded, verify player position updated and state remains healthy
        if valid_step_taken:
            new_pos = (engine.player_row, engine.player_col)
            if new_pos == initial_pos:
                errors.append("Move returned True but player position did not update.")

    return len(errors) == 0, errors


def run_maze_suite():
    print("=" * 70)
    print("      AUTOMATED PROCEDURAL MAZE TEST SUITE (C ENGINE + GENERATOR)")
    print("=" * 70)

    test_plan = [
        ("Small (15x15)", 15, 15, 40, 1000),
        ("Medium (21x21)", 21, 21, 40, 2000),
        ("Large (31x31)", 31, 31, 40, 3000),
    ]

    total_tested = 0
    total_passed = 0
    all_warnings = []
    all_errors = []

    generator = MazeGenerator()
    engine = GameEngine()

    overall_start_time = time.perf_counter()
    category_metrics = []

    for label, rows, cols, count, base_seed in test_plan:
        print(f"\n[+] Testing {count} {label} mazes (Seed range: {base_seed} - {base_seed + count - 1})...")
        cat_start = time.perf_counter()
        cat_passed = 0
        cat_gen_times = []

        for i in range(count):
            seed = base_seed + i
            t0 = time.perf_counter()
            try:
                maze = generator.generate(rows=rows, cols=cols, seed=seed)
            except Exception as e:
                all_errors.append(f"{label} [Seed {seed}]: Generator exception: {e}")
                total_tested += 1
                continue

            gen_time = time.perf_counter() - t0
            cat_gen_times.append(gen_time)

            is_valid, errs = verify_maze_properties(maze, engine)
            total_tested += 1

            if is_valid:
                total_passed += 1
                cat_passed += 1
            else:
                for err in errs:
                    all_errors.append(f"{label} [Seed {seed}]: {err}")

        cat_total_time = time.perf_counter() - cat_start
        avg_gen_time = sum(cat_gen_times) / len(cat_gen_times) if cat_gen_times else 0.0
        category_metrics.append({
            'label': label,
            'count': count,
            'passed': cat_passed,
            'avg_gen_ms': avg_gen_time * 1000.0,
            'cat_time_s': cat_total_time,
        })
        print(f"    Result: {cat_passed}/{count} passed (Avg generation: {avg_gen_time * 1000.0:.2f} ms)")

    overall_elapsed = time.perf_counter() - overall_start_time
    pass_rate = (total_passed / total_tested * 100.0) if total_tested > 0 else 0.0

    print("\n" + "=" * 70)
    print("                     TEST SUITE SUMMARY")
    print("=" * 70)
    print(f"Total Mazes Tested    : {total_tested}")
    print(f"Total Passed          : {total_passed}")
    print(f"Total Failed          : {total_tested - total_passed}")
    print(f"Pass Rate             : {pass_rate:.2f}%")
    print(f"Total Wall Time       : {overall_elapsed:.3f} s")
    print("-" * 70)
    print("Category Breakdown:")
    for m in category_metrics:
        print(f"  - {m['label']:<16} : {m['passed']}/{m['count']} passed | Avg Gen: {m['avg_gen_ms']:6.2f} ms | Total: {m['cat_time_s']:.2f}s")
    print("-" * 70)

    if all_warnings:
        print(f"\n[!] WARNINGS ({len(all_warnings)}):")
        for w in all_warnings[:10]:
            print(f"  - {w}")
        if len(all_warnings) > 10:
            print(f"  ... and {len(all_warnings) - 10} more warnings.")
    else:
        print("Warnings              : None")

    if all_errors:
        print(f"\n[x] ERRORS ({len(all_errors)}):")
        for err in all_errors[:10]:
            print(f"  - {err}")
        if len(all_errors) > 10:
            print(f"  ... and {len(all_errors) - 10} more errors.")
        print("\nTEST SUITE FAILED: Pass rate is below 100%.")
        return False
    else:
        print("Errors                : None")
        print("\nTEST SUITE PASSED: 100% verification rate achieved across all mazes!")
        return True


if __name__ == "__main__":
    success = run_maze_suite()
    exit(0 if success else 1)
