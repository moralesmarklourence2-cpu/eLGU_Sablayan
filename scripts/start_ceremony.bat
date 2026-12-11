@echo off
title eLGU Sablayan - Digital Activation Ceremony
cd /d "%~dp0..\gesture-activation"
echo Starting eLGU Sablayan Digital Activation System...
echo Controls: [A] Arm  [SPACE] Manual Launch  [R] then [Y] Reset  [F] Fullscreen  [ESC] Exit Fullscreen
".venv\Scripts\python.exe" main.py %*
if errorlevel 1 (
    echo.
    echo Application exited with an error. Press any key to close.
    pause >nul
)
