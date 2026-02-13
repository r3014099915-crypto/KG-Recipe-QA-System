from __future__ import annotations

from typing import Dict, Any

from app.config import Settings
from app.llm.client import SiliconFlowLLM
from app.db.neo4j_client import Neo4jClient, Neo4jConfig

from app.nlu.step1_parser import Step1Parser
from app.nlu.step1_prompt import STEP1_PROMPT_TEMPLATE

from app.query.step2_planner import Step2Planner
from app.query.step3_executor import Step3Executor
from app.query.step4_renderer import Step4Renderer
from app.query.graph_service import GraphService


def build_services() -> Dict[str, Any]:
    s = Settings()

    llm = SiliconFlowLLM(
        api_key=s.siliconflow_api_key,
        base_url=s.siliconflow_base_url,
        model=s.siliconflow_model,
        force_json=s.siliconflow_force_json,
    )

    step1 = Step1Parser(llm)
    step2 = Step2Planner()

    neo_cfg = Neo4jConfig(
        uri=s.neo4j_uri,
        user=s.neo4j_user,
        password=s.neo4j_password,
        database=s.neo4j_db,
    )
    neo4j = Neo4jClient(neo_cfg)

    step3 = Step3Executor(neo4j)
    step4 = Step4Renderer()
    graph = GraphService(neo4j)

    return {
        "settings": s,
        "llm": llm,
        "neo4j": neo4j,
        "step1": step1,
        "step2": step2,
        "step3": step3,
        "step4": step4,
        "graph": graph,
        "step1_prompt_template": STEP1_PROMPT_TEMPLATE,
    }
