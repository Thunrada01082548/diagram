#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
export LLM_PROVIDER=mock
export LLM_MODEL=mock-test
export OPENAI_API_KEY=
docker compose up --build -d
echo "Mock mode: http://localhost:8000"
