@echo off
title Riders of Brohan - Install
rem Installs / updates the three addons into WoW Forever. Close the game first.
where uv >nul 2>nul
if %errorlevel%==0 (
  uv run --quiet --directory "%~dp0mcp" python "%~dp0tools\install.py" %*
) else (
  where python >nul 2>nul && (python "%~dp0tools\install.py" %*) || (
    echo Python/uv not found. Install uv once, then run this again:
    echo   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  )
)
pause
