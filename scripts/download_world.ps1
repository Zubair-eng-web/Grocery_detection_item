$root = Split-Path $PSScriptRoot -Parent
Set-Location "$root\backend"
New-Item -ItemType Directory -Force "$root\models" | Out-Null
$py = if (Test-Path .\.venv\Scripts\python.exe) { ".\.venv\Scripts\python.exe" } else { "python" }
& $py -c "from ultralytics import YOLOWorld; m = YOLOWorld('yolov8s-worldv2.pt'); m.set_classes(['apple'])"
if (Test-Path .\yolov8s-worldv2.pt) { Move-Item .\yolov8s-worldv2.pt "$root\models\yolov8s-worldv2.pt" -Force }
Write-Host "Done. Weights: models\yolov8s-worldv2.pt, CLIP: backend\weights\clip (about 340 MB, pehli baar)" -ForegroundColor Green