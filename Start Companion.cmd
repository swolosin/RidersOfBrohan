@echo off
title Riders of Brohan - Companion
rem Runs the AI planner next to the game. Leave this window open while you play.
rem Using OpenAI instead of Claude Code: set your key once with   setx OPENAI_API_KEY sk-...   then reopen this.
rem Using a model on your own PC (Ollama, llama.cpp, LM Studio): see section 2 of SETUP.md.
where uv >nul 2>nul || (
  echo uv not found. Install it once, then run this again:
  echo   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  pause
  exit /b 1
)
uv run --quiet --directory "%~dp0mcp" wow-forever-guide-companion %*
pause
