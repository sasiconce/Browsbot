@echo off
rem make_msix.bat - Browsbot Phase 5 Part B: builds release\Browsbot_1.0.0.0_x64.msix for the Microsoft Store
cd /d "%~dp0"
if not exist "release\Browsbot\Browsbot.exe" (
  echo  release\Browsbot\Browsbot.exe not found - run build_exe.bat first.
  goto failed
)
set "MAKEAPPX="
for /f "delims=" %%F in ('dir /b /s "%ProgramFiles(x86)%\Windows Kits\10\bin\makeappx.exe" 2^>NUL ^| findstr /i "\\x64\\"') do set "MAKEAPPX=%%F"
if not defined MAKEAPPX (
  echo  makeappx.exe not found. Install the Windows SDK first - see Claude's instructions.
  goto failed
)
echo  Using: %MAKEAPPX%
echo.
echo  1/3  Preparing the package folder (msix_build) ...
if exist msix_build rmdir /s /q msix_build
robocopy "release\Browsbot" "msix_build" /E /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto failed
copy /y "msix\AppxManifest.xml" "msix_build\" >nul
xcopy /e /i /y /q "msix\Assets" "msix_build\Assets" >nul
echo  2/3  Building the MSIX package (a few minutes) ...
"%MAKEAPPX%" pack /d msix_build /p "release\Browsbot_1.0.0.0_x64.msix" /o
if errorlevel 1 goto failed
echo  3/3  Done.
echo.
echo  DONE!  Store package:  %~dp0release\Browsbot_1.0.0.0_x64.msix
echo  (Upload this file in Partner Center later. To test it on this PC first, run test_msix.bat)
echo.
pause
exit /b 0
:failed
echo.
echo  FAILED - please send Claude a screenshot of this window.
pause
exit /b 1
