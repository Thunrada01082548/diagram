from __future__ import annotations

import sys
import urllib.error
import urllib.request
from pathlib import Path

VERSION = "11.16.0"
URL = f"https://cdn.jsdelivr.net/npm/mermaid@{VERSION}/dist/mermaid.esm.min.mjs"
ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "frontend" / "vendor" / "mermaid.esm.min.mjs"


def main() -> int:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    if TARGET.exists() and TARGET.stat().st_size > 20_000:
        print(f"Mermaid {VERSION} พร้อมใช้งานแล้ว: {TARGET}")
        return 0

    print(f"กำลังดาวน์โหลด Mermaid {VERSION}...")
    try:
        request = urllib.request.Request(URL, headers={"User-Agent": "text-to-diagram-setup/1.0"})
        with urllib.request.urlopen(request, timeout=60) as response:
            content = response.read()
        if len(content) < 20_000:
            raise RuntimeError("ไฟล์ Mermaid ที่ดาวน์โหลดมีขนาดผิดปกติ")
        TARGET.write_bytes(content)
        print(f"บันทึก Mermaid แล้ว: {TARGET}")
        return 0
    except (urllib.error.URLError, TimeoutError, RuntimeError) as exc:
        print(f"คำเตือน: ดาวน์โหลด Mermaid แบบ local ไม่สำเร็จ: {exc}")
        print("หน้าเว็บจะ fallback ไปใช้ CDN อัตโนมัติเมื่อเปิดใช้งาน")
        return 0


if __name__ == "__main__":
    sys.exit(main())
