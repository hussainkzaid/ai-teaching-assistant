@echo off
rem Tests the whole app (API must be running): every API step through the frontend client, then every page per role.
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
"%~dp0venv-win\Scripts\python.exe" scripts\full_check.py > "%~dp0check-log.txt" 2>&1
echo CHECK_EXIT=%errorlevel% >> "%~dp0check-log.txt"
