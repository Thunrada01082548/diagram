from __future__ import annotations

import httpx


class RendererError(RuntimeError):
    pass


class RendererClient:
    def __init__(self, base_url: str, timeout_seconds: int = 60):
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    async def render_png(self, mermaid: str) -> bytes:
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(self.timeout_seconds)) as client:
                response = await client.post(f"{self.base_url}/render", json={"mermaid": mermaid})
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise RendererError(f"renderer service ใช้งานไม่สำเร็จ: {exc}") from exc
        if response.headers.get("content-type", "").split(";", 1)[0] != "image/png":
            raise RendererError("renderer ไม่ได้คืน content-type image/png")
        if not response.content:
            raise RendererError("renderer คืน PNG ว่าง")
        return response.content
