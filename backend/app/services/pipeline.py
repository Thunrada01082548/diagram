from __future__ import annotations

import asyncio
import json
from typing import Any

from ..core.config import Settings
from ..domain.validation import validate_graph
from ..infrastructure.llm_client import LLMClient, LLMError
from ..infrastructure.renderer_client import RendererClient, RendererError
from ..jobs.store import JobStore
from .finalizer import GraphFinalizer
from .json_parser import compact_preview, parse_llm_json
from .preprocess import preprocess_text
from .prompts import EDIT_SYSTEM_PROMPT, GENERATION_SYSTEM_PROMPT


class DiagramPipeline:
    def __init__(self, settings: Settings, store: JobStore, renderer: RendererClient):
        self.settings = settings
        self.store = store
        self.renderer = renderer
        self.llm = LLMClient(settings)
        self.llm_semaphore = asyncio.Semaphore(settings.llm_max_concurrent)
        self.finalizer = GraphFinalizer(settings, self.llm, store, self.llm_semaphore)

    async def generate(self, job_id: str, text: str) -> None:
        try:
            prepared = await self._prepare(job_id, text, "กำลังเตรียมข้อความ")
            if prepared is None: return
            result = await self._request_graph(job_id, GENERATION_SYSTEM_PROMPT, prepared, "กำลังสกัด Graph JSON", "ได้รับ Graph JSON จาก LLM")
            if result is not None: await self._finish(job_id, *result)
        except Exception as exc:
            await self.store.set_failed(job_id, f"pipeline ล้มเหลว: {exc}")

    async def edit(self, job_id: str, instruction: str, current_graph: dict[str, Any]) -> None:
        try:
            prepared = await self._prepare(job_id, instruction, "กำลังเตรียมคำสั่งแก้ไข")
            if prepared is None: return
            validation = validate_graph(current_graph)
            if not validation["valid"]:
                message = "Graph JSON ปัจจุบันไม่ valid จึงไม่ส่งเข้า edit LLM"
                await self.store.update_stage(job_id, {"stage": "preprocess", "status": "failed", "message": message, "errors": validation["errors"]})
                await self.store.set_failed(job_id, message, validation["errors"])
                return
            user_prompt = "current_json:\n" + json.dumps(current_graph, ensure_ascii=False, indent=2) + "\n\ninstruction:\n" + prepared
            result = await self._request_graph(job_id, EDIT_SYSTEM_PROMPT, user_prompt, "กำลังแก้ Graph JSON แบบ diff edit", "ได้รับ Graph JSON ฉบับแก้ไข")
            if result is not None: await self._finish(job_id, *result)
        except Exception as exc:
            await self.store.set_failed(job_id, f"pipeline ล้มเหลว: {exc}")


    async def compile(self, job_id: str, graph: dict[str, Any]) -> None:
        """Validate, compile and render an existing Graph JSON without calling an LLM."""
        try:
            await self.store.set_running(job_id)
            await self.store.update_stage(
                job_id,
                {
                    "stage": "preprocess",
                    "status": "success",
                    "message": "รับ Graph JSON สำหรับ compile แล้ว",
                },
            )
            await self.store.update_stage(
                job_id,
                {
                    "stage": "llm",
                    "status": "success",
                    "message": "ข้ามการเรียก LLM สำหรับ compile endpoint",
                },
            )
            finalized = await self.finalizer.finalize(
                job_id,
                graph,
                graph,
                [],
                allow_llm_repair=False,
            )
            if finalized is not None:
                await self._render_result(job_id, *finalized)
        except Exception as exc:
            await self.store.set_failed(job_id, f"pipeline ล้มเหลว: {exc}")

    async def _prepare(self, job_id: str, text: str, message: str) -> str | None:
        await self.store.set_running(job_id)
        await self.store.update_stage(job_id, {"stage": "preprocess", "status": "running", "message": message})
        try:
            prepared = preprocess_text(text, self.settings.max_input_chars)
        except ValueError as exc:
            await self.store.update_stage(job_id, {"stage": "preprocess", "status": "failed", "message": str(exc), "errors": [str(exc)]})
            await self.store.set_failed(job_id, str(exc))
            return None
        await self.store.update_stage(job_id, {"stage": "preprocess", "status": "success", "message": "; ".join(prepared.notes)})
        return prepared.text

    async def _request_graph(self, job_id: str, system_prompt: str, user_prompt: str, running_message: str, success_message: str):
        await self.store.set_queued(job_id, "รอคิว LLM")
        await self.store.update_stage(job_id, {"stage": "llm", "status": "queued", "message": "รอคิว LLM"})
        try:
            async with self.llm_semaphore:
                await self.store.set_running(job_id)
                await self.store.update_stage(job_id, {"stage": "llm", "status": "running", "message": running_message})
                raw = await self.llm.chat_json(system_prompt, user_prompt)
        except LLMError as exc:
            await self.store.update_stage(job_id, {"stage": "llm", "status": "failed", "message": str(exc), "errors": [str(exc)]})
            await self.store.set_failed(job_id, str(exc))
            return None
        candidate, parse_errors = parse_llm_json(raw)
        await self.store.update_stage(job_id, {"stage": "llm", "status": "success", "message": success_message if not parse_errors else "LLM ตอบกลับแล้ว แต่ JSON ยัง parse ไม่ผ่าน", "detail": compact_preview(raw) if parse_errors else None})
        return candidate, raw, parse_errors

    async def _finish(self, job_id: str, candidate: Any, raw: Any, parse_errors: list[str]) -> None:
        finalized = await self.finalizer.finalize(job_id, candidate, raw, parse_errors)
        if finalized is None:
            return
        await self._render_result(job_id, *finalized)

    async def _render_result(self, job_id: str, graph: dict[str, Any], mermaid: str) -> None:
        await self.store.update_stage(job_id, {"stage": "render", "status": "running", "message": "กำลัง render Mermaid เป็น PNG"})
        try:
            png = await self.renderer.render_png(mermaid)
        except RendererError as exc:
            await self.store.update_stage(job_id, {"stage": "render", "status": "failed", "message": str(exc), "errors": [str(exc)]})
            await self.store.set_failed(job_id, str(exc))
            return
        await self.store.set_image(job_id, png)
        await self.store.update_stage(job_id, {"stage": "render", "status": "success", "message": "สร้าง PNG สำเร็จ"})
        await self.store.set_result(job_id, {"graph": graph, "mermaid": mermaid, "image_url": f"/api/v1/jobs/{job_id}/image.png", "meta": {"provider": self.settings.llm_provider, "model": self.settings.llm_model, "node_count": len(graph["nodes"]), "edge_count": len(graph["edges"])}})
