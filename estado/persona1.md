# Persona 1 · estado

## Listo
- A1: entorno con uv, Makefile, CI.
- A2: `models/schemas.py` con `AlcoraState` y modelos. **Contrato cerrado**; pide cambios aquí.
- A3: grafo con nodos falsos (`graph/stubs.py`), `interrupt()` en aprobación, checkpointer SQLite.
  Evidencia ∥ investigación legal en paralelo; bucle revisor → redactor (máx. 2). Traza con ms por agente.
- A4: clasificador híbrido en `agents/classifier.py`: palabras clave primero; el LLM decide solo
  si no hay señal clara (`CLASSIFIER_USE_LLM=true`). Si el LLM falla, deriva.
  Falta medirlo contra `evaluacion/` cuando P2 suba los casos (B6).
- A5: API en `api/` (ver `/docs`). SSE en `GET /casos/{id}/eventos`.
- A7 (parcial): límite de tamaño y tipo de archivo, CORS por variable, `DELETE /casos/{id}` borra archivos.

## Cómo conectar tu agente (P2, P3)
1. Implementa `def nodo(state: AlcoraState) -> dict` en tu archivo de `agents/`.
2. Avísame aquí; yo cambio la referencia en `graph/builder.py::NODES`.
3. Para probarlo antes: `compile_graph(nodes={"estratega": mi_nodo})`.
4. Usa `alcora.llm.structured_call(Modelo, mensajes)`: valida con Pydantic y reintenta una vez.
   Tu prompt va en `prompts/<agente>.md` y se lee con `alcora.llm.load_prompt("<agente>")`.
   En pruebas ya hay un LLM falso por defecto (`tests/conftest.py`); cámbialo con
   `set_chat_model(FakeListChatModel(responses=[...]))`.
5. No emitas eventos SSE ni escribas `trace`: el grafo lo hace por ti.

## Para Persona 4 (API)
- `POST /casos` → `{case_id}`
- `POST /casos/{id}/archivos` (multipart, campo `archivo`) — solo mientras el caso está en `entrevista`
- `POST /casos/{id}/mensajes` `{texto}` → 202, corre en segundo plano
- `POST /casos/{id}/aprobacion` `{aprobado, comentarios}` → 202
- `GET /casos/{id}` → `{case_id, estado, mensajes, datos}`.
  `estado`: `entrevista | procesando | esperando_aprobacion | terminado | derivado | error`
- `GET /casos/{id}/eventos` (SSE):
  - `event: agente` con el contrato `{"agente","estado","mensaje","ms"}`
  - `event: estado` con `{"estado": ...}` cuando termina cada corrida
- `GET /casos/{id}/entregables/{nombre}` → PDF
- `DELETE /casos/{id}` → borra el caso y sus archivos

- A8: `Dockerfile` y `compose.yaml` (`make docker`). Servicio `front` comentado para P4.

## Rama
Todo lo de Persona 1 va en `feature/persona1-backend`; un solo PR a `dev` al terminar.

## En curso
- A6: tiempos por agente ya están en `trace`; falta mostrarlos en el pitch.

## Cambios en archivos compartidos
- `demo.py`: casos ficticios `RENTA`, `CONSUMIDOR`, `FUERA_DE_ALCANCE` y `make ejemplo`.
- `tests/conftest.py`: fixtures `settings` y `client` (API con grafo en memoria).

## Bloqueado por
- Nada.
