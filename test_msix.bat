@echo off
rem test_msix.bat - Browsbot Part B: install the package folder on THIS PC for testing (needs Developer Mode)
cd /d "%~dp0"
if not exist "msix_build\AppxManifest.xml" (
  echo  Run make_msix.bat first.
  goto failed
)
echo  Removing any old test copy, then installing Browsbot (Store version) for testing ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-AppxPackage SasikumarRajendran.Browsbot | Remove-AppxPackage; Add-AppxPackage -Register '%~dp0msix_build\AppxManifest.xml'"
if errorlevel 1 goto failed
echo.
echo  DONE!  Open Start, search "Browsbot" and start it from there.
echo  To remove the test copy later: Settings ^> Apps ^> Installed apps ^> Browsbot ^> Uninstall
echo.
pause
exit /b 0
:failed
echo.
echo  FAILED - is Developer Mode on? (Settings ^> System ^> For developers ^> Developer Mode)
echo  Otherwise send Claude a screenshot of this window.
pause
exit /b 1
