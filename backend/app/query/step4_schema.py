# app/query/step4_schema.py
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

View = Literal["detail", "attribute", "ingredients", "steps", "efficacy", "list", "error"]


class Action(BaseModel):
    label: str
    type: Literal["route", "url"] = "route"
    target: str


class Step4Response(BaseModel):
    view: View
    title: str
    summary: str = ""
    data: Any = None
    actions: List[Action] = Field(default_factory=list)
    debug: Dict[str, Any] = Field(default_factory=dict)
    recipe_id: Optional[str] = None
    recipe_name: Optional[str] = None
