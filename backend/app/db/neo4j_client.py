from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from neo4j import GraphDatabase


@dataclass
class Neo4jConfig:
    uri: str = "bolt://localhost:7687"
    user: str = "neo4j"
    password: str = "your_password"
    database: Optional[str] = None  # Community 通常 None；Aura/Enterprise 可指定


class Neo4jClient:
    def __init__(self, cfg: Neo4jConfig) -> None:
        self.cfg = cfg
        self.driver = GraphDatabase.driver(cfg.uri, auth=(cfg.user, cfg.password))

    def close(self) -> None:
        self.driver.close()

    def run(self, cypher: str, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        返回 list[dict]，但不会使用 record.data()（会把 Path 弄成 list）
        而是用 record.keys()/record.get() 保留 Neo4j 原生类型（Path/Node/Rel）。
        """
        with self.driver.session(database=self.cfg.database) as session:
            result = session.run(cypher, params)
            out: List[Dict[str, Any]] = []
            for record in result:
                row = {k: record.get(k) for k in record.keys()}
                out.append(row)
            return out
