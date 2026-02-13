# app/query/step4_renderer.py
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.query.step4_schema import Step4Response, Action


class Step4Renderer:
    """
    把 Step3 的执行结果（plan_type/view/data/debug）渲染成前端友好的结构：
    - P2：结果页（菜系 + 两个按钮）
    - P3：详情页（做法/食材/小贴士）
    - P4：图谱页（前端点按钮后去 /api/graph 获取 HTML）
    """

    def render(self, step3_result: Dict[str, Any]) -> Step4Response:
        view = step3_result.get("view", "error")
        data = step3_result.get("data", None)
        debug = step3_result.get("debug", {})

        if data is None:
            return Step4Response(
                view="error",
                title="未找到结果",
                summary="图谱中没有匹配到相关菜谱/信息，可以换个说法或减少筛选条件再试。",
                data=step3_result,
                debug=debug,
            )

        if view == "detail":
            return self._render_detail(step3_result)

        if view == "attribute":
            return self._render_attribute(step3_result)

        if view == "ingredients":
            return self._render_ingredients(step3_result)

        if view == "steps":
            return self._render_steps(step3_result)

        if view == "efficacy":
            return self._render_efficacy(step3_result)

        if view == "list":
            return self._render_list(step3_result)

        return Step4Response(
            view="error",
            title="未知结果类型",
            summary=f"未知 view={view}",
            data=step3_result,
            debug=debug,
        )

    # ----------------- internal renderers -----------------

    def _recipe_actions(self, recipe_id: str) -> List[Action]:
        # 前端路由你可以自己定义；这里先用后端 API 路径做 target，前端拿到后跳转即可
        return [
            Action(label="查看详情", type="route", target=f"/recipe/{recipe_id}/detail"),
            Action(label="查看图谱", type="route", target=f"/recipe/{recipe_id}/graph"),
        ]

    def _render_detail(self, step3: Dict[str, Any]) -> Step4Response:
        data = step3["data"]
        recipe_id = data.get("id") or data.get("name")
        name = data.get("name") or recipe_id

        cuisines = data.get("cuisines", []) or []
        tastes = data.get("tastes", []) or []
        durations = data.get("durations", []) or []
        crafts = data.get("crafts", []) or []
        difficulties = data.get("difficulties", []) or []
        efficacies = data.get("efficacies", []) or []

        summary_parts = []
        if cuisines:
            summary_parts.append(f"菜系：{' / '.join(cuisines)}")
        if tastes:
            summary_parts.append(f"口味：{' / '.join(tastes)}")
        if durations:
            summary_parts.append(f"耗时：{' / '.join(durations)}")
        if difficulties:
            summary_parts.append(f"难度：{' / '.join(difficulties)}")
        if crafts:
            summary_parts.append(f"工艺：{' / '.join(crafts)}")
        if efficacies:
            summary_parts.append(f"功效：{' / '.join(efficacies)}")

        # 你 P2 需要“介绍菜系 + 两按钮”，所以 detail 直接提供 actions
        return Step4Response(
            view="detail",
            title=name,
            summary="；".join(summary_parts) if summary_parts else "已为你找到菜谱信息。",
            data=data,
            actions=self._recipe_actions(recipe_id),
            debug=step3.get("debug", {}),
            recipe_id=recipe_id,
            recipe_name=name,
        )

    def _render_attribute(self, step3: Dict[str, Any]) -> Step4Response:
        data = step3["data"]
        name = data.get("name", "菜谱")
        ask_field = data.get("ask_field")
        value = data.get("value", [])

        field_map = {
            "taste": "口味",
            "duration": "耗时",
            "difficulty": "难度",
            "craft": "工艺",
            "efficacy": "功效",
            "cuisine": "菜系",
        }
        cn = field_map.get(ask_field, ask_field)

        summary = f"{name} 的{cn}：{(' / '.join(value) if value else '暂无')}"
        # attribute 也给按钮：用户可以继续看详情/图谱
        # recipe_id 在 attribute 结果里可能没有 id，这里用 name 兜底（你的图谱里 r.id 通常=菜名）
        rid = name
        return Step4Response(
            view="attribute",
            title=f"{name} - {cn}",
            summary=summary,
            data=data,
            actions=self._recipe_actions(rid),
            debug=step3.get("debug", {}),
            recipe_id=rid,
            recipe_name=name,
        )

    def _render_ingredients(self, step3: Dict[str, Any]) -> Step4Response:
        data = step3["data"]
        name = data.get("name", "菜谱")
        rid = name
        return Step4Response(
            view="ingredients",
            title=f"{name} - 食材",
            summary="已为你整理主料与辅料。",
            data=data,
            actions=self._recipe_actions(rid),
            debug=step3.get("debug", {}),
            recipe_id=rid,
            recipe_name=name,
        )

    def _render_steps(self, step3: Dict[str, Any]) -> Step4Response:
        data = step3["data"]
        name = data.get("name", "菜谱")
        rid = name
        return Step4Response(
            view="steps",
            title=f"{name} - 步骤",
            summary="已为你整理步骤信息。",
            data=data,
            actions=self._recipe_actions(rid),
            debug=step3.get("debug", {}),
            recipe_id=rid,
            recipe_name=name,
        )

    def _render_efficacy(self, step3: Dict[str, Any]) -> Step4Response:
        data = step3["data"]
        name = data.get("name", "菜谱")
        rid = name
        effs = data.get("efficacies", []) or []
        summary = f"{name} 的功效：{(' / '.join(effs) if effs else '暂无')}"
        return Step4Response(
            view="efficacy",
            title=f"{name} - 功效",
            summary=summary,
            data=data,
            actions=self._recipe_actions(rid),
            debug=step3.get("debug", {}),
            recipe_id=rid,
            recipe_name=name,
        )

    def _render_list(self, step3: Dict[str, Any]) -> Step4Response:
        data = step3["data"]
        if not isinstance(data, list):
            return Step4Response(
                view="error",
                title="结果格式错误",
                summary="list 结果不是数组",
                data=step3,
                debug=step3.get("debug", {}),
            )

        # 给每个 item 附加 actions（点某个菜进入 P2/P3/P4）
        enriched = []
        for item in data:
            rid = item.get("id") or item.get("name")
            enriched.append({**item, "actions": [a.model_dump() for a in self._recipe_actions(rid)]})

        return Step4Response(
            view="list",
            title="为你找到以下菜谱",
            summary="点击某个菜谱可查看详情或查看图谱。",
            data=enriched,
            actions=[],
            debug=step3.get("debug", {}),
        )
