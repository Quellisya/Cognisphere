@echo off
setlocal
if not exist "%~dp0.venv\Scripts\python.exe" (echo No local installation. & pause & exit /b 1)
call "%~dp0release\stop.cmd"
exit /b %errorlevel%
