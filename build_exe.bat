@echo off
cd /d "%~dp0"
call find_python.bat
if not defined PY goto nopython
"%PY%" %PYARG% -m pip install -r requirements.txt pyinstaller
if not "%errorlevel%"=="0" goto end
"%PY%" %PYARG% -m PyInstaller --add-data "assets;assets" --noconfirm --noconsole --name Dota2Overlay main.py
xcopy /e /i /y config dist\Dota2Overlay\config
copy /y README.md dist\Dota2Overlay\
goto end
:nopython
echo Python 3.10+ not found.
:end
pause
