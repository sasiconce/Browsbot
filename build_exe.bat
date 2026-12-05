@echo off
rem build_exe.bat - Browsbot Phase 5, Steps A3-A4: builds release\Browsbot\Browsbot.exe
cd /d "%~dp0"
echo.
echo  Building Browsbot.exe ... this takes 3-5 minutes. Please wait.
echo.
call venv\Scripts\activate.bat
python -m pip install --upgrade pyinstaller
if errorlevel 1 goto failed
python -m PyInstaller --noconfirm --clean --distpath release --workpath "%TEMP%\browsbot_build" browsbot.spec
if errorlevel 1 goto failed
echo.
echo  DONE!  Your app is here:  %~dp0release\Browsbot\Browsbot.exe
echo.
pause
exit /b 0
:failed
echo.
echo  BUILD FAILED - please send Claude a screenshot of this window.
pause
exit /b 1
