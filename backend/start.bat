@echo off
rem Starts the Lead Finder backend using this folder's .venv (never the system Python packages).
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Creating .venv and installing packages...
  python -m venv .venv || exit /b 1
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || exit /b 1
)
".venv\Scripts\python.exe" -m uvicorn main:app --port 8000 %*
