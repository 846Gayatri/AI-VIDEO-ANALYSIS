# start.ps1 — Launch AI Video Analysis System
# Run this instead of 'python app.py' to avoid PATH issues

# Refresh PATH so FFmpeg (installed via winget) is always found
$env:PATH = [System.Environment]::GetEnvironmentVariable('PATH','Machine') + ';' + [System.Environment]::GetEnvironmentVariable('PATH','User')
$env:PYTHONIOENCODING = 'utf-8'

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  AI Video Analysis System" -ForegroundColor Cyan
Write-Host "  Starting at http://127.0.0.1:5000" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

python app.py
