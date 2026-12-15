@echo off
cd /d "%~dp0backend"
"%~dp0venv-win\Scripts\python.exe" -m uvicorn app.main:app --port 8000 > "%~dp0api-log.txt" 2>&1
