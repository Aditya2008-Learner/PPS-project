import ctypes
import os
import struct
import subprocess
import sys
import threading
import zlib
from ctypes import POINTER, Structure, byref, c_char, c_char_p, c_int, c_size_t

import base64
import ctypes
import json
import os
import struct
import subprocess
import sys
import threading
import zlib
from ctypes import POINTER, Structure, byref, c_char, c_char_p, c_int, c_size_t

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

lib = None
lib_name = "game.dll" if sys.platform == "win32" else "game.so"
lib_path = os.path.join(BASE_DIR, lib_name)

if os.path.exists(lib_path):
    try:
        lib = ctypes.CDLL(lib_path)
    except Exception:
        lib = None
else:
    c_src = os.path.join(BASE_DIR, "src", "game.c")
    inc_dir = os.path.join(BASE_DIR, "include")
    try:
        cmd = ["gcc", "-O2", "-shared", "-fPIC", "-o", lib_path, c_src, "-I" + inc_dir]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            lib = ctypes.CDLL(lib_path)
    except Exception:
        lib = None

ROWS = 31
COLS = 31
MAX_ROWS = 31
MAX_COLS = 31
MAX_MESSAGE = 128
MAX_MOVE_LABEL = 16

STATE_MENU = 0
STATE_PLAYING = 1
STATE_PAUSED = 2
STATE_VICTORY = 3

DIR_UP = 0
DIR_DOWN = 1
DIR_LEFT = 2
DIR_RIGHT = 3
DIR_NONE = 4

DEFAULT_ROWS = 10
DEFAULT_COLS = 10
DEFAULT_MAZE = [
    "##########",
    "#.$..K..$#",
    "#.#.#.##.#",
    "#.#...X#.#",
    "#.####.#.#",
    "#$.X.#...#",
    "####.###D#",
    "#.....$#.#",
    "#X####..E#",
    "##########",
]

FONT_3X5 = {
    " ": [0, 0, 0, 0, 0], "!": [2, 2, 2, 0, 2], '"': [5, 5, 0, 0, 0], "#": [5, 7, 5, 7, 5],
    "$": [7, 6, 7, 3, 7], "%": [5, 1, 2, 4, 5], "&": [2, 5, 2, 5, 3], "'": [2, 2, 0, 0, 0],
    "(": [2, 4, 4, 4, 2], ")": [2, 1, 1, 1, 2], "*": [0, 5, 2, 5, 0], "+": [0, 2, 7, 2, 0],
    ",": [0, 0, 0, 2, 4], "-": [0, 0, 7, 0, 0], ".": [0, 0, 0, 0, 2], "/": [1, 1, 2, 4, 4],
    "0": [7, 5, 5, 5, 7], "1": [2, 6, 2, 2, 7], "2": [7, 1, 7, 4, 7], "3": [7, 1, 7, 1, 7],
    "4": [5, 5, 7, 1, 1], "5": [7, 4, 7, 1, 7], "6": [7, 4, 7, 5, 7], "7": [7, 1, 2, 4, 4],
    "8": [7, 5, 7, 5, 7], "9": [7, 5, 7, 1, 7], ":": [0, 2, 0, 2, 0], ";": [0, 2, 0, 2, 4],
    "<": [1, 2, 4, 2, 1], "=": [0, 7, 0, 7, 0], ">": [4, 2, 1, 2, 4], "?": [7, 1, 3, 0, 2],
    "@": [7, 5, 7, 4, 7], "A": [7, 5, 7, 5, 5], "B": [6, 5, 6, 5, 6], "C": [7, 4, 4, 4, 7],
    "D": [6, 5, 5, 5, 6], "E": [7, 4, 7, 4, 7], "F": [7, 4, 7, 4, 4], "G": [7, 4, 5, 5, 7],
    "H": [5, 5, 7, 5, 5], "I": [7, 2, 2, 2, 7], "J": [1, 1, 1, 5, 7], "K": [5, 5, 6, 5, 5],
    "L": [4, 4, 4, 4, 7], "M": [5, 7, 5, 5, 5], "N": [5, 7, 7, 5, 5], "O": [7, 5, 5, 5, 7],
    "P": [7, 5, 7, 4, 4], "Q": [7, 5, 5, 7, 3], "R": [7, 5, 6, 5, 5], "S": [7, 4, 7, 1, 7],
    "T": [7, 2, 2, 2, 2], "U": [5, 5, 5, 5, 7], "V": [5, 5, 5, 5, 2], "W": [5, 5, 5, 7, 5],
    "X": [5, 5, 2, 5, 5], "Y": [5, 5, 2, 2, 2], "Z": [7, 1, 2, 4, 7], "[": [3, 2, 2, 2, 3],
    "]": [6, 2, 2, 2, 6],
}


