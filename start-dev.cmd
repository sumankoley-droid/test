@echo off
rem Double-click to start TutorNest for local development (see start-dev.ps1).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-dev.ps1" %*
if errorlevel 1 pause
