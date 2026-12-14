@echo off
title Riders of Brohan - Install
rem Installs / updates the addons into WoW Forever. Close the game first.
rem Order: uv (handles Python for you), then the py launcher that python.org installs. Plain "python" is
rem skipped on purpose: on a fresh Windows it is the Microsoft Store placeholder, which opens the Store.
setlocal
if not exist "%~dp0tools\install.py" (
  echo Unzip the whole folder first.
  echo Windows can open a zip like a folder, but the installer needs every file next to it on disk:
  echo right-click the zip, Extract All, then run this from the extracted folder.
  pause
  exit /b 1
)
rem uv's own installer puts uv.exe in %USERPROFILE%\.local\bin; a window opened before that misses it on PATH
if exist "%USERPROFILE%\.local\bin\uv.exe" set "PATH=%USERPROFILE%\.local\bin;%PATH%"
where uv >nul 2>nul
if %errorlevel%==0 (
  uv run --quiet --directory "%~dp0mcp" python "%~dp0tools\install.py" %*
  goto done
)
py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
if %errorlevel%==0 (
  py -3 "%~dp0tools\install.py" %*
  goto done
)
echo No uv and no Python 3.11 or newer found (py -3).
echo Needs uv (one-time install). Paste this into PowerShell, then run Install again:
echo   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
set RC=1
goto end
:done
set RC=%errorlevel%
:end
pause
exit /b %RC%
