@echo off
setlocal
cd /d "%~dp0"
where git >nul 2>&1
if errorlevel 1 (
  echo Install Git for Windows and restart this script.
  pause
  exit /b 1
)
if exist "house-design-releases" (
  echo This folder already exists. No files were changed.
  echo To update a Releases clone, run Update_House.cmd inside it.
  pause
  exit /b 1
)
git clone https://github.com/EyR1oN/house-design.git house-design-releases
if errorlevel 1 (
  echo Could not clone the repository. Check your internet connection and access.
  pause
  exit /b 1
)
cd /d "house-design-releases"
call Update_House.cmd
exit /b %errorlevel%
