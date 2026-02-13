from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from flask import (
    Flask,
    request,
    jsonify,
    Response,
    render_template,
    send_from_directory,
    abort,
)
from flask_cors import CORS

from app.services import build_services


def create_app() -> Flask:
    app = Flask(__name__)
    CORS(app)  # 允许前端(本地打开 HTML 或 127.0.0.1)请求

    base_dir = Path(__file__).resolve().parent
    data_dir = (base_dir.parent / "data").resolve()

    svcs = build_services()
    app.config["SVCS"] = svcs

    def _norm_key(s: str) -> str:
        return (s or "").strip().replace(" ", "")

    def _run_qa(q: str) -> Any:
        step1 = app.config["SVCS"]["step1"]
        step2 = app.config["SVCS"]["step2"]
        step3 = app.config["SVCS"]["step3"]
        step4 = app.config["SVCS"]["step4"]
        tpl = app.config["SVCS"]["step1_prompt_template"]

        prompt = tpl.format(q=q)
        p1 = step1.parse(q, prompt)
        plan = step2.build(p1)
        res3 = step3.execute(plan)
        return step4.render(res3)

    def _run_detail(recipe_key: str) -> Any:
        step2 = app.config["SVCS"]["step2"]
        step3 = app.config["SVCS"]["step3"]
        step4 = app.config["SVCS"]["step4"]

        plan = step2.plan_detail(recipe_key)
        res3 = step3.execute(plan)
        return step4.render(res3)

    def _image_url(image_path: Optional[str]) -> Optional[str]:
        if not image_path:
            return None
        rel = image_path.replace("\\", "/").lstrip("/")
        if rel.lower().startswith("data/"):
            rel = rel[5:]
        return f"/media/{rel}"

    def _clean_ingredients(items: Optional[List[Dict[str, Any]]]) -> List[Dict[str, str]]:
        cleaned: List[Dict[str, str]] = []
        for item in items or []:
            name = (item or {}).get("name")
            if not name:
                continue
            cleaned.append(
                {
                    "name": name,
                    "amount": (item or {}).get("amount") or "",
                    "unit": (item or {}).get("unit") or "",
                }
            )
        return cleaned

    def _clean_steps(items: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        cleaned: List[Dict[str, Any]] = []
        for item in items or []:
            content = (item or {}).get("content")
            if not content:
                continue
            cleaned.append({"order": (item or {}).get("order") or 0, "content": content})
        return sorted(cleaned, key=lambda x: x.get("order", 0))

    def _build_tags(data: Dict[str, Any]) -> List[Dict[str, str]]:
        tag_groups: List[Dict[str, str]] = []
        for label, key in [
            ("菜系", "cuisines"),
            ("口味", "tastes"),
            ("耗时", "durations"),
            ("难度", "difficulties"),
            ("工艺", "crafts"),
            ("功效", "efficacies"),
        ]:
            values = [v for v in (data.get(key) or []) if v]
            if values:
                tag_groups.append({"label": label, "value": " / ".join(values)})
        return tag_groups

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/result")
    def result():
        q = (request.args.get("q") or "").strip()
        if not q:
            return render_template("index.html", error="请输入问题后再提交。")
        res4 = _run_qa(q)
        return render_template("result.html", q=q, res=res4.model_dump())

    @app.get("/recipe/<recipe_key>/detail")
    def recipe_detail_page(recipe_key: str):
        key = _norm_key(recipe_key)
        res4 = _run_detail(key)
        res = res4.model_dump()
        data = (res.get("data") or {}) if isinstance(res, dict) else {}

        image_url = _image_url(data.get("image_path"))
        tags = _build_tags(data) if isinstance(data, dict) else []
        main_ingredients = _clean_ingredients(data.get("main_ingredients")) if isinstance(data, dict) else []
        aux_ingredients = _clean_ingredients(data.get("auxiliary_ingredients")) if isinstance(data, dict) else []
        steps = _clean_steps(data.get("steps")) if isinstance(data, dict) else []
        tips = (data.get("tips") or data.get("tip") or "").strip() if isinstance(data, dict) else ""

        return render_template(
            "detail.html",
            res=res,
            image_url=image_url,
            tags=tags,
            main_ingredients=main_ingredients,
            aux_ingredients=aux_ingredients,
            steps=steps,
            tips=tips,
        )

    @app.get("/recipe/<recipe_key>/graph")
    def recipe_graph_page(recipe_key: str):
        key = _norm_key(recipe_key)

        try:
            depth = int(request.args.get("depth", 2))
        except Exception:
            depth = 2
        try:
            limit = int(request.args.get("limit", 150))
        except Exception:
            limit = 150

        depth = max(1, min(depth, 5))
        limit = max(10, min(limit, 500))

        return render_template("graph.html", recipe_key=key, depth=depth, limit=limit)

    @app.get("/media/<path:relpath>")
    def media_file(relpath: str):
        relpath = (relpath or "").replace("\\", "/").lstrip("/")
        if not data_dir.exists():
            abort(404)

        full_path = (data_dir / relpath).resolve()
        if (not full_path.is_file()) or (data_dir not in full_path.parents):
            abort(404)
        return send_from_directory(data_dir, relpath)

    @app.get("/health")
    def health():
        return jsonify({"ok": True})

    # ========== API：P1 -> P2 ==========
    @app.post("/api/qa")
    def api_qa():
        data = request.get_json(silent=True) or {}
        q = (data.get("q") or "").strip()
        if not q:
            return jsonify({"error": "Missing field: q"}), 400

        res4 = _run_qa(q)

        return jsonify(res4.model_dump())

    # ========== API：P3 详情页（不走LLM）==========
    @app.get("/api/recipe/<recipe_key>/detail")
    def api_recipe_detail(recipe_key: str):
        key = _norm_key(recipe_key)
        res4 = _run_detail(key)
        return jsonify(res4.model_dump())

    # ========== API：P4 图谱页（返回HTML）==========
    @app.get("/api/recipe/<recipe_key>/graph")
    def api_recipe_graph(recipe_key: str):
        graph = app.config["SVCS"]["graph"]
        key = _norm_key(recipe_key)

        # query params
        try:
            depth = int(request.args.get("depth", 2))
        except Exception:
            depth = 2
        try:
            limit = int(request.args.get("limit", 150))
        except Exception:
            limit = 150

        depth = max(1, min(depth, 5))
        limit = max(10, min(limit, 500))

        html_str = graph.build_recipe_subgraph_html(key, depth=depth, limit=limit)
        return Response(html_str, mimetype="text/html")

    return app


if __name__ == "__main__":
    app = create_app()
    # Flask默认5000，你也可以改成8000避免和uvicorn冲突
    app.run(host="127.0.0.1", port=5000, debug=True)
