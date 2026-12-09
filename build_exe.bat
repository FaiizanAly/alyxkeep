@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv" (
    echo Creating virtual environment...
    python -m venv .venv
)

call ".venv\Scripts\activate.bat"
echo Installing dependencies and PyInstaller...
pip install -r requirements.txt
pip install pyinstaller

echo Building alyxkeep.exe...
pyinstaller --noconfirm --noconsole --windowed --name "alyxkeep" --icon="logo\alyxkeep.ico" --add-data "logo;logo" --collect-all customtkinter main.py
if errorlevel 1 (
    echo Build failed.
    pause
    exit /b 1
)

echo.
echo Build complete! You can find the app at: dist\alyxkeep\alyxkeep.exe
pause
endlocal
