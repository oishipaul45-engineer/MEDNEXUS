@echo off
setlocal
set "SCRIPTS_DIR=%~dp0"

echo [MEDNEXUS] Launching Backend (port 8000) and Frontend (port 5173)...
start "MEDNEXUS Backend (8000)" cmd /k ""%SCRIPTS_DIR%start-backend.bat""
start "MEDNEXUS Frontend (5173)" cmd /k ""%SCRIPTS_DIR%start-frontend.bat""
echo [MEDNEXUS] Both servers launched in separate windows.
