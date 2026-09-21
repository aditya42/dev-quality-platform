from __future__ import annotations

import json
import httpx

from app.core.config import get_settings


class AIClient:
    """Optional OpenAI-compatible client. Core platform does not depend on AI availability."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def enabled(self) -> bool:
        return bool(self.settings.ai_enabled and self.settings.ai_api_key)

    def analyze_failure(self, payload: dict) -> dict | None:
        if not self.enabled:
            return None
        prompt = (
            "Analyze this software test failure. Return strict JSON with keys: "
            "category, root_cause, confidence (0-1), owner, reasoning. "
            "Do not invent evidence; use only supplied data.\n\n" + json.dumps(payload)
        )
        try:
            with httpx.Client(timeout=20) as client:
                response = client.post(
                    f"{self.settings.ai_base_url.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {self.settings.ai_api_key}"},
                    json={
                        "model": self.settings.ai_model,
                        "temperature": 0,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": "You are a software quality failure triage engine."},
                            {"role": "user", "content": prompt},
                        ],
                    },
                )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                return json.loads(content)
        except Exception:
            return None
