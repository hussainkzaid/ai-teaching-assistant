@echo off
rem Download the course files from the team's Drive folder and add them to the course (API must be running).
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
"%~dp0venv-win\Scripts\python.exe" scripts\load_materials.py > "%~dp0materials-log.txt" 2>&1
echo MATERIALS_EXIT=%errorlevel% >> "%~dp0materials-log.txt"
