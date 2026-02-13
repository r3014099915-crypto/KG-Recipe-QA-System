# app/query/step2_planner.py
from __future__ import annotations

from typing import Dict, List

from app.nlu.step1_schema import Step1Parse
from app.query.step2_schema import Step2Plan


# 你的 Duration 节点是离散枚举（十分钟/半小时/一小时...）
# Step1 给的是分钟数，这里映射到 Duration.name
def minutes_to_duration_names(minutes: int) -> List[str]:
    # 你给的集合：十分钟、廿分钟、半小时、三刻钟、一小时、数小时、一天、数天
    # 按“<= / >= / =” 逻辑，Step2 做成候选集合（SEARCH 用 ANY 匹配 durNames）
    mapping = [
        (10, "十分钟"),
        (20, "廿分钟"),
        (30, "半小时"),
        (45, "三刻钟"),
        (60, "一小时"),
        (180, "数小时"),
        (1440, "一天"),
        (2880, "数天"),
    ]

    # 找最接近的档位（简单策略）
    def nearest(m: int) -> str:
        best = min(mapping, key=lambda x: abs(x[0] - m))
        return best[1]

    return [nearest(minutes)]


class Step2Planner:
    def build(self, p: Step1Parse) -> Step2Plan:
        intent = p.intent

        if intent == "RECIPE_DETAIL":
            return self._detail(p)

        if intent == "RECIPE_ATTRIBUTE":
            return self._attribute(p)

        if intent == "RECIPE_INGREDIENTS":
            return self._ingredients(p)

        if intent == "RECIPE_STEPS":
            return self._steps(p)

        if intent == "RECIPE_EFFICACY":
            return self._efficacy(p)

        if intent == "RECIPE_BY_INGREDIENTS":
            return self._by_ingredients(p)

        if intent == "RECIPE_BY_EFFICACY":
            return self._by_efficacy(p)

        # 默认筛选找菜
        return self._search(p)

    # ========= 各 plan =========

    def plan_detail(self, recipe_name: str) -> Step2Plan:
        """
        给前端“查看详情”按钮用：不走 step1/llm，直接按菜名或 id 查详情
        """
        p = Step1Parse(
            intent="RECIPE_DETAIL",
            recipe_name=recipe_name,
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
        return self._detail(p)


    def _detail(self, p: Step1Parse) -> Step2Plan:
        cypher = """
        MATCH (r:Recipe)
        WHERE r.name = $recipe_name OR r.display_name = $recipe_name OR r.normalized_name = $recipe_name
        OPTIONAL MATCH (r)-[:BELONGS_TO]->(cu:Cuisine)
        OPTIONAL MATCH (r)-[:HAS_TASTE]->(t:Taste)
        OPTIONAL MATCH (r)-[:HAS_DURATION]->(du:Duration)
        OPTIONAL MATCH (r)-[:HAS_CRAFT]->(cr:Craft)
        OPTIONAL MATCH (r)-[:HAS_DIFFICULTY]->(di:Difficulty)
        OPTIONAL MATCH (r)-[:HAS_EFFICACY]->(ef:Efficacy)

        OPTIONAL MATCH (r)-[m:USES_MAIN_INGREDIENT]->(mi:Ingredient)
        OPTIONAL MATCH (r)-[a:USES_AUXILIARY_INGREDIENT]->(ai:Ingredient)

        OPTIONAL MATCH (r)-[hs:HAS_STEP]->(s:Step)

        WITH r,
             collect(DISTINCT cu.name) AS cuisines,
             collect(DISTINCT t.name) AS tastes,
             collect(DISTINCT du.name) AS durations,
             collect(DISTINCT cr.name) AS crafts,
             collect(DISTINCT di.name) AS difficulties,
             collect(DISTINCT ef.name) AS efficacies,
             collect(DISTINCT {name: mi.name, amount: m.amount, unit: m.unit}) AS main_ingredients,
             collect(DISTINCT {name: ai.name, amount: a.amount, unit: a.unit}) AS aux_ingredients,
             collect(DISTINCT {order: s.step_number, content: s.content}) AS steps

        RETURN {
          id: r.id,
          name: r.display_name,
          image_path: r.image_path,
          cuisines: cuisines,
          tastes: tastes,
          durations: durations,
          crafts: crafts,
          difficulties: difficulties,
          efficacies: efficacies,
          main_ingredients: main_ingredients,
          auxiliary_ingredients: aux_ingredients,
          steps: steps
        } AS item
        """
        return Step2Plan(
            plan_type="DETAIL",
            cypher=cypher,
            params={"recipe_name": p.recipe_name},
            view="detail",
            debug={"intent": p.intent},
        )

    def _attribute(self, p: Step1Parse) -> Step2Plan:
        ask = p.ask_field  # taste/duration/difficulty/craft/efficacy/cuisine

        if ask == "taste":
            cypher = """
            MATCH (r:Recipe)
            WHERE r.name = $recipe_name OR r.display_name = $recipe_name OR r.normalized_name = $recipe_name
            OPTIONAL MATCH (r)-[:HAS_TASTE]->(t:Taste)
            WITH r, collect(DISTINCT t.name) AS vals
            RETURN {name: r.display_name, ask_field: $ask_field, value: vals} AS item
            """
        elif ask == "duration":
            cypher = """
            MATCH (r:Recipe)
            WHERE r.name = $recipe_name OR r.display_name = $recipe_name OR r.normalized_name = $recipe_name
            OPTIONAL MATCH (r)-[:HAS_DURATION]->(d:Duration)
            WITH r, collect(DISTINCT d.name) AS vals
            RETURN {name: r.display_name, ask_field: $ask_field, value: vals} AS item
            """
        elif ask == "difficulty":
            cypher = """
            MATCH (r:Recipe)
            WHERE r.name = $recipe_name OR r.display_name = $recipe_name OR r.normalized_name = $recipe_name
            OPTIONAL MATCH (r)-[:HAS_DIFFICULTY]->(d:Difficulty)
            WITH r, collect(DISTINCT d.name) AS vals
            RETURN {name: r.display_name, ask_field: $ask_field, value: vals} AS item
            """
        elif ask == "craft":
            cypher = """
            MATCH (r:Recipe)
            WHERE r.name = $recipe_name OR r.display_name = $recipe_name OR r.normalized_name = $recipe_name
            OPTIONAL MATCH (r)-[:HAS_CRAFT]->(c:Craft)
            WITH r, collect(DISTINCT c.name) AS vals
            RETURN {name: r.display_name, ask_field: $ask_field, value: vals} AS item
            """
        elif ask == "efficacy":
            cypher = """
            MATCH (r:Recipe)
            WHERE r.name = $recipe_name OR r.display_name = $recipe_name OR r.normalized_name = $recipe_name
            OPTIONAL MATCH (r)-[:HAS_EFFICACY]->(e:Efficacy)
            WITH r, collect(DISTINCT e.name) AS vals
            RETURN {name: r.display_name, ask_field: $ask_field, value: vals} AS item
            """
        elif ask == "cuisine":
            cypher = """
            MATCH (r:Recipe)
            WHERE r.name = $recipe_name OR r.display_name = $recipe_name OR r.normalized_name = $recipe_name
            OPTIONAL MATCH (r)-[:BELONGS_TO]->(c:Cuisine)
            WITH r, collect(DISTINCT c.name) AS vals
            RETURN {name: r.display_name, ask_field: $ask_field, value: vals} AS item
            """
        else:
            # 兜底：直接 detail
            return self._detail(p)

        return Step2Plan(
            plan_type="ATTRIBUTE",
            cypher=cypher,
            params={"recipe_name": p.recipe_name, "ask_field": ask},
            view="attribute",
            debug={"intent": p.intent, "ask_field": ask},
        )

    def _ingredients(self, p: Step1Parse) -> Step2Plan:
        cypher = """
        MATCH (r:Recipe)
        WHERE r.name = $recipe_name OR r.display_name = $recipe_name OR r.normalized_name = $recipe_name
        OPTIONAL MATCH (r)-[m:USES_MAIN_INGREDIENT]->(mi:Ingredient)
        OPTIONAL MATCH (r)-[a:USES_AUXILIARY_INGREDIENT]->(ai:Ingredient)
        WITH r,
             collect(DISTINCT {name: mi.name, amount: m.amount, unit: m.unit}) AS main,
             collect(DISTINCT {name: ai.name, amount: a.amount, unit: a.unit}) AS auxiliary
        RETURN {name: r.display_name, main: main, auxiliary: auxiliary} AS item
        """
        return Step2Plan(
            plan_type="INGREDIENTS",
            cypher=cypher,
            params={"recipe_name": p.recipe_name},
            view="ingredients",
            debug={"intent": p.intent},
        )

    def _steps(self, p: Step1Parse) -> Step2Plan:
        if p.step_index:
            cypher = """
            MATCH (r:Recipe)
            WHERE r.name = $recipe_name OR r.display_name = $recipe_name OR r.normalized_name = $recipe_name
            OPTIONAL MATCH (r)-[:HAS_STEP]->(s:Step)
            WHERE s.step_number = $step_index
            WITH r, collect(DISTINCT {order: s.step_number, content: s.content}) AS steps
            RETURN {name: r.display_name, step_index: $step_index, steps: steps} AS item
            """
            params = {"recipe_name": p.recipe_name, "step_index": p.step_index}
        else:
            cypher = """
            MATCH (r:Recipe)
            WHERE r.name = $recipe_name OR r.display_name = $recipe_name OR r.normalized_name = $recipe_name
            OPTIONAL MATCH (r)-[:HAS_STEP]->(s:Step)
            WITH r, collect(DISTINCT {order: s.step_number, content: s.content}) AS steps
            RETURN {name: r.display_name, steps: steps} AS item
            """
            params = {"recipe_name": p.recipe_name}

        return Step2Plan(
            plan_type="STEPS",
            cypher=cypher,
            params=params,
            view="steps",
            debug={"intent": p.intent},
        )

    def _efficacy(self, p: Step1Parse) -> Step2Plan:
        cypher = """
        MATCH (r:Recipe)
        WHERE r.name = $recipe_name OR r.display_name = $recipe_name OR r.normalized_name = $recipe_name
        OPTIONAL MATCH (r)-[:HAS_EFFICACY]->(e:Efficacy)
        WITH r, collect(DISTINCT e.name) AS efficacies
        RETURN {name: r.display_name, efficacies: efficacies} AS item
        """
        return Step2Plan(
            plan_type="EFFICACY",
            cypher=cypher,
            params={"recipe_name": p.recipe_name},
            view="efficacy",
            debug={"intent": p.intent},
        )

    def _search(self, p: Step1Parse) -> Step2Plan:
        duration_names: List[str] = []
        if isinstance(p.time_minutes, int):
            duration_names = minutes_to_duration_names(p.time_minutes)

        where_parts: List[str] = []

        if p.include_ingredients:
            where_parts.append("ALL(x IN $include_ingredients WHERE x IN ingNames)")
        if p.exclude_ingredients:
            where_parts.append("NONE(x IN $exclude_ingredients WHERE x IN ingNames)")

        if p.taste:
            where_parts.append("ALL(x IN $taste WHERE x IN tasteNames)")
        if p.taste_neg:
            where_parts.append("NONE(neg IN $taste_neg WHERE ANY(tn IN tasteNames WHERE tn CONTAINS neg))")

        if p.craft:
            where_parts.append("ALL(x IN $craft WHERE x IN craftNames)")
        if p.difficulty:
            where_parts.append("ALL(x IN $difficulty WHERE x IN diffNames)")

        if p.efficacy:
            where_parts.append("ALL(x IN $efficacy WHERE x IN effNames)")
        if p.cuisine:
            where_parts.append("ALL(x IN $cuisine WHERE x IN cuisineNames)")

        if duration_names:
            # 你现有写法：ANY(x IN $duration_names WHERE x IN durNames)
            where_parts.append("ANY(x IN $duration_names WHERE x IN durNames)")

        where_clause = " AND ".join(where_parts) if where_parts else "true"

        cypher = f"""
        MATCH (r:Recipe)
        OPTIONAL MATCH (r)-[:USES_MAIN_INGREDIENT|:USES_AUXILIARY_INGREDIENT]->(i:Ingredient)
        OPTIONAL MATCH (r)-[:HAS_TASTE]->(t:Taste)
        OPTIONAL MATCH (r)-[:HAS_CRAFT]->(cr:Craft)
        OPTIONAL MATCH (r)-[:HAS_DIFFICULTY]->(di:Difficulty)
        OPTIONAL MATCH (r)-[:HAS_DURATION]->(du:Duration)
        OPTIONAL MATCH (r)-[:HAS_EFFICACY]->(ef:Efficacy)
        OPTIONAL MATCH (r)-[:BELONGS_TO]->(cu:Cuisine)

        WITH r,
             collect(DISTINCT i.name) AS ingNames,
             collect(DISTINCT t.name) AS tasteNames,
             collect(DISTINCT cr.name) AS craftNames,
             collect(DISTINCT di.name) AS diffNames,
             collect(DISTINCT du.name) AS durNames,
             collect(DISTINCT ef.name) AS effNames,
             collect(DISTINCT cu.name) AS cuisineNames

        WHERE {where_clause}

        RETURN {{
          id: r.id,
          name: r.display_name,
          image_path: r.image_path
        }} AS item
        LIMIT $limit
        """

        params: Dict[str, object] = {
            "include_ingredients": p.include_ingredients,
            "exclude_ingredients": p.exclude_ingredients,
            "taste": p.taste,
            "taste_neg": p.taste_neg,
            "craft": p.craft,
            "difficulty": p.difficulty,
            "efficacy": p.efficacy,
            "cuisine": p.cuisine,
            "duration_names": duration_names,
            "limit": p.limit,
        }

        return Step2Plan(
            plan_type="SEARCH",
            cypher=cypher,
            params=params,
            view="list",
            debug={"intent": p.intent},
        )

    def _by_ingredients(self, p: Step1Parse) -> Step2Plan:
        cypher = """
        MATCH (r:Recipe)
        OPTIONAL MATCH (r)-[:USES_MAIN_INGREDIENT|:USES_AUXILIARY_INGREDIENT]->(i:Ingredient)
        WITH r, collect(DISTINCT i.name) AS ingNames
        WHERE ALL(x IN $include_ingredients WHERE x IN ingNames)

        WITH r, ingNames,
             [x IN $have WHERE x IN ingNames] AS hit,
             [x IN ingNames WHERE NOT x IN $have] AS missing

        WITH r, hit, missing,
             CASE WHEN size(ingNames) = 0 THEN 0.0
                  ELSE toFloat(size(hit)) / toFloat(size(ingNames)) END AS coverage

        RETURN {
          id: r.id,
          name: r.display_name,
          image_path: r.image_path,
          coverage: coverage,
          hit: hit,
          missing: missing
        } AS item
        ORDER BY coverage DESC, size(missing) ASC
        LIMIT $limit
        """
        return Step2Plan(
            plan_type="BY_INGREDIENTS",
            cypher=cypher,
            params={"include_ingredients": p.include_ingredients, "have": p.include_ingredients, "limit": p.limit},
            view="list",
            debug={"intent": p.intent},
        )

    def _by_efficacy(self, p: Step1Parse) -> Step2Plan:
        cypher = """
        MATCH (r:Recipe)
        OPTIONAL MATCH (r)-[:HAS_EFFICACY]->(ef:Efficacy)
        WITH r, collect(DISTINCT ef.name) AS effNames
        WHERE ALL(x IN $efficacy WHERE x IN effNames)

        RETURN {
          id: r.id,
          name: r.display_name,
          image_path: r.image_path,
          efficacies: effNames
        } AS item
        LIMIT $limit
        """
        return Step2Plan(
            plan_type="BY_EFFICACY",
            cypher=cypher,
            params={"efficacy": p.efficacy, "limit": p.limit},
            view="list",
            debug={"intent": p.intent},
        )
