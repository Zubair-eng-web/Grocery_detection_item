$root = Split-Path $PSScriptRoot -Parent
Set-Location "$root\backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8002
