$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
py -m pip install -r requirements-build.txt
py -m PyInstaller --noconfirm --clean --onefile --windowed --name "GD Sim Desktop" run_gui.pyw
Write-Host "`nBuild complete. See dist/GD Sim Desktop.exe"
