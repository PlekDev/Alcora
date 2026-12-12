# Alcora · Frontend (Persona 4)

Interfaz de Alcora: chat con carga de pruebas, panel de agentes en vivo, revisión y aprobación de la estrategia, cronología ligada a la evidencia, documentos PDF y pantalla de casos fuera de alcance.

**Stack:** Next.js 16 (App Router, Cache Components) · React 19 · TypeScript · Tailwind CSS 4 · `lucide-react` (iconos) · `geist` (tipografía local: funciona sin internet).

> Lee `AGENTS.md` de esta carpeta antes de tocar código: esta versión de Next.js trae su documentación en `node_modules/next/dist/docs/`.

## Arranque

```bash
cd frontend
npm install
npm run dev        # http://localhost:3000  (también: make front desde la raíz)
```

Comprobaciones antes de un PR:

```bash
npx tsc --noEmit   # tipos
npm run lint       # ESLint
npm run build      # compilación de producción
```

## Modos: simulado o API real

| Variable | Valor | Efecto |
|---|---|---|
| `NEXT_PUBLIC_API_MODE` | `mock` (por defecto) | Todo funciona sin backend, con datos **ficticios**. La interfaz muestra «Modo demostración». |
| | `api` | Usa FastAPI (`make api`). |
| `NEXT_PUBLIC_API_URL` | `http://127.0.0.1:8000` | URL de la API (solo en modo `api`). |
| `NEXT_PUBLIC_MAX_UPLOAD_MB` | `20` | Igual que `MAX_UPLOAD_MB` del backend. |

Copia `.env.example` a `.env.local` para cambiarlas. **Nunca pongas llaves de API aquí:** todo lo que empieza con `NEXT_PUBLIC_` termina dentro del JavaScript que descarga el navegador. Las llaves del LLM viven solo en el `.env` del backend.

## Estructura

```
src/
├── app/
│   ├── page.tsx              # Inicio: qué hace Alcora, alcance y aviso legal
│   └── caso/page.tsx         # Espacio de trabajo del caso
├── components/
│   ├── case/                 # CaseWorkspace (orquesta pestañas), CaseProgress, OutOfScope
│   ├── chat/                 # ChatPanel, MessageBubble, UploadList   (D1)
│   ├── agents/AgentPanel.tsx # 8 agentes con 4 estados                (D2)
│   ├── review/               # StrategyReview, Timeline, EvidenceModal (D3)
│   ├── deliverables/         # Lista, visor y descarga de PDF          (D3)
│   ├── layout/               # Brand, DemoBadge, LegalNotice           (D4)
│   └── ui/                   # Button, Card, Modal (<dialog> nativo)
├── hooks/useCase.ts          # Estado del caso: mensajes, archivos, eventos, aprobación
└── lib/
    ├── api/
    │   ├── types.ts          # Tipos + interfaz AlcoraApi
    │   ├── client.ts         # Elige mock o http según NEXT_PUBLIC_API_MODE
    │   ├── http.ts           # Cliente real (fetch + EventSource) y normalizeCase
    │   ├── mock.ts           # Backend simulado (temporizadores, eventos SSE)
    │   └── mock-pdf.ts       # PDFs de demostración sin dependencias
    ├── agents.ts             # Nombres, descripciones y estado de los agentes
    ├── copy.ts               # Textos compartidos (aviso legal, alcance)
    └── files.ts, format.ts, config.ts, cn.ts
```

**Regla de oro:** los componentes solo importan `api` desde `lib/api/client.ts`. Nunca importan `mock.ts` ni `http.ts`. Así, cambiar a la API real es cambiar una variable de entorno.

## Contrato con el backend (Persona 1)

Rutas de PLAN.md §A5. El formato del evento SSE es el de PLAN.md §4. **Lo demás es una propuesta** (ver `estado/persona4.md`) hasta que exista `models/schemas.py`.

| Ruta | Lo que envía el frontend | Lo que espera |
|---|---|---|
| `POST /casos` | `{}` | `{ id }` o el caso completo |
| `GET /casos/{id}` | — | Caso (ver abajo) |
| `POST /casos/{id}/mensajes` | `{ "contenido": "..." }` | Caso completo o `{ok: true}` (entonces hace un GET) |
| `POST /casos/{id}/archivos` | `multipart/form-data`, campo `archivo` (uno por petición) | `{ id, nombre, tipo, tamano }` |
| `POST /casos/{id}/aprobacion` | `{ "aprobado": bool, "comentarios": "..." }` | Caso completo o `{ok: true}` |
| `GET /casos/{id}/eventos` | — | SSE: `data: {"agente":"analista_evidencia","estado":"en_curso","mensaje":"Leí 3 archivos","ms":1840}` |
| `GET /casos/{id}/entregables/{nombre}` | — | `application/pdf` |

**Caso:** `normalizeCase` (en `http.ts`) acepta llaves en inglés tipo `AlcoraState` (`case_type`, `messages`, `evidence`, `timeline`, `legal_basis`, `strategy`, `deliverables`) o en español (`tipo`, `mensajes`, `evidencia`, `cronologia`…). Si no viene `fase`, la deduce. Si el backend cambia de forma, **solo se ajusta `normalizeCase`**.

Identificadores de agente: `entrevistador`, `clasificador`, `analista_evidencia`, `investigador_legal`, `estratega`, `redactor`, `revisor`, `entrega`. «En espera» es el estado inicial que pone la interfaz; «Completado» corresponde a `listo`.

### Conectar con FastAPI

1. Persona 1 habilita CORS para `http://localhost:3000` (ya está en `CORS_ORIGINS` del `.env.example` raíz).
2. Crea `frontend/.env.local` con `NEXT_PUBLIC_API_MODE=api`.
3. `make api` en una terminal y `make front` en otra.
4. Si algo no cuadra, ajusta `normalizeCase` o los cuerpos en `http.ts`. Los componentes no cambian.

## Probar la demo (modo mock)

1. Abre http://localhost:3000 → **Empezar mi caso**.
2. Toca el ejemplo del depósito (o escribe algo con «depósito», «renta»…).
3. Responde la ciudad («Guadalajara»; si no es de Jalisco, Alcora lo indica) y la fecha.
4. Adjunta PDF o imágenes con el clip o arrastrándolos. Prueba también un `.txt` para ver el error de validación.
5. Pulsa **Ya subí mis pruebas** y observa el panel de agentes.
6. En **Estrategia**: toca un hecho de la cronología para ver su prueba. Prueba **Pedir ajustes** y luego **Aprobar**.
7. En **Documentos**: **Ver** abre el visor y **Descargar** baja el PDF (marcado como demostración).
8. **Fuera de alcance:** en un caso nuevo escribe «Me despidieron sin pagarme el finiquito».

Los casos simulados se guardan en `sessionStorage`: si recargas la página, el caso sigue ahí. **Nuevo caso** empieza de cero.

## Demo en otra laptop (D6)

1. Node.js 20 o superior (`node -v`).
2. `git clone` → `cd frontend` → `npm ci` (instala exactamente lo de `package-lock.json`).
3. Para la presentación, usa la versión compilada, que es más rápida y estable:
   ```bash
   npm run build && npm start   # http://localhost:3000
   ```
4. La tipografía es local: no necesita internet. En modo mock tampoco necesita backend.
5. Antes de presentar: navegador en pantalla completa, zoom al 100 % y un caso de prueba ya recorrido. Ver `pitch/demo.md`.
