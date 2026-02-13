# app/nlu/step1_schema.py
from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field

Intent = Literal[
    "RECIPE_DETAIL",
    "RECIPE_SEARCH",
    "RECIPE_BY_INGREDIENTS",
    "RECIPE_ATTRIBUTE",
    "RECIPE_INGREDIENTS",
    "RECIPE_STEPS",
    "RECIPE_BY_EFFICACY",
    "RECIPE_EFFICACY",
]

AskField = Literal[
    "taste",
    "duration",
    "difficulty",
    "craft",
    "ingredients",
    "steps",
    "efficacy",
    "cuisine",
]


class Step1Parse(BaseModel):
    intent: Intent
    recipe_name: Optional[str] = None

    include_ingredients: List[str] = Field(default_factory=list)
    exclude_ingredients: List[str] = Field(default_factory=list)

    taste: List[str] = Field(default_factory=list)
    taste_neg: List[str] = Field(default_factory=list)

    craft: List[str] = Field(default_factory=list)
    difficulty: List[str] = Field(default_factory=list)

    # 新增功效槽位
    efficacy: List[str] = Field(default_factory=list)

    # 新增菜系槽位
    cuisine: List[str] = Field(default_factory=list)

    time_minutes: Optional[int] = None
    time_op: Optional[Literal["<=", ">=", "="]] = None

    ask_field: Optional[AskField] = None
    step_index: Optional[int] = None

    limit: int = 10
