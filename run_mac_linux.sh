#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if ! command -v docker >/dev/null 2>&1; then
  echo "ไม่พบ Docker กรุณาติดตั้ง Docker Desktop/Engine ก่อน"
  exit 1
fi

if ! docker info >/dev/null 2>&1; then
  echo "Docker Engine ยังไม่พร้อม"
  exit 1
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo "สร้าง .env แล้ว กรุณาใส่ OPENAI_API_KEY จาก OpenRouter และรันใหม่"
  exit 1
fi

provider="$(grep -E '^LLM_PROVIDER=' .env | tail -1 | cut -d= -f2- | tr -d '\r' || true)"
key="$(grep -E '^OPENAI_API_KEY=' .env | tail -1 | cut -d= -f2- | tr -d '\r' || true)"
provider="${provider:-openrouter}"

if [ "$provider" = "openrouter" ] && [[ ! "$key" =~ ^sk-or- ]]; then
  echo "OPENAI_API_KEY ใน .env ยังไม่ถูกต้อง"
  exit 1
fi

docker compose up --build -d

echo "กำลังรอ Health API..."
for _ in $(seq 1 60); do
  if curl -fsS http://localhost:8000/health >/dev/null 2>&1; then
    echo "พร้อมใช้งาน: http://localhost:8000"
    echo "ทดสอบ API: ดู README_DOCKER_API_TH.md"
    exit 0
  fi
  sleep 2
done

docker compose logs --tail 160 api renderer
exit 1
