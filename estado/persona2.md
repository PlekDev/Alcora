# Persona 2 · estado

## Listo
- B1: Base legal verificada en `data/legal/fuentes.json` con citas literales del Código Civil del Estado de Jalisco (arrendamiento, Arts. 1980, 1987, 1995 VII y VIII, 2002, 2005 II/VI/VII, 2008, 2017, 2018, 2023) y de la Ley Federal de Protección al Consumidor (Arts. 7, 7 BIS, 9, 10, 76 BIS, 77, 82, 92, 92 BIS, 92 TER, 93, 99, 100, 105, 111) con URL oficial y fecha de consulta (`2026-12-11`).
- B2: Entrevistador en `agents/interviewer.py` y `prompts/interviewer.md`, con lista de datos mínimos por tipo de caso (`renta` / `consumidor`), inferencia de Jalisco desde ciudades de la ZMG, fusión incremental de `CaseFacts` sin repetir preguntas y salida directa para casos `fuera_de_alcance`.
- B3: RAG local en `rag/store.py` (ChromaDB con embeddings deterministas locales sin descargas externas + desempate léxico) e investigador legal en `agents/legal_researcher.py` y `prompts/legal_researcher.md`. Todas las citas salen exclusivamente de `data/legal/fuentes.json`.
- B4: Estratega en `agents/strategist.py` y `prompts/strategist.md`. Calcula montos y plazos en Python (10 días carta / IJA en Jalisco para renta; 15 días Art. 93 LFPC y 1 año Art. 105 LFPC para consumidor), conserva ruta e incorpora comentarios de rechazo del usuario.
- B5: Revisor en `agents/reviewer.py` y `prompts/reviewer.md`. Valida en Python citas (`citation_ids` y menciones de `Artículo N` en el texto) contra `data/legal/fuentes.json`, presencia de `evidence_ids` en `timeline` y `drafts`, montos y fechas.
- B6: 10 casos de prueba en `evaluacion/casos.json` (4 renta, 4 consumidor, 2 fuera de alcance) y comando `make evaluar` en `src/alcora/evaluar.py`.
  - Hallazgo útil para Persona 1 (`agents/classifier.py`): cuando un caso de renta usa palabras como `"garantía"` y `"devolución"` juntas (p. ej. `"devolución de garantía"`), `CONSUMIDOR` suma 2 puntos y puede empatar con `RENTA`.

## Para Persona 1 (conectar nodos en `graph/builder.py::NODES`)
Cuando quieras activar los agentes reales de Persona 2 en `src/alcora/graph/builder.py`, reemplaza en `NODES`:
- `"entrevistador"`: `alcora.agents.interviewer.interviewer`
- `"investigador_legal"`: `alcora.agents.legal_researcher.legal_researcher`
- `"estratega"`: `alcora.agents.strategist.strategist`
- `"revisor"`: `alcora.agents.reviewer.reviewer`

Nota sobre `demo.py` / `tests/test_graph.py` al conectar `entrevistador` y `revisor`:
- Los mensajes iniciales de `RENTA` y `CONSUMIDOR` en `demo.py` no incluyen nombre de contraparte ni fecha exacta ISO, por lo que el entrevistador real devolverá `missing_info` pidiéndolos en el primer turno (comportamiento esperado de entrevista interactiva).
- El `revisor` real rechazará borradores falsos de `stubs.drafter` (porque tienen `body="(borrador)"` y carecen de `evidence_ids`), hasta que Persona 3 conecte `drafter` real; por el límite de `max_review_rounds=2`, el grafo igual llegará a `entrega`.

## En curso
- Nada pendiente de Persona 2.

## Bloqueado por
- Nada.

## Cambio de interfaz
- Ninguno. Se respetó el contrato de `models/schemas.py` sin agregar dependencias nuevas.