def create_bmp_24(width: int, height: int, pixels: list) -> bytes:
    row_bytes = width * 3
    padding = (4 - (row_bytes % 4)) % 4
    img_size = (row_bytes + padding) * height
    hdr = struct.pack("<2sIHHI", b"BM", 54 + img_size, 0, 0, 54) + struct.pack("<IIIHHIIIIII", 40, width, height, 1, 24, 0, img_size, 2835, 2835, 0, 0)
    data = bytearray(hdr)
    pad = b"\x00" * padding
    for y in range(height - 1, -1, -1):
        s = y * row_bytes
        data.extend(pixels[s : s + row_bytes])
        if padding: data.extend(pad)
    return bytes(data)


def create_png_24(width: int, height: int, pixels: bytearray) -> bytes:
    row_size = width * 3
    raw_data = bytearray()
    for y in range(height):
        raw_data.extend(pixels[y * row_size : (y + 1) * row_size])
    compressed = zlib.compress(raw_data, level=1)
    crc = zlib.crc32(b"") & 0xFFFFFFFF
    def _chunk(chunk_type, data):
        return bytes([len(data) & 0xFF, (len(data) >> 8) & 0xFF, (len(data) >> 16) & 0xFF, (len(data) >> 24) & 0xFF]) + chunk_type + data + bytes([(crc >> 24) & 0xFF, (crc >> 16) & 0xFF, (crc >> 8) & 0xFF, crc & 0xFF])
    ihdr_data = bytes([13, 0, 0, 0, 8, 0, 0, 0, 0, 0]) + struct.pack("<II", width, height) + bytes([8, 0, 0, 0])
    o = bytearray(b"\x89PNG\r\n\x1a\n")
    o.extend(_chunk(b"IHDR", ihdr_data))
    o.extend(_chunk(b"IDAT", compressed))
    o.extend(_chunk(b"IEND", b""))
    return bytes(o)


def draw_text(pixels: bytearray, width: int, height: int, x: int, y: int, text: str, color: tuple, scale: int = 1):
    cur_x = x
    for ch in text.upper():
        glyph = FONT_3X5.get(ch, FONT_3X5[" "])
        for row in range(5):
            bits = glyph[row]
            for col in range(3):
                if bits & (1 << (2 - col)):
                    for dy in range(scale):
                        py = y + row * scale + dy
                        if py < 0 or py >= height: continue
                        for dx in range(scale):
                            px = cur_x + col * scale + dx
                            if 0 <= px < width:
                                pixels[(py * width + px) * 3 : (py * width + px) * 3 + 3] = bytes((color[2], color[1], color[0]))
        cur_x += (3 + 1) * scale


class Game(Structure):
    _fields_ = [
        ("maze", (c_char * MAX_COLS) * MAX_ROWS), ("initialMaze", (c_char * MAX_COLS) * MAX_ROWS),
        ("rows", c_int), ("cols", c_int), ("startRow", c_int), ("startCol", c_int),
        ("playerRow", c_int), ("playerCol", c_int), ("moves", c_int), ("coins", c_int),
        ("totalCoins", c_int), ("hasKey", c_int), ("state", c_int),
        ("lastMessage", c_char * MAX_MESSAGE), ("lastMove", c_char * MAX_MOVE_LABEL),
    ]


