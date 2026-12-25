@echo off
setlocal
set "HERE=%~dp0"
set "PY=%HERE%..\..\cog-v2r-b1-py\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -B -X utf8 "%HERE%g2_manual.py" start
if errorlevel 1 pause
