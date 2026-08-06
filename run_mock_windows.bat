@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo =============================================
echo Text-2-Diagram - Mock mode + Docker
echo =============================================
echo.

where docker.exe >nul 2>nul
if errorlevel 1 goto docker_missing

docker info >nul 2>nul
if errorlevel 1 goto docker_not_running

set "LLM_PROVIDER=mock"
set "LLM_MODEL=mock-smoke-test"
set "OPENAI_API_KEY="

echo [1/2] Building and starting in mock mode...
docker compose up --build -d
if errorlevel 1 goto docker_error

echo [2/2] Waiting for Health API...
set /a tries=0

:wait_health
set /a tries+=1
curl.exe --fail --silent --max-time 3 "http://localhost:8000/health" >nul 2>nul
if not errorlevel 1 goto healthy
if %tries% GEQ 60 goto health_error
timeout /t 2 /nobreak >nul
goto wait_health

:healthy
echo Application is ready in mock mode.
echo Web: http://localhost:8000
echo.
echo Test all three APIs with:
echo powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\smoke_test_windows.ps1
start "" "http://localhost:8000"
exit /b 0

:docker_missing
echo [ERROR] Docker was not found. Install and start Docker Desktop.
exit /b 1

:docker_not_running
echo [ERROR] Docker Engine is not running. Start Docker Desktop and retry.
exit /b 1

:docker_error
echo [ERROR] docker compose failed.
docker compose logs --tail 120
exit /b 1

:health_error
echo [ERROR] Health API did not become ready.
docker compose ps
docker compose logs --tail 160 api renderer
exit /b 1
