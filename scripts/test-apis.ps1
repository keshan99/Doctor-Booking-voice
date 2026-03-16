# Quick API checks. Run with doc-backend on :3001 and (optional) voice-backend on :8000.
$ErrorActionPreference = "Stop"
$Doc = "http://localhost:3001"
$Voice = "http://localhost:8000"

Write-Host "Doc backend ($Doc)..." -ForegroundColor Cyan
$r = Invoke-RestMethod -Uri "$Doc/doctors?specialty=ENT" -Method Get
if ($r.doctors.Count -lt 1) { throw "GET /doctors?specialty=ENT failed" }
Write-Host "  GET /doctors?specialty=ENT OK ($($r.doctors.Count) doctors)"

$r = Invoke-RestMethod -Uri "$Doc/appointments" -Method Get
Write-Host "  GET /appointments OK ($($r.appointments.Count) appointments)"

$r = Invoke-RestMethod -Uri "$Doc/booking-state?doctorId=doc-1&date=2025-03-18" -Method Get
if (-not $r.PSObject.Properties["slotsPerDay"]) { throw "GET /booking-state failed" }
Write-Host "  GET /booking-state OK (openings: $($r.openings))"

$body = '{"doctorId":"doc-1","date":"2025-03-17","patientName":"Script Test","address":"Test","phone":"0770000000","source":"voice"}'
$r = Invoke-RestMethod -Uri "$Doc/appointments" -Method Post -Body $body -ContentType "application/json"
if (-not $r.appointmentNumber) { throw "POST /appointments failed" }
Write-Host "  POST /appointments OK -> $($r.appointmentNumber)"

Write-Host "`nVoice backend ($Voice)..." -ForegroundColor Cyan
try {
    $h = Invoke-RestMethod -Uri "$Voice/health" -Method Get
    Write-Host "  GET /health OK"
} catch {
    Write-Host "  GET /health skipped (voice-backend not running or different port)" -ForegroundColor Yellow
}

Write-Host "`nAll doc-backend APIs OK." -ForegroundColor Green
