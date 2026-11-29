@echo off
setlocal
echo Compiling game.dll shared library from src/game.c...
gcc -O2 -shared -o game.dll src/game.c -Iinclude
if %ERRORLEVEL% equ 0 (
    echo Build successful: game.dll
) else (
    echo Build failed for game.dll with error code %ERRORLEVEL%
    exit /b %ERRORLEVEL%
)

echo Compiling standalone server.exe backup...
gcc -O2 -o server.exe server/server.c src/game.c -Iinclude -lws2_32
if %ERRORLEVEL% equ 0 (
    echo Build successful: server.exe
) else (
    echo Build failed for server.exe with error code %ERRORLEVEL%
    exit /b %ERRORLEVEL%
)

