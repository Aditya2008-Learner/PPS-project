import ctypes
import json
import os
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from engine import (
    COLS,
    DIR_DOWN,
    DIR_LEFT,
    DIR_RIGHT,
    DIR_UP,
    ROWS,
    STATE_MENU,
    STATE_PAUSED,
    STATE_PLAYING,
    STATE_VICTORY,
    GameEngine,
    create_png_24,
    draw_text,
)
from generator import MazeGenerator

PALETTE = {
    "#": (37, 42, 48), ".": (21, 26, 32), "$": (245, 196, 81),
    "K": (243, 156, 18), "D": (122, 136, 155), "X": (224, 82, 82),
    "E": (85, 201, 139), "@": (0, 210, 211),
}
SIZE_CONFIG = {
    "small": {"rows": 15, "cols": 15, "label": "Small 15x15"},
    "medium": {"rows": 21, "cols": 21, "label": "Medium 21x21"},
    "large": {"rows": 31, "cols": 31, "label": "Large 31x31"},
}

state_lock = threading.RLock()
state_cond = threading.Condition(state_lock)
state_version = 0
shutdown_event = threading.Event()

current_size = "medium"
current_seed = None
current_level = 1
maze_generator = MazeGenerator()
engine = GameEngine()
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
frame_cache = {}
cache_lock = threading.Lock()

def notify_state_change():
    global state_version
    with state_cond:
        state_version += 1
        state_cond.notify_all()

def start_new_game(size: str = "medium", seed: int = None) -> dict:
    global current_level, current_seed, current_size
    with state_lock:
        current_size = size
        cfg = SIZE_CONFIG[size]
        rows, cols = cfg["rows"], cfg["cols"]
    res = maze_generator.generate(rows=rows, cols=cols, seed=seed)
    engine.load_maze(rows, cols, res["grid_str"], res["start"][0], res["start"][1])
    with state_lock:
        current_seed = res["seed"]
        current_level += 1
    notify_state_change()
    return {"rows": rows, "cols": cols, "seed": current_seed, "level": current_level, "size_label": cfg["label"]}

