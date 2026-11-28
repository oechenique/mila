"""Fixtures compartidas.

- sin_llm: cualquier llamada al modelo hace fallar el test (para lo que no debe llegar al LLM).
- Los tests marcados con @pytest.mark.llm llaman al modelo real y se saltean si no hay key en .env.
"""

import os

import pytest

from agente import config as config_agente
from agente import openrouter


@pytest.fixture
def sin_llm(monkeypatch):
    def prohibido(**_):
        raise AssertionError("este caso no tendría que llamar al modelo")
    monkeypatch.setattr(openrouter, "completar", prohibido)


def _hay_key() -> bool:
    config_agente._cargar_dotenv()
    key = os.environ.get("OPENROUTER_API_KEY", "")
    return bool(key) and key != "sk-or-de-mentira"


def pytest_collection_modifyitems(items):
    if _hay_key():
        return
    saltear = pytest.mark.skip(reason="sin OPENROUTER_API_KEY en .env")
    for item in items:
        if "llm" in item.keywords:
            item.add_marker(saltear)
