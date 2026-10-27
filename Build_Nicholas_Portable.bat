@echo off
setlocal
cd /d "%~dp0"
if not exist "Runtime\python.exe" (
  echo ERROR: Keep this file in the Launcher folder next to Runtime and Nicholas.py.
  pause
  exit /b 1
)
if not exist "Nicholas.py" (
  echo ERROR: Nicholas.py was not found in Launcher.
  pause
  exit /b 1
)
"Runtime\python.exe" "portable\build_portable.py" --launcher-root "%CD%" --out "%CD%\Nicholas_Portable.zip"
if errorlevel 1 (
  echo.
  echo The portable build failed. Review the error above.
  pause
  exit /b 1
)
echo.
echo Nicholas_Portable.zip is ready next to this batch file.
echo Copy it to another Windows PC and extract the entire archive.
pause
