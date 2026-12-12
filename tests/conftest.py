"""Fixtures compartidas. Archivo compartido: avisa en `estado/` antes de cambiarlo."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models import FakeListChatModel

from alcora.api.main import create_app
from alcora.api.service import CaseService
from alcora.config import Settings, get_settings
from alcora.graph import compile_graph
from alcora.graph.stubs import STUB_NODES
from alcora.llm import set_chat_model


@pytest.fixture(autouse=True)
def _sin_llm_real(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Ninguna prueba llama al LLM real: modo sin LLM, más un modelo falso por defecto.

    Sobrescribe con `set_chat_model(...)`, o `set_chat_model(None)` para probar el modo sin LLM.
    """
    monkeypatch.setenv("LLM_ENABLED", "false")
    get_settings.cache_clear()
    set_chat_model(FakeListChatModel(responses=['{"case_type": "fuera_de_alcance"}']))
    yield
    set_chat_model(None)
    get_settings.cache_clear()


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        uploads_dir=tmp_path / "uploads",
        output_dir=tmp_path / "salidas",
        checkpoint_db=tmp_path / "checkpoints.sqlite",
        max_upload_mb=1,
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    # La API se prueba con nodos falsos: aquí importa la mecánica, no los agentes.
    service = CaseService(compile_graph(nodes=STUB_NODES), settings)
    with TestClient(create_app(service=service, settings=settings)) as c:
        yield c
