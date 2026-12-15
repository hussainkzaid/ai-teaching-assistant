@echo off
cd /d "%~dp0"
"%~dp0venv-win\Scripts\python.exe" -m pytest -q -p no:cacheprovider -W ignore > "%~dp0test-log.txt" 2>&1
echo PYTEST_EXIT=%errorlevel% >> "%~dp0test-log.txt"
