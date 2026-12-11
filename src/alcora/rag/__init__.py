"""Paquete RAG de Alcora sobre la base legal verificada."""

from alcora.rag.store import (
    DEFAULT_SOURCES_PATH,
    LegalFragment,
    LegalRetriever,
    get_fragment_map,
    load_legal_corpus,
)

__all__ = [
    "DEFAULT_SOURCES_PATH",
    "LegalFragment",
    "LegalRetriever",
    "get_fragment_map",
    "load_legal_corpus",
]
