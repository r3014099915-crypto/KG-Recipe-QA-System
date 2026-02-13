# scripts/step2_smoketest.py
from app.llm.client import SiliconFlowLLM
from app.nlu.step1_prompt import STEP1_PROMPT_TEMPLATE
from app.nlu.step1_parser import Step1Parser
from app.query.step2_planner import Step2Planner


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
    llm = SiliconFlowLLM()
    step1 = Step1Parser(llm)
    step2 = Step2Planner()

    for i, q in enumerate(QUESTIONS, 1):
        prompt = STEP1_PROMPT_TEMPLATE.format(q=q)

        print("=" * 100)
        print(f"{i}. {q}")

        p1 = step1.parse(q, prompt)
        print("[Step1Parse]")
        print(p1.model_dump())

        plan = step2.build(p1)
        print("\n[Step2Plan]")
        print(plan.model_dump())

        print("\n[Cypher]")
        print(plan.cypher.strip())
        print("\n[Params]")
        print(plan.params)


if __name__ == "__main__":
    main()
