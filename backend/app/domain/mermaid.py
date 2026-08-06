from __future__ import annotations

from typing import Any


def _escape_common(value: Any) -> str:
    text = "" if value is None else str(value)
    text = " ".join(text.replace("\r", " ").replace("\n", " ").split())
    return (
        text.replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _escape_edge(value: Any) -> str:
    return _escape_common(value).replace("|", "&#124;")


def graph_to_mermaid(graph: dict[str, Any]) -> str:
    lines = [f"flowchart {graph['direction']}"]

    for node in graph["nodes"]:
        node_id = node["id"]
        label = _escape_common(node["label"])
        shape = node["shape"]
        if shape == "round":
            lines.append(f'    {node_id}("{label}")')
        elif shape == "diamond":
            lines.append(f'    {node_id}{{"{label}"}}')
        else:
            lines.append(f'    {node_id}["{label}"]')

    for edge in graph["edges"]:
        from_id = edge["from"]
        to_id = edge["to"]
        label = _escape_edge(edge.get("label", ""))
        lines.append(
            f"    {from_id} -->|{label}| {to_id}" if label else f"    {from_id} --> {to_id}"
        )

    return "\n".join(lines)
