@echo off
rem Download the team's Chroma folder from Drive into chroma_from_drive\ and show what is inside.
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
"%~dp0venv-win\Scripts\python.exe" scripts\get_drive_chroma.py > "%~dp0drive-chroma-log.txt" 2>&1
echo DRIVE_CHROMA_EXIT=%errorlevel% >> "%~dp0drive-chroma-log.txt"
