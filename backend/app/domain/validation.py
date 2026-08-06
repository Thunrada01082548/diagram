from __future__ import annotations

import re
from typing import Any

ID_PATTERN = re.compile(r"^[A-Za-z0-9_]+$")
VALID_DIRECTIONS = {"TD", "LR"}
VALID_SHAPES = {"rect", "round", "diamond"}


def validate_graph(graph: Any) -> dict[str, Any]:
    errors: list[str] = []

    if not isinstance(graph, dict):
        return {"valid": False, "errors": ["root: ต้องเป็น object"]}

    direction = graph.get("direction")
    if direction not in VALID_DIRECTIONS:
        errors.append("direction: ต้องเป็น 'TD' หรือ 'LR'")

    nodes = graph.get("nodes")
    edges = graph.get("edges")

    if not isinstance(nodes, list):
        errors.append("nodes: ต้องเป็น array")
        nodes = []
    if not isinstance(edges, list):
        errors.append("edges: ต้องเป็น array")
        edges = []

    seen_ids: set[str] = set()
    valid_node_ids: set[str] = set()

    for index, node in enumerate(nodes):
        path = f"nodes[{index}]"
        if not isinstance(node, dict):
            errors.append(f"{path}: ต้องเป็น object")
            continue

        node_id = node.get("id")
        label = node.get("label")
        shape = node.get("shape")

        if not isinstance(node_id, str) or not node_id:
            errors.append(f"{path}.id: ต้องเป็น string ที่ไม่ว่าง")
        else:
            if not ID_PATTERN.fullmatch(node_id):
                errors.append(f"{path}.id: '{node_id}' ใช้ได้เฉพาะตัวอักษร ตัวเลข และ underscore")
            if node_id in seen_ids:
                errors.append(f"{path}.id: id '{node_id}' ซ้ำ")
            else:
                seen_ids.add(node_id)
                valid_node_ids.add(node_id)

        if not isinstance(label, str) or not label.strip():
            errors.append(f"{path}.label: ต้องเป็น string ที่ไม่ว่าง")

        if shape not in VALID_SHAPES:
            errors.append(f"{path}.shape: ต้องเป็น rect, round หรือ diamond")

    for index, edge in enumerate(edges):
        path = f"edges[{index}]"
        if not isinstance(edge, dict):
            errors.append(f"{path}: ต้องเป็น object")
            continue

        from_id = edge.get("from")
        to_id = edge.get("to")
        label = edge.get("label", "")

        if not isinstance(from_id, str) or not from_id:
            errors.append(f"{path}.from: ต้องเป็น node id ที่ไม่ว่าง")
        elif from_id not in valid_node_ids:
            errors.append(f"{path}.from: ไม่พบ node id '{from_id}'")

        if not isinstance(to_id, str) or not to_id:
            errors.append(f"{path}.to: ต้องเป็น node id ที่ไม่ว่าง")
        elif to_id not in valid_node_ids:
            errors.append(f"{path}.to: ไม่พบ node id '{to_id}'")

        if label is not None and not isinstance(label, str):
            errors.append(f"{path}.label: ต้องเป็น string หรือไม่ระบุ")

    return {"valid": not errors, "errors": errors}
