# POLYBOT - Windows Startup Script

$pythonPath = "python"
if (Test-Path "$PSScriptRoot\.venv\Scripts\python.exe") {
    $pythonPath = "$PSScriptRoot\.venv\Scripts\python.exe"
}

Write-Host "Using Python: $pythonPath" -ForegroundColor Cyan

# ── Install dependencies ──
Write-Host "[1/3] Installing Python dependencies..." -ForegroundColor Yellow
& $pythonPath -m pip install -r requirements.txt -q

# ── Set environment variables ──
if (-not $env:ADMIN_KEY) { $env:ADMIN_KEY = "polybot2024" }
if (-not $env:PORT) { $env:PORT = "5000" }

Write-Host "[2/3] Configuration:" -ForegroundColor Yellow
Write-Host "  • Admin Key: $($env:ADMIN_KEY)"
Write-Host "  • API Port:  $($env:PORT)"

# ── Start bot ──
Write-Host "[3/3] Starting bot server..." -ForegroundColor Yellow
Write-Host ""
Write-Host "Dashboard: http://localhost:$($env:PORT)/api" -ForegroundColor Green
Write-Host ""
Write-Host "Press Ctrl+C to stop."
Write-Host "---------------------------------------------"

& $pythonPath bot.py
