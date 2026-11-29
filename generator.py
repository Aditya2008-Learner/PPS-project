import random
from collections import deque
from typing import Dict, List, Optional, Set, Tuple, Any

WALL = '#'
FLOOR = '.'
START = '@'
EXIT = 'E'
DOOR = 'D'
KEY = 'K'
COIN = '$'
TRAP = 'X'

DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


def bfs_reachable(
    start: Tuple[int, int],
    grid: List[List[str]],
    blocked: Optional[Set[Tuple[int, int]]] = None
) -> Dict[Tuple[int, int], int]:
    rows = len(grid)
    cols = len(grid[0])
    blocked = blocked or set()

    if start in blocked or grid[start[0]][start[1]] == WALL:
        return {}

    distances = {start: 0}
    queue = deque([start])

    while queue:
        r, c = queue.popleft()
        dist = distances[(r, c)]

        for dr, dc in DIRECTIONS:
            nr, nc = r + dr, c + dc
            pos = (nr, nc)
            if 0 <= nr < rows and 0 <= nc < cols:
                if grid[nr][nc] != WALL and pos not in blocked and pos not in distances:
                    distances[pos] = dist + 1
                    queue.append(pos)

    return distances


def bfs_shortest_path(
    start: Tuple[int, int],
    target: Tuple[int, int],
    grid: List[List[str]],
    blocked: Optional[Set[Tuple[int, int]]] = None
) -> Optional[List[Tuple[int, int]]]:
    rows = len(grid)
    cols = len(grid[0])
    blocked = blocked or set()

    if start == target:
        return [start]
    if start in blocked or target in blocked:
        return None
    if grid[start[0]][start[1]] == WALL or grid[target[0]][target[1]] == WALL:
        return None

    visited = {start: None}
    queue = deque([start])

    while queue:
        curr = queue.popleft()
        if curr == target:
            break

        r, c = curr
        for dr, dc in DIRECTIONS:
            nr, nc = r + dr, c + dc
            neighbor = (nr, nc)
            if 0 <= nr < rows and 0 <= nc < cols:
                if grid[nr][nc] != WALL and neighbor not in blocked and neighbor not in visited:
                    visited[neighbor] = curr
                    queue.append(neighbor)

    if target not in visited:
        return None

    path = []
    curr = target
    while curr is not None:
        path.append(curr)
        curr = visited[curr]
    path.reverse()
    return path


def validate_maze(
    maze: List[List[str]],
    start_pos: Tuple[int, int],
    exit_pos: Tuple[int, int],
    key_pos: Tuple[int, int],
    door_pos: Tuple[int, int]
) -> Tuple[bool, str]:
    rows = len(maze)
    cols = len(maze[0])

    for name, pos in [("Start", start_pos), ("Exit", exit_pos), ("Key", key_pos), ("Door", door_pos)]:
        r, c = pos
        if not (0 <= r < rows and 0 <= c < cols):
            return False, f"{name} position {pos} is out of maze bounds."
        if maze[r][c] == WALL:
            return False, f"{name} position {pos} is placed on a wall."

    # 1. Start can reach Key without passing Door
    reach_before_door = bfs_reachable(start_pos, maze, blocked={door_pos})
    if key_pos not in reach_before_door:
        return False, "Key is not reachable from Start without passing through Door."

    # 2. Start can reach Door once Key is acquired
    reach_to_door = bfs_reachable(start_pos, maze, blocked=set())
    if door_pos not in reach_to_door:
        return False, "Door is not reachable from Start."

    # 3. Start can reach Exit once Door is unlocked (door becomes passable)
    reach_after_door = bfs_reachable(start_pos, maze, blocked=set())
    if exit_pos not in reach_after_door:
        return False, "Exit is not reachable from Start after Door is unlocked."

    # Also verify Door was actually on the path between Start and Exit
    if exit_pos in reach_before_door:
        return False, "Door does not block the Exit; Exit is reachable before unlocking Door."

    # 4. Check all coins are reachable from floor network
    all_reachable = bfs_reachable(start_pos, maze, blocked=set())
    for r in range(rows):
        for c in range(cols):
            if maze[r][c] == COIN:
                if (r, c) not in all_reachable:
                    return False, f"Coin at {(r, c)} is unreachable."

    return True, "Maze layout is valid and fully solvable."


