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
4. **Modo sin LLM (obligatorio):** usa `alcora.llm.try_structured_call(Modelo, mensajes)`.
   Valida con Pydantic, reintenta una vez y devuelve `None` si no hay LLM o si falla.
   Para ese caso tu agente necesita una ruta en Python (reglas, plantilla fija o fixture):
   ```python
   result = try_structured_call(Modelo, mensajes)
   if result is None:
       result = ruta_sin_llm(state)
   ```
   Si aun así tu nodo lanza una excepción, el grafo usa su nodo falso de respaldo
   (`graph/builder.py::FALLBACKS`) y el panel muestra «Se usó la versión de respaldo».
   Tu prompt va en `prompts/<agente>.md` y se lee con `alcora.llm.load_prompt("<agente>")`.
   En pruebas ya hay un LLM falso por defecto (`tests/conftest.py`); cámbialo con
   `set_chat_model(FakeListChatModel(responses=[...]))`.
5. No emitas eventos SSE ni escribas `trace`: el grafo lo hace por ti.

## Para Persona 4 (API)
Revisé `feature/persona4-frontend` (`lib/api/http.ts`) y ajusté la API a tu propuesta:
- `POST /casos` → `{case_id}`
- `POST /casos/{id}/archivos` (multipart, campo `archivo`) → `UploadedFile`. Solo en fase `entrevista`.
- `POST /casos/{id}/mensajes` `{contenido}` (también acepta `texto`) → 202, corre en segundo plano
- `POST /casos/{id}/aprobacion` `{aprobado, comentarios}` → 202
- `GET /casos/{id}` → llaves de `AlcoraState` en la raíz + `id`, `estado`, `fase`.
  - `fase`: `entrevista | analisis | esperando_aprobacion | redaccion | entregado | fuera_de_alcance`
    (`null` si hubo error).
  - `messages`: `[{id, role: "usuario"|"asistente", content}]`.
  - `referral`: `{motivo, recomendaciones}`.
  - Los montos salen como número.
- `GET /casos/{id}/eventos` (SSE): los eventos de agente van **sin nombre** (llegan a
  `onmessage`) con el contrato `{"agente","estado","mensaje","ms"}`. Al terminar cada corrida
  llega `event: estado` con `{"estado": ...}`. También llegan `derivacion` y `aprobacion`
  como agentes; hoy tu `normalizeEvent` los ignora, lo cual está bien.
- `GET /casos/{id}/entregables/{nombre}` → PDF
- `DELETE /casos/{id}` → borra el caso y sus archivos
- `GET /salud` → `{estado, llm}`; `llm` es `proveedor:modelo` o `sin_llm` (útil para `DemoBadge`)

**Llaves que faltan en tu `normalizeCase`** (agrega el nombre de `schemas.py` a cada `pick`):

| Tu campo | Llave del backend |
|---|---|
| `files[].size` | `size_bytes` |
| `evidence[].file` | `filename` |
| `timeline[].amount` | `amount_mxn` |
| `legalBasis[].id` | `citation_id` |
| `legalBasis[].norm` | `law` |
| `legalBasis[].url` | `source_url` |
| `strategy.amount` | `amount_claimed_mxn` |

## Integración con Persona 2 (hecha)
- `NODES` usa los agentes reales de P2: entrevistador, investigador legal, estratega y revisor.
  Evidencia, redactor y entrega siguen falsos hasta que P3 termine.
- Límite de entrevista: tras `MAX_INTERVIEW_TURNS` (3) mensajes del usuario el grafo sigue
  aunque falten datos, para que el caso no se atore.
- Clasificador: corregí el empate que reportó P2. "garantía", "devolución", "reembolso", etc.
  ya no suman para consumidor si hay señal de renta ("devolución de la garantía al casero" → renta).
- `make ejemplo` conversa por turnos con los agentes reales; `make evaluar` sigue 10/10.
- Pruebas: `tests/test_integracion.py` (grafo con agentes reales). Las pruebas de mecánica del
  grafo y de la API usan `graph/stubs.py::STUB_NODES`.
- Toqué `tests/test_evaluar.py` (de P2): su prueba de integración ahora usa el entrevistador
  falso, porque el real pide más datos y no avanza con un solo mensaje.

### Pendiente para Persona 2
1. **Entrevistador sin LLM:** hoy solo guarda el resumen. Pregunta la ciudad aunque el usuario
   dijo "Guadalajara", y nunca extrae monto, fecha ni contraparte. Sugerencia: en la ruta del
   `except`, sacar con regex el monto (`$12,000`), la fecha y la ciudad (`_JALISCO_CITIES`).
2. Cambiar `structured_call` + `try/except` por `try_structured_call`: hace lo mismo, pero
   sin escribir un traceback en el log en cada llamada en modo sin LLM.

## Integración con Persona 3 (hecha)
- Fusioné `feature/persona3` en mi rama. `NODES` usa sus tres nodos a través de
  `graph/adapters.py`, que traduce entre `AlcoraState` y su formato (diccionarios en español
  y `documents/models.py`). **No hace falta que P3 cambie su código.**
- `schemas.py`: agregué lo que pidió P3, todo con valor por defecto (no rompe a P2 ni a P4):
  `Evidence.text/date/amount_mxn/verified`, `TimelineEvent.verified`, `Draft.fmt`.
  No adopté `Fact`/`Event` como modelos del estado: P2 y P4 ya usan los de `schemas.py`.
- `pyproject.toml`: `pillow` y el extra `ocr` (`pytesseract`; el programa Tesseract es aparte).
- Generé y subí los archivos de demo (`data/demo/`), que faltaban: sin ellos fallaban 7 pruebas de P3.
- Sin LLM, el analista no lee archivos (necesita visión) y devuelve listas vacías; el redactor usa
  su redacción fija. Los archivos subidos se guardan con su nombre original (se ve en los anexos).
- Verificado: con los agentes reales de P2 y P3, el redactor pasa la revisión a la primera y la API
  entrega la carta en PDF.

### Pendiente para Persona 3
1. Los nombres de la demo de renta (Jean Kirschtein, Mikasa Ackerman) son personajes de un anime.
   Para el pitch conviene usar nombres inventados neutros.
2. Ruta sin LLM del analista: leer el texto de los PDFs y sacar fechas y montos con `parse.py`,
   para tener cronología aunque no haya LLM.

## En curso
- A6: tiempos por agente ya están en `trace`; falta mostrarlos en el pitch.

## Cambios en archivos compartidos
- `demo.py`: casos ficticios `RENTA`, `CONSUMIDOR`, `FUERA_DE_ALCANCE` y `make ejemplo`.
- `tests/conftest.py`: fixtures `settings` y `client` (API con grafo en memoria).

## Bloqueado por
- Nada.
