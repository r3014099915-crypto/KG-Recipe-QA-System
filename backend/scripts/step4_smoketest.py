# scripts/step4_smoketest.py
import os
from dataclasses import dataclass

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


QUESTIONS = [
    "鱼香肉丝怎么做？",
    "鱼香肉丝的口味是什么？",
    "鱼香肉丝是什么菜系？",
    "鱼香肉丝有什么功效？",
    "红烧肉需要什么食材？",
    "10分钟以内、清淡的菜推荐几个。",
    "想吃驱寒暖身的菜，有推荐吗？",
    "粤菜里不辣的菜推荐几个。",
]


def _make_cfg() -> Neo4jCfg:
    """
    你可以在 PowerShell 里先设环境变量，例如：
    $env:NEO4J_URI="bolt://localhost:7687"
    $env:NEO4J_USER="neo4j"
    $env:NEO4J_PASSWORD="xxxx"
    $env:NEO4J_DB="neo4j"
    """
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "thisisneo4j")
    db = os.getenv("NEO4J_DB", "neo4j")
    return Neo4jCfg(uri=uri, user=user, password=password, database=db)


def main():
    llm = SiliconFlowLLM()
    step1 = Step1Parser(llm)
    step2 = Step2Planner()

    cfg = _make_cfg()
    neo4j = Neo4jClient(cfg)  # ✅ 修复：必须传 cfg
    step3 = Step3Executor(neo4j)

    step4 = Step4Renderer()
    graph = GraphService(neo4j)

    for i, q in enumerate(QUESTIONS, 1):
        prompt = STEP1_PROMPT_TEMPLATE.format(q=q)
        p1 = step1.parse(q, prompt)
        plan = step2.build(p1)
        res3 = step3.execute(plan)
        res4 = step4.render(res3)

        print("=" * 100)
        print(f"{i}. {q}")
        print("[Step1]", p1.model_dump())
        print("[Step2Plan]", plan.model_dump())
        print("[Step3Result]", res3)
        print("[Step4Response]", res4.model_dump())

        # 额外：演示生成图谱 HTML（只对“单菜谱”类结果尝试）
        if res4.recipe_id:
            html_str = graph.build_recipe_subgraph_html(res4.recipe_id, depth=2, limit=150)
            print(f"[GraphHTML] length={len(html_str)} (可在 API 中直接返回给前端)")

    neo4j.close()


if __name__ == "__main__":
    main()
