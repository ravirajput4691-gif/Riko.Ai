@echo off
cd /d "%~dp0"

echo Creating .venv...
py -3 -m venv .venv
call .venv\Scripts\activate.bat

python -m pip install --upgrade pip
pip install -r requirements.txt
if exist backend\Ollama\requirements.txt (
    pip install -r backend\Ollama\requirements.txt
)

echo.
echo Setup complete!
echo.
echo To run Riko:
echo   1) Double-click run_ollama_backend.bat  (in a separate window)
echo   2) Double-click run_riko.bat
echo.
pause
