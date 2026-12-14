@echo off
rem The guide's tools as commands, for AI apps that can run commands on this PC (see tools\guide.py).
setlocal
if exist "%USERPROFILE%\.local\bin\uv.exe" set "PATH=%USERPROFILE%\.local\bin;%PATH%"
uv run --quiet --directory "%~dp0mcp" python "%~dp0tools\guide.py" %*
