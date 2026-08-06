from __future__ import annotations

GRAPH_JSON_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "required": ["direction", "nodes", "edges"],
    "properties": {
        "direction": {"type": "string", "enum": ["TD", "LR"]},
        "nodes": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["id", "label", "shape"],
                "properties": {
                    "id": {
                        "type": "string",
                        "pattern": "^[A-Za-z0-9_]+$",
                        "minLength": 1,
                    },
                    "label": {"type": "string"},
                    "shape": {
                        "type": "string",
                        "enum": ["rect", "round", "diamond"],
                    },
                },
            },
        },
        "edges": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["from", "to"],
                "properties": {
                    "from": {"type": "string", "minLength": 1},
                    "to": {"type": "string", "minLength": 1},
                    "label": {"type": "string"},
                },
            },
        },
    },
}
