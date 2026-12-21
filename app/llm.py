"""Pluggable LLM providers behind one small interface.

The provider is chosen in one place: LLM_PROVIDER in .env ("gemini" or "ollama").
Both return the model's raw text; asking for JSON and parsing it is agent.py's job.
"""

import time
from dataclasses import dataclass
from typing import Literal, Protocol

from app import config

Role = Literal["user", "assistant"]

# Seconds to wait before each retry of a temporary provider error.
TRANSIENT_RETRY_WAITS = (2, 6)


class ProviderBusyError(RuntimeError):
    """The LLM provider is rate-limiting or overloaded; try again later."""


@dataclass(frozen=True)
class Message:
    role: Role
    text: str


class LLM(Protocol):
    name: str

    def complete(self, system: str, messages: list[Message], json_schema: dict) -> str:
        """Return the model's reply to `messages`, constrained to `json_schema`."""
        ...


class GeminiLLM:
    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set (put it in .env or the app's Secrets).")
        # Imported here so Ollama-only setups don't need the Gemini SDK configured.
        from google import genai
        from google.genai import types

        # A stuck request must not hold a server thread forever (milliseconds).
        self._client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=60_000))
        self.model = model
        self.name = f"Gemini · {model}"

    def complete(self, system: str, messages: list[Message], json_schema: dict) -> str:
        from google.genai import errors

        # 429 (rate limit) and 503 (overloaded) are usually gone within seconds on
        # the free tier, so retry those a couple of times before giving up.
        waits = (*TRANSIENT_RETRY_WAITS, None)  # None: last try, no more waiting
        for wait in waits:
            try:
                return self._complete_once(system, messages, json_schema)
            except errors.APIError as exc:
                if exc.code not in (429, 503):
                    raise
                if wait is None:
                    raise ProviderBusyError(f"Gemini is busy or rate-limited ({exc.code}).") from exc
                time.sleep(wait)
        raise AssertionError("unreachable")

    def _complete_once(self, system: str, messages: list[Message], json_schema: dict) -> str:
        from google.genai import types

        contents = [
            types.Content(
                role="model" if m.role == "assistant" else "user",
                parts=[types.Part(text=m.text)],
            )
            for m in messages
        ]
        response = self._client.models.generate_content(
            model=self.model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system,
                temperature=0,
                response_mime_type="application/json",
                response_json_schema=json_schema,
                # Thinking multiplies latency and is not needed when the schema and
                # value lists are in the prompt. ("minimal" rather than a 0 budget,
                # which some Gemini 3 models reject.)
                thinking_config=types.ThinkingConfig(thinking_level="minimal"),
            ),
        )
        return response.text or ""


class OllamaLLM:
    def __init__(self, model: str, host: str):
        import ollama

        self._client = ollama.Client(host=host, timeout=180)
        self.model = model
        self.name = f"Ollama · {model}"

    def complete(self, system: str, messages: list[Message], json_schema: dict) -> str:
        response = self._client.chat(
            model=self.model,
            messages=[{"role": "system", "content": system}]
            + [{"role": m.role, "content": m.text} for m in messages],
            format=json_schema,  # Ollama constrains the output to this JSON schema
            options={"temperature": 0},
        )
        return response.message.content or ""


def get_llm(provider: str | None = None, model: str | None = None) -> LLM:
    """Build the configured provider. `provider` / `model` override .env (used by evals)."""
    provider = (provider or config.LLM_PROVIDER).lower()
    if provider == "gemini":
        return GeminiLLM(config.GEMINI_API_KEY, model or config.GEMINI_MODEL)
    if provider == "ollama":
        return OllamaLLM(model or config.OLLAMA_MODEL, config.OLLAMA_HOST)
    raise ValueError(f"Unknown LLM_PROVIDER {provider!r}; use 'gemini' or 'ollama'.")
