@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY (
  echo Python is not on this machine.
  echo Install it from python.org/downloads and tick "Add Python to PATH".
  pause
  exit /b 1
)
%PY% rook.py
if errorlevel 1 pause
