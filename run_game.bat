@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" main.py
) else (
    echo Virtual environment not found. Create it with:
    echo   py -m venv .venv
    echo   .venv\Scripts\python.exe -m pip install pygame-ce
    pause
)