def render_frame(snap: dict, anim_tick: int = 0) -> bytes:
    ver = snap.get("version", 0)
    phase = anim_tick % 8
    with state_lock:
        sz = current_size
        sd = current_seed
    cache_key = (ver, phase, sz, sd)
    with cache_lock:
        if cache_key in frame_cache:
            return frame_cache[cache_key]

    maze, rows, cols = snap["maze"], snap["rows"], snap["cols"]
    w, h, hud_h = 560, 620, 76
    maze_area_h = h - hud_h
    cell_size = max(16, min(maze_area_h // rows, w // cols))
    maze_w, maze_h = cols * cell_size, rows * cell_size
    ox, oy = (w - maze_w) // 2, 20

    pixels = bytearray(w * h * 3)
    bg_row = bytes((13, 9, 7)) * w
    for y in range(h):
        pixels[y * w * 3 : (y + 1) * w * 3] = bg_row

    pr, pc = snap["player_row"], snap["player_col"]
    glow = abs((phase * 2) - 8)

    for r in range(rows):
        row_str = maze[r] if r < len(maze) else "#" * cols
        for c in range(cols):
            tile = row_str[c] if c < len(row_str) else "#"
            x0, y0 = ox + c * cell_size, oy + r * cell_size
            clr = PALETTE.get(tile, PALETTE["."])
            if tile == "#":
                c_main, c_top, c_bot = clr, (48, 54, 62), (18, 20, 24)
            elif tile == "$":
                c_main = (min(255, clr[0] + glow * 3), min(255, clr[1] + glow * 2), clr[2])
                c_top, c_bot = c_main, (21, 26, 32)
            elif tile == "E":
                c_main = (clr[0], min(255, clr[1] + glow * 3), min(255, clr[2] + glow * 2))
                c_top, c_bot = c_main, (21, 26, 32)
            elif tile == "X":
                c_main = (min(255, clr[0] + glow * 4), clr[1], clr[2])
                c_top, c_bot = c_main, (21, 26, 32)
            else:
                c_main, c_top, c_bot = clr, clr, (16, 20, 26)

            rm = bytes((c_main[2], c_main[1], c_main[0])) * (cell_size - 1)
            rt = bytes((c_top[2], c_top[1], c_top[0])) * (cell_size - 1)
            rb = bytes((c_bot[2], c_bot[1], c_bot[0])) * (cell_size - 1)

            for py in range(y0, y0 + cell_size - 1):
                idx = (py * w + x0) * 3
                if py == y0:
                    pixels[idx : idx + (cell_size - 1) * 3] = rt
                elif py == y0 + cell_size - 2:
                    pixels[idx : idx + (cell_size - 1) * 3] = rb
                else:
                    pixels[idx : idx + (cell_size - 1) * 3] = rm

    if 0 <= pr < rows and 0 <= pc < cols:
        px0, py0 = ox + pc * cell_size, oy + pr * cell_size
        p_clr, halo = PALETTE["@"], min(255, 180 + glow * 9)
        cx, cy = px0 + cell_size // 2, py0 + cell_size // 2
        rad2 = (cell_size // 2 - 4) ** 2
        for py in range(py0 + 3, py0 + cell_size - 4):
            for px in range(px0 + 3, px0 + cell_size - 4):
                d2 = (px - cx) ** 2 + (py - cy) ** 2
                if d2 <= rad2:
                    idx = (py * w + px) * 3
                    blend = (halo, p_clr[1], p_clr[2]) if d2 > rad2 - 16 else p_clr
                    pixels[idx : idx + 3] = bytes((blend[2], blend[1], blend[0]))

    b_bytes = bytes((40, 52, 68))
    for py in range(oy - 2, oy + maze_h + 2):
        for dx in (ox - 2, ox - 1, ox + maze_w, ox + maze_w + 1):
            if 0 <= py < h and 0 <= dx < w:
                pixels[(py * w + dx) * 3 : (py * w + dx) * 3 + 3] = b_bytes
    for px in range(ox - 2, ox + maze_w + 2):
        for dy in (oy - 2, oy - 1, oy + maze_h, oy + maze_h + 1):
            if 0 <= dy < h and 0 <= px < w:
                pixels[(dy * w + px) * 3 : (dy * w + px) * 3 + 3] = b_bytes

    hud_y = h - hud_h + 4
    draw_text(pixels, w, h, 10, hud_y, f"MOVES: {snap['moves']:03d}", (56, 189, 248), scale=2)
    draw_text(pixels, w, h, 160, hud_y, f"COINS: {snap['coins']:02d}/{snap['total_coins']:02d}", (245, 196, 81), scale=2)
    kt, kc = ("KEY: YES", (245, 196, 81)) if snap['has_key'] else ("KEY: NO", (224, 82, 82))
    draw_text(pixels, w, h, 320, hud_y, kt, kc, scale=2)
    draw_text(pixels, w, h, 440, hud_y, f"LEVEL: {snap.get('level', 1)}", (85, 201, 139), scale=2)

    with state_lock:
        s_lbl = SIZE_CONFIG[current_size]["label"]
        s_val = current_seed
    draw_text(pixels, w, h, 10, hud_y + 22, f"SIZE: {s_lbl}", (200, 220, 240), scale=1)
    draw_text(pixels, w, h, 220, hud_y + 22, f"SEED: {s_val}" if s_val else "SEED: -", (150, 160, 180), scale=1)

    msg = snap["last_message"] or "Explore the dark dungeon..."
    msg_clr = (200, 210, 225)
    if "Bonk" in msg: msg_clr = (242, 204, 158)
    elif "coin" in msg: msg_clr = (245, 196, 81)
    elif "Key" in msg or "key" in msg: msg_clr = (251, 191, 36)
    elif "TRAP" in msg or "pit" in msg: msg_clr = (224, 82, 82)
    elif "door" in msg or "LOCKED" in msg: msg_clr = (180, 195, 210)
    elif "VICTORY" in msg or "escaped" in msg: msg_clr = (85, 201, 139)
    draw_text(pixels, w, h, 10, hud_y + 42, msg[:56], msg_clr, scale=1)

    st = snap["state"]
    if st == STATE_PAUSED:
        draw_text(pixels, w, h, 140, 260, "** GAME PAUSED **", (245, 196, 81), scale=3)
        draw_text(pixels, w, h, 170, 300, "PRESS P TO RESUME", (200, 220, 240), scale=2)
    elif st == STATE_VICTORY:
        draw_text(pixels, w, h, 145, 250, "VICTORY ACHIEVED!", (85, 201, 139), scale=3)
        draw_text(pixels, w, h, 150, 290, "YOU ESCAPED THE MAZE", (245, 196, 81), scale=2)
        draw_text(pixels, w, h, 175, 325, "PRESS R TO RESTART", (200, 220, 240), scale=2)
    elif st == STATE_MENU:
        draw_text(pixels, w, h, 155, 250, "DUNGEON ESCAPE", (245, 196, 81), scale=3)
        draw_text(pixels, w, h, 135, 295, "PRESS W/A/S/D TO ENTER", (0, 210, 211), scale=2)

    png_bytes = create_png_24(w, h, pixels)
    with cache_lock:
        if len(frame_cache) > 64: frame_cache.clear()
        frame_cache[cache_key] = png_bytes
    return png_bytes

HTML_PAGE = None
def get_html_page():
    global HTML_PAGE
    if HTML_PAGE is None:
        pub = os.path.join(BASE_DIR, "public", "index.html")
        idx = os.path.join(BASE_DIR, "html", "index.html")
        target = pub if os.path.exists(pub) else idx
        if os.path.exists(target):
            with open(target, "r", encoding="utf-8") as f: HTML_PAGE = f.read()
        else:
            HTML_PAGE = '<!DOCTYPE html><html><head><title>Maze</title></head><body><img src="/frame"></body></html>'
    return HTML_PAGE

class MazeHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True
    def handle_error(self, request, client_address):
        t, v, _ = sys.exc_info()
        if t in (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, TimeoutError): return
        if isinstance(v, OSError) and getattr(v, "winerror", None) in (10053, 10054, 10058): return
        super().handle_error(request, client_address)

class GameStreamHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, fmt, *args): pass

    def finish(self):
        try:
            super().finish()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass

    def _send(self, status, ctype, body, is_head=False):
        try:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            if not is_head:
                self.wfile.write(body)
                self.wfile.flush()
            self.close_connection = True
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            self.close_connection = True

    def _get_engine(self):
        cookie_header = self.headers.get("Cookie", "")
        if "game_state=" in cookie_header:
            try:
                for item in cookie_header.split(";"):
                    item = item.strip()
                    if item.startswith("game_state="):
                        val = item[len("game_state="):]
                        eng = GameEngine()
                        if eng.deserialize(val):
                            return eng
            except Exception:
                pass
        return engine

    def do_POST(self):
        return self.do_GET()

    def do_HEAD(self):
        self.close_connection = True
        p = urlparse(self.path).path
        if p in ("/css/style.css", "/css/animations.css"):
            rel = p.lstrip("/")
            fp = os.path.join(BASE_DIR, "public", rel) if os.path.exists(os.path.join(BASE_DIR, "public", rel)) else os.path.join(BASE_DIR, rel)
            if os.path.exists(fp):
                with open(fp, "rb") as f: self._send(200, "text/css; charset=utf-8", f.read(), True)
            else: self._send(404, "text/plain", b"Not Found", True)
        elif p in ("/", "/index.html", "/html/index.html"):
            self._send(200, "text/html; charset=utf-8", get_html_page().encode("utf-8"), True)
        else: self._send(404, "text/plain", b"Not Found", True)

    def do_GET(self):
        self.close_connection = True
        p = urlparse(self.path).path
        if p in ("/", "/index.html", "/html/index.html"):
            self._send(200, "text/html; charset=utf-8", get_html_page().encode("utf-8"))
        elif p in ("/css/style.css", "/css/animations.css"):
            rel = p.lstrip("/")
            fp = os.path.join(BASE_DIR, "public", rel) if os.path.exists(os.path.join(BASE_DIR, "public", rel)) else os.path.join(BASE_DIR, rel)
            if os.path.exists(fp):
                with open(fp, "rb") as f: self._send(200, "text/css; charset=utf-8", f.read())
            else: self._send(404, "text/plain", b"Not Found")
        elif p in ("/frame", "/api/frame"):
            eng = self._get_engine()
            snap = eng.get_snapshot()
            snap["version"] = eng.moves
            snap["level"] = getattr(eng, "_level", current_level)
            frame = render_frame(snap, 0)
            self._send(200, "image/png", frame)
        elif p in ("/state", "/api/state"):
            eng = self._get_engine()
            snap = eng.get_snapshot()
            self._send(200, "application/json", json.dumps(snap).encode("utf-8"))
        elif p == "/stream":
            try:
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                self.send_header("Pragma", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True
                last_ver, anim_tick = -1, 0
                while not shutdown_event.is_set():
                    with state_cond:
                        curr_ver = state_version
                        if curr_ver == last_ver:
                            state_cond.wait(timeout=0.25)
                            curr_ver = state_version
                        last_ver = curr_ver
                    with state_lock:
                        snap = engine.get_snapshot()
                        snap["version"] = curr_ver
                        snap["level"] = current_level
                    frame = render_frame(snap, anim_tick)
                    part = b"--frame\r\nContent-Type: image/png\r\nContent-Length: " + str(len(frame)).encode("ascii") + b"\r\n\r\n" + frame + b"\r\n"
                    self.wfile.write(part)
                    self.wfile.flush()
                    anim_tick = (anim_tick + 1) % 64
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
            finally:
                self.close_connection = True
        elif p in ("/action", "/api/action"):
            global current_size
            qs = parse_qs(urlparse(self.path).query)
            act, d, size, seed = qs.get("action", [""])[0], qs.get("dir", [""])[0], qs.get("size", [""])[0], qs.get("seed", [""])[0]
            eng = self._get_engine()
            with state_lock:
                if act == "newgame" or (act == "start" and size):
                    if size in SIZE_CONFIG: current_size = size
                    s = int(seed) if seed.isdigit() else (int(seed, 16) if seed.lower().startswith("0x") else None)
                    cfg = SIZE_CONFIG[current_size]
                    res = maze_generator.generate(rows=cfg["rows"], cols=cfg["cols"], seed=s)
                    eng.load_maze(cfg["rows"], cfg["cols"], res["grid_str"], res["start"][0], res["start"][1])
                    if eng is engine: start_new_game(current_size, s)
                elif act == "size" or size:
                    if size in SIZE_CONFIG:
                        current_size = size
                        cfg = SIZE_CONFIG[current_size]
                        res = maze_generator.generate(rows=cfg["rows"], cols=cfg["cols"], seed=None)
                        eng.load_maze(cfg["rows"], cfg["cols"], res["grid_str"], res["start"][0], res["start"][1])
                        if eng is engine: start_new_game(current_size, None)
                elif act == "pause":
                    if eng.state == STATE_PLAYING: eng.pause()
                    elif eng.state == STATE_PAUSED: eng.resume()
                    if eng is engine: notify_state_change()
                elif act in ("restart", "reset"):
                    eng.reset()
                    if eng is engine: notify_state_change()
                elif act == "move":
                    dm = {"up": DIR_UP, "down": DIR_DOWN, "left": DIR_LEFT, "right": DIR_RIGHT}
                    if d in dm:
                        eng.move(dm[d])
                        if eng is engine: notify_state_change()
            new_state = eng.serialize()
            try:
                self.send_response(204)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Set-Cookie", f"game_state={new_state}; Path=/; SameSite=Lax; Max-Age=86400")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
        else:
            self._send(404, "text/plain", b"Not Found")

def keyboard_listener():
    global current_size
    try: user32 = ctypes.windll.user32
    except Exception: return
    kc = [
        (0x57, DIR_UP, False), (0x26, DIR_UP, False), (0x53, DIR_DOWN, False), (0x28, DIR_DOWN, False),
        (0x41, DIR_LEFT, False), (0x25, DIR_LEFT, False), (0x44, DIR_RIGHT, False), (0x27, DIR_RIGHT, False),
        (0x50, "pause", True), (0x52, "reset", True), (0x4E, "newgame", True),
        (0x31, "size_small", True), (0x32, "size_medium", True), (0x33, "size_large", True),
    ]
    kd, lt = [False] * len(kc), [0.0] * len(kc)
    tb = ctypes.create_unicode_buffer(512)
    vt = ("console maze escape", "dungeon maze", "localhost", ":8080", ":8081", ":8082", "chrome", "edge", "firefox", "brave", "python", "cmd", "powershell", "terminal")
    while not shutdown_event.is_set():
        time.sleep(0.015)
        try:
            fg = user32.GetForegroundWindow()
            if not fg: continue
            user32.GetWindowTextW(fg, tb, 512)
            if not any(t in tb.value.lower() for t in vt):
                for i in range(len(kd)): kd[i] = False
                continue
            now = time.time()
            for idx, (vk, action, single_shot) in enumerate(kc):
                pressed = bool(user32.GetAsyncKeyState(vk) & 0x8000)
                trigger = False
                if pressed:
                    rd = 0.50 if single_shot else 0.18
                    if not kd[idx] or (now - lt[idx] >= rd):
                        trigger = True
                        lt[idx] = now
                    kd[idx] = True
                else: kd[idx] = False
                if trigger:
                    with state_lock:
                        if action == "pause":
                            if engine.state == STATE_PLAYING: engine.pause()
                            elif engine.state == STATE_PAUSED: engine.resume()
                        elif action == "reset": engine.reset()
                        elif action == "newgame": start_new_game(current_size, None)
                        elif action == "size_small": current_size = "small"; start_new_game("small", None)
                        elif action == "size_medium": current_size = "medium"; start_new_game("medium", None)
                        elif action == "size_large": current_size = "large"; start_new_game("large", None)
                        elif isinstance(action, int):
                            if engine.state == STATE_MENU: engine.resume()
                            if engine.state == STATE_PLAYING: engine.move(action)
                    notify_state_change()
        except Exception: pass

def main():
    global current_level
    start_new_game("medium", None)
    with state_lock: current_level = 1
    port = 8080
    if len(sys.argv) > 1:
        try: port = int(sys.argv[1])
        except ValueError: pass
    server, http_port = None, None
    for p in range(port, port + 10):
        try:
            server = MazeHTTPServer(("0.0.0.0", p), GameStreamHandler)
            http_port = p
            break
        except OSError: continue
    if http_port is None or server is None:
        print("Error: Could not bind port", file=sys.stderr)
        sys.exit(1)
    threading.Thread(target=keyboard_listener, daemon=True).start()
    url = f"http://localhost:{http_port}/"
    print(url)
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        shutdown_event.set()
        notify_state_change()
        if server: server.server_close()

if __name__ == "__main__":
    main()