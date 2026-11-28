@echo off
cd /d "%~dp0"
echo === Generated voice (Kokoro) setup ===
echo This is optional. It downloads about 1.5 GB once (PyTorch and the Kokoro voice model).
if not exist ".venv\Scripts\python.exe" (echo Run setup.bat first. & pause & exit /b 1)
".venv\Scripts\python.exe" -c "import sys; sys.exit(not (3,10) <= sys.version_info[:2] < (3,13))" || (echo The voice needs Python 3.10, 3.11 or 3.12. Install Python 3.12, delete the .venv folder, then run setup.bat and this file again. & pause & exit /b 1)
".venv\Scripts\python.exe" -m pip install -r requirements-voice.txt || (echo Install failed. Check your internet. & pause & exit /b 1)
echo.
echo Downloading the voice model and testing Hindi and English...
".venv\Scripts\python.exe" app\tts.py || (echo Voice test failed. & pause & exit /b 1)
echo.
echo Done. Start the studio with start.bat and choose a voice in Settings.
pause
