#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <winsock2.h>
#include <windows.h>
#include <ws2tcpip.h>
typedef SOCKET sock_t;
#define CLOSESOCK closesocket
#define SOCK_ERR INVALID_SOCKET
#else
#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>
typedef int sock_t;
#define CLOSESOCK close
#define SOCK_ERR (-1)
#endif

#include "game.h"
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define RECV_CAP 65536
#define HTML_CAP 131072

#ifdef _WIN32
static CRITICAL_SECTION g_lock;
#endif
static Game g_game;
static volatile int g_version = 0;

static const char *html_esc(char c) {
    switch (c) {
    case '&': return "&amp;";
    case '<': return "&lt;";
    case '>': return "&gt;";
    case '"': return "&quot;";
    default: return NULL;
    }
}

static void append(char *out, size_t max, size_t *n, const char *s) {
    size_t len;
    if (!s) return;
    len = strlen(s);
    if (*n + len >= max) len = (max > *n + 1) ? max - *n - 1 : 0;
    if (len) memcpy(out + *n, s, len);
    *n += len;
    out[*n] = '\0';
}

static void append_esc(char *out, size_t max, size_t *n, const char *s) {
    char one[2] = {0, 0};
    if (!s) return;
    for (; *s; s++) {
        const char *e = html_esc(*s);
        if (e) append(out, max, n, e);
        else { one[0] = *s; append(out, max, n, one); }
    }
}

static const char *tile_cls(char t) {
    switch (t) {
    case TILE_WALL: return "tile tile-wall";
    case TILE_COIN: return "tile tile-coin";
    case TILE_KEY: return "tile tile-key";
    case TILE_DOOR: return "tile tile-door";
    case TILE_TRAP: return "tile tile-trap";
    case TILE_EXIT: return "tile tile-exit";
    default: return "tile tile-floor";
    }
}

static const char *log_cls(const char *msg) {
    if (!msg || !msg[0]) return "log";
    if (strstr(msg, "Bonk")) return "log msg-wall";
    if (strstr(msg, "coin")) return "log msg-coin";
    if (strstr(msg, "Key") || strstr(msg, "key")) return "log msg-key";
    if (strstr(msg, "TRAP") || strstr(msg, "pit")) return "log msg-trap";
    if (strstr(msg, "door") || strstr(msg, "LOCKED")) return "log msg-door";
    if (strstr(msg, "VICTORY") || strstr(msg, "escaped")) return "log msg-exit";
    return "log";
}

static void maze_html(const Game *g, char *out, size_t max, size_t *n) {
    int r, c;
    append(out, max, n, "<div class=\"maze\">");
    for (r = 0; r < ROWS; r++) {
        for (c = 0; c < COLS; c++) {
            if (r == g->playerRow && c == g->playerCol) {
                append(out, max, n, "<div class=\"tile tile-floor tile-player\"></div>");
            } else {
                append(out, max, n, "<div class=\"");
                append(out, max, n, tile_cls(g->maze[r][c]));
                append(out, max, n, "\"></div>");
            }
        }
    }
    append(out, max, n, "</div>");
}

static void hud_html(const Game *g, char *out, size_t max, size_t *n) {
    char buf[128];
    snprintf(buf, sizeof(buf),
        "<div class=\"hud\"><div class=\"hud-stat moves\"><span class=\"ico\">#</span>%d moves</div>"
        "<div class=\"hud-stat coins\"><span class=\"ico\">$</span>%d coins</div>"
        "<div class=\"hud-stat\"><span class=\"ico\">K</span>%s</div>"
        "<div class=\"hud-actions\">"
        "<form method=\"get\" action=\"/action\"><button class=\"btn\" type=\"submit\" name=\"action\" value=\"pause\">Pause</button></form>"
        "<form method=\"get\" action=\"/action\"><button class=\"btn btn-danger\" type=\"submit\" name=\"action\" value=\"restart\">Restart</button></form>"
        "</div></div>", g->moves, g->coins, g->hasKey ? "[UNLOCKED]" : "[LOCKED]");
    append(out, max, n, buf);
}

