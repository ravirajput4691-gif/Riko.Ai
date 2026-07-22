@echo off
cd /d "%~dp0"

if exist ".venv\Scripts\activate.bat" (
    call .venv\Scripts\activate.bat
) else if exist "envRiko\Scripts\activate.bat" (
    call envRiko\Scripts\activate.bat
) else (
    echo ERROR: No virtual environment found.
    echo Run setup_env.bat first to create one.
    pause
    exit /b 1
)

python -m backend.Ollama.main
pause
