@echo off
rem Unit tests, re-index the course files, restart the servers, then test the whole running app.
cd /d "%~dp0"
del /q check-log.txt test-log.txt reindex-log.txt 2>nul
call "%~dp0run_tests.bat"
call "%~dp0reindex.bat"
call "%~dp0restart.bat"
timeout /t 20 /nobreak >nul
call "%~dp0full_check.bat"
