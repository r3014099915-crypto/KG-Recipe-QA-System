from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class Settings:
    # Neo4j
    neo4j_uri: str = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user: str = os.getenv("NEO4J_USER", "neo4j")
    neo4j_password: str = os.getenv("NEO4J_PASSWORD", "your_password")
    neo4j_db: Optional[str] = os.getenv("NEO4J_DB", None) or None

    # LLM（SiliconFlow）
    siliconflow_api_key: str = os.getenv("SILICONFLOW_API_KEY", "")
    siliconflow_base_url: str = os.getenv("SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1")
    siliconflow_model: str = os.getenv("SILICONFLOW_MODEL", "Qwen/Qwen2-7B-Instruct")
    siliconflow_force_json: bool = os.getenv("SILICONFLOW_FORCE_JSON", "0") == "1"
    dry_run: bool = os.getenv("DRY_RUN", "0") == "1"
