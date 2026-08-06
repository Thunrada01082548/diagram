from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse, Response

from ..core.config import FRONTEND_DIR, Settings
from ..jobs.store import JobStore
from ..models.requests import CompileRequest, EditRequest, GenerateRequest
from ..services.pipeline import DiagramPipeline


def create_router(settings: Settings, pipeline: DiagramPipeline, store: JobStore) -> APIRouter:
    router = APIRouter()

    @router.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "index.html")

    @router.get("/health")
    async def health() -> dict:
        return {
            "status": "ok",
            "provider": settings.llm_provider,
            "model": settings.llm_model,
            "max_llm_repair_retries": settings.max_llm_repair_retries,
            "llm_max_concurrent": settings.llm_max_concurrent,
            "renderer_url": settings.renderer_url,
            "llm_configured": (
                settings.llm_provider != "openrouter"
                or bool(settings.openai_api_key)
            ),
        }

    @router.post("/api/v1/graph/generate", status_code=status.HTTP_202_ACCEPTED)
    async def generate(payload: GenerateRequest) -> dict[str, str]:
        job_id = await store.create()
        asyncio.create_task(pipeline.generate(job_id, payload.text))
        return {"job_id": job_id}

    @router.post("/api/v1/graph/edit", status_code=status.HTTP_202_ACCEPTED)
    async def edit(payload: EditRequest) -> dict[str, str]:
        job_id = await store.create()
        asyncio.create_task(pipeline.edit(job_id, payload.instruction, payload.current_graph))
        return {"job_id": job_id}

    @router.post("/api/v1/graph/compile", status_code=status.HTTP_202_ACCEPTED)
    async def compile_graph(payload: CompileRequest) -> dict[str, str]:
        job_id = await store.create()
        asyncio.create_task(pipeline.compile(job_id, payload.graph))
        return {"job_id": job_id}

    @router.get("/api/v1/jobs/{job_id}/status")
    async def job_status(job_id: str) -> dict:
        data = await store.get_status(job_id)
        if data is None:
            raise HTTPException(status_code=404, detail="ไม่พบ job_id")
        return data

    @router.get("/api/v1/jobs/{job_id}/result")
    async def job_result(job_id: str) -> dict:
        state = await store.get_status(job_id)
        if state is None:
            raise HTTPException(status_code=404, detail="ไม่พบ job_id")
        if state["state"] not in {"succeeded", "failed"}:
            raise HTTPException(status_code=409, detail="job ยังประมวลผลไม่เสร็จ")
        if state["state"] == "failed":
            return {"job_id": job_id, "state": "failed", "error": state.get("error")}
        result = await store.get_result(job_id)
        if result is None:
            raise HTTPException(status_code=500, detail="job สำเร็จแต่ไม่พบผลลัพธ์")
        return result

    @router.get("/api/v1/jobs/{job_id}/image.png")
    async def job_image(job_id: str) -> Response:
        state = await store.get_status(job_id)
        if state is None:
            raise HTTPException(status_code=404, detail="ไม่พบ job_id")
        image = await store.get_image(job_id)
        if image is None:
            if state["state"] not in {"succeeded", "failed"}:
                raise HTTPException(status_code=409, detail="รูปภาพยังไม่พร้อม")
            raise HTTPException(status_code=404, detail="job นี้ไม่มีรูปภาพ")
        return Response(content=image, media_type="image/png")

    return router
