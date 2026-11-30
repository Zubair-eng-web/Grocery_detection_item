$root = Split-Path $PSScriptRoot -Parent
Set-Location "$root\backend"
.\.venv\Scripts\python.exe -c "from app.detection.detector import detector; import json; print(json.dumps(detector.status(), indent=2))"