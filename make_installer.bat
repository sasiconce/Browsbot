@echo off
rem make_installer.bat - Browsbot Phase 5, Step A5: builds release\Browsbot-Setup-1.0.0.exe
cd /d "%~dp0"
if not exist "release\Browsbot\Browsbot.exe" (
  echo  release\Browsbot\Browsbot.exe not found - run build_exe.bat first.
  goto failed
)
set "ISCC="
for %%P in ("%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe" "%ProgramFiles(x86)%\Inno Setup 7\ISCC.exe" "%ProgramFiles%\Inno Setup 7\ISCC.exe") do if exist %%P set "ISCC=%%~P"
if not defined ISCC (
  echo  Inno Setup not found. Install it first:  winget install JRSoftware.InnoSetup
  goto failed
)
echo.
echo  Building Browsbot-Setup.exe ... this takes 5-10 minutes (it compresses about 700 MB). Please wait.
echo.
"%ISCC%" installer.iss
if errorlevel 1 goto failed
echo.
echo  DONE!  Your installer is here:  %~dp0release\Browsbot-Setup-1.0.0.exe
echo.
pause
exit /b 0
:failed
echo.
echo  FAILED - please send Claude a screenshot of this window.
pause
exit /b 1