if lib:
    lib.game_init.argtypes, lib.game_init.restype = [POINTER(Game)], None
    lib.game_reset.argtypes, lib.game_reset.restype = [POINTER(Game)], None
    lib.game_load_maze.argtypes, lib.game_load_maze.restype = [POINTER(Game), c_int, c_int, c_char_p, c_int, c_int], c_int
    lib.game_move.argtypes, lib.game_move.restype = [POINTER(Game), c_int], c_int
    lib.game_pause.argtypes, lib.game_pause.restype = [POINTER(Game)], None
    lib.game_resume.argtypes, lib.game_resume.restype = [POINTER(Game)], None
    lib.game_serialize.argtypes, lib.game_serialize.restype = [POINTER(Game), c_char_p, c_size_t], None
    lib.game_deserialize.argtypes, lib.game_deserialize.restype = [POINTER(Game), c_char_p], c_int
    lib.game_tile_class.argtypes, lib.game_tile_class.restype = [c_char, c_int], c_char_p


class GameEngine:
    def __init__(self):
        self._lock = threading.Lock()
        if lib:
            self._game = Game()
        else:
            self._game = None
            self._maze = []
            self._initial_maze = []
            self._rows = DEFAULT_ROWS
            self._cols = DEFAULT_COLS
            self._start_row = 1
            self._start_col = 1
            self._player_row = 1
            self._player_col = 1
            self._moves = 0
            self._coins = 0
            self._total_coins = 0
            self._has_key = False
            self._state = STATE_PLAYING
            self._last_message = ""
            self._last_move = "none"
        self.init()

    def init(self):
        with self._lock:
            if lib:
                lib.game_init(byref(self._game))
            else:
                self._rows = DEFAULT_ROWS
                self._cols = DEFAULT_COLS
                self._start_row, self._start_col = 1, 1
                self._player_row, self._player_col = 1, 1
                self._moves = 0
                self._coins = 0
                self._has_key = False
                self._state = STATE_PLAYING
                self._last_message = ""
                self._last_move = "none"
                self._maze = [list(r) for r in DEFAULT_MAZE]
                self._initial_maze = [list(r) for r in DEFAULT_MAZE]
                self._total_coins = sum(r.count("$") for r in DEFAULT_MAZE)

    def reset(self):
        with self._lock:
            if lib:
                lib.game_reset(byref(self._game))
            else:
                self._maze = [list(r) for r in self._initial_maze]
                self._player_row, self._player_col = self._start_row, self._start_col
                self._moves = 0
                self._coins = 0
                self._has_key = False
                self._state = STATE_PLAYING
                self._last_message = ""
                self._last_move = "none"

    def load_maze(self, rows: int, cols: int, grid_str: str, start_r: int, start_c: int) -> bool:
        with self._lock:
            if lib:
                return bool(lib.game_load_maze(byref(self._game), rows, cols, grid_str.encode("ascii"), start_r, start_c))
            clean = [ch for ch in grid_str if ch not in ("\r", "\n")]
            if len(clean) < rows * cols:
                return False
            grid = []
            coins_count = 0
            idx = 0
            for r in range(rows):
                row = []
                for c in range(cols):
                    ch = clean[idx]
                    idx += 1
                    if ch == "$":
                        coins_count += 1
                    row.append(ch)
                grid.append(row)
            self._rows, self._cols = rows, cols
            self._start_row, self._start_col = start_r, start_c
            self._player_row, self._player_col = start_r, start_c
            self._moves = 0
            self._coins = 0
            self._total_coins = coins_count
            self._has_key = False
            self._state = STATE_PLAYING
            self._maze = [list(r) for r in grid]
            self._initial_maze = [list(r) for r in grid]
            self._last_message = "A new procedural dungeon awaits!"
            self._last_move = "none"
            return True

    def move(self, direction: int) -> bool:
        with self._lock:
            if lib:
                return bool(lib.game_move(byref(self._game), direction))
            if self._state != STATE_PLAYING:
                return False
            deltas = {DIR_UP: (-1, 0, "up"), DIR_DOWN: (1, 0, "down"), DIR_LEFT: (0, -1, "left"), DIR_RIGHT: (0, 1, "right")}
            if direction not in deltas:
                self._last_move = "none"
                return False
            dr, dc, label = deltas[direction]
            nr, nc = self._player_row + dr, self._player_col + dc
            if not (0 <= nr < self._rows and 0 <= nc < self._cols):
                self._last_move = "wall"
                self._last_message = "Bonk! That's a solid wall."
                return False
            tile = self._maze[nr][nc]
            if tile == "#":
                self._last_move = "wall"
                self._last_message = "Bonk! That's a solid wall."
                return False
            if tile == "D":
                if self._has_key:
                    self._maze[nr][nc] = "."
                    self._player_row, self._player_col = nr, nc
                    self._moves += 1
                    self._last_move = label
                    self._last_message = "You unlocked the door!"
                    return True
                self._last_move = "door"
                self._last_message = "The door is LOCKED! Find the Key ('K') first."
                return False
            if tile == "X":
                self._player_row, self._player_col = self._start_row, self._start_col
                self._moves += 1
                self._last_move = "trap"
                self._last_message = "TRAP! You fell into a pit and were sent back to the start!"
                return True
            self._player_row, self._player_col = nr, nc
            self._moves += 1
            self._last_move = label
            if tile == "$":
                self._coins += 1
                self._maze[nr][nc] = "."
                self._last_message = "Picked up a gold coin!"
                return True
            if tile == "K":
                self._has_key = True
                self._maze[nr][nc] = "."
                self._last_message = "You found the Key! Now you can open the Door ('D')."
                return True
            if tile == "E":
                self._state = STATE_VICTORY
                self._last_message = f"VICTORY! You escaped in {self._moves} moves with {self._coins}/{self._total_coins} coins!"
                return True
            self._last_message = ""
            return True

    def pause(self):
        with self._lock:
            if lib:
                lib.game_pause(byref(self._game))
            elif self._state == STATE_PLAYING:
                self._state = STATE_PAUSED

    def resume(self):
        with self._lock:
            if lib:
                lib.game_resume(byref(self._game))
            elif self._state == STATE_PAUSED:
                self._state = STATE_PLAYING

    @property
    def rows(self) -> int:
        with self._lock: return self._game.rows if lib else self._rows
    @property
    def cols(self) -> int:
        with self._lock: return self._game.cols if lib else self._cols
    @property
    def player_row(self) -> int:
        with self._lock: return self._game.playerRow if lib else self._player_row
    @property
    def player_col(self) -> int:
        with self._lock: return self._game.playerCol if lib else self._player_col
    @property
    def moves(self) -> int:
        with self._lock: return self._game.moves if lib else self._moves
    @property
    def coins(self) -> int:
        with self._lock: return self._game.coins if lib else self._coins
    @property
    def total_coins(self) -> int:
        with self._lock: return self._game.totalCoins if lib else self._total_coins
    @property
    def has_key(self) -> bool:
        with self._lock: return bool(self._game.hasKey) if lib else self._has_key
    @property
    def state(self) -> int:
        with self._lock: return self._game.state if lib else self._state
    @property
    def last_message(self) -> str:
        with self._lock:
            if lib: return bytes(self._game.lastMessage).split(b"\x00", 1)[0].decode("utf-8", errors="replace")
            return self._last_message
    @property
    def last_move(self) -> str:
        with self._lock:
            if lib: return bytes(self._game.lastMove).split(b"\x00", 1)[0].decode("utf-8", errors="replace")
            return self._last_move

    def get_maze(self) -> list[str]:
        with self._lock:
            if lib:
                r_count = self._game.rows if self._game.rows > 0 else ROWS
                c_count = self._game.cols if self._game.cols > 0 else COLS
                return [bytes(self._game.maze[r][:c_count]).decode("ascii", errors="replace") for r in range(r_count)]
            return ["".join(r) for r in self._maze]

    def serialize(self) -> str:
        with self._lock:
            if lib:
                buf = ctypes.create_string_buffer(4096)
                lib.game_serialize(byref(self._game), buf, len(buf))
                return buf.value.decode("ascii")
            d = {
                "maze": ["".join(r) for r in self._maze],
                "init": ["".join(r) for r in self._initial_maze],
                "rows": self._rows, "cols": self._cols,
                "sr": self._start_row, "sc": self._start_col,
                "pr": self._player_row, "pc": self._player_col,
                "m": self._moves, "c": self._coins, "tc": self._total_coins,
                "k": int(self._has_key), "s": self._state,
                "msg": self._last_message, "lm": self._last_move
            }
            return base64.b64encode(json.dumps(d).encode("utf-8")).decode("ascii")

    def deserialize(self, data: str) -> bool:
        with self._lock:
            if lib and not data.startswith("eyJ"):
                return bool(lib.game_deserialize(byref(self._game), data.encode("ascii")))
            try:
                d = json.loads(base64.b64decode(data.encode("ascii")).decode("utf-8"))
                self._maze = [list(r) for r in d["maze"]]
                self._initial_maze = [list(r) for r in d["init"]]
                self._rows, self._cols = d["rows"], d["cols"]
                self._start_row, self._start_col = d["sr"], d["sc"]
                self._player_row, self._player_col = d["pr"], d["pc"]
                self._moves, self._coins, self._total_coins = d["m"], d["c"], d["tc"]
                self._has_key = bool(d["k"])
                self._state = d["s"]
                self._last_message, self._last_move = d["msg"], d["lm"]
                return True
            except Exception:
                return False

    def tile_class(self, tile: str, is_player: bool = False) -> str:
        if is_player: return "tile player"
        classes = {"#": "tile wall", ".": "tile floor", "$": "tile coin", "K": "tile key", "D": "tile door", "X": "tile trap", "E": "tile exit"}
        return classes.get(tile, "tile")

    def get_snapshot(self) -> dict:
        with self._lock:
            if lib:
                r_count = self._game.rows if self._game.rows > 0 else ROWS
                c_count = self._game.cols if self._game.cols > 0 else COLS
                maze_data = [bytes(self._game.maze[r][:c_count]).decode("ascii", errors="replace") for r in range(r_count)]
                return {
                    "maze": maze_data,
                    "rows": self._game.rows, "cols": self._game.cols,
                    "player_row": self._game.playerRow, "player_col": self._game.playerCol,
                    "moves": self._game.moves, "coins": self._game.coins, "total_coins": self._game.totalCoins,
                    "has_key": bool(self._game.hasKey), "state": self._game.state,
                    "last_message": bytes(self._game.lastMessage).split(b"\x00", 1)[0].decode("utf-8", errors="replace"),
                    "last_move": bytes(self._game.lastMove).split(b"\x00", 1)[0].decode("utf-8", errors="replace"),
                }
            return {
                "maze": ["".join(r) for r in self._maze],
                "rows": self._rows, "cols": self._cols,
                "player_row": self._player_row, "player_col": self._player_col,
                "moves": self._moves, "coins": self._coins, "total_coins": self._total_coins,
                "has_key": self._has_key, "state": self._state,
                "last_message": self._last_message, "last_move": self._last_move,
            }

    def __repr__(self):
        return (
            f"GameEngine(pos=({self.player_row},{self.player_col}), "
            f"moves={self.moves}, coins={self.coins}, key={self.has_key}, "
            f"state={self.state})"
        )


