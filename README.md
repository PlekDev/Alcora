# Alcora

**Tu reclamación legal, lista para presentar, sin pagar un abogado.**

Alcora es un asistente de autogestión legal hecho con agentes de IA. Cuentas tu problema como se lo contarías a un amigo, subes tus pruebas (el contrato, las capturas del chat, las fotos) y en minutos tienes tu carta de reclamación, una cronología de los hechos con cada prueba anexada y, si aplica, el borrador de tu queja ante Profeco. Tú solo apruebas lo importante; el resto lo hacen nueve agentes que trabajan en equipo.

> Alcora es una herramienta de autogestión y **no sustituye a un abogado**. El aviso está en la interfaz y en cada documento. No se envía nada: los documentos quedan listos para que tú decidas qué hacer con ellos.

---

## El problema

Te mudas y el arrendador se queda con tus $15,000 de depósito «por reparaciones» que nunca existieron. La tienda en línea te cobró una lavadora que jamás llegó. Entregaste un trabajo y el cliente dejó de contestar.

Son problemas pequeños para un despacho y enormes para quien los vive. Contratar a un abogado cuesta más de lo que se reclama, así que casi todos se rinden. La ley ya está de su lado; lo que les falta es saber qué artículo aplica, cómo se escribe un requerimiento formal y cómo ordenar sus pruebas para que alguien las tome en serio.

**Alcora hace ese trabajo en minutos.**

## Qué casos atiende

| Caso | Situación | Ley aplicable | Documentos |
|---|---|---|---|
| 🏠 **Renta** | El arrendador no devuelve el depósito en garantía (Guadalajara y zona metropolitana) | Código Civil del Estado de Jalisco | Carta de requerimiento, cronología con anexos, mensaje corto para WhatsApp o correo |
| 🛒 **Consumidor** | Compra que no llegó, producto defectuoso, garantía no respetada o cobro indebido | Ley Federal de Protección al Consumidor | Reclamo al proveedor, borrador de queja para Profeco, cronología con anexos |
| 💼 **Servicios** | El cliente no te paga un trabajo independiente que ya entregaste (Jalisco) | Código Civil del Estado de Jalisco | Requerimiento de pago, cronología con anexos, mensaje corto |

Si el caso es penal, familiar o laboral, Alcora no improvisa: lo detecta, lo explica y te recomienda asesoría profesional o una clínica jurídica gratuita.

---

## Así se usa

1. **Cuentas tu problema** en el chat, con tus palabras. El entrevistador te pregunta solo lo que falta (monto, fechas, con quién es el problema) y nunca repite preguntas.
2. **Subes tus pruebas:** PDFs, capturas de pantalla, fotos. Pueden estar torcidas o borrosas.
3. **Ves a los agentes trabajar en vivo.** Un panel muestra cada agente, qué está haciendo y cuánto tardó.
4. **Revisas la estrategia:** la ruta a seguir, cuánto reclamar, los plazos y los riesgos, con los artículos de ley que la respaldan. Cada hecho de la cronología se abre con un clic para ver la prueba que lo sostiene.
5. **Apruebas o pides ajustes.** Nada se redacta sin tu visto bueno.
6. **Descargas tus documentos en PDF**, con las pruebas anexadas y numeradas.

---

## Cómo funciona por dentro

