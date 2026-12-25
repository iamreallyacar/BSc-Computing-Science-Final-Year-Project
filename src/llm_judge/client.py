import json
import time
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


class ServerUnreachableError(RuntimeError):
    """Raised when the configured llama-server endpoint cannot be reached or is unhealthy."""


class ServerRequestError(RuntimeError):
    """Raised when llama-server fails mid-run with an HTTP or transport error."""


class LlamaServerClient:
    """Thin client for llama.cpp's OpenAI-compatible llama-server."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8080",
        model: str = "local-model",
        timeout: float = 120.0,
    ) -> None:
        cleaned = base_url.strip().rstrip("/")
        if not cleaned.startswith(("http://", "https://")):
            raise ServerUnreachableError(
                f"Invalid llama-server URL {base_url!r}. Expected http:// or https://."
            )
        try:
            httpx.URL(cleaned)
        except httpx.InvalidURL as exc:
            raise ServerUnreachableError(
                f"Invalid llama-server URL {base_url!r}: {exc}"
            ) from exc
        self.base_url = cleaned
        self.model = model
        self._client = httpx.Client(
            timeout=httpx.Timeout(connect=5.0, read=timeout, write=10.0, pool=5.0)
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "LlamaServerClient":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def check_health(self) -> None:
        """Verify that llama-server is reachable and healthy before starting a run."""
        endpoints = ("/health", "/v1/models")
        last_error: str | None = None
        for idx, path in enumerate(endpoints):
            url = f"{self.base_url}{path}"
            try:
                resp = self._client.get(url, timeout=10.0)
            except httpx.RequestError as exc:
                raise ServerUnreachableError(
                    f"Cannot reach llama-server at {self.base_url} ({exc}). "
                    "Ensure llama-server is running and the --base-url is correct."
                ) from exc

            if 200 <= resp.status_code < 300:
                return
            if resp.status_code == 404 and idx == 0:
                last_error = f"HTTP 404 from {url}"
                continue
            last_error = f"HTTP {resp.status_code} from {url}"
            break

        raise ServerUnreachableError(
            f"llama-server at {self.base_url} is not ready ({last_error}). "
            "Ensure llama-server has finished loading the model."
        )

    def complete_json_safe(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_cls: type[T],
        temperature: float = 0.0,
        seed: int | None = None,
        max_tokens: int = 4096,
    ) -> tuple[T | None, str, str | None, float]:
        """Request a grammar-constrained JSON response, returning parse errors instead of crashing."""
        payload: dict[str, Any] = {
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
        if seed is not None:
            payload["seed"] = seed

        start = time.perf_counter()
        try:
            resp = self._client.post(f"{self.base_url}/v1/chat/completions", json=payload)
            resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise ServerRequestError(
                f"llama-server returned HTTP {exc.response.status_code} during completion."
            ) from exc
        except httpx.HTTPError as exc:
            raise ServerRequestError(
                f"llama-server request failed ({exc}). Re-run the command to resume."
            ) from exc
        latency = round(time.perf_counter() - start, 3)

        try:
            data = resp.json()
            raw_content = data["choices"][0]["message"]["content"]
            if not isinstance(raw_content, str):
                return None, str(raw_content), "Model content is not a string", latency
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            return None, resp.text, f"Malformed completion payload: {exc}", latency

        try:
            parsed = schema_cls.model_validate(json.loads(raw_content))
            return parsed, raw_content, None, latency
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            return None, raw_content, str(exc), latency
