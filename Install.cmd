@echo off
title Riders of Brohan - Install
rem Installs / updates the addons into WoW Forever. Close the game first.
rem Order: uv (handles Python for you), then the py launcher that python.org installs. Plain "python" is
rem skipped on purpose: on a fresh Windows it is the Microsoft Store placeholder, which opens the Store.
setlocal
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
echo Needs uv (one-time install). Paste this into PowerShell, then run Install again:
echo   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
set RC=1
goto end
:done
set RC=%errorlevel%
:end
pause
exit /b %RC%
