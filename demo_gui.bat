@echo off
rem Opens the demonstration window (scripts/08_demo_gui.py).
title Demo program - keep open, or minimise
cd /d "%~dp0"
python scripts\08_demo_gui.py
if errorlevel 1 pause
