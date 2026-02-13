# app/api/router_qa.py
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Request, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from app.query.step4_schema import Step4Response


router = APIRouter(prefix="/api", tags=["qa"])


class QARequest(BaseModel):
    q: str = Field(..., description="用户自然语言问题")


def _norm_key(s: str) -> str:
    # 你的数据里常出现 “秘 制红烧肉 / 驱寒暖 身 / 葱 爆羊肉”
    return (s or "").strip().replace(" ", "")


@router.post("/qa", response_model=Step4Response)
def qa(req: QARequest, request: Request) -> Step4Response:
    """
    P1 -> P2：
    输入自然语言问题，返回 Step4Response（前端可直接渲染）。
    """
    svcs = request.app.state.svcs
    step1 = svcs["step1"]
    step2 = svcs["step2"]
    step3 = svcs["step3"]
    step4 = svcs["step4"]
    tpl = svcs["step1_prompt_template"]

    q = req.q.strip()
    prompt = tpl.format(q=q)

    p1 = step1.parse(q, prompt)
    plan = step2.build(p1)
    res3 = step3.execute(plan)
    res4 = step4.render(res3)
    return res4


@router.get("/recipe/{recipe_key}/detail", response_model=Step4Response)
def recipe_detail(recipe_key: str, request: Request) -> Step4Response:
    """
    P3：
    不走 LLM，直接根据 recipe_key 查详情（稳定、快、可复用）。
    """
    svcs = request.app.state.svcs
    step2 = svcs["step2"]
    step3 = svcs["step3"]
    step4 = svcs["step4"]

    key = _norm_key(recipe_key)

    # 复用 Step2Planner 的 detail 逻辑：构造一个“伪 Step1Parse”
    # 只用到 recipe_name + intent
    from app.nlu.step1_schema import Step1Parse  # 避免循环引用放这里

    p = Step1Parse(
        intent="RECIPE_DETAIL",
        recipe_name=key,
        include_ingredients=[],
        exclude_ingredients=[],
        taste=[],
        taste_neg=[],
        craft=[],
        difficulty=[],
        efficacy=[],
        cuisine=[],
        time_minutes=None,
        time_op=None,
        ask_field=None,
        step_index=None,
        limit=10,
    )

    plan = step2.build(p)
    res3 = step3.execute(plan)
    res4 = step4.render(res3)
    return res4


@router.get("/recipe/{recipe_key}/graph", response_class=HTMLResponse)
def recipe_graph(
    recipe_key: str,
    request: Request,
    depth: int = Query(2, ge=1, le=5),
    limit: int = Query(150, ge=10, le=500),
) -> HTMLResponse:
    """
    P4：
    返回 PyVis 生成的 HTML，前端 iframe 直接嵌。
    """
    svcs = request.app.state.svcs
    graph = svcs["graph"]

    key = _norm_key(recipe_key)
    html_str = graph.build_recipe_subgraph_html(key, depth=depth, limit=limit)
    return HTMLResponse(content=html_str)
