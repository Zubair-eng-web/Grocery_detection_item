$root = Split-Path $PSScriptRoot -Parent
$py = "$root\backend\.venv\Scripts\python.exe"
Write-Host "Installing CPU-only PyTorch (~200 MB) then Ultralytics YOLO + OpenCV..." -ForegroundColor Yellow
& $py -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
if ($LASTEXITCODE -ne 0) { Write-Host "PyTorch install failed" -ForegroundColor Red; exit 1 }
& $py -m pip install -r "$root\backend\requirements-ai.txt"
if ($LASTEXITCODE -ne 0) { Write-Host "Ultralytics install failed" -ForegroundColor Red; exit 1 }
Write-Host "AI packages installed. Next: scripts\download_model.ps1" -ForegroundColor Green