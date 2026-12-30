@echo off
cd /d "%~dp0"
python -I -B launcher.py install
if errorlevel 1 (pause & exit /b 1)
