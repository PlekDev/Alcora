# Alcora · Plan de trabajo del hackathon

Alcora es un asistente de autogestión legal hecho con LangGraph. Una persona cuenta su problema, sube sus pruebas y sale con su reclamación lista para presentar: carta, cronología con anexos y borrador de queja. Varios agentes hacen el trabajo y la persona solo aprueba las decisiones importantes.

Este archivo dice **qué vamos a construir**, **quién hace qué**, **qué interfaz entrega cada quien**, **cómo trabajamos sin esperar a nadie** y **cómo deben trabajar los agentes de código** (Claude, Gemini, Copilot, Cursor, etc.).

**Equipo:** Persona 1 (líder técnico) · Persona 2 · Persona 3 · Persona 4
> Reemplacen "Persona N" por los nombres reales en todo el archivo.

---

## 0. Alcance del MVP

- **Dos casos funcionales de punta a punta:**
  1. **Renta:** el arrendador no devuelve el depósito en garantía. Cobertura legal: **solo Jalisco (Guadalajara y zona metropolitana)**. El arrendamiento lo regula el **Código Civil del Estado de Jalisco** (no hay una ley de arrendamiento aparte); se dice claramente en la interfaz.
  2. **Consumidor (Profeco):** compra que no llegó, producto defectuoso, garantía no respetada o cobro indebido de un proveedor. Ley Federal de Protección al Consumidor.
- **Fuera de alcance:** penal, familiar, laboral y montos muy altos. Alcora lo detecta, lo dice y recomienda asesoría profesional o una clínica jurídica gratuita.
- **Entregables por caso:**
  - Renta: carta de requerimiento al arrendador, cronología con anexos y mensaje corto (WhatsApp o correo).
  - Consumidor: reclamo al proveedor, borrador de queja para Profeco con los campos que pide y cronología con anexos.
- **No se envía nada de verdad.** Los documentos quedan "listos para presentar"; el usuario decide qué hacer con ellos.
- **Alcora no sustituye a un abogado.** El aviso es visible en la interfaz y en cada PDF.

---

## 1. Arquitectura

### Flujo del grafo (LangGraph)

```
entrevistador ──(faltan datos)──┐
      │                          │
      └──────────────────────────┘
      ▼
clasificador ──(fuera_de_alcance)──► respuesta de derivación ──► FIN
      │
      ├──► analista_evidencia ──┐   (en paralelo)
      └──► investigador_legal ──┤
                                ▼
                           estratega
                                ▼
                  aprobación del usuario  (interrupt)
                                ▼
                           redactor ◄──(rechazo, máx. 2 vueltas)──┐
                                ▼                                 │
                           revisor ───────────────────────────────┘
                                ▼
                           entrega (PDFs) ──► FIN
```

| Nodo | Qué hace |
|---|---|
| Entrevistador | Conversa hasta tener los datos mínimos del caso. Llena `case_facts` y vacía `missing_info` |
| Clasificador | `renta`, `consumidor` o `fuera_de_alcance`. Arista condicional |
| Analista de evidencia | Lee PDFs, fotos y capturas. Extrae hechos con fecha, monto y fuente (archivo + página) |
| Investigador legal | RAG sobre la base legal verificada. **Solo cita lo que está en la base** |
| Estratega | Ruta (carta → conciliación/queja), monto a reclamar, plazos y riesgos. En renta, la conciliación es ante el Instituto de Justicia Alternativa del Estado de Jalisco y, si no hay acuerdo, la vía civil |
| Aprobación | `interrupt()` con checkpointer. El usuario aprueba o ajusta |
| Redactor | Genera los entregables desde plantillas |
| Revisor | Verifica fechas, montos, citas legales y que cada afirmación tenga evidencia |
| Entrega | Arma los PDFs con anexos numerados |

### Stack

- **Backend:** Python 3.11, LangGraph, FastAPI, Pydantic. Checkpointer SQLite.
- **LLM:** un modelo con visión y uso de herramientas (configurable por `.env`). Temperatura 0 y JSON validado con Pydantic y un reintento.
- **RAG:** base vectorial local pequeña (Chroma o FAISS) con textos legales verificados.
- **PDFs:** plantillas HTML (Jinja2) → WeasyPrint.
- **Frontend:** Next.js + TypeScript. Streaming de eventos del grafo por SSE.

### Estructura del repo

