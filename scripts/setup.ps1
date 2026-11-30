$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
if (!(Test-Path "$root\backend\requirements.txt")) { Write-Host "backend\requirements.txt NOT FOUND" -ForegroundColor Red; exit 1 }
if (!(Test-Path "$root\backend\.venv\Scripts\python.exe")) { python -m venv "$root\backend\.venv" }
$py = "$root\backend\.venv\Scripts\python.exe"
& $py -m pip install -r "$root\backend\requirements.txt"
& $py -m pip install pytest httpx
if (Test-Path "$root\frontend\package.json") {
  Set-Location "$root\frontend"; npm install; Set-Location $root
} else { Write-Host "frontend\package.json NOT FOUND" -ForegroundColor Red }
Write-Host "Setup complete." -ForegroundColor Green
