@echo off
setlocal
cd /d "%~dp0"
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%PY%" (
  "%PY%" automation\house_assets.py update
) else (
  where py >nul 2>&1
  if errorlevel 1 (
    python automation\house_assets.py update
  ) else (
    py -3 automation\house_assets.py update
  )
)
if errorlevel 1 (
  echo Update failed. Check the messages above. Requires Git and Python 3.10+.
  pause
  exit /b 1
)
echo House ready. Open House_Browser_Viewer\House_Viewer.html
pause
