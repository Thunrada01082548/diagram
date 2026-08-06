from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

STAGES = ("preprocess", "llm", "validate", "repair", "mermaid", "render")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobStore(ABC):
    """Storage boundary. A Redis implementation can replace this without changing routes."""

    @abstractmethod
    async def create(self) -> str: ...

    @abstractmethod
    async def update_stage(self, job_id: str, stage_event: dict[str, Any]) -> None: ...

    @abstractmethod
    async def set_queued(self, job_id: str, message: str | None = None) -> None: ...

    @abstractmethod
    async def set_running(self, job_id: str) -> None: ...

    @abstractmethod
    async def set_result(self, job_id: str, result: dict[str, Any]) -> None: ...

    @abstractmethod
    async def set_image(self, job_id: str, png_bytes: bytes) -> None: ...

    @abstractmethod
    async def set_failed(self, job_id: str, error: str, errors: list[str] | None = None) -> None: ...

    @abstractmethod
    async def get_status(self, job_id: str) -> dict[str, Any] | None: ...

    @abstractmethod
    async def get_result(self, job_id: str) -> dict[str, Any] | None: ...

    @abstractmethod
    async def get_image(self, job_id: str) -> bytes | None: ...


class InMemoryJobStore(JobStore):
    """Single-process store for one API container. Use Redis before scaling API replicas."""

    def __init__(self) -> None:
        self._jobs: dict[str, dict[str, Any]] = {}
        self._lock = asyncio.Lock()

    async def create(self) -> str:
        job_id = str(uuid4())
        async with self._lock:
            self._jobs[job_id] = {
                "job_id": job_id,
                "state": "queued",
                "current_stage": None,
                "stages": [],
                "result": None,
                "image": None,
                "error": None,
                "created_at": _now(),
                "updated_at": _now(),
            }
        return job_id

    async def update_stage(self, job_id: str, stage_event: dict[str, Any]) -> None:
        async with self._lock:
            job = self._jobs[job_id]
            stage = stage_event["stage"]
            if stage not in STAGES:
                raise ValueError(f"unknown stage: {stage}")
            normalized = {
                "stage": stage,
                "status": stage_event.get("status", "running"),
                "message": stage_event.get("message", ""),
                "errors": list(stage_event.get("errors") or []),
            }
            for key in ("actions", "detail"):
                if stage_event.get(key) is not None:
                    normalized[key] = stage_event[key]
            existing = next((i for i, item in enumerate(job["stages"]) if item["stage"] == stage), None)
            if existing is None:
                job["stages"].append(normalized)
            else:
                job["stages"][existing] = normalized
            job["current_stage"] = stage
            job["updated_at"] = _now()

    async def set_queued(self, job_id: str, message: str | None = None) -> None:
        async with self._lock:
            job = self._jobs[job_id]
            job["state"] = "queued"
            if message:
                job["queue_message"] = message
            job["updated_at"] = _now()

    async def set_running(self, job_id: str) -> None:
        async with self._lock:
            self._jobs[job_id]["state"] = "running"
            self._jobs[job_id]["updated_at"] = _now()

    async def set_result(self, job_id: str, result: dict[str, Any]) -> None:
        async with self._lock:
            job = self._jobs[job_id]
            job["result"] = deepcopy(result)
            job["state"] = "succeeded"
            job["updated_at"] = _now()

    async def set_image(self, job_id: str, png_bytes: bytes) -> None:
        async with self._lock:
            self._jobs[job_id]["image"] = bytes(png_bytes)
            self._jobs[job_id]["updated_at"] = _now()

    async def set_failed(self, job_id: str, error: str, errors: list[str] | None = None) -> None:
        async with self._lock:
            job = self._jobs[job_id]
            job["state"] = "failed"
            job["error"] = {"message": error, "errors": errors or [error]}
            job["updated_at"] = _now()

    async def get_status(self, job_id: str) -> dict[str, Any] | None:
        async with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            return deepcopy({k: v for k, v in job.items() if k not in {"result", "image"}})

    async def get_result(self, job_id: str) -> dict[str, Any] | None:
        async with self._lock:
            job = self._jobs.get(job_id)
            return deepcopy(job["result"]) if job and job["result"] is not None else None

    async def get_image(self, job_id: str) -> bytes | None:
        async with self._lock:
            job = self._jobs.get(job_id)
            return bytes(job["image"]) if job and job["image"] is not None else None
