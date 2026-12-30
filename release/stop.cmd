@echo off
cd /d "%~dp0"
"..\.venv\Scripts\python.exe" -I -B launcher.py stop
if errorlevel 1 (pause & exit /b 1)
