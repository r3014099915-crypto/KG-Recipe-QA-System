from __future__ import annotations

import os
import json
from typing import Any, Dict, List, Optional
import requests


class SiliconFlowLLM:
    """
    OpenAI-compatible chat/completions wrapper for SiliconFlow.

    Updated for Step1:
    1) 支持 system + user（可选）
    2) DRY_RUN=1 时返回符合 Step1 的 JSON（方便你本地验证链路）
    3) 可选开启 response_format={"type":"json_object"}（若模型支持会更稳）
    4) 兼容旧用法：llm.chat(prompt) 只传一个 user prompt
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1600,
        timeout_s: int = 180,
        force_json: bool | None = None,
    ) -> None:
        self.api_key = (api_key or os.getenv("SILICONFLOW_API_KEY", "")).strip()
        self.base_url = (
            base_url or os.getenv("SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1")
        ).rstrip("/")
        self.model = model or os.getenv("SILICONFLOW_MODEL", "Qwen/Qwen2-7B-Instruct")
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout_s = timeout_s

        # Env: SILICONFLOW_FORCE_JSON=1
        if force_json is None:
            force_json = os.getenv("SILICONFLOW_FORCE_JSON", "0") == "1"
        self.force_json = force_json

        self.dry_run = os.getenv("DRY_RUN", "0") == "1"
        if (not self.dry_run) and (not self.api_key):
            raise ValueError("Missing SILICONFLOW_API_KEY. Or set DRY_RUN=1 to run without LLM.")

    def _headers(self) -> Dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    def _post(self, payload: Dict[str, Any]) -> str:
        url = f"{self.base_url}/chat/completions"
        resp = requests.post(url, headers=self._headers(), json=payload, timeout=self.timeout_s)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()

    @staticmethod
    def _dry_run_step1_json() -> str:
        # Deterministic fallback for Step1 schema
        return json.dumps(
            {
                "intent": "RECIPE_DETAIL",
                "recipe_name": "鱼香肉丝",
                "include_ingredients": [],
                "exclude_ingredients": [],
                "taste": [],
                "taste_neg": [],
                "craft": [],
                "difficulty": [],
                "time_minutes": None,
                "time_op": None,
                "ask_field": None,
                "step_index": None,
                "limit": 10,
            },
            ensure_ascii=False,
        )

    def chat(
        self,
        prompt: str,
        *,
        system: Optional[str] = None,
        messages: Optional[List[Dict[str, str]]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        force_json: Optional[bool] = None,
    ) -> str:
        """
        Backward compatible:
          llm.chat(prompt)  # prompt treated as user content

        Preferred usage (optional):
          llm.chat(user_prompt, system=system_prompt)

        Or pass full messages:
          llm.chat("", messages=[{"role":"system","content":"..."},{"role":"user","content":"..."}])
        """
        if self.dry_run:
            return self._dry_run_step1_json()

        if force_json is None:
            force_json = self.force_json

        if messages is None:
            msgs: List[Dict[str, str]] = []
            if system:
                msgs.append({"role": "system", "content": system})
            msgs.append({"role": "user", "content": prompt})
        else:
            msgs = messages

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": msgs,
            "temperature": self.temperature if temperature is None else temperature,
            "max_tokens": self.max_tokens if max_tokens is None else max_tokens,
        }

        # Some providers/models support forcing JSON object output.
        if force_json:
            payload["response_format"] = {"type": "json_object"}

        return self._post(payload)

    def chat_su(self, system: str, user: str, **kwargs: Any) -> str:
        return self.chat(user, system=system, **kwargs)
