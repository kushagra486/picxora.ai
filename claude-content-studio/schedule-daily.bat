@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Run setup.bat first. & pause & exit /b 1)
set /p WHEN=Daily time in 24-hour HH:MM [07:30]: 
if "%WHEN%"=="" set WHEN=07:30
schtasks /Create /F /SC DAILY /ST %WHEN% /TN "ClaudeContentStudioDaily" /TR "\"%~dp0run-daily.bat\"" && echo Scheduled. The laptop must be on and you must be signed in to Windows.
echo To remove it: schtasks /Delete /TN ClaudeContentStudioDaily /F
pause
