from app.domain.mermaid import graph_to_mermaid


def test_deterministic_mermaid_and_escape():
    graph = {
        "direction": "LR",
        "nodes": [
            {"id": "start", "label": 'เริ่ม "งาน"', "shape": "round"},
            {"id": "check", "label": "ผ่านไหม?", "shape": "diamond"},
        ],
        "edges": [{"from": "start", "to": "check", "label": "ใช่|ไม่ใช่"}],
    }
    first = graph_to_mermaid(graph)
    second = graph_to_mermaid(graph)
    assert first == second
    assert "flowchart LR" in first
    assert "&quot;งาน&quot;" in first
    assert "&#124;" in first
