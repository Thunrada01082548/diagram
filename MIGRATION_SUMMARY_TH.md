# สรุปการย้ายจาก Ollama ไป OpenRouter

เวอร์ชันนี้เปลี่ยนค่าเริ่มต้นจาก Ollama local เป็น OpenRouter โดยไม่ลบ provider เดิม

## ไฟล์ runtime ที่แก้

- `backend/app/core/config.py`
  - default `LLM_PROVIDER=openrouter`
  - default base URL `https://openrouter.ai/api/v1`
  - รองรับ `OPENROUTER_SITE_URL`, `OPENROUTER_APP_NAME`
  - รองรับ `OPENAI_API_KEY` และ alias `OPENROUTER_API_KEY`

- `backend/app/infrastructure/llm_client.py`
  - เพิ่ม branch `openrouter`
  - ส่ง Bearer token
  - ส่ง `HTTP-Referer` และ `X-OpenRouter-Title` เมื่อกำหนด
  - fallback structured output
  - ข้อความ error ชัดเจนสำหรับ 401, 402, 403, 404, 408, 429, 502, 503 และ 529
  - คง `ollama`, `openai_compatible`, `vllm`, `mock`

- `backend/app/api/routes.py`
  - เพิ่ม `POST /api/v1/graph/compile`
  - `/health` แสดง `llm_configured`

- `backend/app/services/pipeline.py`
  - เพิ่ม compile flow ที่ไม่เรียก LLM

- `backend/app/services/finalizer.py`
  - compile ใช้ rule-based repair เท่านั้นและห้าม fallback ไป LLM

- `frontend/modules/application.js`
  - Restore/Undo เรียก compile endpoint

## ไฟล์ deploy/run ที่แก้

- `.env.example`
- `docker-compose.yml`
- `run_windows.bat`
- `run_mock_windows.bat`
- `stop_windows.bat`
- `run_mac_linux.sh`
- `run_mock_mac_linux.sh`
- `smoke_test_windows.ps1`

## API 3 เส้น

1. `POST /api/v1/graph/generate`
2. `POST /api/v1/graph/edit`
3. `POST /api/v1/graph/compile`

## ไฟล์ที่ตัดออก

- `.git/`
- `.DS_Store`
- `__MACOSX/`
- `__pycache__/`
- `.pytest_cache/`
- `node_modules/`
- `.env` จริง
- ZIP และ build artifacts เก่า
