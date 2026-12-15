@echo off
cd /d "%~dp0"
"%~dp0venv-win\Scripts\python.exe" -W ignore scripts\check_keys.py > "%~dp0keys-log.txt" 2>&1
