# Dev launcher for IDSylox.
$root = Split-Path -Parent $PSScriptRoot

# Frontend (new PowerShell window)
Start-Process powershell -ArgumentList '-NoExit', '-Command', "Set-Location '$root\Frontend'; npm run dev"

# Backend (enable in Phase B1)
# Start-Process powershell -ArgumentList '-NoExit', '-Command', "Set-Location '$root\Backend'; uvicorn app.main:app --reload --port 8000"
