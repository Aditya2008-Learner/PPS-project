#include "game.h"

#include <stdio.h>
#include <string.h>

#define DEFAULT_ROWS 10
#define DEFAULT_COLS 10

static const char DEFAULT_MAZE[DEFAULT_ROWS][DEFAULT_COLS] = {
    {'#', '#', '#', '#', '#', '#', '#', '#', '#', '#'},
    {'#', '.', '$', '.', '#', 'K', '.', '.', '$', '#'},
    {'#', '.', '#', '.', '#', '.', '#', '#', '.', '#'},
    {'#', '.', '#', '.', '.', '.', 'X', '#', '.', '#'},
    {'#', '.', '#', '#', '#', '#', '.', '#', '.', '#'},
    {'#', '$', '.', 'X', '.', '#', '.', '.', '.', '#'},
    {'#', '#', '#', '#', '.', '#', '#', '#', 'D', '#'},
    {'#', '.', '.', '.', '.', '.', '$', '#', '.', '#'},
    {'#', 'X', '#', '#', '#', '#', '.', '.', 'E', '#'},
    {'#', '#', '#', '#', '#', '#', '#', '#', '#', '#'}
};

static const char B64[] =
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";

static void set_message(Game *g, const char *msg) {
    snprintf(g->lastMessage, sizeof(g->lastMessage), "%s", msg);
}

static void set_move(Game *g, const char *label) {
    snprintf(g->lastMove, sizeof(g->lastMove), "%s", label);
}

static int dir_delta(MoveDir dir, int *dr, int *dc, const char **label) {
    switch (dir) {
    case DIR_UP:    *dr = -1; *dc = 0; *label = "up";    return 1;
    case DIR_DOWN:  *dr = 1;  *dc = 0; *label = "down";  return 1;
    case DIR_LEFT:  *dr = 0;  *dc = -1; *label = "left"; return 1;
    case DIR_RIGHT: *dr = 0;  *dc = 1; *label = "right"; return 1;
    default:        *dr = 0;  *dc = 0; *label = "none";  return 0;
    }
}

static int b64_index(char c) {
    const char *p = strchr(B64, c);
    return p ? (int)(p - B64) : -1;
}

static void b64_encode(const unsigned char *in, size_t len, char *out, size_t out_size) {
    size_t i = 0, o = 0;
    while (i + 2 < len && o + 4 < out_size) {
        unsigned int n = ((unsigned int)in[i] << 16)
                       | ((unsigned int)in[i + 1] << 8)
                       | (unsigned int)in[i + 2];
        out[o++] = B64[(n >> 18) & 63];
        out[o++] = B64[(n >> 12) & 63];
        out[o++] = B64[(n >> 6) & 63];
        out[o++] = B64[n & 63];
        i += 3;
    }
    if (o < out_size) out[o] = '\0';
    else if (out_size > 0) out[out_size - 1] = '\0';
}

static int b64_decode(const char *in, unsigned char *out, size_t out_cap, size_t *out_len) {
    size_t n = strlen(in);
    size_t i = 0, o = 0;
    if (n % 4 != 0) return 0;
    while (i < n) {
        int a = b64_index(in[i]);
        int b = b64_index(in[i + 1]);
        int c = b64_index(in[i + 2]);
        int d = b64_index(in[i + 3]);
        if (a < 0 || b < 0 || c < 0 || d < 0) return 0;
        if (o >= out_cap) return 0;
        out[o++] = (unsigned char)((a << 2) | (b >> 4));
        if (o >= out_cap) return 0;
        out[o++] = (unsigned char)(((b & 15) << 4) | (c >> 2));
        if (o >= out_cap) return 0;
        out[o++] = (unsigned char)(((c & 3) << 6) | d);
        i += 4;
    }
    *out_len = o;
    return 1;
}

static void pack_i32(unsigned char *p, int v) {
    unsigned int u = (unsigned int)v;
    p[0] = (unsigned char)(u & 0xFF);
    p[1] = (unsigned char)((u >> 8) & 0xFF);
    p[2] = (unsigned char)((u >> 16) & 0xFF);
    p[3] = (unsigned char)((u >> 24) & 0xFF);
}

static int unpack_i32(const unsigned char *p) {
    unsigned int u = (unsigned int)p[0]
        | ((unsigned int)p[1] << 8)
        | ((unsigned int)p[2] << 16)
        | ((unsigned int)p[3] << 24);
    return (int)u;
}

