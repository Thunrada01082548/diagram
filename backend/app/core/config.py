from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

OPENROUTER_DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_DEFAULT_MODEL = "qwen/qwen3-8b"

# รองรับทั้งการรันจาก source tree และภายใน Docker container
#
# Source tree:
#   <project>/backend/app/core/config.py
#   <project>/frontend
#
# Docker image:
#   /app/app/core/config.py
#   /app/frontend
BACKEND_ROOT = Path(__file__).resolve().parents[2]
SOURCE_PROJECT_ROOT = BACKEND_ROOT.parent

if (SOURCE_PROJECT_ROOT / "frontend").is_dir():
    PROJECT_ROOT = SOURCE_PROJECT_ROOT
else:
    PROJECT_ROOT = BACKEND_ROOT

FRONTEND_DIR = PROJECT_ROOT / "frontend"

# .env อาจอยู่ที่ project root ตอนรัน local หรือถูกส่งผ่าน environment ใน Docker
load_dotenv(PROJECT_ROOT / ".env")


def _int_env(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        value = default
    return max(minimum, min(maximum, value))


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    llm_provider: str = os.getenv("LLM_PROVIDER", "openrouter").strip().lower()
    llm_model: str = os.getenv("LLM_MODEL", OPENROUTER_DEFAULT_MODEL).strip()
    llm_temperature: float = _float_env("LLM_TEMPERATURE", 0.05)
    llm_timeout_seconds: int = _int_env("LLM_TIMEOUT_SECONDS", 180, 10, 900)
    max_llm_repair_retries: int = _int_env("MAX_LLM_REPAIR_RETRIES", 2, 0, 2)
    max_input_chars: int = _int_env("MAX_INPUT_CHARS", 20000, 500, 100000)
    llm_max_concurrent: int = _int_env("LLM_MAX_CONCURRENT", 3, 1, 32)
    renderer_url: str = os.getenv("RENDERER_URL", "http://127.0.0.1:3000").rstrip("/")
    renderer_timeout_seconds: int = _int_env("RENDERER_TIMEOUT_SECONDS", 60, 5, 300)

    # Provider หลัก: OpenRouter ผ่าน OpenAI-compatible chat completions
    openrouter_base_url: str = os.getenv(
        "OPENROUTER_BASE_URL", OPENROUTER_DEFAULT_BASE_URL
    ).rstrip("/")
    openrouter_site_url: str = os.getenv("OPENROUTER_SITE_URL", "").strip()
    openrouter_app_name: str = os.getenv(
        "OPENROUTER_APP_NAME", "Text-2-Diagram"
    ).strip()

    openai_base_url: str = os.getenv(
        "OPENAI_BASE_URL",
        os.getenv("OPENROUTER_BASE_URL", OPENROUTER_DEFAULT_BASE_URL),
    ).rstrip("/")
    openai_api_key: str = os.getenv(
        "OPENAI_API_KEY", os.getenv("OPENROUTER_API_KEY", "")
    ).strip()
    structured_output_mode: str = os.getenv(
        "STRUCTURED_OUTPUT_MODE", "auto"
    ).strip().lower()

    # ทางเลือก local: Ollama
    ollama_base_url: str = os.getenv(
        "OLLAMA_BASE_URL", "http://127.0.0.1:11434"
    ).rstrip("/")

    host: str = os.getenv("APP_HOST", "127.0.0.1")
    port: int = _int_env("APP_PORT", 8000, 1, 65535)


settings = Settings()
