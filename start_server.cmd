@echo off
echo ========================================
echo AI Image Auto Tagger - REST API Server
echo ========================================
echo.
echo Usage: start_server.cmd [--port PORT] [--workers WORKERS] [--model MODEL]
echo Example: start_server.cmd --port 8765 --workers 4 --model wd-convnext-v3
echo.

echo Activating virtual environment...
call venv\Scripts\activate.bat

if errorlevel 1 (
    echo ERROR: Failed to activate virtual environment
    echo Please ensure venv exists: python -m venv venv
    pause
    exit /b 1
)

echo Virtual environment activated
echo.

echo Starting FastAPI server...
python -u server.py %*

if errorlevel 1 (
    echo.
    echo ERROR: Server failed to start
    echo Check if all dependencies are installed:
    echo   pip install fastapi uvicorn
    pause
    exit /b 1
)
