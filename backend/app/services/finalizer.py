from __future__ import annotations

import json
from typing import Any

from ..core.config import Settings
from ..domain.mermaid import graph_to_mermaid
from ..domain.repair import rule_based_repair
from ..domain.validation import validate_graph
from ..infrastructure.llm_client import LLMClient, LLMError
from ..jobs.store import JobStore
from .json_parser import parse_llm_json
from .prompts import REPAIR_SYSTEM_PROMPT


class GraphFinalizer:
    def __init__(self, settings: Settings, llm: LLMClient, store: JobStore, llm_semaphore):
        self.settings = settings
        self.llm = llm
        self.store = store
        self.llm_semaphore = llm_semaphore

    async def finalize(
        self,
        job_id: str,
        candidate: Any,
        raw_candidate: Any,
        parse_errors: list[str],
        *,
        allow_llm_repair: bool = True,
    ) -> tuple[dict[str, Any], str] | None:
        await self.store.update_stage(job_id, {"stage": "validate", "status": "running", "message": "กำลังตรวจ schema และ references"})
        validation = {"valid": False, "errors": parse_errors} if parse_errors else validate_graph(candidate)
        valid_graph = candidate if validation["valid"] else None
        if valid_graph is not None:
            await self.store.update_stage(job_id, {"stage": "validate", "status": "success", "message": "Graph JSON ผ่าน validation"})
            await self.store.update_stage(job_id, {"stage": "repair", "status": "success", "message": "ไม่จำเป็นต้องซ่อม"})
        else:
            valid_graph = await self._repair(
                job_id,
                candidate,
                raw_candidate,
                validation,
                bool(parse_errors),
                allow_llm_repair=allow_llm_repair,
            )
        if valid_graph is None:
            return None
        await self.store.update_stage(job_id, {"stage": "mermaid", "status": "running", "message": "กำลังสร้าง Mermaid แบบ deterministic"})
        try:
            mermaid = graph_to_mermaid(valid_graph)
        except Exception as exc:
            message = f"Mermaid generator ล้มเหลว: {exc}"
            await self.store.update_stage(job_id, {"stage": "mermaid", "status": "failed", "message": message, "errors": [str(exc)]})
            await self.store.set_failed(job_id, message)
            return None
        await self.store.update_stage(job_id, {"stage": "mermaid", "status": "success", "message": "สร้าง Mermaid code สำเร็จ"})
        return valid_graph, mermaid

    async def _repair(
        self,
        job_id: str,
        candidate: Any,
        raw_candidate: Any,
        validation: dict[str, Any],
        prefer_original_errors: bool,
        *,
        allow_llm_repair: bool,
    ) -> dict[str, Any] | None:
        await self.store.update_stage(job_id, {"stage": "validate", "status": "failed", "message": f"พบข้อผิดพลาด {len(validation['errors'])} รายการ", "errors": validation["errors"]})
        await self.store.update_stage(job_id, {"stage": "repair", "status": "running", "message": "กำลังทำ rule-based repair"})
        repaired, actions = rule_based_repair(candidate)
        repaired_validation = validate_graph(repaired)
        if repaired_validation["valid"]:
            await self.store.update_stage(job_id, {"stage": "repair", "status": "success", "message": "rule-based repair สำเร็จ", "actions": actions})
            await self.store.update_stage(job_id, {"stage": "validate", "status": "success", "message": "Graph JSON ผ่าน validation หลัง repair"})
            return repaired
        current_candidate = repaired if isinstance(repaired, dict) else raw_candidate
        current_errors = validation["errors"] if prefer_original_errors else repaired_validation["errors"]
        if not allow_llm_repair:
            message = "Graph JSON ไม่ผ่าน validation หลัง rule-based repair และ compile endpoint จะไม่เรียก LLM"
            await self.store.update_stage(
                job_id,
                {
                    "stage": "repair",
                    "status": "failed",
                    "message": message,
                    "errors": current_errors,
                    "actions": actions,
                },
            )
            await self.store.set_failed(job_id, message, current_errors)
            return None

        for attempt in range(1, self.settings.max_llm_repair_retries + 1):
            await self.store.update_stage(job_id, {"stage": "repair", "status": "running", "message": f"กำลัง LLM repair รอบ {attempt}/{self.settings.max_llm_repair_retries}", "errors": current_errors, "actions": actions})
            repair_raw, llm_error = await self._request_repair(job_id, current_candidate, current_errors)
            if llm_error:
                current_errors = [llm_error]
                continue
            repaired_candidate, parse_errors = parse_llm_json(repair_raw)
            if parse_errors:
                current_candidate, current_errors = repair_raw, parse_errors
                continue
            repaired_candidate, retry_actions = rule_based_repair(repaired_candidate)
            retry_validation = validate_graph(repaired_candidate)
            if retry_validation["valid"]:
                actions.extend(retry_actions)
                await self.store.update_stage(job_id, {"stage": "repair", "status": "success", "message": f"LLM repair สำเร็จในรอบ {attempt}", "actions": actions})
                await self.store.update_stage(job_id, {"stage": "validate", "status": "success", "message": "Graph JSON ผ่าน validation หลัง LLM repair"})
                return repaired_candidate
            current_candidate, current_errors = repaired_candidate, retry_validation["errors"]
        message = "ไม่สามารถซ่อม Graph JSON ภายในจำนวน retry ที่กำหนด"
        await self.store.update_stage(job_id, {"stage": "repair", "status": "failed", "message": message, "errors": current_errors, "actions": actions})
        await self.store.set_failed(job_id, message, current_errors)
        return None

    async def _request_repair(self, job_id: str, candidate: Any, errors: list[str]) -> tuple[str, str | None]:
        candidate_text = candidate if isinstance(candidate, str) else json.dumps(candidate, ensure_ascii=False, indent=2, default=repr)
        prompt = "candidate:\n" + candidate_text + "\n\nvalidation_errors:\n" + json.dumps(errors, ensure_ascii=False, indent=2)
        try:
            await self.store.set_queued(job_id, "รอคิว LLM repair")
            async with self.llm_semaphore:
                await self.store.set_running(job_id)
                return await self.llm.chat_json(REPAIR_SYSTEM_PROMPT, prompt), None
        except LLMError as exc:
            return "", str(exc)
