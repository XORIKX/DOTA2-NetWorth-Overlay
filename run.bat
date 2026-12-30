@echo off
cd /d "%~dp0"
call find_python.bat
if not defined PY goto nopython
echo Python: "%PY%" %PYARG%
"%PY%" %PYARG% -m pip install --disable-pip-version-check -q -r requirements.txt
if not "%errorlevel%"=="0" goto end
"%PY%" %PYARG% tools\install_cfg.py
"%PY%" %PYARG% main.py %*
goto end
:nopython
echo Python 3.10+ not found. Install it from https://www.python.org/downloads/
:end
pause
