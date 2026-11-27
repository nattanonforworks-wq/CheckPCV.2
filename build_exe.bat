@echo off
title IT Care - Build EXE
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Please run install.bat first.
    pause
    exit /b 1
)

call ".venv\Scripts\activate.bat"

python -m PyInstaller --noconfirm --clean --onefile --windowed --name IT-Care main.py

if errorlevel 1 (
    echo.
    echo Build failed.
    pause
    exit /b 1
)

echo.
echo ======================================
echo BUILD COMPLETED
echo EXE location: dist\IT-Care.exe
echo ======================================
pause
