"""Single entry point to the local Ollama server.

* Retries transient failures with exponential backoff.
* NEVER returns an error message as if it were model output: callers get an
  exception (`LLMError`) and decide what to show / save.
* `generate_json()` validates the reply against a Pydantic model and does one
  "repair" round-trip when the model returns malformed JSON.
"""
import json
import logging
import re
import time
from typing import Optional, Type, TypeVar

import requests
from pydantic import BaseModel, ValidationError

from config import settings

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """Base class for all LLM failures."""


class LLMUnavailable(LLMError):
    """Ollama is not reachable (not running / wrong host)."""


class LLMBadOutput(LLMError):
    """The model answered, but not with usable / valid JSON."""


def _extract_json(text: str) -> dict:
    text = (text or "").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Models sometimes wrap JSON in prose or ``` fences: grab the outermost object.
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    raise LLMBadOutput("Model did not return valid JSON.")


class LLMClient:
    def __init__(self, host=None, model=None, timeout=None, retries=None, sleep=time.sleep):
        self.host = (host or settings.OLLAMA_HOST).rstrip("/")
        self.model = model or settings.OLLAMA_MODEL
        self.timeout = timeout or settings.LLM_TIMEOUT
        self.retries = settings.LLM_RETRIES if retries is None else retries
        self._sleep = sleep

    # ---- health ----
    def is_available(self) -> bool:
        try:
            return requests.get(f"{self.host}/api/tags", timeout=3).status_code == 200
        except requests.RequestException:
            return False

    # ---- text ----
    def generate(self, prompt: str, system: Optional[str] = None, json_mode: bool = False,
                 max_tokens: Optional[int] = None, temperature: float = 0.1) -> str:
        if not settings.USE_LLM:
            raise LLMUnavailable("LLM disabled (USE_LLM=false).")

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "keep_alive": "30m",
            "options": {
                "temperature": temperature,
                "num_ctx": settings.LLM_NUM_CTX,
                "num_predict": max_tokens or settings.LLM_NUM_PREDICT,
            },
        }
        if json_mode:
            payload["format"] = "json"

        last_error: Exception = LLMError("unknown error")
        for attempt in range(self.retries + 1):
            try:
                response = requests.post(
                    f"{self.host}/api/chat", json=payload, timeout=self.timeout
                )
                if response.status_code >= 500:
                    raise requests.HTTPError(f"server error {response.status_code}")
                if response.status_code != 200:
                    # 4xx (e.g. model not pulled) will not fix itself: do not retry.
                    raise LLMError(f"Ollama returned {response.status_code}: {response.text[:200]}")
                return response.json()["message"]["content"]

            except LLMError:
                raise
            except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as exc:
                last_error = exc
                logger.warning("LLM attempt %d/%d failed: %s", attempt + 1, self.retries + 1, exc)
                if attempt < self.retries:
                    self._sleep(min(2 ** attempt, 8))
            except (KeyError, ValueError) as exc:
                raise LLMBadOutput(f"Unexpected Ollama response: {exc}") from exc

        if isinstance(last_error, requests.ConnectionError):
            raise LLMUnavailable("Cannot reach Ollama. Is it running (`ollama serve`)?") from last_error
        raise LLMError(f"Ollama request failed after retries: {last_error}") from last_error

    # ---- structured ----
    def generate_json(self, prompt: str, schema: Type[T], system: Optional[str] = None,
                      max_tokens: Optional[int] = None) -> T:
        raw = self.generate(prompt, system=system, json_mode=True, max_tokens=max_tokens)
        try:
            return schema.model_validate(_extract_json(raw))
        except (LLMBadOutput, ValidationError) as first_error:
            logger.info("Invalid JSON from model, attempting one repair: %s", first_error)

        repair_prompt = (
            "The following reply was supposed to be a JSON object matching this schema:\n"
            f"{json.dumps(schema.model_json_schema())[:1500]}\n\n"
            f"Reply:\n{raw[:3000]}\n\n"
            "Return ONLY the corrected JSON object."
        )
        raw = self.generate(repair_prompt, system=system, json_mode=True, max_tokens=max_tokens)
        try:
            return schema.model_validate(_extract_json(raw))
        except (LLMBadOutput, ValidationError) as exc:
            raise LLMBadOutput(f"Model output failed validation: {exc}") from exc


_default_client: Optional[LLMClient] = None


def get_client() -> LLMClient:
    global _default_client
    if _default_client is None:
        _default_client = LLMClient()
    return _default_client
