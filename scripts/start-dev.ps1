$ErrorActionPreference = "Stop"
$ScriptsDir = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "[MEDNEXUS] Launching Backend (port 8000) and Frontend (port 5173)..."
Start-Process -FilePath "cmd.exe" -ArgumentList "/k", "`"$ScriptsDir\start-backend.bat`"" -WorkingDirectory (Split-Path -Parent $ScriptsDir)
Start-Process -FilePath "cmd.exe" -ArgumentList "/k", "`"$ScriptsDir\start-frontend.bat`"" -WorkingDirectory (Split-Path -Parent $ScriptsDir)
Write-Host "[MEDNEXUS] Both servers launched in separate windows."
