import ctypes
import os
import struct
import subprocess
import sys
import threading
import zlib
from ctypes import POINTER, Structure, byref, c_char, c_char_p, c_int, c_size_t

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
dll_path = os.path.join(BASE_DIR, "game.dll")

if not os.path.exists(dll_path):
    c_src = os.path.join(BASE_DIR, "src", "game.c")
    inc_dir = os.path.join(BASE_DIR, "include")
    print(f"game.dll not found. Compiling {c_src}...")
    try:
        cmd = ["gcc", "-O2", "-shared", "-o", dll_path, c_src, "-I" + inc_dir]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            print(f"Error compiling game.dll:\n{res.stderr}", file=sys.stderr)
            print("Please ensure GCC (MinGW/MSYS2) is installed and available in PATH.", file=sys.stderr)
            sys.exit(1)
        print("game.dll compiled successfully.")
    except FileNotFoundError:
        print("GCC compiler not found in PATH.", file=sys.stderr)
        print("Please install MinGW-w64 or MSYS2 and add gcc to your PATH environment variable.", file=sys.stderr)
        sys.exit(1)

lib = ctypes.CDLL(dll_path)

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

FONT_3X5 = {
    " ": [0, 0, 0, 0, 0],
    "!": [2, 2, 2, 0, 2],
    '"': [5, 5, 0, 0, 0],
    "#": [5, 7, 5, 7, 5],
    "$": [7, 6, 7, 3, 7],
    "%": [5, 1, 2, 4, 5],
    "&": [2, 5, 2, 5, 3],
    "'": [2, 2, 0, 0, 0],
    "(": [2, 4, 4, 4, 2],
    ")": [2, 1, 1, 1, 2],
    "*": [0, 5, 2, 5, 0],
    "+": [0, 2, 7, 2, 0],
    ",": [0, 0, 0, 2, 4],
    "-": [0, 0, 7, 0, 0],
    ".": [0, 0, 0, 0, 2],
    "/": [1, 1, 2, 4, 4],
    "0": [7, 5, 5, 5, 7],
    "1": [2, 6, 2, 2, 7],
    "2": [7, 1, 7, 4, 7],
    "3": [7, 1, 7, 1, 7],
    "4": [5, 5, 7, 1, 1],
    "5": [7, 4, 7, 1, 7],
    "6": [7, 4, 7, 5, 7],
    "7": [7, 1, 2, 4, 4],
    "8": [7, 5, 7, 5, 7],
    "9": [7, 5, 7, 1, 7],
    ":": [0, 2, 0, 2, 0],
    ";": [0, 2, 0, 2, 4],
    "<": [1, 2, 4, 2, 1],
    "=": [0, 7, 0, 7, 0],
    ">": [4, 2, 1, 2, 4],
    "?": [7, 1, 3, 0, 2],
    "@": [7, 5, 7, 4, 7],
    "A": [7, 5, 7, 5, 5],
    "B": [6, 5, 6, 5, 6],
    "C": [7, 4, 4, 4, 7],
    "D": [6, 5, 5, 5, 6],
    "E": [7, 4, 7, 4, 7],
    "F": [7, 4, 7, 4, 4],
    "G": [7, 4, 5, 5, 7],
    "H": [5, 5, 7, 5, 5],
    "I": [7, 2, 2, 2, 7],
    "J": [1, 1, 1, 5, 7],
    "K": [5, 5, 6, 5, 5],
    "L": [4, 4, 4, 4, 7],
    "M": [5, 7, 5, 5, 5],
    "N": [5, 7, 7, 5, 5],
    "O": [7, 5, 5, 5, 7],
    "P": [7, 5, 7, 4, 4],
    "Q": [7, 5, 5, 7, 3],
    "R": [7, 5, 6, 5, 5],
    "S": [7, 4, 7, 1, 7],
    "T": [7, 2, 2, 2, 2],
    "U": [5, 5, 5, 5, 7],
    "V": [5, 5, 5, 5, 2],
    "W": [5, 5, 5, 7, 5],
    "X": [5, 5, 2, 5, 5],
    "Y": [5, 5, 2, 2, 2],
    "Z": [7, 1, 2, 4, 7],
    "[": [3, 2, 2, 2, 3],
    "]": [6, 2, 2, 2, 6],
}


def create_bmp_24(width: int, height: int, pixels: list) -> bytes:
    row_bytes = width * 3
    padding = (4 - (row_bytes % 4)) % 4
    stride = row_bytes + padding
    img_size = stride * height
    file_size = 54 + img_size
    header = struct.pack(
        "<2sIHHI", b"BM", file_size, 0, 0, 54
    ) + struct.pack(
        "<IIIHHIIIIII", 40, width, height, 1, 24, 0, img_size, 2835, 2835, 0, 0
    )
    pad_bytes = b"\x00" * padding
    data = bytearray(header)
    for y in range(height - 1, -1, -1):
        row_start = y * width * 3
        data.extend(pixels[row_start : row_start + row_bytes])
        if padding:
            data.extend(pad_bytes)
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
    def _crc(chunk_data):
        return bytes([(zlib.crc32(chunk_data) & 0xFF000000) >> 24, (zlib.crc32(chunk_data) & 0xFF0000) >> 16, (zlib.crc32(chunk_data) & 0xFF00) >> 8, zlib.crc32(chunk_data) & 0xFF])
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
                        if py < 0 or py >= height:
                            continue
                        for dx in range(scale):
                            px = cur_x + col * scale + dx
                            if 0 <= px < width:
                                idx = (py * width + px) * 3
                                pixels[idx : idx + 3] = bytes((color[2], color[1], color[0]))
    cur_x += (3 + 1) * scale