Alcora es un grafo de [LangGraph](https://github.com/langchain-ai/langgraph) con nueve agentes especializados. Cada uno hace una sola cosa y le pasa su resultado al siguiente a través de un estado compartido y tipado.

```
                    ┌──────────────────────────────┐
                    │  entrevistador               │◄── tú, en el chat
                    └──────────────┬───────────────┘
                                   ▼
                    ┌──────────────────────────────┐   fuera de alcance
                    │  clasificador                │──────────────────► derivación
                    └──────────────┬───────────────┘
                     ┌─────────────┴──────────────┐
                     ▼          en paralelo       ▼
        ┌────────────────────────┐   ┌────────────────────────┐
        │  analista de evidencia │   │  investigador legal    │
        └────────────┬───────────┘   └────────────┬───────────┘
                     └─────────────┬──────────────┘
                                   ▼
                    ┌──────────────────────────────┐
                    │  estratega                   │
                    └──────────────┬───────────────┘
                                   ▼
                    ┌──────────────────────────────┐
                    │  aprobación (tú)             │◄── el grafo se pausa
                    └──────────────┬───────────────┘
                                   ▼
                    ┌──────────────────────────────┐
                    │  redactor                    │◄─────┐
                    └──────────────┬───────────────┘      │ rechazo
                                   ▼                      │ (máx. 2 vueltas)
                    ┌──────────────────────────────┐      │
                    │  revisor                     │──────┘
                    └──────────────┬───────────────┘
                                   ▼
                    ┌──────────────────────────────┐
                    │  entrega: PDFs con anexos    │
                    └──────────────────────────────┘
```

### Los nueve agentes

| Agente | Qué hace |
|---|---|
| **Entrevistador** | Conversa contigo y va llenando los datos mínimos de cada tipo de caso. Reconoce las ciudades de la zona metropolitana de Guadalajara y acumula lo que dices entre mensajes |
| **Clasificador** | Decide si el caso es de renta, consumidor, servicios o está fuera de alcance. Usa reglas en Python para lo claro y el LLM solo cuando hay ambigüedad |
| **Analista de evidencia** | Lee cada página de tus PDFs y cada imagen. Extrae hechos con fecha, monto y la **cita literal** del documento, y descarta cualquier cita que no aparezca de verdad en el texto |
| **Investigador legal** | Busca los artículos que aplican en una base vectorial local con textos legales verificados. **No puede citar nada que no esté en esa base** |
| **Estratega** | Propone la ruta (carta, conciliación, queja o vía civil), calcula el monto y los plazos legales en Python e identifica riesgos. Si pides ajustes, los incorpora |
| **Aprobación** | Pausa el grafo y espera tu decisión. El estado queda guardado, así que puedes volver después |
| **Redactor** | Llena las plantillas de cada documento a partir de la cronología. Si el revisor encuentra algo, lo corrige en una segunda vuelta |
| **Revisor** | Comprueba en Python cada cita contra la base legal, cada fecha, cada monto y que todo hecho tenga una prueba detrás. Rechaza cualquier artículo inventado |
| **Entrega** | Genera los PDFs finales: anexos numerados, la huella SHA-256 de cada prueba y el aviso legal en cada hoja |

### Por qué puedes confiar en lo que genera

Un documento legal con un artículo inventado es peor que no tener documento. Alcora está construido para que eso no pase:

- **El LLM extrae y redacta; Python decide.** Montos, plazos, fechas y comparaciones se calculan en código, nunca se le piden al modelo.
- **Cero citas de memoria.** Todo artículo sale de `data/legal/fuentes.json`, copiado de fuentes oficiales con URL y fecha de consulta. El revisor rechaza cualquier artículo que no esté ahí.
- **Cada hecho tiene su prueba.** Cada línea de la cronología apunta al archivo, la página y la cita de donde salió.
- **Candados contra alteraciones de la IA.** La descripción de un hecho no puede traer fechas ni montos que no estén en su cita. Lo que se leyó de una foto y no se pudo confirmar con OCR queda marcado «POR CONFIRMAR» hasta que tú lo revises.
- **Pruebas difíciles, bien leídas.** Antes de mandar una foto al modelo se corrige su orientación, se amplía, se le sube el contraste y se afila. El anexo del PDF sigue siendo el archivo original.
- **No se cae.** Si el LLM falla o no hay conexión, cada agente tiene una ruta en Python y el grafo usa una versión de respaldo. El caso siempre llega al final.

### La plataforma

- **Backend:** Python 3.11, LangGraph, FastAPI y Pydantic. El grafo se guarda con un checkpointer de SQLite, así que un caso puede pausarse en la aprobación y retomarse.
- **En vivo:** cada agente emite eventos que la API transmite al navegador por SSE.
- **LLM intercambiable:** Gemini, Claude u OpenAI, configurable desde `.env`. Temperatura 0 y respuestas validadas con Pydantic, con un reintento.
- **RAG local:** ChromaDB con embeddings deterministas, sin descargas ni servicios externos.
- **Documentos:** plantillas HTML con Jinja2, convertidas a PDF con WeasyPrint y ensambladas con PyMuPDF.
- **Frontend:** Next.js 16, React 19, TypeScript y Tailwind CSS 4. Funciona también en modo demostración, sin backend.

---

## Arranque rápido

**Requisitos:** [uv](https://docs.astral.sh/uv/), Node.js 20.9 o más reciente y Pango, que usa WeasyPrint para los PDFs (`sudo apt install libpango-1.0-0 libpangoft2-1.0-0` en Ubuntu, `brew install pango` en macOS).

```bash
make setup     # Python 3.11, dependencias y .env (a partir de .env.example)
make check     # ruff, mypy y pytest, igual que el CI
make ejemplo   # casos ficticios de punta a punta en la terminal
make api       # API en http://127.0.0.1:8000 (documentación en /docs)
make front     # interfaz en http://localhost:3000
make evaluar   # reporte de aciertos contra evaluacion/casos.json
make docker    # API en un contenedor
```

La primera vez, instala también el frontend con `cd frontend && npm install`.

### Configurar el LLM

En `.env` (nunca se sube al repo):

```bash
LLM_PROVIDER=google            # google (Gemini), anthropic u openai
LLM_MODEL=gemini-3.5-flash-lite
GOOGLE_API_KEY=tu-llave
```

Sin llave, o con `LLM_ENABLED=false`, Alcora corre completo en modo sin LLM. `GET /salud` dice qué modo está activo.

Para leer fotos con OCR de respaldo, instala Tesseract con español: `sudo apt install tesseract-ocr tesseract-ocr-spa` (opcional).

### Conectar la interfaz con la API

Crea `frontend/.env.local`:

```bash
NEXT_PUBLIC_API_MODE=api
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

Sin este archivo, la interfaz corre en modo demostración con datos ficticios.

---

## API

| Método y ruta | Qué hace |
|---|---|
| `POST /casos` | Crea un caso |
| `POST /casos/{id}/archivos` | Sube una prueba (PDF, PNG, JPEG, WebP o texto, hasta 20 MB) |
| `POST /casos/{id}/mensajes` | Envía un mensaje al chat |
| `POST /casos/{id}/aprobacion` | Aprueba la estrategia o pide ajustes |
| `GET /casos/{id}` | Estado completo del caso |
| `GET /casos/{id}/eventos` | Eventos en vivo de los agentes (SSE) |
| `GET /casos/{id}/entregables/{nombre}` | Descarga un documento |
| `DELETE /casos/{id}` | Borra el caso y todos sus archivos |
| `GET /salud` | Estado de la API y modo del LLM |

Cada evento del panel de agentes:

```json
{"agente": "analista_evidencia", "estado": "en_curso|listo|error", "mensaje": "Leí 3 archivos", "ms": 1840}
```

---

## Calidad

**91 pruebas automáticas** cubren cada agente, el grafo, la API, la generación de PDFs y el flujo de punta a punta. Corren en cada PR con GitHub Actions, junto con `ruff` y `mypy` en modo estricto.

**Evaluación** con 12 casos etiquetados de renta, consumidor, servicios y fuera de alcance (`make evaluar`):

| Métrica | Resultado |
|---|---|
| Clasificación correcta | **12/12** |
| Citas verificadas contra la base legal | **12/12** |
| Estrategia coherente | **12/12** |
| El revisor bloquea citas inventadas | **12/12** |

**Base legal verificada:** 32 fragmentos copiados de fuentes oficiales, cada uno con su URL y fecha de consulta: 17 del Código Civil del Estado de Jalisco y 15 de la Ley Federal de Protección al Consumidor.

**Privacidad:** el repo solo contiene datos ficticios. Las llaves, los archivos subidos y los documentos generados nunca se suben, y borrar un caso elimina todo lo suyo.

---

## Estructura del repo

```
├── src/alcora/
│   ├── models/schemas.py        # contrato de datos: AlcoraState y modelos
│   ├── graph/                   # grafo, aristas, nodos de respaldo y adaptadores
│   ├── agents/                  # un archivo por agente
│   ├── prompts/                 # un prompt por agente
│   ├── rag/                     # base vectorial local sobre data/legal/
│   ├── documents/               # lectura de PDFs e imágenes, cronología y PDFs finales
│   ├── api/                     # FastAPI, servicio de casos y eventos SSE
│   ├── llm.py · config.py       # acceso al LLM y configuración
│   ├── demo.py                  # casos ficticios (make ejemplo)
│   └── evaluar.py               # make evaluar
├── data/
│   ├── legal/fuentes.json       # textos legales verificados con su fuente
│   ├── templates/               # plantillas de cada documento
│   └── demo/                    # pruebas ficticias para la demo
├── frontend/                    # interfaz en Next.js
├── evaluacion/casos.json        # casos de prueba etiquetados
├── tests/                       # pruebas automáticas
├── pitch/                       # guion del pitch y recorrido de la demo
└── Dockerfile · compose.yaml
```

---

## Equipo

| Integrante | Rol | Qué construyó |
|---|---|---|
| **Andrés Guzmán** | Líder técnico · Backend e integración | Arquitectura del grafo en LangGraph, contrato de datos, clasificador, capa de LLM con modo sin LLM y respaldos por agente, API con FastAPI y streaming SSE, CI, Docker e integración de todos los agentes |
| **Carlos Gloria** | Agentes de razonamiento y base legal | Entrevistador, investigador legal, estratega y revisor; base legal verificada, RAG con ChromaDB, caso de servicios y sistema de evaluación |
| **Jessica Cordero** | Agentes de evidencia y generación de documentos | Analista de evidencia con visión y OCR, preprocesamiento de imágenes, cronología, redactor, plantillas, PDFs con anexos y huellas SHA-256, y pruebas ficticias de la demo |
| **Eilyn Resendez** | Frontend y producto | Interfaz en Next.js: chat con carga de pruebas, panel de agentes en vivo, revisión de estrategia, visor de evidencia y documentos; modo demostración, textos y pitch |
