@echo off
setlocal
cd /d %~dp0\..
py -m pip install -r requirements-build.txt
py -m PyInstaller --noconfirm --clean --onefile --windowed --name "GD Sim Desktop" run_gui.pyw
if errorlevel 1 exit /b 1
echo.
echo Build complete. See dist\GD Sim Desktop.exe
