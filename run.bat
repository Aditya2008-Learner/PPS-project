@echo off
setlocal
cd /d "%~dp0"

python --version >nul 2>&1
if errorlevel 1 (
    py --version >nul 2>&1
    if errorlevel 1 (
        echo Python 3 is required but not found in PATH. Exiting.
        pause
        exit /b 1
    ) else (
        py run.py %*
    )
) else (
    python run.py %*
)
if errorlevel 1 pause
