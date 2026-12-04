@echo off
setlocal
echo ============================================
echo   ETRAVEN - Windows Executable Builder (.exe)
echo ============================================

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 3 is not installed or not on PATH.
    pause
    exit /b 1
)

echo [1/3] Installing runtime and PyInstaller dependencies...
python -m pip install --upgrade pip
python -m pip install pygame pyinstaller

echo [2/3] Building standalone dist\Etraven.exe...
python -m PyInstaller --clean --noconfirm etraven.spec
if errorlevel 1 (
    echo [ERROR] Build failed!
    pause
    exit /b 1
)

echo [3/3] Build complete!
echo Executable created at: %CD%\dist\Etraven.exe
pause
