from __future__ import annotations

from copy import deepcopy
from typing import Any

from .validation import VALID_DIRECTIONS, VALID_SHAPES


def rule_based_repair(graph: Any) -> tuple[Any, list[str]]:
    """Repair deterministic, low-risk issues without inventing workflow meaning."""
    actions: list[str] = []
    if not isinstance(graph, dict):
        return graph, ["rule-based repair ใช้ไม่ได้ เพราะ root ไม่ใช่ object"]

    repaired = deepcopy(graph)

    if repaired.get("direction") not in VALID_DIRECTIONS:
        repaired["direction"] = "TD"
        actions.append("กำหนด direction เป็น TD")

    nodes = repaired.get("nodes")
    if not isinstance(nodes, list):
        nodes = []
        repaired["nodes"] = nodes
        actions.append("แทน nodes ที่ไม่ใช่ array ด้วย array ว่าง")

    clean_nodes: list[dict[str, Any]] = []
    used_ids: set[str] = set()

    for index, node in enumerate(nodes):
        if not isinstance(node, dict):
            actions.append(f"ตัด nodes[{index}] เพราะไม่ใช่ object")
            continue

        node_id = node.get("id")
        if not isinstance(node_id, str) or not node_id:
            actions.append(f"ตัด nodes[{index}] เพราะไม่มี id")
            continue

        clean_node = deepcopy(node)
        if node_id in used_ids:
            suffix = 2
            new_id = f"{node_id}_{suffix}"
            while new_id in used_ids:
                suffix += 1
                new_id = f"{node_id}_{suffix}"
            clean_node["id"] = new_id
            actions.append(f"แก้ id ซ้ำ '{node_id}' เป็น '{new_id}'")
            node_id = new_id

        if clean_node.get("shape") not in VALID_SHAPES:
            clean_node["shape"] = "rect"
            actions.append(f"กำหนด shape ของ '{node_id}' เป็น rect")

        used_ids.add(node_id)
        clean_nodes.append(clean_node)

    repaired["nodes"] = clean_nodes

    edges = repaired.get("edges")
    if not isinstance(edges, list):
        edges = []
        actions.append("แทน edges ที่ไม่ใช่ array ด้วย array ว่าง")

    clean_edges: list[dict[str, Any]] = []
    for index, edge in enumerate(edges):
        if not isinstance(edge, dict):
            actions.append(f"ตัด edges[{index}] เพราะไม่ใช่ object")
            continue
        from_id = edge.get("from")
        to_id = edge.get("to")
        if from_id not in used_ids or to_id not in used_ids:
            actions.append(f"ตัด edges[{index}] เพราะอ้างถึง node ที่ไม่มีอยู่จริง")
            continue
        clean_edge = deepcopy(edge)
        if clean_edge.get("label") is None:
            clean_edge["label"] = ""
        clean_edges.append(clean_edge)

    repaired["edges"] = clean_edges

    if not actions:
        actions.append("ไม่พบรายการที่ rule-based repair แก้ได้")
    return repaired, actions
