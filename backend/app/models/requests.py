from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class GenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1)


class EditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    instruction: str = Field(min_length=1)
    current_graph: dict[str, Any]


class CompileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    graph: dict[str, Any]