```
alcora/
├── src/alcora/
│   ├── models/schemas.py        # AlcoraState y modelos Pydantic (solo Persona 1)
│   ├── graph/builder.py         # construcción del grafo
│   ├── graph/routing.py         # aristas condicionales
│   ├── llm.py · config.py
│   ├── api/                     # FastAPI + SSE
│   ├── agents/
│   │   ├── interviewer.py       # Persona 2
│   │   ├── classifier.py        # Persona 1
│   │   ├── legal_researcher.py  # Persona 2
│   │   ├── strategist.py        # Persona 2
│   │   ├── reviewer.py          # Persona 2
│   │   ├── evidence.py          # Persona 3
│   │   └── drafter.py           # Persona 3
│   ├── prompts/                 # un .md por agente (dueño = dueño del agente)
│   ├── rag/                     # Persona 2
│   ├── documents/               # timeline, plantillas, PDF (Persona 3)
│   └── demo.py                  # fixtures ficticios (compartido)
├── data/
│   ├── legal/                   # textos legales verificados + fuentes.json (Persona 2)
│   ├── templates/               # plantillas HTML (Persona 3)
│   └── demo/                    # archivos ficticios de la demo (Persona 3)
├── frontend/                    # Persona 4
├── evaluacion/                  # casos de prueba y etiquetas (Persona 2)
├── estado/                      # un .md por persona
├── pitch/                       # Persona 4
├── tests/
├── AGENTS.md                    # copia de la sección 8 de este archivo
└── PLAN.md                      # este archivo
```

### Arranque

```bash
make setup     # entorno Python 3.11 + dependencias + .env
make ejemplo   # caso ficticio de punta a punta con LLM falso
make check     # lo mismo que el CI: ruff, mypy, pytest
make api       # http://127.0.0.1:8000/docs
make front     # http://localhost:3000
```

---

## 2. Roles y archivos

| Persona | Responsable de | Archivos (bajo `src/alcora/` salvo indicación) |
|---|---|---|
| **Persona 1** · líder técnico | Contrato de datos, grafo, clasificador, LLM, API y streaming, CI, integración | `models/schemas.py`, `graph/`, `agents/classifier.py`, `llm.py`, `config.py`, `api/`, `pyproject.toml`, `Makefile`, `.github/`, `PLAN.md`, `AGENTS.md` |
| **Persona 2** · razonamiento y ley | Entrevistador, investigador legal, estratega, revisor, base legal, RAG, evaluación | `agents/interviewer.py`, `agents/legal_researcher.py`, `agents/strategist.py`, `agents/reviewer.py`, `prompts/` de esos agentes, `rag/`, `data/legal/`, `evaluacion/` |
| **Persona 3** · evidencia y documentos | Analista de evidencia (visión/OCR), cronología, redactor, plantillas y PDFs, archivos de demo | `agents/evidence.py`, `agents/drafter.py`, `prompts/` de esos agentes, `documents/`, `data/templates/`, `data/demo/` |
| **Persona 4** · producto y pitch | Interfaz, textos, flujo de la demo, pitch y video | `frontend/`, `pitch/` |

**Archivos compartidos (avisa en `estado/` antes de tocarlos):** `demo.py`, `tests/conftest.py`, `README.md`.

---

## 3. Tareas por persona

**P0** = antes del Hito 1 · **P1** = antes del Hito 2 · **P2** = solo si sobra tiempo.
Si una tarea depende de alguien, la columna "Mientras tanto" dice qué usar.

### Persona 1 · grafo, API, integración

| # | Prioridad | Tarea | Hecha cuando | Mientras tanto |
|---|---|---|---|---|
| A1 | P0 | Repo, ramas protegidas, `make setup/check`, CI (ruff, mypy, pytest) | CI en verde en `dev` | — |
| A2 | P0 | `AlcoraState` y modelos en `schemas.py`. Se cierra en la primera hora | Todos importan los modelos sin error | — |
| A3 | P0 | Grafo con **nodos falsos** que pasan el estado de punta a punta, con `interrupt()` y checkpointer | `make ejemplo` llega a la entrega con PDFs vacíos | — |
| A4 | P0 | Clasificador `renta` / `consumidor` / `fuera_de_alcance` | Acierta en los casos de `evaluacion/` | Palabras clave |
| A5 | P0 | API: `POST /casos`, `POST /casos/{id}/mensajes`, `POST /casos/{id}/archivos`, `POST /casos/{id}/aprobacion`, `GET /casos/{id}`, `GET /casos/{id}/eventos` (SSE), `GET /casos/{id}/entregables/{nombre}` | Persona 4 consume la API real | Respuestas fijas desde `demo.py` |
| A6 | P1 | Paralelismo evidencia ∥ investigación y bucle revisor → redactor (máx. 2) | Traza con tiempos por agente en el estado | — |
| A7 | P1 | Seguridad básica: límites de tamaño y tipo de archivo, borrar archivos al cerrar el caso, CORS por variable | Archivo de 30 MB rechazado | — |
| A8 | P2 | `docker compose` y tag `v0.1-demo` | — | — |

