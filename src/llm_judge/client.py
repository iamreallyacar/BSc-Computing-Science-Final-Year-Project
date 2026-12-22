import json
import time
from typing import TypeVar

import httpx
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LlamaServerClient:
    """Thin client for llama.cpp's OpenAI-compatible llama-server."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8080",
        model: str = "local-model",
        timeout: float = 120.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._client = httpx.Client(timeout=timeout)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "LlamaServerClient":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_cls: type[T],
        temperature: float = 0.0,
        max_tokens: int = 512,
    ) -> tuple[T, float]:
        """Request a grammar-constrained JSON response matching schema_cls."""
        payload = {
            "model": self.model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema_cls.__name__,
                    "strict": True,
                    "schema": schema_cls.model_json_schema(),
                },
            },
        }

        start = time.perf_counter()
        resp = self._client.post(f"{self.base_url}/v1/chat/completions", json=payload)
        resp.raise_for_status()
        latency = time.perf_counter() - start

        content = resp.json()["choices"][0]["message"]["content"]
        parsed = schema_cls.model_validate(json.loads(content))
        return parsed, round(latency, 3)
