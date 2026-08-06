from __future__ import annotations

import json
from typing import Any

import httpx

from ..core.config import Settings
from ..domain.schema import GRAPH_JSON_SCHEMA


class LLMError(RuntimeError):
    pass


class LLMClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def chat_json(self, system_prompt: str, user_prompt: str) -> str:
        provider = self.settings.llm_provider
        if provider == "openrouter":
            return await self._openrouter_chat(system_prompt, user_prompt)
        if provider == "ollama":
            return await self._ollama_chat(system_prompt, user_prompt)
        if provider in {"openai", "openai_compatible", "vllm"}:
            return await self._openai_compatible_chat(system_prompt, user_prompt)
        if provider == "mock":
            return self._mock_chat(system_prompt, user_prompt)
        raise LLMError(
            f"LLM_PROVIDER '{provider}' ไม่รองรับ ใช้ openrouter, ollama, "
            "openai_compatible, vllm หรือ mock"
        )

    async def _ollama_chat(self, system_prompt: str, user_prompt: str) -> str:
        url = f"{self.settings.ollama_base_url}/api/chat"
        payload: dict[str, Any] = {
            "model": self.settings.llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "format": GRAPH_JSON_SCHEMA,
            "options": {"temperature": self.settings.llm_temperature},
            "think": False,
        }
        timeout = httpx.Timeout(self.settings.llm_timeout_seconds)
        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                response = await client.post(url, json=payload)
                if response.status_code == 400 and "think" in payload:
                    payload.pop("think", None)
                    response = await client.post(url, json=payload)
                response.raise_for_status()
            except httpx.ConnectError as exc:
                raise LLMError(
                    f"เชื่อมต่อ Ollama ไม่ได้ที่ {self.settings.ollama_base_url}; "
                    "ตรวจสอบว่า ollama serve ทำงานอยู่"
                ) from exc
            except httpx.TimeoutException as exc:
                raise LLMError(
                    f"Ollama ตอบเกิน {self.settings.llm_timeout_seconds} วินาที"
                ) from exc
            except httpx.HTTPStatusError as exc:
                detail = self._response_detail(exc.response)
                raise LLMError(
                    f"Ollama HTTP {exc.response.status_code}: {detail}"
                ) from exc

        data = response.json()
        content = data.get("message", {}).get("content")
        if not isinstance(content, str) or not content.strip():
            raise LLMError("Ollama ไม่คืน message.content ที่ใช้งานได้")
        return content

    async def _openrouter_chat(self, system_prompt: str, user_prompt: str) -> str:
        if not self.settings.openai_api_key:
            raise LLMError(
                "ยังไม่ได้ตั้ง OPENAI_API_KEY สำหรับ OpenRouter; "
                "สร้าง API key แล้วใส่ค่าในไฟล์ .env"
            )

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.settings.openai_api_key}",
        }
        if self.settings.openrouter_site_url:
            headers["HTTP-Referer"] = self.settings.openrouter_site_url
        if self.settings.openrouter_app_name:
            headers["X-OpenRouter-Title"] = self.settings.openrouter_app_name

        return await self._openai_style_chat(
            system_prompt,
            user_prompt,
            base_url=(
                self.settings.openai_base_url
                or self.settings.openrouter_base_url
            ),
            headers=headers,
            provider_name="OpenRouter",
            modes=self._openrouter_structured_modes(),
            compatibility_statuses={400, 422},
        )

    async def _openai_compatible_chat(self, system_prompt: str, user_prompt: str) -> str:
        headers = {"Content-Type": "application/json"}
        if self.settings.openai_api_key:
            headers["Authorization"] = f"Bearer {self.settings.openai_api_key}"

        return await self._openai_style_chat(
            system_prompt,
            user_prompt,
            base_url=self.settings.openai_base_url,
            headers=headers,
            provider_name="OpenAI-compatible API",
            modes=self._structured_modes(),
            compatibility_statuses={400, 404, 422},
        )

    async def _openai_style_chat(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        base_url: str,
        headers: dict[str, str],
        provider_name: str,
        modes: list[str],
        compatibility_statuses: set[int],
    ) -> str:
        url = f"{base_url.rstrip('/')}/chat/completions"
        base_payload: dict[str, Any] = {
            "model": self.settings.llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.settings.llm_temperature,
            "stream": False,
        }

        timeout = httpx.Timeout(self.settings.llm_timeout_seconds)
        last_response: httpx.Response | None = None
        last_mode = "none"
        async with httpx.AsyncClient(timeout=timeout) as client:
            for mode in modes:
                last_mode = mode
                payload = dict(base_payload)
                self._apply_structured_mode(payload, mode)
                try:
                    response = await client.post(url, headers=headers, json=payload)
                except httpx.ConnectError as exc:
                    raise LLMError(
                        f"เชื่อมต่อ {provider_name} ไม่ได้ที่ {base_url}"
                    ) from exc
                except httpx.TimeoutException as exc:
                    raise LLMError(
                        f"{provider_name} ตอบเกิน "
                        f"{self.settings.llm_timeout_seconds} วินาที"
                    ) from exc

                if response.is_success:
                    return self._extract_chat_content(response, provider_name)

                last_response = response
                if response.status_code not in compatibility_statuses:
                    break

        if last_response is None:
            raise LLMError(f"{provider_name} ใช้งานไม่สำเร็จโดยไม่พบ response")
        raise LLMError(
            self._http_error_message(provider_name, last_response, last_mode)
        )

    @staticmethod
    def _extract_chat_content(response: httpx.Response, provider_name: str) -> str:
        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMError(
                f"{provider_name} response ไม่มี choices[0].message.content"
            ) from exc

        if isinstance(content, list):
            content = "".join(
                part.get("text", "")
                for part in content
                if isinstance(part, dict) and isinstance(part.get("text"), str)
            )
        if not isinstance(content, str) or not content.strip():
            raise LLMError(f"{provider_name} คืน content ว่าง")
        return content

    def _http_error_message(
        self,
        provider_name: str,
        response: httpx.Response,
        mode: str,
    ) -> str:
        status = response.status_code
        detail = self._response_detail(response)
        suffix = f" รายละเอียด: {detail}" if detail else ""

        if provider_name == "OpenRouter":
            if status == 401:
                return "OpenRouter ยืนยันตัวตนไม่สำเร็จ: OPENAI_API_KEY ไม่ถูกต้องหรือถูกยกเลิก" + suffix
            if status == 402:
                return "OpenRouter เครดิตไม่เพียงพอ กรุณาเติมเครดิตหรือตรวจวงเงินของ API key" + suffix
            if status == 403:
                return "OpenRouter ปฏิเสธคำขอ: key ไม่มีสิทธิ์ โมเดลถูกจำกัด หรือคำขอถูก guardrail บล็อก" + suffix
            if status == 404:
                return f"OpenRouter ไม่พบโมเดล '{self.settings.llm_model}' หรือ endpoint ที่ร้องขอ" + suffix
            if status == 408:
                return "OpenRouter ใช้เวลาประมวลผลเกินกำหนด" + suffix
            if status == 429:
                retry_after = response.headers.get("Retry-After")
                wait_text = f" ลองใหม่หลังประมาณ {retry_after} วินาที" if retry_after else ""
                return "OpenRouter ถูกจำกัดอัตราการเรียก (rate limit)." + wait_text + suffix
            if status in {502, 503, 529}:
                return "OpenRouter หรือผู้ให้บริการโมเดลไม่พร้อมใช้งานชั่วคราว กรุณาลองใหม่" + suffix

        return (
            f"{provider_name} ใช้งานไม่สำเร็จ (mode={mode}, HTTP {status})"
            + suffix
        )

    @staticmethod
    def _response_detail(response: httpx.Response) -> str:
        try:
            data = response.json()
        except ValueError:
            return response.text.strip()[:700]

        error = data.get("error") if isinstance(data, dict) else None
        if isinstance(error, dict):
            message = error.get("message")
            if isinstance(message, str):
                return message[:700]
        if isinstance(error, str):
            return error[:700]
        return json.dumps(data, ensure_ascii=False)[:700]

    def _openrouter_structured_modes(self) -> list[str]:
        mode = self.settings.structured_output_mode
        if mode == "auto":
            # OpenRouter รองรับ OpenAI-style response_format; หาก endpoint ของโมเดล
            # ไม่รองรับ json_schema ให้ fallback เป็น json_object และ plain JSON prompt
            return ["json_schema", "json_object", "none"]
        return [mode]

    def _structured_modes(self) -> list[str]:
        mode = self.settings.structured_output_mode
        if mode == "auto":
            return ["json_schema", "structured_outputs", "guided_json", "json_object", "none"]
        return [mode]

    @staticmethod
    def _apply_structured_mode(payload: dict[str, Any], mode: str) -> None:
        if mode == "json_schema":
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "workflow_graph",
                    "strict": True,
                    "schema": GRAPH_JSON_SCHEMA,
                },
            }
        elif mode == "structured_outputs":
            payload["structured_outputs"] = {"json": GRAPH_JSON_SCHEMA}
        elif mode == "guided_json":
            payload["guided_json"] = GRAPH_JSON_SCHEMA
        elif mode == "json_object":
            payload["response_format"] = {"type": "json_object"}
        elif mode == "none":
            return
        else:
            raise LLMError(
                "STRUCTURED_OUTPUT_MODE ต้องเป็น auto, json_schema, "
                "structured_outputs, guided_json, json_object หรือ none"
            )

    def _mock_chat(self, system_prompt: str, user_prompt: str) -> str:
        # ใช้เฉพาะ smoke test โดยไม่ต้องติดตั้งโมเดลจริง
        if "current_json:" in user_prompt:
            current_text = user_prompt.split("current_json:", 1)[1].split(
                "instruction:", 1
            )[0].strip()
            try:
                current = json.loads(current_text)
            except json.JSONDecodeError:
                current = {
                    "direction": "TD",
                    "nodes": [{"id": "start", "label": "เริ่มต้น", "shape": "round"}],
                    "edges": [],
                }
            return json.dumps(current, ensure_ascii=False)

        graph = {
            "direction": "TD",
            "nodes": [
                {"id": "start", "label": "เริ่มต้น", "shape": "round"},
                {"id": "process", "label": "ดำเนินการ", "shape": "rect"},
                {"id": "finish", "label": "สิ้นสุด", "shape": "round"},
            ],
            "edges": [
                {"from": "start", "to": "process", "label": ""},
                {"from": "process", "to": "finish", "label": ""},
            ],
        }
        return json.dumps(graph, ensure_ascii=False)
