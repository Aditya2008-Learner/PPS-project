#include <stdio.h>

#define ROWS 10
#define COLS 10

int main() {
    // '#' = Wall, '.' = Path, 'E' = Exit
    // '$' = Coin, 'K' = Key, 'D' = Locked Door, 'X' = Trap
    char maze[ROWS][COLS] = {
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

    // Player stats & inventory (just simple integers!)
    int playerRow = 1;
    int playerCol = 1;
    int moves = 0;
    int coins = 0;
    int hasKey = 0; // 0 = No key, 1 = Has key
    char input;

    printf("=== CONSOLE MAZE ESCAPE: DELUXE ===\n");
    printf("Legend: @ = You | E = Exit | $ = Coin | K = Key | D = Door | X = Trap\n");
    printf("Controls: W (Up), A (Left), S (Down), D (Right), Q (Quit)\n\n");

    while (1) {
        // Print the maze
        for (int i = 0; i < ROWS; i++) {
            for (int j = 0; j < COLS; j++) {
                if (i == playerRow && j == playerCol) {
                    printf("@ ");
                } else {
                    printf("%c ", maze[i][j]);
                }
            }
            printf("\n");
        }

        // Check win condition
        if (maze[playerRow][playerCol] == 'E') {
            printf("\nVICTORY! You escaped in %d moves with %d coins!\n", moves, coins);
            break;
        }

        // Display live HUD (Status bar)
        printf("\nMoves: %d | Coins: %d | Key: %s\n", moves, coins, hasKey ? "YES" : "NO");
        printf("Enter move (W/A/S/D): ");
        scanf(" %c", &input);

        int nextRow = playerRow;
        int nextCol = playerCol;

        if (input == 'w' || input == 'W') nextRow--;
        else if (input == 's' || input == 'S') nextRow++;
        else if (input == 'a' || input == 'A') nextCol--;
        else if (input == 'd' || input == 'D') nextCol++;
        else if (input == 'q' || input == 'Q') {
            printf("Game exited.\n");
            break;
        } else {
            printf("Invalid key! Use W, A, S, or D.\n\n");
            continue;
        }

        // Check what is on the next tile
        char nextTile = maze[nextRow][nextCol];

        if (nextTile == '#') {
            printf("Bonk! That's a solid wall.\n\n");
        } 
        else if (nextTile == 'D') {
            if (hasKey == 1) {
                printf("You unlocked the door!\n\n");
                maze[nextRow][nextCol] = '.'; // Remove the door
                playerRow = nextRow;
                playerCol = nextCol;
                moves++;
            } else {
                printf("The door is LOCKED! Find the Key ('K') first.\n\n");
            }
        } 
        else if (nextTile == 'X') {
            printf("TRAP! You fell into a pit and were sent back to the start!\n\n");
            playerRow = 1;
            playerCol = 1;
            moves++;
        } 
        else {
            // Move the player to the valid spot
            playerRow = nextRow;
            playerCol = nextCol;
            moves++;

            // Pick up items if standing on them
            if (nextTile == '$') {
                coins++;
                maze[playerRow][playerCol] = '.'; // Remove coin from map
                printf("Picked up a gold coin!\n\n");
            } 
            else if (nextTile == 'K') {
                hasKey = 1;
                maze[playerRow][playerCol] = '.'; // Remove key from map
                printf("You found the Key! Now you can open the Door ('D').\n\n");
            }
        }
    }

    return 0;
}