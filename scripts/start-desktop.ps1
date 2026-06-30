# Start Tasky desktop app (global Ctrl+Shift+K works from anywhere)
# Requires: backend + frontend already running

Write-Host "Tasky Desktop — global hotkey Ctrl+Shift+K" -ForegroundColor Cyan
Write-Host "Keep this running in the background (system tray)." -ForegroundColor Gray

Set-Location "$PSScriptRoot\..\desktop"
if (-not (Test-Path node_modules)) {
    npm install
}
npm start
