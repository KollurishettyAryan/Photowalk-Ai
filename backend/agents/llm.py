"""Thin Ollama wrapper. Every call is bounded by a timeout and never raises:
callers get None and must fall back to deterministic behaviour."""

import json
import logging
import os

log = logging.getLogger("photowalk.llm")


def model_name() -> str:
    return os.getenv("OLLAMA_MODEL", "smollm:latest")


def llm_enabled() -> bool:
    return os.getenv("PHOTOWALK_LLM", "on").lower() != "off"


def polish_enabled() -> bool:
    return llm_enabled() and os.getenv("PHOTOWALK_CHAT_POLISH", "off").lower() == "on"


def complete(system: str, prompt: str, timeout: float | None = None, max_tokens: int = 160) -> str | None:
    if not llm_enabled():
        return None
    try:
        from langchain_ollama import ChatOllama

        client = ChatOllama(
            model=model_name(),
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            temperature=0.2,
            num_predict=max_tokens,
            client_kwargs={"timeout": timeout or float(os.getenv("OLLAMA_TIMEOUT", "25"))},
        )
        reply = client.invoke([("system", system), ("human", prompt)])
        text = str(reply.content).strip()
        return text or None
    except Exception as exc:  # timeouts, connection errors, missing model
        log.warning("LLM call failed: %s", exc)
        return None


def complete_json(system: str, prompt: str, timeout: float | None = None) -> dict | None:
    text = complete(system, prompt, timeout)
    if not text:
        return None
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None