### Persona 2 · razonamiento y ley

| # | Prioridad | Tarea | Hecha cuando | Mientras tanto |
|---|---|---|---|---|
| B1 | P0 | Base legal: seleccionar artículos para renta (Código Civil del Estado de Jalisco, capítulo de arrendamiento) y consumidor (LFPC), **verificados en fuente oficial**, en `data/legal/` con `fuentes.json` (norma, artículo, URL, fecha de consulta) | Cada fragmento tiene fuente | — |
| B2 | P0 | Entrevistador con lista de datos mínimos por tipo de caso | En los fixtures pregunta lo que falta y no repite | LLM falso en pruebas |
| B3 | P0 | RAG + investigador legal. Devuelve `legal_basis` con texto literal y fuente | Ninguna cita sin fragmento de la base | — |
| B4 | P1 | Estratega: ruta, monto, plazos y riesgos por tipo de caso | Estrategia coherente en los casos de prueba | Estrategia fija por tipo |
| B5 | P1 | Revisor: valida citas contra la base, fechas y montos **en Python**, y que cada hecho tenga `evidence_ids` | Rechaza un borrador con una cita inventada | — |
| B6 | P1 | 6 a 10 casos de prueba en `evaluacion/` (3–5 por tipo + 2 fuera de alcance) y `make evaluar` | Reporte de aciertos para el pitch | — |

### Persona 3 · evidencia y documentos

| # | Prioridad | Tarea | Hecha cuando | Mientras tanto |
|---|---|---|---|---|
| C1 | P0 | Archivos de demo **ficticios**: contrato de renta, chat con arrendador, fotos, ticket, confirmación de pedido, chat con atención a clientes | En `data/demo/`, sin datos de personas reales | — |
| C2 | P0 | Analista de evidencia: PDFs (PyMuPDF) e imágenes (visión). Cada hecho con archivo, página y cita | Extrae fechas y montos de los archivos de demo | — |
| C3 | P0 | Cronología: hechos ordenados y ligados a evidencia | Cronología correcta del caso de renta | — |
| C4 | P1 | Plantillas y redactor: carta de requerimiento, reclamo al proveedor, borrador de queja Profeco, mensaje corto | PDFs legibles con anexos numerados y aviso legal | Plantilla con texto fijo |
| C5 | P1 | Atender comentarios del revisor en el redactor | Segunda vuelta corrige lo señalado | — |
| C6 | P2 | OCR de respaldo para fotos de baja calidad | — | — |

### Persona 4 · interfaz y pitch

| # | Prioridad | Tarea | Hecha cuando | Mientras tanto |
|---|---|---|---|---|
| D1 | P0 | Next.js: chat + carga de archivos | Se puede contar un caso y subir pruebas | Datos fijos |
| D2 | P0 | Panel de agentes en vivo (consume SSE: agente, estado, mensaje corto) | Se ve cada agente trabajando | Eventos simulados con temporizador |
| D3 | P1 | Pantalla de aprobación de estrategia, cronología con clic a la evidencia y descarga del paquete | Flujo completo con la API real | — |
| D4 | P1 | Textos en lenguaje sencillo, aviso legal, pantalla de "fuera de alcance" | Revisado por el equipo | — |
| D5 | P0 | Guion del pitch v1 en `pitch/guion_v1.md` | Leído en voz alta en 3:00 | Cifras entre corchetes hasta tener B6 |
| D6 | P1 | Video de respaldo y 3 ensayos con la demo real | Video guardado en 2 laptops | — |

---

## 4. Interfaces entre módulos

Firmas estables. Si cambias una, avisa en tu archivo de `estado/` antes del PR.

**Todos los nodos tienen la misma forma:** `def nodo(state: AlcoraState) -> dict` y devuelven **solo las llaves que modifican**.

