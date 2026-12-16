@echo off
rem Stop the servers, copy the team's ready-made embeddings into the app's search, start the servers again.
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8501 " ^| findstr LISTENING') do taskkill /PID %%a /F >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 " ^| findstr LISTENING') do taskkill /PID %%a /F >nul 2>&1
timeout /t 2 /nobreak >nul
"%~dp0venv-win\Scripts\python.exe" scripts\import_drive_chroma.py > "%~dp0import-log.txt" 2>&1
echo IMPORT_EXIT=%errorlevel% >> "%~dp0import-log.txt"
call "%~dp0restart.bat"
