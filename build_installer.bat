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

echo Installing/upgrading PyInstaller...
pip install --upgrade pyinstaller

echo.
echo Building Riko.exe - this can take a few minutes on the first run...
pyinstaller installer\riko.spec --noconfirm

if not exist "dist\Riko\Riko.exe" (
    echo.
    echo BUILD FAILED - dist\Riko\Riko.exe was not produced.
    echo Scroll up for the actual Python/PyInstaller error.
    pause
    exit /b 1
)

echo.
echo ==============================================
echo  Build finished: dist\Riko\Riko.exe
echo.
echo  Next step: open installer\riko_setup.iss in the
echo  Inno Setup Compiler and click Build ^> Compile.
echo  That produces installer\Output\Riko-Setup.exe,
echo  which is the single file you distribute.
echo ==============================================
pause