int game_load_maze(Game *g, int rows, int cols, const char *grid_str, int startR, int startC) {
    int r, c;
    size_t idx = 0;
    int coins_count = 0;

    if (!g || !grid_str) return 0;
    if (rows <= 0 || rows > MAX_ROWS || cols <= 0 || cols > MAX_COLS) return 0;
    if (startR < 0 || startR >= rows || startC < 0 || startC >= cols) return 0;

    memset(g->maze, TILE_WALL, sizeof(g->maze));
    memset(g->initialMaze, TILE_WALL, sizeof(g->initialMaze));

    for (r = 0; r < rows; r++) {
        for (c = 0; c < cols; c++) {
            while (grid_str[idx] == '\r' || grid_str[idx] == '\n') {
                idx++;
            }
            if (grid_str[idx] == '\0') {
                return 0;
            }
            char ch = grid_str[idx++];
            if (ch == TILE_COIN) {
                coins_count++;
            }
            g->maze[r][c] = ch;
            g->initialMaze[r][c] = ch;
        }
    }

    g->rows = rows;
    g->cols = cols;
    g->startRow = startR;
    g->startCol = startC;
    g->playerRow = startR;
    g->playerCol = startC;
    g->moves = 0;
    g->coins = 0;
    g->totalCoins = coins_count;
    g->hasKey = 0;
    g->state = STATE_PLAYING;
    set_message(g, "A new procedural dungeon awaits!");
    set_move(g, "none");

    return 1;
}

void game_init(Game *g) {
    if (!g) return;
    int r, c, coinCount = 0;
    memset(g, 0, sizeof(*g));
    g->rows = DEFAULT_ROWS;
    g->cols = DEFAULT_COLS;
    g->startRow = 1;
    g->startCol = 1;

    for (r = 0; r < DEFAULT_ROWS; r++) {
        for (c = 0; c < DEFAULT_COLS; c++) {
            char t = DEFAULT_MAZE[r][c];
            g->maze[r][c] = t;
            g->initialMaze[r][c] = t;
            if (t == TILE_COIN) coinCount++;
        }
    }
    g->totalCoins = coinCount;
    game_reset(g);
}

void game_reset(Game *g) {
    int r, c;
    if (!g) return;

    if (g->rows <= 0 || g->rows > MAX_ROWS || g->cols <= 0 || g->cols > MAX_COLS) {
        g->rows = DEFAULT_ROWS;
        g->cols = DEFAULT_COLS;
        g->startRow = 1;
        g->startCol = 1;
    }

    for (r = 0; r < g->rows; r++) {
        for (c = 0; c < g->cols; c++) {
            g->maze[r][c] = g->initialMaze[r][c];
        }
    }

    g->playerRow = g->startRow;
    g->playerCol = g->startCol;
    g->moves = 0;
    g->coins = 0;
    g->hasKey = 0;
    g->state = STATE_PLAYING;
    g->lastMessage[0] = '\0';
    set_move(g, "none");
}

int game_move(Game *g, MoveDir dir) {
    int dr, dc, nr, nc;
    const char *label;
    char next;

    if (!g || g->state != STATE_PLAYING) return 0;
    if (!dir_delta(dir, &dr, &dc, &label)) {
        set_move(g, "none");
        return 0;
    }

    nr = g->playerRow + dr;
    nc = g->playerCol + dc;
    if (nr < 0 || nr >= g->rows || nc < 0 || nc >= g->cols) {
        set_move(g, "wall");
        set_message(g, "Bonk! That's a solid wall.");
        return 0;
    }

    next = g->maze[nr][nc];
    if (next == TILE_WALL) {
        set_move(g, "wall");
        set_message(g, "Bonk! That's a solid wall.");
        return 0;
    }

    if (next == TILE_DOOR) {
        if (g->hasKey == 1) {
            g->maze[nr][nc] = TILE_FLOOR;
            g->playerRow = nr;
            g->playerCol = nc;
            g->moves++;
            set_move(g, label);
            set_message(g, "You unlocked the door!");
            return 1;
        }
        set_move(g, "door");
        set_message(g, "The door is LOCKED! Find the Key ('K') first.");
        return 0;
    }

    if (next == TILE_TRAP) {
        g->playerRow = g->startRow;
        g->playerCol = g->startCol;
        g->moves++;
        set_move(g, "trap");
        set_message(g, "TRAP! You fell into a pit and were sent back to the start!");
        return 1;
    }

    g->playerRow = nr;
    g->playerCol = nc;
    g->moves++;
    set_move(g, label);

    if (next == TILE_COIN) {
        g->coins++;
        g->maze[nr][nc] = TILE_FLOOR;
        set_message(g, "Picked up a gold coin!");
        return 1;
    }
    if (next == TILE_KEY) {
        g->hasKey = 1;
        g->maze[nr][nc] = TILE_FLOOR;
        set_message(g, "You found the Key! Now you can open the Door ('D').");
        return 1;
    }
    if (next == TILE_EXIT) {
        g->state = STATE_VICTORY;
        snprintf(g->lastMessage, sizeof(g->lastMessage),
                 "VICTORY! You escaped in %d moves with %d/%d coins!",
                 g->moves, g->coins, g->totalCoins);
        return 1;
    }

    set_message(g, "");
    return 1;
}

void game_pause(Game *g) {
    if (g && g->state == STATE_PLAYING) g->state = STATE_PAUSED;
}

void game_resume(Game *g) {
    if (g && g->state == STATE_PAUSED) g->state = STATE_PLAYING;
}

#define RAW_HEADER_SIZE (2 * MAX_ROWS * MAX_COLS + 11 * 4 + MAX_MESSAGE + MAX_MOVE_LABEL)
#define RAW_BUF_SIZE (((RAW_HEADER_SIZE + 2) / 3) * 3)

