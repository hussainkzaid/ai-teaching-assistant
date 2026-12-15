@echo off
rem Stop the API (8000) and the frontend (8501), then start both again.
cd /d "%~dp0"
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8501 " ^| findstr LISTENING') do taskkill /PID %%a /F >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 " ^| findstr LISTENING') do taskkill /PID %%a /F >nul 2>&1
start "AI TA - API (keep open)" cmd /k "%~dp0run_api.bat"
start "AI TA - Frontend (keep open)" cmd /k "%~dp0run_ui.bat"
