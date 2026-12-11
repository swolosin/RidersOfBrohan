@echo off
title WoW Forever Guide - Companion
rem Runs the AI planner next to the game. Leave this window open while you play.
rem Friend using OpenAI: set your key once with   setx OPENAI_API_KEY sk-...   then reopen this.
uv run --quiet --directory "%~dp0mcp" wow-forever-guide-companion %*
pause
