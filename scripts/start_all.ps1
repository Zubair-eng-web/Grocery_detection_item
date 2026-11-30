$root = Split-Path $PSScriptRoot -Parent

# 1. Purane servers band (port 8002 backend, 3002 frontend)
foreach ($port in 8002, 3002) {
  foreach ($c in (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)) {
    taskkill /F /T /PID $c.OwningProcess 2>&1 | Out-Null
    Write-Host "Port $port band kiya" -ForegroundColor Yellow
  }
}
Start-Sleep -Seconds 3

# 2. Frontend cache saaf (dev server band hai, to safe hai)
Remove-Item "$root\frontend\.next" -Recurse -Force -ErrorAction SilentlyContinue

# 3. Backend start
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "$root\scripts\run_backend.ps1"
Write-Host "Backend start ho raha hai..." -ForegroundColor Cyan
$ok = $false
for ($i = 0; $i -lt 30; $i++) {
  Start-Sleep -Seconds 2
  try { Invoke-RestMethod "http://127.0.0.1:8002/api/dashboard" -TimeoutSec 5 | Out-Null; $ok = $true; break } catch {}
}
if ($ok) { Write-Host "Backend theek chal raha hai" -ForegroundColor Green }
else { Write-Host "Backend 60 second me nahi chala, uski window ka error dekhein" -ForegroundColor Red }

# 4. Frontend start
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", "$root\scripts\run_frontend.ps1"
Write-Host "Frontend start ho raha hai (pehli baar 30-40 second lagte hain)..." -ForegroundColor Cyan
Start-Sleep -Seconds 25
Start-Process "http://localhost:3002"
Write-Host "Browser khol diya. Agar loading rahe to 20 second baad Ctrl+F5 dabayein." -ForegroundColor Green