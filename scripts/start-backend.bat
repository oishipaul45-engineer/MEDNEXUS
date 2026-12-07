@echo off
setlocal
set "ROOT_DIR=%~dp0.."
cd /d "%ROOT_DIR%\backend"

if not exist ".venv\Scripts\python.exe" (
    echo [MEDNEXUS] Virtual environment not found at backend\.venv
    echo Run: python -m venv backend\.venv ^&^& backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
    exit /b 1
)

echo [MEDNEXUS] Starting FastAPI backend on http://127.0.0.1:8000 ...
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
