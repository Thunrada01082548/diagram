@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo =============================================
echo Text-2-Diagram - OpenRouter + Docker
echo =============================================
echo.

where docker.exe >nul 2>nul
if errorlevel 1 goto docker_missing

docker info >nul 2>nul
if errorlevel 1 goto docker_not_running

if not exist ".env" (
  copy /Y ".env.example" ".env" >nul
  echo [ACTION] Created .env from .env.example.
  echo [ACTION] Add your OpenRouter key to OPENAI_API_KEY and save the file.
  start "" notepad.exe ".env"
  exit /b 1
)

findstr /R /B /C:"LLM_PROVIDER=openrouter" ".env" >nul
if errorlevel 1 goto provider_error

findstr /R /B /C:"OPENAI_API_KEY=sk-or-" ".env" >nul
if errorlevel 1 goto missing_key

echo [1/3] Building and starting backend + renderer...
docker compose up --build -d
if errorlevel 1 goto docker_error

echo [2/3] Waiting for Health API...
set /a tries=0

:wait_health
set /a tries+=1
curl.exe --fail --silent --max-time 3 "http://localhost:8000/health" >nul 2>nul
if not errorlevel 1 goto healthy
if %tries% GEQ 60 goto health_error
timeout /t 2 /nobreak >nul
goto wait_health

:healthy
echo [3/3] Application is ready.
echo.
echo Web:     http://localhost:8000
echo Swagger: http://localhost:8000/docs
echo.
echo Test all three APIs with:
echo powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\smoke_test_windows.ps1
echo.
start "" "http://localhost:8000"
exit /b 0

:docker_missing
echo [ERROR] Docker was not found. Install and start Docker Desktop.
exit /b 1

:docker_not_running
echo [ERROR] Docker Engine is not running. Start Docker Desktop and retry.
exit /b 1

:provider_error
echo [ERROR] .env must contain exactly:
echo LLM_PROVIDER=openrouter
start "" notepad.exe ".env"
exit /b 1

:missing_key
echo [ERROR] OpenRouter API key is missing or invalid in .env.
echo Add a line like:
echo OPENAI_API_KEY=sk-or-v1-your-real-key
start "" notepad.exe ".env"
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
