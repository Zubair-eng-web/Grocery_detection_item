$root = Split-Path -Parent $PSScriptRoot
New-Item -ItemType Directory -Force "$root\backups" | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
Copy-Item "$root\backend\freshscan.db" "$root\backups\freshscan_$stamp.db"
Write-Host "Backup ban gaya: backups\freshscan_$stamp.db" -ForegroundColor Green