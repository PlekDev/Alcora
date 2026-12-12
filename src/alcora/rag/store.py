"""Base legal local y recuperación (RAG) sobre `data/legal/fuentes.json`.

Toda cita legal proviene únicamente de los fragmentos verificados en `data/legal/`.
Usa ChromaDB con embeddings locales deterministas (sin descargas externas) y
puntuación léxica normalizada en español.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from datetime import date
from pathlib import Path
from typing import Any, Literal

import chromadb
import numpy as np
from chromadb.api.types import Embeddable, EmbeddingFunction, Embeddings, Metadata
from pydantic import BaseModel, Field

from alcora.models.schemas import LegalCitation

LEGAL_DIR = Path(__file__).resolve().parents[3] / "data" / "legal"
DEFAULT_SOURCES_PATH = LEGAL_DIR / "fuentes.json"
_EMBED_DIM = 256


class LegalFragment(BaseModel):
    """Fragmento verificado de una fuente oficial en `data/legal/fuentes.json`."""

    citation_id: str
    case_type: Literal["renta", "consumidor", "servicios"]
    law: str
    article: str
    title: str
    keywords: list[str] = Field(default_factory=list)
    text: str
    source_url: str
    consulted_on: date

    def to_citation(self, relevance: str = "") -> LegalCitation:
        return LegalCitation(
            citation_id=self.citation_id,
            law=self.law,
            article=self.article,
            text=self.text,
            source_url=self.source_url,
            consulted_on=self.consulted_on,
            relevance=relevance,
        )


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _tokenize(text: str) -> list[str]:
    norm = _normalize(text)
    words = re.findall(r"[a-z0-9]{2,}", norm)
    grams = list(words)
    for w in words:
        if len(w) >= 4:
            for i in range(len(w) - 3):
                grams.append(w[i : i + 4])
    return grams


class _HashedSpanishEmbedding(EmbeddingFunction[Embeddable]):
    """Embedding local determinista por hashing de tokens y n-gramas en español."""

    def __init__(self) -> None:
        pass

    @staticmethod
    def name() -> str:
        return "alcora-hashed-spanish"

    def get_config(self) -> dict[str, Any]:
        return {"dim": _EMBED_DIM}

    @staticmethod
    def build_from_config(config: dict[str, Any]) -> _HashedSpanishEmbedding:
        return _HashedSpanishEmbedding()

    def __call__(self, input: Embeddable) -> Embeddings:
        vectors: Embeddings = []
        for item in input:
            text = item if isinstance(item, str) else str(item)
            vec = [0.0] * _EMBED_DIM
            for token in _tokenize(text):
                digest = hashlib.blake2b(token.encode("utf-8"), digest_size=4).digest()
                idx = int.from_bytes(digest, "little") % _EMBED_DIM
                vec[idx] += 1.0
            norm = math.sqrt(sum(v * v for v in vec))
            if norm > 0.0:
                vec = [v / norm for v in vec]
            vectors.append(np.array(vec, dtype=np.float32))
        return vectors


def load_legal_corpus(path: Path | None = None) -> list[LegalFragment]:
    """Carga los fragmentos legales verificados desde `fuentes.json`."""
    target = path or DEFAULT_SOURCES_PATH
    raw = json.loads(target.read_text(encoding="utf-8"))
    entries = raw.get("fuentes", []) if isinstance(raw, dict) else raw
    return [LegalFragment.model_validate(item) for item in entries]


def get_fragment_map(path: Path | None = None) -> dict[str, LegalFragment]:
    """Devuelve un índice `{citation_id: LegalFragment}`."""
    return {frag.citation_id: frag for frag in load_legal_corpus(path)}


class LegalRetriever:
    """Índice vectorial local (ChromaDB) con desempate léxico sobre `fuentes.json`."""

    def __init__(
        self,
        sources_path: Path | None = None,
        persist_dir: Path | None = None,
    ) -> None:
        self._fragments = load_legal_corpus(sources_path)
        self._by_id = {f.citation_id: f for f in self._fragments}
        self._client = (
            chromadb.PersistentClient(path=str(persist_dir))
            if persist_dir is not None
            else chromadb.EphemeralClient()
        )
        self._collection = self._client.get_or_create_collection(
            name="alcora_legal",
            embedding_function=_HashedSpanishEmbedding(),
        )
        self._index_fragments()

    def _index_fragments(self) -> None:
        if not self._fragments:
            return
        ids = [f.citation_id for f in self._fragments]
        docs = [f"{f.title}. {' '.join(f.keywords)}. {f.text}" for f in self._fragments]
        metas: list[Metadata] = [
            {"case_type": f.case_type, "law": f.law, "article": f.article} for f in self._fragments
        ]
        self._collection.upsert(ids=ids, documents=docs, metadatas=metas)

    def search(
        self,
        query: str,
        case_type: Literal["renta", "consumidor", "servicios"] | None = None,
        top_k: int = 5,
    ) -> list[LegalFragment]:
        """Busca hasta `top_k` fragmentos verificados relevantes para `query`."""
        candidates = [f for f in self._fragments if case_type is None or f.case_type == case_type]
        if not candidates:
            return []

        n_results = min(len(candidates), max(top_k * 2, top_k))
        where = {"case_type": case_type} if case_type is not None else None
        result = self._collection.query(
            query_texts=[query or "consulta legal"],
            n_results=n_results,
            where=where,  # type: ignore[arg-type]
        )
        returned_ids = (result.get("ids") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        vector_scores: dict[str, float] = {}
        for rank, cid in enumerate(returned_ids):
            dist = distances[rank] if rank < len(distances) else 1.0
            vector_scores[cid] = 1.0 / (1.0 + max(0.0, float(dist)))

        query_terms = set(re.findall(r"[a-z0-9]{3,}", _normalize(query)))
        scored: list[tuple[float, LegalFragment]] = []
        for frag in candidates:
            kw_norm = {_normalize(k) for k in frag.keywords}
            kw_hits = sum(1 for k in kw_norm if any(t in k or k in t for t in query_terms))
            body_norm = _normalize(f"{frag.title} {frag.text}")
            body_hits = sum(1 for t in query_terms if t in body_norm)
            score = vector_scores.get(frag.citation_id, 0.0) + 0.5 * kw_hits + 0.15 * body_hits
            scored.append((score, frag))

        scored.sort(key=lambda pair: (-pair[0], pair[1].citation_id))
        return [frag for _, frag in scored[:top_k]]
