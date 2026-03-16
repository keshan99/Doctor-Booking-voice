$ErrorActionPreference = "Stop"

Write-Host "`n=== Zyshaire Voice + Doc Booking Stack ===" -ForegroundColor Cyan

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $scriptDir
Set-Location $root

# --- Kill any old processes on our ports first ---
Write-Host "`nKilling old processes on ports 3001, 5000, 5001, 8000..." -ForegroundColor Yellow
foreach ($port in @(3001, 5000, 5001, 8000)) {
    $conns = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        try { Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue } catch {}
    }
}
Start-Sleep -Seconds 2
Write-Host "Done." -ForegroundColor Green

function Start-Window($title, $command) {
    Write-Host "  -> $title" -ForegroundColor DarkCyan
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "& { `$Host.UI.RawUI.WindowTitle = '$title'; $command }" -WindowStyle Normal
}

# 1) Doc backend (Node/Express on :3001)
$docBackendPath = Join-Path $root "doc-backend"
if (-not (Test-Path $docBackendPath)) {
    Write-Host "doc-backend folder not found at $docBackendPath" -ForegroundColor Red
} else {
    Start-Window "Doc backend :3001" @"
Set-Location '$docBackendPath'
if (-not (Test-Path 'node_modules')) {
  Write-Host 'node_modules not found, running npm install...' -ForegroundColor Yellow
  npm install
}
npm start
"@
}

# 2) Voice backend (FastAPI + Realtime on :8000)
$voiceBackendPath = Join-Path $root "voice-backend"
if (-not (Test-Path $voiceBackendPath)) {
    Write-Host "voice-backend folder not found at $voiceBackendPath" -ForegroundColor Red
} else {
    $envFile = Join-Path $voiceBackendPath ".env"
    if (-not (Test-Path $envFile)) {
        Write-Host "WARNING: .env not found in voice-backend. Create $envFile with OPENAI_API_KEY=..." -ForegroundColor Yellow
    } else {
        $envText = Get-Content $envFile -Raw
        if ($envText -match "sk-your-openai-key-here") {
            Write-Host "WARNING: .env still has placeholder OPENAI_API_KEY. Edit it before using Realtime." -ForegroundColor Yellow
        }
    }

    Start-Window "Voice backend :8000" @"
Set-Location '$voiceBackendPath'
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
"@
}

# 3) Doc frontend (static, :5000)
$docFrontendPath = Join-Path $root "doc-frontend"
if (-not (Test-Path $docFrontendPath)) {
    Write-Host "doc-frontend folder not found at $docFrontendPath" -ForegroundColor Red
} else {
    Start-Window "Doc frontend :5000" @"
Set-Location '$docFrontendPath'
python -m http.server 5000
"@
}

# 4) Voice frontend (static, :5001)
$voiceFrontendPath = Join-Path $root "voice-frontend"
if (-not (Test-Path $voiceFrontendPath)) {
    Write-Host "voice-frontend folder not found at $voiceFrontendPath" -ForegroundColor Red
} else {
    Start-Window "Voice frontend :5001" @"
Set-Location '$voiceFrontendPath'
python -m http.server 5001
"@
}

Write-Host "`nAll processes launched (in separate PowerShell windows)." -ForegroundColor Green
Write-Host "Open:" -ForegroundColor Green
Write-Host "  Doc app:   http://localhost:5000/" -ForegroundColor Green
Write-Host "  Voice app: http://localhost:5001/" -ForegroundColor Green
Write-Host "`nTip: Re-running this script will auto-kill old processes." -ForegroundColor DarkGray
