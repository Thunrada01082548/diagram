import asyncio
import time

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

PNG = b"\x89PNG\r\n\x1a\nmock-png"


class FakeRenderer:
    async def render_png(self, mermaid: str) -> bytes:
        await asyncio.sleep(0.01)
        assert mermaid.startswith("flowchart")
        return PNG


def wait_finished(client: TestClient, job_id: str, timeout: float = 3.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = client.get(f"/api/v1/jobs/{job_id}/status")
        assert status.status_code == 200
        data = status.json()
        if data["state"] in {"succeeded", "failed"}:
            return data
        time.sleep(0.01)
    raise AssertionError("job timeout")


def test_job_lifecycle_and_png():
    app = create_app(
        Settings(llm_provider="mock", llm_model="mock-test"),
        renderer_client=FakeRenderer(),
    )
    with TestClient(app) as client:
        created = client.post("/api/v1/graph/generate", json={"text": "เริ่ม ทำงาน จบ"})
        assert created.status_code == 202
        job_id = created.json()["job_id"]

        early = client.get(f"/api/v1/jobs/{job_id}/result")
        assert early.status_code in {200, 409}

        status_data = wait_finished(client, job_id)
        assert status_data["state"] == "succeeded"
        assert {s["stage"] for s in status_data["stages"]} == {
            "preprocess", "llm", "validate", "repair", "mermaid", "render"
        }

        result = client.get(f"/api/v1/jobs/{job_id}/result")
        assert result.status_code == 200
        assert result.json()["meta"]["node_count"] == 3
        assert result.json()["image_url"].endswith("/image.png")

        image = client.get(f"/api/v1/jobs/{job_id}/image.png")
        assert image.status_code == 200
        assert image.headers["content-type"] == "image/png"
        assert image.content == PNG


def test_ten_concurrent_jobs_finish():
    app = create_app(
        Settings(llm_provider="mock", llm_model="mock-test", llm_max_concurrent=3),
        renderer_client=FakeRenderer(),
    )
    with TestClient(app) as client:
        job_ids = [
            client.post("/api/v1/graph/generate", json={"text": f"workflow {i}"}).json()["job_id"]
            for i in range(10)
        ]
        states = [wait_finished(client, job_id)["state"] for job_id in job_ids]
        assert states == ["succeeded"] * 10


def test_generate_edit_compile_endpoints_all_finish():
    app = create_app(
        Settings(llm_provider="mock", llm_model="mock-test"),
        renderer_client=FakeRenderer(),
    )
    base_graph = {
        "direction": "TD",
        "nodes": [
            {"id": "start", "label": "เริ่มต้น", "shape": "round"},
            {"id": "finish", "label": "สิ้นสุด", "shape": "round"},
        ],
        "edges": [{"from": "start", "to": "finish", "label": ""}],
    }

    with TestClient(app) as client:
        requests = [
            client.post("/api/v1/graph/generate", json={"text": "เริ่ม ทำงาน จบ"}),
            client.post(
                "/api/v1/graph/edit",
                json={"instruction": "เปลี่ยนชื่อขั้นตอน", "current_graph": base_graph},
            ),
            client.post("/api/v1/graph/compile", json={"graph": base_graph}),
        ]

        assert [response.status_code for response in requests] == [202, 202, 202]
        for response in requests:
            job_id = response.json()["job_id"]
            assert wait_finished(client, job_id)["state"] == "succeeded"
            assert client.get(f"/api/v1/jobs/{job_id}/result").status_code == 200
            assert client.get(f"/api/v1/jobs/{job_id}/image.png").content == PNG


def test_compile_does_not_require_llm_credentials():
    app = create_app(
        Settings(llm_provider="openrouter", openai_api_key=""),
        renderer_client=FakeRenderer(),
    )
    graph = {
        "direction": "TD",
        "nodes": [{"id": "start", "label": "เริ่มต้น", "shape": "round"}],
        "edges": [],
    }

    with TestClient(app) as client:
        created = client.post("/api/v1/graph/compile", json={"graph": graph})
        assert created.status_code == 202
        status_data = wait_finished(client, created.json()["job_id"])
        assert status_data["state"] == "succeeded"
        llm_stage = next(stage for stage in status_data["stages"] if stage["stage"] == "llm")
        assert llm_stage["status"] == "success"
        assert "ข้ามการเรียก LLM" in llm_stage["message"]
