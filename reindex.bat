@echo off
rem Index every course file again (if generation says no course material was found).
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
"%~dp0venv-win\Scripts\python.exe" scripts\reindex.py > "%~dp0reindex-log.txt" 2>&1
echo REINDEX_EXIT=%errorlevel% >> "%~dp0reindex-log.txt"
