from __future__ import annotations

import json
from typing import Any


def parse_llm_json(raw: Any) -> tuple[Any | None, list[str]]:
    if isinstance(raw, dict):
        return raw, []
    if not isinstance(raw, str):
        return None, [f"LLM output ต้องเป็น string หรือ object แต่ได้ {type(raw).__name__}"]

    text = _strip_markdown_fence(raw.strip())
    candidates = _json_candidates(text)

    errors: list[str] = []
    for candidate in candidates:
        try:
            return json.loads(candidate), []
        except json.JSONDecodeError as exc:
            errors.append(f"JSON parse error บรรทัด {exc.lineno} คอลัมน์ {exc.colno}: {exc.msg}")
    return None, errors[:2]


def compact_preview(raw: Any, limit: int = 500) -> str:
    if isinstance(raw, str):
        text = raw
    else:
        try:
            text = json.dumps(raw, ensure_ascii=False)
        except TypeError:
            text = repr(raw)
    text = text.replace("\n", " ")
    return text if len(text) <= limit else text[:limit] + "…"


def _strip_markdown_fence(text: str) -> str:
    if not text.startswith("```"):
        return text
    lines = text.splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()


def _json_candidates(text: str) -> list[str]:
    candidates = [text]
    first = text.find("{")
    last = text.rfind("}")
    if first >= 0 and last > first:
        sliced = text[first : last + 1]
        if sliced != text:
            candidates.append(sliced)
    return candidates
