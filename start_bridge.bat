@echo off
REM DriveAtHome Bridge Server Startup Script for Windows

echo ========================================
echo DriveAtHome Bridge Server
echo ========================================
echo.

REM Change to script directory
cd /d "%~dp0"

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found!
    echo Please install Python 3.7-3.9 and add it to PATH
    pause
    exit /b 1
)

REM Activate virtual environment if it exists
if exist "venv\Scripts\activate.bat" (
    echo Activating virtual environment...
    call venv\Scripts\activate.bat
)

REM Check if SDK is available
python -c "import robomaster" >nul 2>&1
if errorlevel 1 (
    echo WARNING: RoboMaster SDK not found!
    echo Please install the SDK from DJI website
    echo.
)

REM Check if dependencies are installed
python -c "import websockets" >nul 2>&1
if errorlevel 1 (
    echo WARNING: websockets not found!
    echo Installing dependencies...
    pip install -r requirements.txt
)

REM Start bridge server
echo.
echo Starting bridge server...
echo.
python robot_bridge.py

REM Keep window open on error
if errorlevel 1 (
    echo.
    echo Server stopped with error!
    pause
)

