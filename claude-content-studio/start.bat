@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Run setup.bat first. & pause & exit /b 1)
start "" /min cmd /c "timeout /t 2 >nul & start msedge --app=http://127.0.0.1:8765"
".venv\Scripts\python.exe" app\server.py
pause
