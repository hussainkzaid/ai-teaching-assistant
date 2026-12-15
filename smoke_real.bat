@echo off
cd /d "%~dp0"
"%~dp0venv-win\Scripts\python.exe" -W ignore scripts\smoke_real.py > "%~dp0smoke-log.txt" 2>&1