| Módulo | Dueño | Lee del estado | Escribe en el estado |
|---|---|---|---|
| `agents/interviewer.py` | P2 | `messages` | `messages`, `case_facts`, `missing_info` |
| `agents/classifier.py` | P1 | `case_facts`, `messages` | `case_type` |
| `agents/evidence.py` | P3 | archivos del caso | `evidence`, `timeline` |
| `agents/legal_researcher.py` | P2 | `case_type`, `case_facts` | `legal_basis` |
| `agents/strategist.py` | P2 | `case_facts`, `timeline`, `legal_basis` | `strategy` |
| `agents/drafter.py` | P3 | todo lo anterior + `user_approval`, `review` | `drafts` |
| `agents/reviewer.py` | P2 | `drafts`, `evidence`, `legal_basis` | `review` |
| `documents/pdf.py` | P3 | `drafts`, `evidence` | `deliverables` |
| `api/` | P1 | — | expone el estado y los eventos |

**Formato de evento SSE** (contrato P1 ↔ P4):
```json
{"agente": "analista_evidencia", "estado": "en_curso|listo|error", "mensaje": "Leí 3 archivos", "ms": 1840}
```

**Reglas del contrato**
- **Solo Persona 1 cambia `models/schemas.py`.** Si necesitas un campo, pídelo en `estado/`.
- **Todo hecho lleva evidencia:** archivo, página y cita.
- **Toda cita legal sale de `data/legal/`.** Nada de memoria del modelo.
- **Python decide; el LLM extrae y redacta.** Fechas, plazos, montos y comparaciones se calculan en código.

---

## 5. Ramas y PRs

- `main`: solo lo que se entrega. Se actualiza desde `dev` en cada hito. Protegida.
- `dev`: integración. Protegida: PR + CI en verde.
- `feature/<nombre>-<tema>`: tu trabajo. Ejemplo: `feature/persona3-cronologia`.
- PRs **pequeños** hacia `dev`. Menciona al dueño si tocas algo que no es tuyo.
- Antes de cada PR: `make check`.
- Commits en español, en imperativo: `Agrega revisor de citas legales`.
- Nada de `push --force` a `dev` ni a `main`.

---

## 6. Cómo trabajamos sin depender de nadie

1. **Tu archivo es tuyo.** Edita solo lo de tu fila.
2. **Fixtures antes que integración.** Todo corre con los casos ficticios de `demo.py` y con un LLM falso en las pruebas. Si dependes de otra pieza, usa el fixture y sigue.
3. **Medir siempre:** `make evaluar` antes y después de cambiar un prompt o una regla.
4. **Temperatura 0**, JSON validado con Pydantic y un reintento.
5. **En la duda, pedir más datos o derivar.** Es peor una carta con una cita inventada que preguntar una vez más.

### Sincronización asíncrona

Cada persona mantiene su archivo en `estado/` (`persona1.md`, …): **Listo**, **En curso**, **Bloqueado por** (y qué fixture usas mientras tanto), **Cambio de interfaz**. Revisa `estado/` al inicio de cada bloque y no esperes respuesta para avanzar.

---

## 7. Datos y restricciones

- **Solo datos ficticios en el repo.** Nada de contratos, INE, CURP, direcciones o chats de personas reales.
- `.env`, `data/uploads/`, `*.sqlite` y archivos subidos por usuarios están en `.gitignore`.
- Las llaves de API van en `.env`, nunca en el código ni en los commits.
- Los textos legales se copian de la fuente oficial (Congreso del Estado de Jalisco para el Código Civil local, Cámara de Diputados para la LFPC, gob.mx/profeco) con URL y fecha de consulta.

---

## 8. Instrucciones para agentes de código (Claude, Gemini, Copilot, Cursor…)

> Copien esta sección a `AGENTS.md` en la raíz, y si su herramienta lo pide, también a `CLAUDE.md` o `GEMINI.md`. Cada persona le dice a su agente **quién es** al empezar: "Trabajo como Persona 3".

### Antes de escribir código
1. Lee `PLAN.md` (este archivo) y el archivo `estado/` de tu persona.
2. Identifica qué archivos son de tu persona (sección 2). **Solo modificas esos.**
3. Trabaja en una rama `feature/<nombre>-<tema>` creada desde `dev` actualizado. Nunca trabajes directo en `dev` ni en `main`.

### Lo que SÍ puedes hacer
- Modificar los archivos de tu persona.
- Agregar pruebas en `tests/` para tu módulo (archivos nuevos `test_<modulo>.py`).
- Crear archivos nuevos dentro de tus carpetas.
- Usar los fixtures de `demo.py` y LLMs falsos (`FakeListChatModel`) en las pruebas.

