# Text-2-Diagram — OpenRouter + API 3 เส้น

โปรเจกต์ FastAPI ที่แปลงข้อความเป็น Graph JSON และ Mermaid จากนั้นเรียก renderer service เพื่อสร้าง PNG

ค่าเริ่มต้นของเวอร์ชันนี้คือ:

- `LLM_PROVIDER=openrouter`
- `LLM_MODEL=qwen/qwen3-8b`
- OpenRouter endpoint: `https://openrouter.ai/api/v1`
- API หลักครบ 3 เส้น: `generate`, `edit`, `compile`
- ยังเก็บ `ollama`, `openai_compatible`, `vllm` และ `mock` ไว้เป็นทางเลือก

> ห้ามใส่ API key จริงลง Git, Dockerfile หรือ `docker-compose.yml` ให้เก็บไว้ใน `.env` เท่านั้น

## โครงสร้างสำคัญ

```text
Text-2-Diagram/
├─ backend/app/                 FastAPI backend
├─ frontend/                    Web UI
├─ renderer/                    Node.js Mermaid → PNG service
├─ tests/                       Unit/API tests
├─ docker-compose.yml
├─ .env.example
├─ run_windows.bat              เปิดระบบครบด้วย Docker บน Windows
├─ smoke_test_windows.ps1       ทดสอบ API 3 เส้นอัตโนมัติ
├─ stop_windows.bat
└─ run_mac_linux.sh
```

## วิธีรันบน Windows แบบแนะนำ

### 1. ติดตั้งและเปิด Docker Desktop

ตรวจใน PowerShell:

```powershell
docker --version
docker compose version
docker info
```

### 2. แตก ZIP แล้วเข้าโฟลเดอร์

```powershell
cd C:\Users\PC02\Downloads\Text-2-Diagram
```

### 3. ดับเบิลคลิก `run_windows.bat`

ครั้งแรกสคริปต์จะสร้าง `.env` และเปิด Notepad ให้ใส่ key:

```env
LLM_PROVIDER=openrouter
LLM_MODEL=qwen/qwen3-8b
OPENAI_BASE_URL=https://openrouter.ai/api/v1
OPENAI_API_KEY=sk-or-v1-คีย์จริงของคุณ
```

บันทึก `.env` แล้วรัน `run_windows.bat` อีกครั้ง สคริปต์จะ:

1. ตรวจ Docker
2. build backend และ renderer
3. รอ `/health`
4. เปิด `http://localhost:8000`

### 4. ตรวจระบบ

```powershell
docker compose ps
Invoke-RestMethod http://localhost:8000/health | ConvertTo-Json -Depth 10
```

ผลสำคัญที่ควรได้:

```text
provider       = openrouter
model          = qwen/qwen3-8b
llm_configured = true
```

### 5. ทดสอบ API 3 เส้นอัตโนมัติ

```powershell
powershell -ExecutionPolicy Bypass -File .\smoke_test_windows.ps1
```

สคริปต์จะทดสอบตามลำดับ:

1. `compile` — ไม่เรียก LLM
2. `generate` — เรียก OpenRouter
3. `edit` — เรียก OpenRouter

ผลจะถูกบันทึกไว้ใน:

```text
test_outputs/
├─ compile.json
├─ compile.png
├─ generate.json
├─ generate.png
├─ edit.json
└─ edit.png
```

## เปิดและปิดระบบ

เปิด:

```powershell
.\run_windows.bat
```

ปิด:

```powershell
.\stop_windows.bat
```

หรือ:

```powershell
docker compose down --remove-orphans
```

ดู log:

```powershell
docker compose logs -f api renderer
```

## Offline/mock mode

ใช้ตรวจระบบโดยไม่เรียก OpenRouter และไม่เสียเครดิต:

```powershell
.\run_mock_windows.bat
```

จากนั้นทดสอบ API ได้ตามเดิม แต่ผล Generate/Edit จะเป็นข้อมูลจำลอง

