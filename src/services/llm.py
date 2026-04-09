import json
import time
from typing import Any
from urllib import error, request

from src.config.settings import settings


class LLMService:
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: int | None = None,
        max_retries: int | None = None,
        opener: Any | None = None,
    ):
        self.api_key = api_key or settings.openai_api_key
        self.model = model or settings.openai_model
        self.timeout_seconds = timeout_seconds or settings.llm_timeout_seconds
        self.max_retries = max_retries or settings.llm_max_retries
        self.opener = opener or request.urlopen

        if not self.api_key:
            raise ValueError("OPENAI_API_KEY is not configured.")

    def extract_json(self, prompt: str, system_prompt: str | None = None) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                    or "Extract structured data and return only valid JSON.",
                },
                {"role": "user", "content": prompt},
            ],
        }

        raw_response = self._post_json("https://api.openai.com/v1/chat/completions", payload)
        message = raw_response["choices"][0]["message"]["content"]

        if not isinstance(message, str):
            raise ValueError("OpenAI response content is not a JSON string.")

        parsed = json.loads(message)
        if not isinstance(parsed, dict):
            raise ValueError("OpenAI response JSON must be an object.")
        return parsed

    def _post_json(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        req = request.Request(url, data=body, headers=headers, method="POST")

        for attempt in range(1, self.max_retries + 1):
            try:
                with self.opener(req, timeout=self.timeout_seconds) as response:
                    raw = response.read().decode("utf-8")
                    return json.loads(raw)
            except (error.HTTPError, error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                if attempt == self.max_retries:
                    raise RuntimeError(f"OpenAI request failed after {attempt} attempts: {exc}") from exc
                time.sleep(min(attempt, 5))

        raise RuntimeError("OpenAI request failed unexpectedly.")