class Game(Structure):
    _fields_ = [
        ("maze", (c_char * MAX_COLS) * MAX_ROWS),
        ("initialMaze", (c_char * MAX_COLS) * MAX_ROWS),
        ("rows", c_int),
        ("cols", c_int),
        ("startRow", c_int),
        ("startCol", c_int),
        ("playerRow", c_int),
        ("playerCol", c_int),
        ("moves", c_int),
        ("coins", c_int),
        ("totalCoins", c_int),
        ("hasKey", c_int),
        ("state", c_int),
        ("lastMessage", c_char * MAX_MESSAGE),
        ("lastMove", c_char * MAX_MOVE_LABEL),
    ]


lib.game_init.argtypes = [POINTER(Game)]
lib.game_init.restype = None

lib.game_reset.argtypes = [POINTER(Game)]
lib.game_reset.restype = None

lib.game_load_maze.argtypes = [POINTER(Game), c_int, c_int, c_char_p, c_int, c_int]
lib.game_load_maze.restype = c_int

lib.game_move.argtypes = [POINTER(Game), c_int]
lib.game_move.restype = c_int

lib.game_pause.argtypes = [POINTER(Game)]
lib.game_pause.restype = None

lib.game_resume.argtypes = [POINTER(Game)]
lib.game_resume.restype = None

lib.game_serialize.argtypes = [POINTER(Game), c_char_p, c_size_t]
lib.game_serialize.restype = None

lib.game_deserialize.argtypes = [POINTER(Game), c_char_p]
lib.game_deserialize.restype = c_int

lib.game_tile_class.argtypes = [c_char, c_int]
lib.game_tile_class.restype = c_char_p


class GameEngine:
    def __init__(self):
        self._game = Game()
        self._lock = threading.Lock()
        self.init()

    def init(self):
        with self._lock:
            lib.game_init(byref(self._game))

    def reset(self):
        with self._lock:
            lib.game_reset(byref(self._game))

    def load_maze(self, rows: int, cols: int, grid_str: str, start_r: int, start_c: int) -> bool:
        with self._lock:
            return bool(lib.game_load_maze(byref(self._game), rows, cols, grid_str.encode("ascii"), start_r, start_c))

    def move(self, direction: int) -> bool:
        with self._lock:
            return bool(lib.game_move(byref(self._game), direction))

    def pause(self):
        with self._lock:
            lib.game_pause(byref(self._game))

    def resume(self):
        with self._lock:
            lib.game_resume(byref(self._game))

    @property
    def rows(self) -> int:
        with self._lock:
            return self._game.rows

    @property
    def cols(self) -> int:
        with self._lock:
            return self._game.cols

    @property
    def player_row(self) -> int:
        with self._lock:
            return self._game.playerRow

    @property
    def player_col(self) -> int:
        with self._lock:
            return self._game.playerCol

    @property
    def moves(self) -> int:
        with self._lock:
            return self._game.moves

    @property
    def coins(self) -> int:
        with self._lock:
            return self._game.coins

    @property
    def total_coins(self) -> int:
        with self._lock:
            return self._game.totalCoins

    @property
    def has_key(self) -> bool:
        with self._lock:
            return bool(self._game.hasKey)

    @property
    def state(self) -> int:
        with self._lock:
            return self._game.state

    @property
    def last_message(self) -> str:
        with self._lock:
            return bytes(self._game.lastMessage).split(b"\x00", 1)[0].decode("utf-8", errors="replace")

    @property
    def last_move(self) -> str:
        with self._lock:
            return bytes(self._game.lastMove).split(b"\x00", 1)[0].decode("utf-8", errors="replace")

    def get_maze(self) -> list[str]:
        with self._lock:
            r_count = self._game.rows if self._game.rows > 0 else ROWS
            c_count = self._game.cols if self._game.cols > 0 else COLS
            return [
                bytes(self._game.maze[r][:c_count]).decode("ascii", errors="replace")
                for r in range(r_count)
            ]

    def serialize(self) -> str:
        with self._lock:
            buf = ctypes.create_string_buffer(4096)
            lib.game_serialize(byref(self._game), buf, len(buf))
            return buf.value.decode("ascii")

    def deserialize(self, data: str) -> bool:
        with self._lock:
            return bool(lib.game_deserialize(byref(self._game), data.encode("ascii")))

    def tile_class(self, tile: str, is_player: bool = False) -> str:
        return lib.game_tile_class(tile.encode("ascii")[0], int(is_player)).decode("ascii")

    def get_snapshot(self) -> dict:
        with self._lock:
            r_count = self._game.rows if self._game.rows > 0 else ROWS
            c_count = self._game.cols if self._game.cols > 0 else COLS
            maze_data = [
                bytes(self._game.maze[r][:c_count]).decode("ascii", errors="replace")
                for r in range(r_count)
            ]
            return {
                "maze": maze_data,
                "rows": self._game.rows,
                "cols": self._game.cols,
                "player_row": self._game.playerRow,
                "player_col": self._game.playerCol,
                "moves": self._game.moves,
                "coins": self._game.coins,
                "total_coins": self._game.totalCoins,
                "has_key": bool(self._game.hasKey),
                "state": self._game.state,
                "last_message": bytes(self._game.lastMessage).split(b"\x00", 1)[0].decode("utf-8", errors="replace"),
                "last_move": bytes(self._game.lastMove).split(b"\x00", 1)[0].decode("utf-8", errors="replace"),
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