void game_serialize(const Game *g, char *out_buf, size_t buf_size) {
    unsigned char raw[RAW_BUF_SIZE];
    size_t off = 0;

    if (!out_buf || buf_size == 0) return;
    out_buf[0] = '\0';
    if (!g) return;

    memset(raw, 0, sizeof(raw));
    memcpy(raw + off, g->maze, MAX_ROWS * MAX_COLS);
    off += MAX_ROWS * MAX_COLS;
    memcpy(raw + off, g->initialMaze, MAX_ROWS * MAX_COLS);
    off += MAX_ROWS * MAX_COLS;

    pack_i32(raw + off, g->rows);       off += 4;
    pack_i32(raw + off, g->cols);       off += 4;
    pack_i32(raw + off, g->startRow);   off += 4;
    pack_i32(raw + off, g->startCol);   off += 4;
    pack_i32(raw + off, g->playerRow);  off += 4;
    pack_i32(raw + off, g->playerCol);  off += 4;
    pack_i32(raw + off, g->moves);      off += 4;
    pack_i32(raw + off, g->coins);      off += 4;
    pack_i32(raw + off, g->totalCoins); off += 4;
    pack_i32(raw + off, g->hasKey);     off += 4;
    pack_i32(raw + off, (int)g->state); off += 4;

    memcpy(raw + off, g->lastMessage, MAX_MESSAGE);
    off += MAX_MESSAGE;
    memcpy(raw + off, g->lastMove, MAX_MOVE_LABEL);
    off += MAX_MOVE_LABEL;

    while (off < sizeof(raw)) {
        raw[off++] = 0;
    }

    b64_encode(raw, off, out_buf, buf_size);
}

int game_deserialize(Game *g, const char *in_buf) {
    unsigned char raw[RAW_BUF_SIZE];
    size_t need = sizeof(raw);
    size_t got = 0;
    size_t off = 0;
    int rows, cols, startRow, startCol, playerRow, playerCol;
    int moves, coins, totalCoins, hasKey, state;
    char msg[MAX_MESSAGE];
    char move[MAX_MOVE_LABEL];

    if (!g || !in_buf || !in_buf[0]) return 0;
    if (!b64_decode(in_buf, raw, need, &got) || got != need) return 0;

    off = 2 * MAX_ROWS * MAX_COLS;
    rows = unpack_i32(raw + off);       off += 4;
    cols = unpack_i32(raw + off);       off += 4;
    startRow = unpack_i32(raw + off);   off += 4;
    startCol = unpack_i32(raw + off);   off += 4;
    playerRow = unpack_i32(raw + off);  off += 4;
    playerCol = unpack_i32(raw + off);  off += 4;
    moves = unpack_i32(raw + off);      off += 4;
    coins = unpack_i32(raw + off);      off += 4;
    totalCoins = unpack_i32(raw + off); off += 4;
    hasKey = unpack_i32(raw + off);     off += 4;
    state = unpack_i32(raw + off);      off += 4;

    memcpy(msg, raw + off, MAX_MESSAGE); off += MAX_MESSAGE;
    memcpy(move, raw + off, MAX_MOVE_LABEL);

    if (rows <= 0 || rows > MAX_ROWS || cols <= 0 || cols > MAX_COLS) return 0;
    if (playerRow < 0 || playerRow >= rows || playerCol < 0 || playerCol >= cols) return 0;
    if (startRow < 0 || startRow >= rows || startCol < 0 || startCol >= cols) return 0;
    if (moves < 0 || coins < 0 || totalCoins < 0 || (hasKey != 0 && hasKey != 1)) return 0;
    if (state < STATE_MENU || state > STATE_VICTORY) return 0;

    msg[MAX_MESSAGE - 1] = '\0';
    move[MAX_MOVE_LABEL - 1] = '\0';

    memcpy(g->maze, raw, MAX_ROWS * MAX_COLS);
    memcpy(g->initialMaze, raw + MAX_ROWS * MAX_COLS, MAX_ROWS * MAX_COLS);
    g->rows = rows;
    g->cols = cols;
    g->startRow = startRow;
    g->startCol = startCol;
    g->playerRow = playerRow;
    g->playerCol = playerCol;
    g->moves = moves;
    g->coins = coins;
    g->totalCoins = totalCoins;
    g->hasKey = hasKey;
    g->state = (GameState)state;
    memcpy(g->lastMessage, msg, MAX_MESSAGE);
    memcpy(g->lastMove, move, MAX_MOVE_LABEL);
    g->lastMessage[MAX_MESSAGE - 1] = '\0';
    g->lastMove[MAX_MOVE_LABEL - 1] = '\0';
    return 1;
}

const char *game_tile_class(char tile, int isPlayer) {
    if (isPlayer) return "tile player";
    switch (tile) {
    case TILE_WALL:  return "tile wall";
    case TILE_FLOOR: return "tile floor";
    case TILE_COIN:  return "tile coin";
    case TILE_KEY:   return "tile key";
    case TILE_DOOR:  return "tile door";
    case TILE_TRAP:  return "tile trap";
    case TILE_EXIT:  return "tile exit";
    default:         return "tile";
    }
}
