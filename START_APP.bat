@echo off
setlocal
title ConcreteFrost3D
cd /d "%~dp0"
set "PY="
where py >nul 2>&1 && set "PY=py -3"
if not defined PY ( where python >nul 2>&1 && set "PY=python" )
if not defined PY (
    echo Python was not found. Install Python 3.11 or later from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during installation.
    pause
    exit /b 1
)
if not exist ".venv\installed.txt" (
    echo First start: installing the required packages into this folder.
    echo This downloads about 500 MB and is needed once.
    %PY% -m venv .venv
    if errorlevel 1 goto fail
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto fail
    echo ok> ".venv\installed.txt"
)
".venv\Scripts\python.exe" main.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo.
echo ConcreteFrost3D could not start. The message above says why.
pause
exit /b 1
