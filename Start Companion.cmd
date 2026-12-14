@echo off
setlocal
title Riders of Brohan - Companion
rem Runs the AI planner next to the game. Leave this window open while you play.
rem It uses the AI app you're already signed in to, with your normal subscription (no API key):
rem   Claude Code, Codex (ChatGPT plan), Gemini CLI or Grok Build. Connect them once with
rem   Install.cmd --connect all
rem To pick one:  "Start Companion.cmd" --backend codex --save   (claude, codex, gemini, grok, ollama, llamacpp, local)
rem A model on your own PC (Ollama, llama.cpp, LM Studio): see section 3 of SETUP.md.
if not exist "%~dp0tools\install.py" (
  echo Unzip the whole folder first.
  echo Windows can open a zip like a folder, but the installer needs every file next to it on disk:
  echo right-click the zip, Extract All, then run this from the extracted folder.
  pause
  exit /b 1
)
rem uv's own installer puts uv.exe in %USERPROFILE%\.local\bin; a window opened before that misses it on PATH
if exist "%USERPROFILE%\.local\bin\uv.exe" set "PATH=%USERPROFILE%\.local\bin;%PATH%"
where uv >nul 2>nul || (
  echo uv not found. Install it once, then run this again:
  echo   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  pause
  exit /b 1
)
uv run --quiet --directory "%~dp0mcp" wow-forever-guide-companion %*
set RC=%errorlevel%
pause
exit /b %RC%