### Lo que NO debes hacer
- **No modificar `models/schemas.py`** salvo que trabajes como Persona 1. Si hace falta un campo, deténte y propónlo en `estado/` para que lo agregue Persona 1.
- **No cambiar firmas** de funciones públicas ni el formato de eventos SSE (sección 4).
- **No tocar** archivos de otra persona, `.github/`, `pyproject.toml`, `Makefile` ni `PLAN.md` salvo que trabajes como Persona 1.
- **No agregar dependencias** sin anotarlo en `estado/` para que Persona 1 las meta a `pyproject.toml`.
- **No inventar artículos de ley**, números de artículo, plazos legales ni requisitos de Profeco. Todo texto legal viene de `data/legal/` con su fuente. Si falta, déjalo como `TODO: verificar en fuente oficial`.
- **No meter datos reales** de personas en fixtures, pruebas o ejemplos.
- **No escribir llaves de API** ni contenido de `.env` en el código.
- **No hacer** `git push --force`, `git reset --hard` en ramas compartidas, ni fusionar a `dev`/`main`. Los PRs los fusiona una persona.
- **No desactivar pruebas, lint o mypy** para que pase el CI.
- **No hacer refactors grandes** fuera de la tarea pedida.

### Convenciones de código
- Python 3.11, tipado completo, `ruff` y `mypy` en verde.
- Nodos: `def nodo(state: AlcoraState) -> dict`, devuelven solo las llaves que cambian.
- Toda salida del LLM se valida con un modelo Pydantic y tiene un reintento.
- Cálculos de fechas, plazos y montos en Python, nunca en el LLM.
- Prompts en `src/alcora/prompts/<agente>.md`, no incrustados en el código.
- Nombres de código en inglés; textos al usuario y comentarios en español.

### Antes de terminar
1. Corre `make check` y deja todo en verde.
2. Resume en el mensaje del PR qué cambió, qué probaste y si afecta a otra persona.
3. Actualiza `estado/<persona>.md`.

---

## 9. Cronograma

Ajusten las horas a la duración real del hackathon.

| Bloque | Qué pasa | Quién |
|---|---|---|
| H+0:00 – 0:30 | Leer este plan, `make setup` en todas las laptops | Todos |
| H+0:30 – 1:00 | Cerrar `AlcoraState`, API y eventos SSE (A2, A5). Grafo con nodos falsos (A3) | Persona 1 dirige |
| H+1:00 – 3:00 | Tareas P0 en paralelo, contra fixtures | Cada quien lo suyo |
| **Hito 1** | El caso de renta pasa de punta a punta con el LLM real y se ve en la interfaz | Persona 1 integra |
| Hito 1 – Hito 2 | Tareas P1: caso de consumidor, revisor, aprobación, PDFs finales | Todos |
| **Hito 2** | Ya no se agregan funciones; solo arreglos. Los dos casos funcionan | Todos |
| Hito 2 – cierre −0:45 | Estabilizar, grabar video, ensayar el pitch ×3 midiendo 3:00 | Persona 4 dirige |
| Últimos 45 min | No se toca código. Laptop de la demo cargada, ensayo final | Todos |

---

## 10. Demo

1. Caso de renta en vivo, en Guadalajara: *"Me salí hace 2 meses y no me regresan mis $12,000 de depósito."* Se suben contrato, chat y fotos.
2. El panel muestra a los agentes trabajando; aparece la cronología ligada a las pruebas.
3. Alcora propone la estrategia; el usuario la aprueba con un clic.
4. Se descarga la carta de requerimiento en PDF con anexos.
5. Cierre con el caso de consumidor ya resuelto, para demostrar que generaliza.

---

## 11. Riesgos

| Riesgo | Mitigación |
|---|---|
| Citas legales inventadas | RAG cerrado en `data/legal/` y revisor que rechaza citas sin fragmento |
| La integración se atrasa | Estado y API cerrados en la primera hora; todo corre con fixtures |
| El LLM falla con imágenes | Extracción de PDF primero; visión solo para fotos; OCR de respaldo (C6) |
| La demo falla en vivo | Video de respaldo (D6) y caso precargado |
| "¿Eso es ejercer la abogacía sin título?" | Herramienta de autogestión, aviso visible y derivación a profesionales |
| Agentes de código que rompen el trabajo de otro | Sección 8, ramas protegidas y PRs pequeños |
