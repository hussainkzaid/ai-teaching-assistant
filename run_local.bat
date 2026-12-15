@echo off
rem First local run: venv, packages, database, demo data, then API + frontend in two windows.
cd /d "%~dp0"
set "LOG=%~dp0run-log.txt"
echo === %date% %time% === > "%LOG%"
set "PY="
where py >nul 2>&1 && set "PY=py -3"
if not defined PY where python >nul 2>&1 && set "PY=python"
if not defined PY (
  echo PYTHON_NOT_FOUND >> "%LOG%"
  echo Python is not installed. & pause & exit /b 1
)
%PY% --version >> "%LOG%" 2>&1
if not exist "venv-win\Scripts\python.exe" %PY% -m venv venv-win >> "%LOG%" 2>&1
set "VPY=%~dp0venv-win\Scripts\python.exe"
echo Installing packages, this takes a few minutes...
"%VPY%" -m pip install --upgrade pip >> "%LOG%" 2>&1
"%VPY%" -m pip install fastapi==0.115.6 "uvicorn[standard]==0.34.0" python-multipart==0.0.20 pydantic-settings sqlalchemy alembic PyJWT bcrypt email-validator "langchain>=0.3.14,<0.4" "langchain-core>=0.3.29,<0.4" "langchain-text-splitters>=0.3.4,<0.4" "langchain-groq>=0.2.3,<0.4" "langchain-openai>=0.2.14,<0.4" "langchain-google-genai>=2.0.8,<3" "langchain-chroma>=0.2,<0.3" chromadb pymupdf python-docx python-pptx "streamlit==1.48.1" "protobuf>=6.33.5,<7" pandas requests >> "%LOG%" 2>&1
set "PIP_EXIT=%errorlevel%"
echo PIP_EXIT=%PIP_EXIT% >> "%LOG%"
if not "%PIP_EXIT%"=="0" (echo Package install failed, see run-log.txt & pause & exit /b 1)
echo Creating the database...
"%VPY%" -m alembic upgrade head >> "%LOG%" 2>&1
echo ALEMBIC_EXIT=%errorlevel% >> "%LOG%"
set "SEED_PASSWORD=Passw0rd!"
"%VPY%" scripts\seed_data.py >> "%LOG%" 2>&1
echo SEED_EXIT=%errorlevel% >> "%LOG%"
start "AI TA - API (keep open)" cmd /k "%~dp0run_api.bat"
start "AI TA - Frontend (keep open)" cmd /k "%~dp0run_ui.bat"
echo STARTED >> "%LOG%"
echo Done. API: http://localhost:8000/docs   Frontend: http://localhost:8501