class MazeGenerator:
    CONFIGS = {
        15: {'coins': (4, 6), 'traps': (2, 3), 'braid_ratio': 0.08},
        21: {'coins': (8, 12), 'traps': (4, 6), 'braid_ratio': 0.08},
        31: {'coins': (16, 24), 'traps': (8, 12), 'braid_ratio': 0.07},
    }

    def __init__(self):
        pass

    def _init_grid(self, rows: int, cols: int) -> List[List[str]]:
        return [[WALL for _ in range(cols)] for _ in range(rows)]

    def _carve_passages_iterative(
        self,
        grid: List[List[str]],
        rows: int,
        cols: int,
        start_cell: Tuple[int, int],
        rng: random.Random
    ) -> None:
        sr, sc = start_cell
        grid[sr][sc] = FLOOR
        stack = [(sr, sc)]

        while stack:
            r, c = stack[-1]
            neighbors = []
            for dr, dc in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
                nr, nc = r + dr, c + dc
                if 1 <= nr < rows - 1 and 1 <= nc < cols - 1:
                    if grid[nr][nc] == WALL:
                        neighbors.append((nr, nc, r + dr // 2, c + dc // 2))

            if neighbors:
                rng.shuffle(neighbors)
                nr, nc, wr, wc = neighbors[0]
                grid[wr][wc] = FLOOR
                grid[nr][nc] = FLOOR
                stack.append((nr, nc))
            else:
                stack.pop()

    def _add_braiding(
        self,
        grid: List[List[str]],
        rows: int,
        cols: int,
        braid_ratio: float,
        rng: random.Random
    ) -> None:
        dead_ends = []
        for r in range(1, rows - 1):
            for c in range(1, cols - 1):
                if grid[r][c] == FLOOR:
                    wall_count = sum(
                        1 for dr, dc in DIRECTIONS
                        if grid[r + dr][c + dc] == WALL
                    )
                    if wall_count == 3:
                        dead_ends.append((r, c))

        rng.shuffle(dead_ends)
        remove_count = max(1, int(len(dead_ends) * braid_ratio))

        carved = 0
        for r, c in dead_ends:
            if carved >= remove_count:
                break
            candidates = []
            for dr, dc in DIRECTIONS:
                wr, wc = r + dr, c + dc
                nr, nc = r + 2 * dr, c + 2 * dc
                if 1 <= nr < rows - 1 and 1 <= nc < cols - 1:
                    if grid[wr][wc] == WALL and grid[nr][nc] == FLOOR:
                        candidates.append((wr, wc))
            if candidates:
                rng.shuffle(candidates)
                wr, wc = candidates[0]
                grid[wr][wc] = FLOOR
                carved += 1

    def generate(
        self,
        rows: int = 21,
        cols: int = 21,
        seed: Optional[int] = None
    ) -> Dict[str, Any]:
        if rows % 2 == 0:
            rows += 1
        if cols % 2 == 0:
            cols += 1

        cfg_key = rows if rows in self.CONFIGS else 21
        cfg = self.CONFIGS.get(cfg_key, {'coins': (8, 12), 'traps': (4, 6), 'braid_ratio': 0.08})
        braid_ratio = cfg['braid_ratio']

        base_seed = seed if seed is not None else random.randint(1, 10_000_000)
        attempt_seed = base_seed

        for attempt in range(100):
            rng = random.Random(attempt_seed)
            grid = self._init_grid(rows, cols)

            start = (1, 1)
            self._carve_passages_iterative(grid, rows, cols, start, rng)
            self._add_braiding(grid, rows, cols, braid_ratio, rng)

            start_distances = bfs_reachable(start, grid)
            if not start_distances:
                attempt_seed += 1
                continue

            # Pick exit at max BFS distance
            candidates_exit = sorted(
                start_distances.keys(),
                key=lambda pos: start_distances[pos],
                reverse=True
            )
            exit_pos = None
            for cand in candidates_exit:
                if cand != start:
                    exit_pos = cand
                    break

            if not exit_pos:
                attempt_seed += 1
                continue

            start_to_exit_path = bfs_shortest_path(start, exit_pos, grid)
            if not start_to_exit_path or len(start_to_exit_path) < 6:
                attempt_seed += 1
                continue

            # Find bottleneck corridors for Door
            # A bottleneck along path must partition maze into region containing Start and region containing Exit
            path_interior = start_to_exit_path[1:-1]
            door_candidates = []

            for pos in path_interior:
                # Test if blocking pos disconnects Start from Exit
                reach = bfs_reachable(start, grid, blocked={pos})
                if exit_pos not in reach:
                    door_candidates.append(pos)

            if not door_candidates:
                attempt_seed += 1
                continue

            # Pick door near middle/later half of path so Start has space for Key and exploration
            door_candidates.sort(key=lambda p: abs(start_distances[p] - len(start_to_exit_path) // 2))
            door_pos = door_candidates[0]

            # Find key candidates: floor cells reachable from Start WITHOUT passing Door
            reach_before_door = bfs_reachable(start, grid, blocked={door_pos})
            key_candidates = [
                p for p in reach_before_door
                if p != start and p not in start_to_exit_path
            ]
            if not key_candidates:
                key_candidates = [p for p in reach_before_door if p != start]

            if not key_candidates:
                attempt_seed += 1
                continue

            # Prefer key placed deep in a branch
            key_candidates.sort(key=lambda p: reach_before_door[p], reverse=True)
            key_pos = key_candidates[0]

            # Determine Coin count and Trap count
            min_c, max_c = cfg['coins']
            min_t, max_t = cfg['traps']
            num_coins = rng.randint(min_c, max_c)
            num_traps = rng.randint(min_t, max_t)

            occupied = {start, exit_pos, door_pos, key_pos}

            # Collect floor cells for items
            all_floors = [p for p in start_distances if p not in occupied]
            rng.shuffle(all_floors)

            # Dead ends & alcoves preference for coins
            dead_ends = []
            regular_floors = []
            for r, c in all_floors:
                walls = sum(1 for dr, dc in DIRECTIONS if grid[r + dr][c + dc] == WALL)
                if walls >= 3:
                    dead_ends.append((r, c))
                else:
                    regular_floors.append((r, c))

            coin_pool = dead_ends + regular_floors
            coins = coin_pool[:min(num_coins, len(coin_pool))]
            occupied.update(coins)

            # Trap placement: must NEVER block the only path to Key or Exit
            key_path = bfs_shortest_path(start, key_pos, grid, blocked={door_pos})
            post_door_exit_path = bfs_shortest_path(door_pos, exit_pos, grid)
            critical_steps = set(key_path or []) | set(post_door_exit_path or [])

            trap_candidates = [
                p for p in start_distances
                if p not in occupied and p not in critical_steps
            ]
            rng.shuffle(trap_candidates)

            traps = []
            for cand in trap_candidates:
                if len(traps) >= num_traps:
                    break
                # Validate that adding cand does not sever reachability
                test_blocked = {door_pos, cand} | set(traps)
                if key_pos in bfs_reachable(start, grid, blocked=test_blocked):
                    test_post = {cand} | set(traps)
                    if exit_pos in bfs_reachable(start, grid, blocked=test_post):
                        traps.append(cand)
                        occupied.add(cand)

            # Build final grid representation
            final_grid = [row[:] for row in grid]
            final_grid[door_pos[0]][door_pos[1]] = DOOR
            final_grid[key_pos[0]][key_pos[1]] = KEY
            final_grid[exit_pos[0]][exit_pos[1]] = EXIT
            for cr, cc in coins:
                final_grid[cr][cc] = COIN
            for tr, tc in traps:
                final_grid[tr][tc] = TRAP
            # Keep start cell as floor in grid, player starts on top
            final_grid[start[0]][start[1]] = FLOOR

            is_valid, reason = validate_maze(
                final_grid, start, exit_pos, key_pos, door_pos
            )

            if is_valid:
                grid_str = "".join("".join(row) for row in final_grid)
                return {
                    'rows': rows,
                    'cols': cols,
                    'grid_str': grid_str,
                    'grid': final_grid,
                    'start': start,
                    'exit': exit_pos,
                    'key': key_pos,
                    'door': door_pos,
                    'coins': coins,
                    'traps': traps,
                    'seed': attempt_seed,
                }

            attempt_seed += 1

        raise RuntimeError("Failed to generate a valid maze within retry limit.")


if __name__ == "__main__":
    gen = MazeGenerator()
    for size in [15, 21, 31]:
        print(f"--- Generating {size}x{size} maze ---")
        result = gen.generate(rows=size, cols=size, seed=42)
        valid, msg = validate_maze(
            result['grid'],
            result['start'],
            result['exit'],
            result['key'],
            result['door']
        )
        print(f"Validation: {valid} ({msg})")
        print(f"Start: {result['start']}, Exit: {result['exit']}, Door: {result['door']}, Key: {result['key']}")
        print(f"Coins: {len(result['coins'])}, Traps: {len(result['traps'])}, Seed: {result['seed']}")