## API หลัก

### 1. Generate

```http
POST /api/v1/graph/generate
```

Request:

```json
{
  "text": "เริ่มต้น รับคำสั่งซื้อ ตรวจสอบสต็อก จากนั้นจัดส่งและสิ้นสุด"
}
```

### 2. Edit

```http
POST /api/v1/graph/edit
```

Request:

```json
{
  "instruction": "เพิ่มขั้นตอนส่งอีเมลยืนยันก่อนสิ้นสุด",
  "current_graph": {
    "direction": "TD",
    "nodes": [],
    "edges": []
  }
}
```

### 3. Compile

```http
POST /api/v1/graph/compile
```

เส้นนี้รับ Graph JSON ที่มีอยู่แล้ว ตรวจ validation สร้าง Mermaid และ PNG โดย **ไม่เรียก LLM**

Request:

```json
{
  "graph": {
    "direction": "TD",
    "nodes": [
      {"id": "start", "label": "เริ่มต้น", "shape": "round"},
      {"id": "finish", "label": "สิ้นสุด", "shape": "round"}
    ],
    "edges": [
      {"from": "start", "to": "finish", "label": ""}
    ]
  }
}
```

ทั้งสามเส้นคืนค่า:

```json
{"job_id": "..."}
```

ตรวจสถานะ:

```http
GET /api/v1/jobs/{job_id}/status
```

รับผล:

```http
GET /api/v1/jobs/{job_id}/result
```

รับรูป:

```http
GET /api/v1/jobs/{job_id}/image.png
```

Swagger:

```text
http://localhost:8000/docs
```

## วิธีรันบน macOS/Linux

```bash
cp .env.example .env
# แก้ OPENAI_API_KEY ใน .env
./run_mac_linux.sh
```

## Unit tests แบบไม่ใช้ network

```powershell
py -3 -m venv .venv-test
.\.venv-test\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
$env:LLM_PROVIDER="mock"
.\.venv-test\Scripts\python.exe -m pytest -q
```

## การใช้ Ollama local เป็นทางเลือก

แก้ `.env`:

```env
LLM_PROVIDER=ollama
LLM_MODEL=qwen3:8b
OLLAMA_BASE_URL=http://host.docker.internal:11434
```

แล้ว rebuild API:

```powershell
docker compose down
docker compose up --build -d
```

## Troubleshooting

### `LLM_PROVIDER 'openrouter' ไม่รองรับ`

หมายถึง Docker ยังใช้ image เก่า ให้รัน:

```powershell
docker compose down --remove-orphans
docker compose build --no-cache api
docker compose up -d --force-recreate
```

ตรวจโค้ดใน container:

```powershell
docker compose exec api python -c "from app.core.config import settings; print(settings.llm_provider)"
```

ต้องแสดง `openrouter`

### `has_key = False`

ตรวจ `.env` ว่ามี:

```env
OPENAI_API_KEY=sk-or-v1-คีย์จริง
```

จากนั้น:

```powershell
docker compose up -d --force-recreate api
```

### `/api/v1/graph/compile` ได้ 404

ตรวจ route:

```powershell
(Invoke-RestMethod http://localhost:8000/openapi.json).paths.PSObject.Properties.Name
```

ถ้าไม่มี compile แสดงว่ายังรัน image เก่า ให้ rebuild แบบ `--no-cache`

### OpenRouter 401

API key ผิด หมดอายุ หรือถูกยกเลิก

### OpenRouter 402

เครดิตไม่เพียงพอ

### OpenRouter 429

เรียกถี่เกิน rate limit ให้รอแล้วลองใหม่

### Renderer ไม่ healthy

```powershell
docker compose logs --tail 200 renderer
```

## ตรวจว่าเรียก OpenRouter จริง

หลัง Generate/Edit สำเร็จ ให้ตรวจหน้า OpenRouter Activity ควรมี request และ token usage ส่วน Compile ไม่ควรสร้าง LLM request
