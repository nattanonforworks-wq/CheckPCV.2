@echo off
title IT Care - Build EXE
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Please run install.bat first.
    pause
    exit /b 1
)

call ".venv\Scripts\activate.bat"

REM เพิ่ม --uac-admin เพื่อบังคับขอสิทธิ์ Administrator ทุกครั้งที่เปิดโปรแกรม
REM หมายเหตุ: หากไฟล์โค้ดของคุณชื่อ main_2.py ให้แก้คำว่า main.py ท้ายบรรทัดเป็น main_2.py
python -m PyInstaller --noconfirm --clean --onefile --windowed --uac-admin --name IT-Care main.py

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