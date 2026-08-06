# คู่มือ Docker และการทดสอบ API บน Windows

## เปิดระบบ

```powershell
.\run_windows.bat
```

หรือสั่งเอง:

```powershell
Copy-Item .env.example .env
notepad .env
docker compose up --build -d
docker compose ps
```

## ตรวจ Health

```powershell
Invoke-RestMethod http://localhost:8000/health | ConvertTo-Json -Depth 10
```

## ทดสอบครบอัตโนมัติ

```powershell
powershell -ExecutionPolicy Bypass -File .\smoke_test_windows.ps1
```

วิธีนี้แนะนำที่สุด เพราะไม่ต้องวาง PowerShell Hashtable หลายบรรทัด และป้องกันปัญหา PSReadLine/วงเล็บไม่ครบ

## ตรวจ API routes

```powershell
(Invoke-RestMethod http://localhost:8000/openapi.json).paths.PSObject.Properties.Name
```

ต้องมีอย่างน้อย:

```text
/api/v1/graph/generate
/api/v1/graph/edit
/api/v1/graph/compile
/api/v1/jobs/{job_id}/status
/api/v1/jobs/{job_id}/result
/api/v1/jobs/{job_id}/image.png
```

## ตรวจค่าภายใน container

```powershell
docker compose exec api python -c "from app.core.config import settings; print('provider =', settings.llm_provider); print('model =', settings.llm_model); print('base_url =', settings.openai_base_url); print('has_key =', bool(settings.openai_api_key))"
```

ผลที่ต้องได้เมื่อใช้ OpenRouter:

```text
provider = openrouter
model = qwen/qwen3-8b
base_url = https://openrouter.ai/api/v1
has_key = True
```

## ดู log

```powershell
docker compose logs -f api renderer
```

## บังคับ rebuild เมื่อแก้โค้ด

```powershell
docker compose down --remove-orphans
docker compose build --no-cache
docker compose up -d --force-recreate
```

## ปิดระบบ

```powershell
.\stop_windows.bat
```
