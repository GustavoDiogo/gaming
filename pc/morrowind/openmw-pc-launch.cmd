@echo off
REM Steam Launch Options wrapper for OpenMW 0.51.0 on Windows PC.
REM Set Morrowind (app 22320) launch options in Steam to:
REM   "C:\Users\gusta\.gemini\antigravity\scratch\gaming\pc\morrowind\openmw-pc-launch.cmd" %command%
REM (The %command% arguments from Steam are ignored so Morrowind.exe never starts.)
powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0openmw-pc-launch.ps1"
exit /b %ERRORLEVEL%
