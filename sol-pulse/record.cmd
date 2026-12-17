@echo off
cd /d "%~dp0"
py -3 -m venv .venv || goto failure
.venv\Scripts\python.exe -m pip install "websockets>=14,<17" || goto failure
.venv\Scripts\python.exe collector.py
:failure
pause
