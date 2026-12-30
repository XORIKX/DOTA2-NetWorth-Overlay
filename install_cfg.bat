@echo off
rem Usage: install_cfg.bat "D:\SteamLibrary\steamapps\common\dota 2 beta"
cd /d "%~dp0"
call find_python.bat
if defined PY ("%PY%" %PYARG% tools\install_cfg.py %*) else echo Python 3.10+ not found.
pause
