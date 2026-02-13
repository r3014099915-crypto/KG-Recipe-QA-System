# scripts/step3_smoketest.py
from __future__ import annotations

import json

from app.llm.client import SiliconFlowLLM
from app.nlu.step1_prompt import STEP1_PROMPT_TEMPLATE
from app.nlu.step1_parser import Step1Parser
from app.query.step2_planner import Step2Planner

from app.db.neo4j_client import Neo4jClient, Neo4jConfig
from app.query.step3_executor import Step3Executor


QUESTIONS = [
    "鱼香肉丝怎么做？",
    "鱼香肉丝的口味是什么？",
    "鱼香肉丝是什么菜系？",
    "鱼香肉丝有什么功效？",
    "红烧肉需要什么食材？",
    "10分钟以内、清淡的菜推荐几个。",
    "我只有鸡蛋和番茄，能做什么？",
    "想吃驱寒暖身的菜，有推荐吗？",
    "粤菜里不辣的菜推荐几个。",
    "不要葱蒜的菜有哪些？",
]


def main():
    # ===== Step1/Step2 =====
    llm = SiliconFlowLLM()
    step1 = Step1Parser(llm)
    step2 = Step2Planner()

    # ===== Neo4j =====
    cfg = Neo4jConfig(
        uri="bolt://localhost:7687",
        user="neo4j",
        password="thisisneo4j",
        database=None,
    )
    neo4j = Neo4jClient(cfg)
    step3 = Step3Executor(neo4j)

    try:
        for i, q in enumerate(QUESTIONS, 1):
            prompt = STEP1_PROMPT_TEMPLATE.format(q=q)
            p1 = step1.parse(q, prompt)
            plan = step2.build(p1)

            print("=" * 100)
            print(f"{i}. {q}")
            print("[Step1]")
            print(p1.model_dump())
            print("\n[Step2Plan]")
            print(plan.model_dump())

            res = step3.execute(plan)
            print("\n[Step3Result]")
            print(json.dumps(res, ensure_ascii=False, indent=2))

    finally:
        neo4j.close()


if __name__ == "__main__":
    main()
