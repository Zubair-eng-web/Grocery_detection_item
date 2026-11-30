$root = Split-Path $PSScriptRoot -Parent
Set-Location "$root\frontend"
npx next dev -p 3002
