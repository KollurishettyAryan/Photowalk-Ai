import pytest


@pytest.fixture(autouse=True)
def no_live_llm(monkeypatch):
    # Tests must be deterministic and must not depend on a running Ollama.
    monkeypatch.setenv("PHOTOWALK_LLM", "off")
