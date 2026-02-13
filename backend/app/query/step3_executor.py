# app/query/step3_executor.py
from __future__ import annotations

from typing import Any, Dict, List, Union

from app.db.neo4j_client import Neo4jClient
from app.query.step2_schema import Step2Plan


def _unwrap_items(rows: List[Dict[str, Any]]) -> Union[Dict[str, Any], List[Dict[str, Any]], None]:
    """
    你的 Cypher 全都 RETURN { ... } AS item
    所以这里统一把 record["item"] 提出来
    """
    if not rows:
        return None

    # 只要是 detail/attribute/ingredients/steps/efficacy 这种，一般只返回 1 条
    items = [r.get("item") for r in rows if "item" in r]

    # 兼容：某些情况下 record 直接返回字段
    if not items:
        return rows

    # 如果只有一个 item：返回 dict；否则返回 list
    if len(items) == 1:
        return items[0]
    return items


class Step3Executor:
    """
    Step3：执行 Step2Plan 并返回结构化结果（给 API / CLI / UI）
    """

    def __init__(self, neo4j: Neo4jClient) -> None:
        self.neo4j = neo4j

    def execute(self, plan: Step2Plan) -> Dict[str, Any]:
        rows = self.neo4j.run(plan.cypher, plan.params)
        data = _unwrap_items(rows)

        # 统一包装
        return {
            "plan_type": plan.plan_type,
            "view": plan.view,
            "data": data,
            "debug": plan.debug,
        }
