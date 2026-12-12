# Alcora

**Asistente de autogestión legal.** Una persona cuenta su problema, sube sus pruebas y sale con su reclamación lista para presentar: carta, cronología con anexos y borrador de queja. Varios agentes hechos con LangGraph hacen el trabajo; la persona solo aprueba las decisiones importantes.

> **Alcora no sustituye a un abogado.** Es una herramienta de autogestión. El aviso aparece en la interfaz y en cada documento que genera. No se envía nada: los documentos quedan listos para que la persona decida qué hacer con ellos.

---

## Qué casos atiende

| Caso | Situación | Ley aplicable | Documentos que genera |
|---|---|---|---|
| **Renta** | El arrendador no devuelve el depósito en garantía (Jalisco, Guadalajara y zona metropolitana) | Código Civil del Estado de Jalisco | Carta de requerimiento, cronología con anexos, mensaje corto (WhatsApp o correo) |
| **Consumidor** | Compra que no llegó, producto defectuoso, garantía no respetada o cobro indebido | Ley Federal de Protección al Consumidor | Reclamo al proveedor, borrador de queja para Profeco, cronología con anexos |
| **Servicios** | El cliente o contratante no le paga a quien prestó un servicio independiente (Jalisco) | Código Civil del Estado de Jalisco | Requerimiento de pago, cronología con anexos, mensaje corto |

**Fuera de alcance:** asuntos penales, familiares, laborales (despido, finiquito) y montos muy altos. Alcora lo detecta, lo dice y recomienda asesoría profesional o una clínica jurídica gratuita.

---

## Cómo funciona

```
entrevistador ──(faltan datos: espera al usuario, máx. 3 turnos)──► FIN del turno
      ▼
clasificador ──(fuera de alcance)──► derivación ──► FIN
      │
      ├──► analista de evidencia ──┐   (en paralelo)
      └──► investigador legal ─────┤
                                   ▼
                              estratega
                                   ▼
                    aprobación del usuario (interrupt)
                                   ▼
                              redactor ◄──(rechazo, máx. 2 vueltas)──┐
                                   ▼                                 │
                              revisor ───────────────────────────────┘
                                   ▼
                          entrega (PDFs) ──► FIN
```

| Agente | Qué hace |
|---|---|
| Entrevistador | Conversa hasta tener los datos mínimos del caso, sin repetir preguntas |
| Clasificador | Decide `renta`, `consumidor`, `servicios` o `fuera_de_alcance`. Palabras clave primero; el LLM solo si no hay señal clara |
| Analista de evidencia | Lee PDFs, fotos y capturas. Cada hecho guarda archivo, página y cita literal |
| Investigador legal | Busca en la base legal verificada (RAG local). **Solo cita lo que está en `data/legal/`** |
| Estratega | Ruta, monto a reclamar, plazos y riesgos. Montos y plazos se calculan en Python |
| Aprobación | Pausa el grafo hasta que la persona aprueba o pide ajustes |
| Redactor | Llena las plantillas de cada documento a partir de la cronología |
| Revisor | Verifica en Python citas, fechas, montos y que cada hecho tenga evidencia |
| Entrega | Arma los PDFs con anexos numerados, huella SHA-256 de cada anexo y aviso legal |

**Reglas de diseño**
- **Python decide; el LLM extrae y redacta.** Fechas, plazos, montos y comparaciones se calculan en código.
- **Ninguna cita legal sale de la memoria del modelo.** Todas vienen de `data/legal/fuentes.json`, con URL oficial y fecha de consulta.
- **Todo hecho lleva evidencia.** Lo que se leyó de una imagen sin poder confirmarse queda marcado «POR CONFIRMAR».
- **La demo no se cae por el LLM.** Cada agente tiene una ruta sin LLM y, si un agente falla, el grafo usa su versión de respaldo.

---

## Arranque rápido

