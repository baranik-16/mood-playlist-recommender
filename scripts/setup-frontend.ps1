$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\..\frontend"
if (-not (Test-Path .env.local)) { Copy-Item .env.example .env.local }
npm install
Set-Location "$PSScriptRoot\.."
Write-Host "Frontend ready. From the frontend folder run: npm run dev"
