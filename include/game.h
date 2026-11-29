#ifndef GAME_H
#define GAME_H

#include <stddef.h>

#define MAX_ROWS 31
#define MAX_COLS 31
#define MAX_MESSAGE 128
#define MAX_MOVE_LABEL 16

/* Legacy compatibility aliases */
#define ROWS MAX_ROWS
#define COLS MAX_COLS

typedef enum {
    STATE_MENU,
    STATE_PLAYING,
    STATE_PAUSED,
    STATE_VICTORY
} GameState;

typedef enum {
    DIR_UP,
    DIR_DOWN,
    DIR_LEFT,
    DIR_RIGHT,
    DIR_NONE
} MoveDir;

typedef enum {
    TILE_WALL = '#',
    TILE_FLOOR = '.',
    TILE_COIN = '$',
    TILE_KEY = 'K',
    TILE_DOOR = 'D',
    TILE_TRAP = 'X',
    TILE_EXIT = 'E'
} TileType;

typedef struct {
    char maze[MAX_ROWS][MAX_COLS];
    char initialMaze[MAX_ROWS][MAX_COLS];
    int rows;
    int cols;
    int startRow;
    int startCol;
    int playerRow;
    int playerCol;
    int moves;
    int coins;
    int totalCoins;
    int hasKey;
    GameState state;
    char lastMessage[MAX_MESSAGE];
    char lastMove[MAX_MOVE_LABEL];
} Game;

void game_init(Game *g);
void game_reset(Game *g);
int game_load_maze(Game *g, int rows, int cols, const char *grid_str, int startR, int startC);
int game_move(Game *g, MoveDir dir);
void game_pause(Game *g);
void game_resume(Game *g);
void game_serialize(const Game *g, char *out_buf, size_t buf_size);
int game_deserialize(Game *g, const char *in_buf);
const char *game_tile_class(char tile, int isPlayer);

#endif
