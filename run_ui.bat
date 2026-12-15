@echo off
cd /d "%~dp0frontend"
set "USE_MOCK=0"
set "API_BASE_URL=http://localhost:8000"
"%~dp0venv-win\Scripts\python.exe" -m streamlit run app.py --server.port 8501 --server.headless true > "%~dp0ui-log.txt" 2>&1
