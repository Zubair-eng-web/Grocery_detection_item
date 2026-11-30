param([ValidateSet("n","s","m")][string]$Size = "s")
$root = Split-Path $PSScriptRoot -Parent
$dir = "$root\models"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$name = "yolov8$Size.pt"
$out = "$dir\$name"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Write-Host "Downloading $name (COCO classes, AGPL-3.0 license; n ~6 MB, s ~22 MB, m ~50 MB) to $out" -ForegroundColor Yellow
Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/ultralytics/assets/releases/download/v8.3.0/$name" -OutFile $out
if ((Get-Item $out).Length -lt 1MB) { Remove-Item $out -Force; Write-Host "Download failed or incomplete" -ForegroundColor Red; exit 1 }
Write-Host "Model ready. Restart the backend to use it (the largest downloaded model is used)." -ForegroundColor Green