from app.domain.repair import rule_based_repair
from app.domain.validation import validate_graph


def test_rule_repair_direction_duplicate_and_broken_edge():
    graph = {
        "direction": "DOWN",
        "nodes": [
            {"id": "task", "label": "งานหนึ่ง", "shape": "rect"},
            {"id": "task", "label": "งานสอง", "shape": "unknown"},
            {"label": "ไม่มี id", "shape": "rect"},
        ],
        "edges": [
            {"from": "task", "to": "task", "label": "ต่อ"},
            {"from": "task", "to": "missing", "label": "เสีย"},
        ],
    }
    repaired, actions = rule_based_repair(graph)
    assert repaired["direction"] == "TD"
    assert [node["id"] for node in repaired["nodes"]] == ["task", "task_2"]
    assert repaired["nodes"][1]["shape"] == "rect"
    assert len(repaired["edges"]) == 1
    assert actions
    assert validate_graph(repaired)["valid"]
