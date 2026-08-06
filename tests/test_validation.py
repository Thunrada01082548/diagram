from app.domain.validation import validate_graph


def test_valid_graph():
    graph = {
        "direction": "TD",
        "nodes": [
            {"id": "start", "label": "เริ่ม", "shape": "round"},
            {"id": "check", "label": "ข้อมูลครบ?", "shape": "diamond"},
        ],
        "edges": [{"from": "start", "to": "check", "label": ""}],
    }
    assert validate_graph(graph) == {"valid": True, "errors": []}


def test_duplicate_and_broken_reference_are_reported():
    graph = {
        "direction": "TD",
        "nodes": [
            {"id": "same", "label": "A", "shape": "rect"},
            {"id": "same", "label": "B", "shape": "rect"},
        ],
        "edges": [{"from": "same", "to": "missing", "label": ""}],
    }
    result = validate_graph(graph)
    assert not result["valid"]
    assert any("id 'same' ซ้ำ" in item for item in result["errors"])
    assert any("ไม่พบ node id 'missing'" in item for item in result["errors"])
