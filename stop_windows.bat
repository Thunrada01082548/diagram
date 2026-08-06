@echo off
setlocal EnableExtensions
cd /d "%~dp0"
echo Stopping Text-2-Diagram containers...
docker compose down --remove-orphans
exit /b %errorlevel%
