import json

import httpx
import pytest

from app.core.config import Settings
from app.infrastructure.llm_client import LLMClient, LLMError


def install_mock_transport(monkeypatch, handler):
    real_async_client = httpx.AsyncClient
    transport = httpx.MockTransport(handler)

    def factory(*args, **kwargs):
        kwargs["transport"] = transport
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", factory)


@pytest.mark.asyncio
async def test_openrouter_uses_expected_url_headers_and_schema(monkeypatch):
    captured = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        captured["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            request=request,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"direction":"TD","nodes":[],"edges":[]}'
                        }
                    }
                ]
            },
        )

    install_mock_transport(monkeypatch, handler)
    settings = Settings(
        llm_provider="openrouter",
        llm_model="qwen/qwen3-8b",
        openai_base_url="https://openrouter.ai/api/v1",
        openai_api_key="test-key",
        openrouter_site_url="https://example.com",
        openrouter_app_name="Text-2-Diagram Test",
        structured_output_mode="auto",
    )

    result = await LLMClient(settings).chat_json("system", "user")

    assert json.loads(result)["direction"] == "TD"
    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["headers"]["authorization"] == "Bearer test-key"
    assert captured["headers"]["http-referer"] == "https://example.com"
    assert captured["headers"]["x-openrouter-title"] == "Text-2-Diagram Test"
    assert captured["payload"]["model"] == "qwen/qwen3-8b"
    assert captured["payload"]["response_format"]["type"] == "json_schema"


@pytest.mark.asyncio
async def test_openrouter_missing_key_fails_before_network():
    settings = Settings(
        llm_provider="openrouter",
        openai_api_key="",
    )

    with pytest.raises(LLMError, match="OPENAI_API_KEY"):
        await LLMClient(settings).chat_json("system", "user")


@pytest.mark.asyncio
async def test_openrouter_401_has_clear_auth_message(monkeypatch):
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401,
            request=request,
            json={"error": {"code": 401, "message": "Invalid API key"}},
        )

    install_mock_transport(monkeypatch, handler)
    settings = Settings(
        llm_provider="openrouter",
        openai_api_key="wrong-key",
    )

    with pytest.raises(LLMError, match="ยืนยันตัวตนไม่สำเร็จ"):
        await LLMClient(settings).chat_json("system", "user")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "message", "expected"),
    [
        (402, "Insufficient credits", "เครดิตไม่เพียงพอ"),
        (429, "Too many requests", "rate limit"),
    ],
)
async def test_openrouter_common_errors_are_readable(
    monkeypatch, status_code, message, expected
):
    async def handler(request: httpx.Request) -> httpx.Response:
        headers = {"Retry-After": "30"} if status_code == 429 else {}
        return httpx.Response(
            status_code,
            request=request,
            headers=headers,
            json={"error": {"code": status_code, "message": message}},
        )

    install_mock_transport(monkeypatch, handler)
    settings = Settings(llm_provider="openrouter", openai_api_key="test-key")

    with pytest.raises(LLMError, match=expected):
        await LLMClient(settings).chat_json("system", "user")


@pytest.mark.asyncio
async def test_openrouter_auto_falls_back_to_json_object(monkeypatch):
    payloads = []

    async def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        payloads.append(payload)
        if len(payloads) == 1:
            return httpx.Response(
                400,
                request=request,
                json={"error": {"code": 400, "message": "json_schema unsupported"}},
            )
        return httpx.Response(
            200,
            request=request,
            json={"choices": [{"message": {"content": '{"direction":"TD","nodes":[],"edges":[]}'}}]},
        )

    install_mock_transport(monkeypatch, handler)
    settings = Settings(
        llm_provider="openrouter",
        openai_api_key="test-key",
        structured_output_mode="auto",
    )

    await LLMClient(settings).chat_json("system", "user")

    assert payloads[0]["response_format"]["type"] == "json_schema"
    assert payloads[1]["response_format"]["type"] == "json_object"
