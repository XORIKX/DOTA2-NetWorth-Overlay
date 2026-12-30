@echo off
rem Finds a working Python 3.10+. Broken WindowsApps aliases are skipped.
set "PY="
set "PYARG="
set "PYTHONUTF8=1"
call :scan "%LOCALAPPDATA%\Python" pythoncore-3*
call :scan "%LOCALAPPDATA%\Programs\Python" Python3*
call :try py -3
call :try python
exit /b 0

:try
if defined PY exit /b 0
"%~1" %~2 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not "%errorlevel%"=="0" exit /b 0
set "PY=%~1"
set "PYARG=%~2"
exit /b 0

:scan
if defined PY exit /b 0
if not exist "%~1" exit /b 0
pushd "%~1"
for /d %%D in (%2) do call :try "%~1\%%D\python.exe"
popd
exit /b 0
