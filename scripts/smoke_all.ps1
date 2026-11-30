$ErrorActionPreference = "Continue"
$env:NPM_CONFIG_UPDATE_NOTIFIER = "false"
$env:PYTHONWARNINGS = "ignore"
$root = (Get-Location).Path

try {
  Write-Host "`n=== SMOKE TEST (backend endpoints) ===" -ForegroundColor Cyan
  Set-Location "$root\backend"
  $py = if (Test-Path .\.venv\Scripts\python.exe) { ".\.venv\Scripts\python.exe" } else { "python" }
  $out = & $py -W ignore -m pytest tests\test_smoke_all.py -q -s -p no:warnings 2>&1 | ForEach-Object { "$_" }
  $out | Select-Object -Last 40
  "pytest exit code: $LASTEXITCODE  (0 = sab theek)"

  Set-Location $root
  Write-Host "`n=== FRONTEND PAGES ===" -ForegroundColor Cyan
  Get-ChildItem "$root\frontend\app" -Recurse -Filter page.tsx | ForEach-Object {
    $_.FullName.Replace("$root\frontend\app", "")
  }

  Write-Host "`n=== FRONTEND BUILD ===" -ForegroundColor Cyan
  Set-Location "$root\frontend"
  $b = npm run build 2>&1 | ForEach-Object { "$_" }
  $b | Select-Object -Last 60
  "build exit code: $LASTEXITCODE  (0 = sab theek)"
}
finally {
  Set-Location $root
}
Write-Host "`nDone." -ForegroundColor Green