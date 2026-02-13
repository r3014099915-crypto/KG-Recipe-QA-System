# app/api/services.py
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict

from app.llm.client import SiliconFlowLLM
from app.nlu.step1_prompt import STEP1_PROMPT_TEMPLATE
from app.nlu.step1_parser import Step1Parser
from app.query.step2_planner import Step2Planner
from app.query.step3_executor import Step3Executor
from app.query.step4_renderer import Step4Renderer
from app.query.graph_service import GraphService
from app.db.neo4j_client import Neo4jClient


@dataclass
class Neo4jCfg:
    uri: str
    user: str
    password: str
    database: str = "neo4j"


def _make_cfg() -> Neo4jCfg:
    """
    PowerShell 示例：
    $env:NEO4J_URI="bolt://localhost:7687"
    $env:NEO4J_USER="neo4j"
    $env:NEO4J_PASSWORD="thisisneo4j"
    $env:NEO4J_DB="neo4j"
    """
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "thisisneo4j")
    db = os.getenv("NEO4J_DB", "neo4j")
    return Neo4jCfg(uri=uri, user=user, password=password, database=db)


def create_services() -> Dict[str, Any]:
    llm = SiliconFlowLLM()
    step1 = Step1Parser(llm)
    step2 = Step2Planner()

    cfg = _make_cfg()
    neo4j = Neo4jClient(cfg)  # ✅ 你之前踩过坑：必须传 cfg
    step3 = Step3Executor(neo4j)

    step4 = Step4Renderer()
    graph = GraphService(neo4j)

    return {
        "llm": llm,
        "step1": step1,
        "step2": step2,
        "step3": step3,
        "step4": step4,
        "graph": graph,
        "neo4j": neo4j,
        "step1_prompt_template": STEP1_PROMPT_TEMPLATE,
    }


def close_services(svcs: Dict[str, Any]) -> None:
    neo4j = svcs.get("neo4j")
    if neo4j:
        neo4j.close()
