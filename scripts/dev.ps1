# Dev launcher for IDSylox: backend and frontend, each in its own PowerShell window.
$root = Split-Path -Parent $PSScriptRoot

function Test-PortBusy([int]$Port) {
    [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

# Backend (FastAPI, port 8000)
if (Test-PortBusy 8000) {
    Write-Host 'Port 8000 sudah dipakai, backend tidak dijalankan lagi.'
} else {
    Start-Process powershell -ArgumentList '-NoExit', '-Command', "Set-Location '$root\Backend'; .venv\Scripts\python -m uvicorn app.main:app --reload --port 8000"
}

# Frontend (Vite, port 5173)
if (Test-PortBusy 5173) {
    Write-Host 'Port 5173 sudah dipakai, frontend tidak dijalankan lagi.'
} else {
    Start-Process powershell -ArgumentList '-NoExit', '-Command', "Set-Location '$root\Frontend'; npm run dev"
}
