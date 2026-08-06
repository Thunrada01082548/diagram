# ผลการตรวจสอบแพ็กเกจ

วันที่จัดทำ: 6 สิงหาคม 2026

## การทดสอบที่ดำเนินการแล้ว

- Python syntax compile: ผ่าน
- JavaScript syntax (`renderer` และ `frontend/modules`): ผ่าน
- `docker-compose.yml` YAML parse: ผ่าน
- Unit/API tests: **14 passed**
- Windows batch scripts (`run_windows.bat`, `run_mock_windows.bat`, `stop_windows.bat`): ASCII + CRLF, ไม่มีข้อความ Unicode ที่ CMD อาจตีความผิด
- Windows PowerShell smoke test: ASCII + CRLF เพื่อลดปัญหา Windows PowerShell 5.1/PSReadLine
- ตรวจ API `generate`, `edit`, `compile` ด้วย FastAPI TestClient และ mock renderer: ผ่าน
- ตรวจว่า compile ทำงานได้โดยไม่มี OpenRouter API key: ผ่าน
- ตรวจ OpenRouter URL, Authorization header, optional attribution headers และ JSON schema payload: ผ่านด้วย mock transport
- ตรวจ error path 401, 402 และ 429: ผ่าน
- ตรวจ fallback `json_schema` → `json_object`: ผ่าน
- ตรวจ concurrent jobs 10 jobs: ผ่าน

## สิ่งที่ไม่ได้รันในสภาพแวดล้อมจัดทำแพ็กเกจ

- ไม่ได้ build Docker image จริง เนื่องจากสภาพแวดล้อมจัดทำไม่มี Docker Engine
- ไม่ได้ยิง OpenRouter จริง เนื่องจากไม่ได้รับ API key ของผู้ใช้

ผู้ใช้สามารถทดสอบ end-to-end บน Windows ได้ด้วย:

```powershell
.\run_windows.bat
powershell -ExecutionPolicy Bypass -File .\smoke_test_windows.ps1
```

สคริปต์ smoke test จะสร้าง `compile.png`, `generate.png`, `edit.png` และผล JSON ในโฟลเดอร์ `test_outputs` พร้อมตรวจว่า API ทั้ง 3 เส้นมีอยู่จริง
