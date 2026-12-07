@echo off
setlocal
set "ROOT_DIR=%~dp0.."
cd /d "%ROOT_DIR%\frontend"

if not exist "node_modules" (
    echo [MEDNEXUS] node_modules not found. Installing frontend dependencies...
    call npm.cmd install
    if errorlevel 1 exit /b 1
)

echo [MEDNEXUS] Starting Vite frontend on http://127.0.0.1:5173 ...
call npm.cmd run dev -- --host 127.0.0.1 --port 5173
