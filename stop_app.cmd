@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run setup.cmd first to prepare this application.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" "app\launch.py" --stop