**Requisitos:** [uv](https://docs.astral.sh/uv/), Node.js 20.9 o más reciente y Pango (lo usa WeasyPrint para los PDFs).

```bash
# Pango: Ubuntu/Debian
sudo apt install libpango-1.0-0 libpangoft2-1.0-0
# Pango: macOS
brew install pango
```

```bash
make setup     # Python 3.11, dependencias y .env (a partir de .env.example)
make check     # lo mismo que el CI: ruff, mypy y pytest
make ejemplo   # casos ficticios de punta a punta en la terminal
make api       # API en http://127.0.0.1:8000 (documentación en /docs)
make front     # interfaz en http://localhost:3000
make evaluar   # reporte de aciertos contra evaluacion/casos.json
make docker    # API en un contenedor (docker compose)
```

La primera vez, instala también el frontend:

```bash
cd frontend && npm install
```

### Configurar el LLM

Edita `.env` (nunca lo subas al repo):

```bash
LLM_PROVIDER=google            # google (Gemini), anthropic u openai
LLM_MODEL=gemini-3.5-flash-lite
GOOGLE_API_KEY=tu-llave
```

| Modo | Cómo se activa | Qué pasa |
|---|---|---|
| Con LLM | Hay llave del proveedor en `.env` | Todos los agentes usan el modelo |
| Sin LLM | Sin llave, o `LLM_ENABLED=false` | Cada agente usa su ruta en Python. Sirve para desarrollar y como respaldo en la demo |

`GET /salud` dice qué modo está activo.

### Conectar la interfaz con la API

El frontend arranca en modo simulado (datos ficticios, sin backend). Para usar la API real, crea `frontend/.env.local`:

```bash
NEXT_PUBLIC_API_MODE=api
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

Las llaves del LLM nunca van en el frontend: todo lo que empieza con `NEXT_PUBLIC_` termina en el navegador.

---

## API

| Método y ruta | Qué hace |
|---|---|
| `POST /casos` | Crea un caso → `{case_id}` |
| `POST /casos/{id}/archivos` | Sube una prueba (multipart, campo `archivo`). PDF, PNG, JPEG, WebP o texto, máx. 20 MB |
| `POST /casos/{id}/mensajes` | Envía un mensaje `{contenido}`. Corre en segundo plano (202) |
| `POST /casos/{id}/aprobacion` | Aprueba o pide ajustes a la estrategia `{aprobado, comentarios}` |
| `GET /casos/{id}` | Estado del caso: llaves de `AlcoraState`, más `estado` y `fase` |
| `GET /casos/{id}/eventos` | Eventos en vivo de los agentes (SSE) |
| `GET /casos/{id}/entregables/{nombre}` | Descarga un documento |
| `DELETE /casos/{id}` | Borra el caso y sus archivos |
| `GET /salud` | Estado de la API y modo del LLM |

Formato de cada evento SSE:

```json
{"agente": "analista_evidencia", "estado": "en_curso|listo|error", "mensaje": "Leí 3 archivos", "ms": 1840}
```

---

## Estructura del repo

```
├── src/alcora/
│   ├── models/schemas.py        # contrato de datos: AlcoraState y modelos
│   ├── graph/                   # grafo, aristas, nodos de respaldo y adaptadores
│   ├── agents/                  # un archivo por agente
│   ├── prompts/                 # un .md por agente
│   ├── rag/                     # base vectorial local sobre data/legal/
│   ├── documents/               # lectura de PDFs e imágenes, cronología, PDFs finales
│   ├── api/                     # FastAPI, servicio de casos y bus de eventos SSE
│   ├── llm.py · config.py       # acceso al LLM y configuración
│   ├── demo.py                  # casos ficticios (make ejemplo)
│   └── evaluar.py               # make evaluar
├── data/
│   ├── legal/fuentes.json       # textos legales verificados con su fuente
│   ├── templates/               # plantillas HTML de cada documento
│   └── demo/                    # archivos ficticios para la demo
├── frontend/                    # Next.js (ver frontend/README.md)
├── evaluacion/casos.json        # casos de prueba etiquetados
├── tests/                       # pruebas de Python
├── pitch/                       # guion del pitch y recorrido de la demo
├── estado/                      # avance de cada persona
├── PLAN.md                      # plan de trabajo del hackathon
└── Dockerfile · compose.yaml
```

---

## Calidad

- **91 pruebas** (`make check`): agentes, grafo, API, integración de punta a punta y generación de PDFs. Ninguna llama a un LLM real.
- **Evaluación** (`make evaluar`, 12 casos: renta, consumidor, servicios y fuera de alcance):

| Métrica | Resultado |
|---|---|
| Clasificación correcta | 12/12 |
| Citas verificadas contra la base legal | 12/12 |
| Estrategia coherente | 12/12 |
| El revisor bloquea citas inventadas | 12/12 |

La evaluación corre sin LLM, así que mide la parte determinista (Python, RAG y reglas).

## Base legal

32 fragmentos copiados de fuentes oficiales, cada uno con URL y fecha de consulta:

| Ley | Fragmentos | Casos |
|---|---|---|
| Código Civil del Estado de Jalisco | 17 | Renta y servicios |
| Ley Federal de Protección al Consumidor | 15 | Consumidor |

## Datos y privacidad

- En el repo solo hay datos **ficticios**: los archivos de `data/demo/` dicen «DOCUMENTO FICTICIO PARA DEMOSTRACIÓN».
- `.env`, los archivos subidos (`data/uploads/`), las bases SQLite y los documentos generados están en `.gitignore`.
- La API limita tamaño y tipo de archivo, y `DELETE /casos/{id}` borra todo lo del caso.

---

## Limitaciones conocidas

- **Con LLM real solo se probó el clasificador** (Gemini). El caso completo hace entre 8 y 15 llamadas; con el plan gratuito de Gemini puede topar con el límite por minuto.
- **Sin LLM**, el analista no lee fotos (necesita visión) y el entrevistador extrae menos datos; lo que falte aparece marcado en los documentos, por ejemplo `[NOMBRE DEL ARRENDADOR]`.
- **Queja de Profeco:** la plantilla usa secciones genéricas; los campos exactos del formato oficial están pendientes de verificar y el documento lo avisa.
- **Servicios** no tiene archivos de demo todavía.
- El OCR de respaldo para fotos necesita Tesseract con el idioma `spa` (opcional): `sudo apt install tesseract-ocr tesseract-ocr-spa`.

---

## Equipo

| Persona | Responsable de |
|---|---|
| Persona 1 · líder técnico | Contrato de datos, grafo, clasificador, LLM, API, CI e integración |
| Persona 2 · razonamiento y ley | Entrevistador, investigador legal, estratega, revisor, base legal, RAG y evaluación |
| Persona 3 · evidencia y documentos | Analista de evidencia, cronología, redactor, plantillas, PDFs y archivos de demo |
| Persona 4 · producto y pitch | Interfaz, textos, demo, pitch y video |

Cómo se trabaja en el repo (ramas, PRs, reglas para asistentes de código): [`PLAN.md`](PLAN.md).
