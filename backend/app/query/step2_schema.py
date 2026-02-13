# app/query/step2_schema.py
from __future__ import annotations

from typing import Any, Dict, Literal, Optional
from pydantic import BaseModel, Field


PlanType = Literal[
    "DETAIL",
    "SEARCH",
    "BY_INGREDIENTS",
    "BY_EFFICACY",
    "ATTRIBUTE",
    "INGREDIENTS",
    "STEPS",
    "EFFICACY",
]


class Step2Plan(BaseModel):
    """
    Step2 输出：可直接拿去 Neo4j 执行的 Cypher + 参数
    """
    plan_type: PlanType
    cypher: str
    params: Dict[str, Any] = Field(default_factory=dict)

    # 给前端/上层的提示：结果类型
    view: Literal["list", "detail", "steps", "ingredients", "attribute", "efficacy"] = "list"

    # 可选：调试用
    debug: Dict[str, Any] = Field(default_factory=dict)