static void controls_html(char *out, size_t max, size_t *n) {
    append(out, max, n,
        "<div class=\"side\"><form class=\"dpad\" method=\"get\" action=\"/action\">"
        "<input type=\"hidden\" name=\"action\" value=\"move\">"
        "<button class=\"pad up\" type=\"submit\" name=\"dir\" value=\"up\" accesskey=\"w\">^<small>W</small></button>"
        "<button class=\"pad left\" type=\"submit\" name=\"dir\" value=\"left\" accesskey=\"a\">&lt;<small>A</small></button>"
        "<button class=\"pad right\" type=\"submit\" name=\"dir\" value=\"right\" accesskey=\"d\">&gt;<small>D</small></button>"
        "<button class=\"pad down\" type=\"submit\" name=\"dir\" value=\"down\" accesskey=\"s\">v<small>S</small></button>"
        "</form><p class=\"hint\">W A S D move. P pause. R restart. Direct keyboard active.</p></div>");
}

static void page_open(char *out, size_t max, size_t *n, const char *title) {
    append(out, max, n, "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<meta http-equiv=\"refresh\" content=\"1\"><title>");
    append_esc(out, max, n, title);
    append(out, max, n, "</title><link rel=\"stylesheet\" href=\"/css/style.css\">"
        "<link rel=\"stylesheet\" href=\"/css/animations.css\"></head><body><div class=\"app\">"
        "<header class=\"site-header\"><h1>Console Maze Escape</h1><p>Escape the dungeon</p></header>");
}

static void legend_html(char *out, size_t max, size_t *n) {
    append(out, max, n, "<div class=\"legend\">"
        "<span class=\"swatch wall\"></span><span>Wall</span><span class=\"swatch coin\"></span><span>Coin</span>"
        "<span class=\"swatch key\"></span><span>Key</span><span class=\"swatch door\"></span><span>Locked door</span>"
        "<span class=\"swatch trap\"></span><span>Trap</span><span class=\"swatch exit\"></span><span>Exit</span>"
        "<span class=\"swatch hero\"></span><span>You</span></div>");
}

static int render_html(const Game *g, char *out, size_t max_len) {
    size_t n = 0;
    out[0] = '\0';
    page_open(out, max_len, &n, "Console Maze Escape – Deluxe");

    if (g->state == STATE_MENU) {
        append(out, max_len, &n, "<div class=\"overlay\"><div class=\"panel\"><h2>Console Maze Escape</h2>"
            "<p>Find the key, open the door, avoid traps, and reach the exit.</p>");
        legend_html(out, max_len, &n);
        append(out, max_len, &n, "<p>Direct WASD / Arrow keys active. P pauses. R restarts.</p>"
            "<form method=\"get\" action=\"/action\" class=\"actions\">"
            "<button class=\"btn btn-gold\" type=\"submit\" name=\"action\" value=\"start\">START GAME</button>"
            "</form></div></div>");
    } else if (g->state == STATE_PLAYING) {
        hud_html(g, out, max_len, &n);
        append(out, max_len, &n, "<div class=\"");
        append(out, max_len, &n, log_cls(g->lastMessage));
        append(out, max_len, &n, "\">");
        append_esc(out, max_len, &n, g->lastMessage);
        append(out, max_len, &n, "</div><div class=\"stage\">");
        maze_html(g, out, max_len, &n);
        controls_html(out, max_len, &n);
        append(out, max_len, &n, "</div>");
    } else if (g->state == STATE_PAUSED) {
        hud_html(g, out, max_len, &n);
        append(out, max_len, &n, "<div class=\"stage\">");
        maze_html(g, out, max_len, &n);
        append(out, max_len, &n, "</div><div class=\"overlay\"><div class=\"panel\"><h2>GAME PAUSED</h2>"
            "<div class=\"actions\"><form method=\"get\" action=\"/action\">"
            "<button class=\"btn btn-gold\" type=\"submit\" name=\"action\" value=\"resume\">Resume</button></form>"
            "<form method=\"get\" action=\"/action\"><button class=\"btn\" type=\"submit\" name=\"action\" value=\"restart\">Restart</button></form>"
            "</div></div></div>");
    } else {
        char buf[256];
        snprintf(buf, sizeof(buf),
            "<div class=\"overlay victory\"><div class=\"panel\"><div class=\"trophy\"></div>"
            "<h2>VICTORY! You Escaped the Dungeon!</h2><p class=\"stats-line\">Moves taken: %d &middot; Coins collected: %d</p>"
            "<form method=\"get\" action=\"/action\" class=\"actions\">"
            "<button class=\"btn btn-gold\" type=\"submit\" name=\"action\" value=\"restart\">PLAY AGAIN</button>"
            "</form></div></div>", g->moves, g->coins);
        append(out, max_len, &n, buf);
    }
    append(out, max_len, &n, "</div></body></html>");
    return (int)n;
}

