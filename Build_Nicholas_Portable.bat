@echo off
setlocal
set "SOURCE=%~dp0"
if not exist "%SOURCE%portable\run_portable_builder.ps1" (
  echo ERROR: Portable build tools not found next to this BAT file.
  echo Extract the portable folder alongside the BAT file, then try again.
  pause
  exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SOURCE%portable\run_portable_builder.ps1" -SourceDir "%SOURCE%."
set "RESULT=%ERRORLEVEL%"
echo.
if not "%RESULT%"=="0" (
  echo Portable build not completed. Read the specific error above.
) else (
  echo Nicholas portable build complete.
)
pause
exit /b %RESULT%