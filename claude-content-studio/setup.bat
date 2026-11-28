@echo off
cd /d "%~dp0"
echo === Claude Content Studio setup ===
set PY=
py -3 --version >nul 2>&1 && set PY=py -3
if not defined PY python --version >nul 2>&1 && set PY=python
if not defined PY (echo Python 3.10 or newer is required: https://www.python.org/downloads/ & pause & exit /b 1)
%PY% -c "import sys; sys.exit(sys.version_info < (3,10))" || (echo Please update Python to 3.10 or newer. & pause & exit /b 1)
%PY% -m venv .venv || (echo Could not create the Python environment. & pause & exit /b 1)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || (echo Package install failed. Check your internet. & pause & exit /b 1)
".venv\Scripts\python.exe" -m playwright install chromium || echo Browser download failed. Rendering will try Microsoft Edge or Chrome.
where claude >nul 2>&1 || echo WARNING: Claude Code was not found. Install it, then run "claude" once to sign in.
echo.
echo Rendering the sample video to test...
".venv\Scripts\python.exe" renderer\render.py library\videos\sample-short || (echo Test render failed. & pause & exit /b 1)
echo.
echo Setup finished. Double-click start.bat
pause