if __name__ == "__main__":
    engine = GameEngine()
    assert engine.state == STATE_PLAYING
    assert engine.player_row == 1
    assert engine.player_col == 1
    assert engine.moves == 0
    assert engine.coins == 0
    assert engine.has_key is False

    moved = engine.move(DIR_RIGHT)
    assert moved is True
    assert engine.player_row == 1
    assert engine.player_col == 2
    assert engine.coins == 1
    assert engine.moves == 1
    assert engine.last_message == "Picked up a gold coin!"
    assert engine.last_move == "right"

    wall_move = engine.move(DIR_UP)
    assert wall_move is False
    assert engine.player_row == 1
    assert engine.player_col == 2
    assert engine.moves == 1
    assert engine.last_move == "wall"

    engine.pause()
    assert engine.state == STATE_PAUSED
    assert engine.move(DIR_LEFT) is False

    engine.resume()
    assert engine.state == STATE_PLAYING
    assert engine.move(DIR_LEFT) is True
    assert engine.player_row == 1
    assert engine.player_col == 1

    engine.reset()
    assert engine.player_row == 1
    assert engine.player_col == 1
    assert engine.coins == 0
    assert engine.moves == 0

    serialized = engine.serialize()
    assert len(serialized) > 0
    engine2 = GameEngine()
    success = engine2.deserialize(serialized)
    assert success is True
    assert engine2.player_row == 1
    assert engine2.player_col == 1

    print("All engine tests passed successfully.")