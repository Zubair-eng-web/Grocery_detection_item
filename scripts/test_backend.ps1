$root = Split-Path $PSScriptRoot -Parent
Set-Location "$root\backend"
.\.venv\Scripts\python.exe -m pytest tests -q
