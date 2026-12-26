@echo off
rem Headless setup step for RecompLauncher (see recomplauncher.json).
rem Wine and Proton ship a powershell.exe that does nothing and returns 0, so ask for a particular exit code.
powershell.exe -NoProfile -NonInteractive -Command "exit 42"
if not "%ERRORLEVEL%"=="42" goto nopowershell
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%~dp0kit\prepare.ps1" %*
exit /b %ERRORLEVEL%

:nopowershell
echo Setup needs Windows PowerShell, which is missing or does not work here.
echo On Linux, install the Linux download of this game instead. It sets up without PowerShell. See README.md, under Linux.
exit /b 1
