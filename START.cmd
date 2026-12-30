@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto run
python -I -B -c "import sys,sysconfig;sys.exit(0 if sys.version_info[:2]==(3,13) and sysconfig.get_platform()=='win-amd64' else 1)"
if errorlevel 1 goto needpython
call "%~dp0release\install.cmd"
if errorlevel 1 exit /b 1
:run
echo Cognisphere v2.0 - open the local URL printed below after startup.
"%~dp0.venv\Scripts\python.exe" -I -B "%~dp0release\launcher.py" start %*
if errorlevel 1 (pause & exit /b 1)
exit /b 0
:needpython
echo Install CPython 3.13 x64 with python.exe on PATH, then reopen this file.
pause
exit /b 1
