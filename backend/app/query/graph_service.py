# app/query/graph_service.py
from __future__ import annotations

import html
from typing import Any, Dict, List, Tuple

from pyvis.network import Network


class GraphService:
    def __init__(self, neo4j_client) -> None:
        self.neo4j = neo4j_client

    def build_recipe_subgraph_html(self, recipe_key: str, depth: int = 2, limit: int = 200) -> str:
        """
        从 Neo4j 拉取“以菜谱为中心”的关系子图，返回可直接嵌入的 HTML 字符串。
        recipe_key 可以是 r.id / r.name / r.display_name / r.normalized_name
        """

        # ✅ 不返回 Path 对象（p），而是返回 “纯 dict 列表”
        # 这样 Neo4jClient.run() 就算用 record.data() 也不会把 p 搞成 list 导致 p.nodes 崩掉
        cypher = f"""
        MATCH (r:Recipe)
        WHERE r.id = $k OR r.name = $k OR r.display_name = $k OR r.normalized_name = $k
        MATCH p=(r)-[*1..{depth}]-(n)
        WITH p
        LIMIT $limit
        RETURN
          [x IN nodes(p) | {{
              id: toString(id(x)),
              labels: labels(x),
              props: properties(x)
          }}] AS nodes,
          [e IN relationships(p) | {{
              type: type(e),
              start: toString(id(startNode(e))),
              end: toString(id(endNode(e))),
              props: properties(e)
          }}] AS rels
        """

        rows = self.neo4j.run(cypher, {"k": recipe_key, "limit": limit})

        # 聚合：去重节点 + 收集边
        nodes: Dict[str, Dict[str, Any]] = {}
        rels: List[Tuple[str, str, str]] = []

        for row in rows:
            row_nodes = row.get("nodes") or []
            row_rels = row.get("rels") or []

            # nodes: [{id, labels, props}, ...]
            for nd in row_nodes:
                nid = str(nd.get("id"))
                if not nid:
                    continue
                if nid not in nodes:
                    labels = nd.get("labels") or []
                    props = nd.get("props") or {}

                    # 展示名优先：display_name/name/id
                    title = props.get("display_name") or props.get("name") or props.get("id") or nid
                    nodes[nid] = {
                        "labels": labels,
                        "title": str(title),
                        "props": props,
                    }

            # rels: [{type, start, end, props}, ...]
            for e in row_rels:
                s = str(e.get("start"))
                t = str(e.get("end"))
                typ = str(e.get("type"))
                if s and t and typ:
                    rels.append((s, t, typ))

        net = Network(height="700px", width="100%", directed=False)
        net.barnes_hut()

        # 添加节点
        for nid, info in nodes.items():
            label = info["title"]
            lbls = info.get("labels") or []
            props = info.get("props") or {}

            tip_lines = []
            for k in ("display_name", "name", "id"):
                if k in props and props[k] is not None:
                    tip_lines.append(f"{k}: {props[k]}")
            tip = "\n".join(tip_lines) if tip_lines else label

            net.add_node(
                nid,
                label=label,
                title=html.escape(tip),
                group=(lbls[0] if lbls else "Node"),
            )

        # 添加边
        for s, t, typ in rels:
            if s in nodes and t in nodes:
                net.add_edge(s, t, label=typ)

        return net.generate_html()