static int hex_val(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static void url_decode(char *s) {
    char *r = s, *w = s;
    while (*r) {
        if (*r == '+') { *w++ = ' '; r++; }
        else if (*r == '%' && hex_val(r[1]) >= 0 && hex_val(r[2]) >= 0) {
            *w++ = (char)((hex_val(r[1]) << 4) | hex_val(r[2]));
            r += 3;
        } else *w++ = *r++;
    }
    *w = '\0';
}

static const char *param_get(const char *qs, const char *key, char *buf, size_t cap) {
    size_t klen = strlen(key);
    const char *p = qs;
    buf[0] = '\0';
    if (!qs) return buf;
    while (*p) {
        if ((p == qs || p[-1] == '&') && strncmp(p, key, klen) == 0 && p[klen] == '=') {
            size_t i = 0;
            p += klen + 1;
            while (*p && *p != '&' && i + 1 < cap) buf[i++] = *p++;
            buf[i] = '\0';
            url_decode(buf);
            return buf;
        }
        p++;
    }
    return buf;
}

static MoveDir dir_from(const char *dir, const char *cmd) {
    char c = (cmd && cmd[0]) ? (char)tolower((unsigned char)cmd[0]) : 0;
    if (c == 'w' || (dir && strcmp(dir, "up") == 0)) return DIR_UP;
    if (c == 's' || (dir && strcmp(dir, "down") == 0)) return DIR_DOWN;
    if (c == 'a' || (dir && strcmp(dir, "left") == 0)) return DIR_LEFT;
    if (c == 'd' || (dir && strcmp(dir, "right") == 0)) return DIR_RIGHT;
    return DIR_NONE;
}

static void apply_action(Game *g, const char *action, const char *dir, const char *cmd) {
    char act = (cmd && cmd[0]) ? (char)tolower((unsigned char)cmd[0]) : 0;
    if (act == 'p' || (action && strcmp(action, "pause") == 0)) { game_pause(g); return; }
    if (act == 'q' || (action && strcmp(action, "menu") == 0)) { g->state = STATE_MENU; return; }
    if (action && strcmp(action, "resume") == 0) { game_resume(g); return; }
    if (act == 'r' || (action && strcmp(action, "restart") == 0) || (action && strcmp(action, "start") == 0)) {
        game_reset(g); return;
    }
    if (g->state == STATE_PLAYING && ((action && strcmp(action, "move") == 0) || (cmd && cmd[0]))) {
        game_move(g, dir_from(dir, cmd));
    }
}

static int read_file(const char *path, char **data, size_t *len) {
    FILE *f = fopen(path, "rb");
    long sz;
    if (!f) return 0;
    if (fseek(f, 0, SEEK_END) != 0 || (sz = ftell(f)) < 0) { fclose(f); return 0; }
    rewind(f);
    *data = (char *)malloc((size_t)sz + 1);
    if (!*data) { fclose(f); return 0; }
    *len = fread(*data, 1, (size_t)sz, f);
    (*data)[*len] = '\0';
    fclose(f);
    return 1;
}

static void send_all(sock_t c, const char *buf, size_t len) {
    size_t off = 0;
    while (off < len) {
        int n = send(c, buf + off, (int)(len - off), 0);
        if (n <= 0) return;
        off += (size_t)n;
    }
}

static void respond(sock_t c, int code, const char *reason, const char *ctype, const char *body, size_t blen, int is_head) {
    char hdr[256];
    int hlen = snprintf(hdr, sizeof(hdr),
        "HTTP/1.1 %d %s\r\nContent-Type: %s\r\nContent-Length: %u\r\nConnection: close\r\n\r\n",
        code, reason, ctype, (unsigned)blen);
    if (hlen > 0) send_all(c, hdr, (size_t)hlen);
    if (!is_head && body && blen) send_all(c, body, blen);
}

static void serve_css(sock_t c, const char *path, int is_head) {
    char *data = NULL;
    size_t len = 0;
    if (!read_file(path, &data, &len)) {
        respond(c, 404, "Not Found", "text/plain", "missing css\n", 12, is_head);
        return;
    }
    respond(c, 200, "OK", "text/css; charset=utf-8", data, len, is_head);
    free(data);
}

static void handle_client(sock_t c) {
    char req[RECV_CAP], action[32], dir[16], cmd[8], method[8], path[2048];
    const char *qs = "", *src;
    char *hdr_end, *sp, *qmark, *body_params = NULL;
    int got = 0, n, is_head;

    while (got < RECV_CAP - 1) {
        n = recv(c, req + got, RECV_CAP - 1 - got, 0);
        if (n <= 0) break;
        got += n;
        req[got] = '\0';
        if (strstr(req, "\r\n\r\n")) break;
    }
    if (got <= 0) { CLOSESOCK(c); return; }
    req[got] = '\0';

    method[0] = path[0] = '\0';
    sp = strchr(req, ' ');
    if (sp && (size_t)(sp - req) < sizeof(method)) {
        memcpy(method, req, (size_t)(sp - req));
        method[sp - req] = '\0';
        qmark = strchr(sp + 1, ' ');
        if (qmark) {
            size_t plen = (size_t)(qmark - (sp + 1));
            if (plen >= sizeof(path)) plen = sizeof(path) - 1;
            memcpy(path, sp + 1, plen);
            path[plen] = '\0';
        }
    }

    qmark = strchr(path, '?');
    if (qmark) { *qmark = '\0'; qs = qmark + 1; }
    hdr_end = strstr(req, "\r\n\r\n");
    if (hdr_end && strcmp(method, "POST") == 0) body_params = hdr_end + 4;
    is_head = (strcmp(method, "HEAD") == 0);

    if (strcmp(path, "/css/style.css") == 0 && (strcmp(method, "GET") == 0 || is_head)) {
        serve_css(c, "css/style.css", is_head);
    } else if (strcmp(path, "/css/animations.css") == 0 && (strcmp(method, "GET") == 0 || is_head)) {
        serve_css(c, "css/animations.css", is_head);
    } else if ((strcmp(path, "/") == 0 || strcmp(path, "/action") == 0) &&
               (strcmp(method, "GET") == 0 || strcmp(method, "POST") == 0 || is_head)) {
        char html[HTML_CAP];
        Game snap;
        src = (strcmp(method, "POST") == 0 && body_params) ? body_params : qs;
        param_get(src, "action", action, sizeof(action));
        param_get(src, "dir", dir, sizeof(dir));
        param_get(src, "cmd", cmd, sizeof(cmd));

#ifdef _WIN32
        EnterCriticalSection(&g_lock);
#endif
        if (strcmp(path, "/action") == 0) {
            apply_action(&g_game, action, dir, cmd);
            g_version++;
        }
        snap = g_game;
#ifdef _WIN32
        LeaveCriticalSection(&g_lock);
#endif
        render_html(&snap, html, sizeof(html));
        respond(c, 200, "OK", "text/html; charset=utf-8", html, strlen(html), is_head);
    } else {
        respond(c, 404, "Not Found", "text/plain", "not found\n", 10, is_head);
    }
    CLOSESOCK(c);
}

#ifdef _WIN32
typedef struct {
    int vk;
    int is_down;
    DWORD last_trigger_time;
} KeyState;

static DWORD WINAPI KeyboardThread(LPVOID lpParam) {
    (void)lpParam;
    static KeyState keys[] = {
        {'W', 0, 0}, {'A', 0, 0}, {'S', 0, 0}, {'D', 0, 0},
        {VK_UP, 0, 0}, {VK_LEFT, 0, 0}, {VK_DOWN, 0, 0}, {VK_RIGHT, 0, 0},
        {'P', 0, 0}, {'R', 0, 0}
    };
    const int num_keys = (int)(sizeof(keys) / sizeof(keys[0]));

    for (;;) {
        HWND fg = GetForegroundWindow();
        char title[256];
        int valid_window = 0, i;
        DWORD now = GetTickCount();

        Sleep(15);
        if (!fg) continue;

        title[0] = '\0';
        GetWindowTextA(fg, title, sizeof(title));
        if (strstr(title, "Console Maze Escape") != NULL ||
            strstr(title, "localhost:8080") != NULL ||
            strstr(title, "8080") != NULL ||
            strstr(title, "Maze") != NULL) {
            valid_window = 1;
        }

        if (!valid_window) {
            for (i = 0; i < num_keys; i++) keys[i].is_down = 0;
            continue;
        }

        for (i = 0; i < num_keys; i++) {
            SHORT state = GetAsyncKeyState(keys[i].vk);
            int pressed = (state & 0x8000) != 0;
            int trigger = 0;

            if (pressed) {
                if (!keys[i].is_down || (now - keys[i].last_trigger_time >= 200)) {
                    trigger = 1;
                    keys[i].last_trigger_time = now;
                }
                keys[i].is_down = 1;
            } else {
                keys[i].is_down = 0;
            }

            if (trigger) {
                int changed = 0;
                EnterCriticalSection(&g_lock);
                if (keys[i].vk == 'W' || keys[i].vk == VK_UP) {
                    if (g_game.state == STATE_PLAYING) { game_move(&g_game, DIR_UP); changed = 1; }
                } else if (keys[i].vk == 'S' || keys[i].vk == VK_DOWN) {
                    if (g_game.state == STATE_PLAYING) { game_move(&g_game, DIR_DOWN); changed = 1; }
                } else if (keys[i].vk == 'A' || keys[i].vk == VK_LEFT) {
                    if (g_game.state == STATE_PLAYING) { game_move(&g_game, DIR_LEFT); changed = 1; }
                } else if (keys[i].vk == 'D' || keys[i].vk == VK_RIGHT) {
                    if (g_game.state == STATE_PLAYING) { game_move(&g_game, DIR_RIGHT); changed = 1; }
                } else if (keys[i].vk == 'P') {
                    if (g_game.state == STATE_PLAYING) { game_pause(&g_game); changed = 1; }
                    else if (g_game.state == STATE_PAUSED) { game_resume(&g_game); changed = 1; }
                } else if (keys[i].vk == 'R') {
                    game_reset(&g_game);
                    changed = 1;
                }
                if (changed) {
                    g_version++;
                    keybd_event(VK_F5, 0, 0, 0);
                    keybd_event(VK_F5, 0, KEYEVENTF_KEYUP, 0);
                }
                LeaveCriticalSection(&g_lock);
            }
        }
    }
    return 0;
}
#endif

int main(int argc, char **argv) {
    int port = 8080, opt = 1;
    sock_t srv;
    struct sockaddr_in addr;

    game_init(&g_game);
    g_game.state = STATE_MENU;

#ifdef _WIN32
    InitializeCriticalSection(&g_lock);
    CreateThread(NULL, 0, KeyboardThread, NULL, 0, NULL);
    {
        WSADATA wsa;
        if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) return 1;
    }
#endif

    if (argc > 1) port = atoi(argv[1]);
    if (port <= 0 || port > 65535) port = 8080;

    srv = socket(AF_INET, SOCK_STREAM, 0);
    if (srv == SOCK_ERR) return 1;
    setsockopt(srv, SOL_SOCKET, SO_REUSEADDR, (const char *)&opt, sizeof(opt));
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_ANY);
    addr.sin_port = htons((unsigned short)port);
    if (bind(srv, (struct sockaddr *)&addr, sizeof(addr)) != 0 || listen(srv, 8) != 0) {
        CLOSESOCK(srv);
        return 1;
    }
    printf("Console Maze Escape Server running at http://localhost:%d/\n", port);
    fflush(stdout);
    for (;;) {
        sock_t c = accept(srv, NULL, NULL);
        if (c == SOCK_ERR) continue;
        handle_client(c);
    }
}
