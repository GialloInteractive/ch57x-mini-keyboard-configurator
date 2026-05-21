@echo off
setlocal
cd /d "%~dp0"
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw mini_keyboard_gui.py
) else (
    python mini_keyboard_gui.py
)
