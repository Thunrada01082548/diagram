from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass
class PreprocessResult:
    text: str
    notes: list[str]


CONTROL_CHARS = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]")
MULTI_SPACES = re.compile(r"[ \t]+")
MANY_BLANK_LINES = re.compile(r"\n{3,}")


def preprocess_text(value: str, max_chars: int) -> PreprocessResult:
    if not isinstance(value, str):
        raise ValueError("ข้อมูลต้องเป็นข้อความ")

    notes: list[str] = []
    text = unicodedata.normalize("NFC", value)
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    cleaned = CONTROL_CHARS.sub("", text)
    if cleaned != text:
        notes.append("ลบ control character ที่ไม่ปลอดภัย")
    text = cleaned

    lines = [MULTI_SPACES.sub(" ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = MANY_BLANK_LINES.sub("\n\n", text).strip()

    if not text:
        raise ValueError("ไม่พบข้อความหลัง preprocessing")
    if len(text) > max_chars:
        raise ValueError(f"ข้อความยาวเกินกำหนด {max_chars:,} ตัวอักษร")

    if not notes:
        notes.append("ข้อความอยู่ในรูปแบบพร้อมใช้งาน")
    return PreprocessResult(text=text, notes=notes)
