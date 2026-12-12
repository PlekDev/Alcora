# Estado · Persona 4 (interfaz y pitch)

Rama: `feature/persona4-frontend`

## Listo

- **Frontend inicializado** en `frontend/`: Next.js 16 + TypeScript + Tailwind 4. Dependencias extra: `lucide-react` (iconos) y `geist` (tipografía local, sin internet). Detalles en `frontend/README.md`.
- **D1 · Chat y carga de archivos:** mensajes con estados de envío y error con reintento, adjuntar con clip o arrastrando, validación de tipo (PDF e imágenes) y tamaño (20 MB), estados de carga por archivo.
- **D2 · Panel de agentes:** 8 agentes con «En espera», «En curso», «Completado» y «Error», mensaje corto y tiempo en `ms`. Consume eventos con el formato SSE de PLAN.md (simulados en modo mock).
- **D3 · Aprobación y entrega:** revisión de la estrategia (ruta, monto, plazos, riesgos, base legal), aprobar o pedir ajustes, cronología con clic a la prueba (vista previa de imagen o PDF) y visor y descarga de PDF.
- **D4 · UX y textos:** aviso legal en el inicio, el panel, los documentos y cada PDF; pantalla de fuera de alcance; diseño responsive; accesibilidad (roles, `aria-live`, foco con `<dialog>`, `prefers-reduced-motion`).
- **D5 · Pitch:** `pitch/guion_v1.md` (cifras entre corchetes hasta tener B6).
- **D6 · Demo:** `pitch/demo.md` con el recorrido, la checklist, el plan B y cómo grabar el video. El README explica cómo correr la demo en otra laptop.

## En curso

- Ensayos del pitch (×3) y grabación del video de respaldo.

## Bloqueado por

- **API real (A5, Persona 1).** Mientras tanto: `NEXT_PUBLIC_API_MODE=mock` (backend simulado en `frontend/src/lib/api/mock.ts`). Cambiar a la API real es una variable de entorno.
- **Cifras del pitch (B6, Persona 2).**
- **Archivos de demo ficticios (C1, Persona 3)** para el ensayo final.

## Cambio de interfaz · propuesta para Persona 1 (por confirmar)

El contrato SSE de PLAN.md se respeta tal cual. Para lo demás propongo lo siguiente; si prefieres otra forma, el frontend se adapta en `frontend/src/lib/api/http.ts` (`normalizeCase`) sin tocar componentes:

1. **Identificadores de agente en el SSE:** `entrevistador`, `clasificador`, `analista_evidencia`, `investigador_legal`, `estratega`, `redactor`, `revisor`, `entrega`.
2. **`POST /casos`** → `{ "id": "..." }` (o el caso completo).
3. **`POST /casos/{id}/mensajes`** con cuerpo `{ "contenido": "..." }`.
4. **`POST /casos/{id}/archivos`** con `multipart/form-data`, campo `archivo`, un archivo por petición → `{ id, nombre, tipo, tamano }`.
5. **`POST /casos/{id}/aprobacion`** con `{ "aprobado": true|false, "comentarios": "..." }`.
6. **`GET /casos/{id}`** → estado con llaves de `AlcoraState`: `case_type`, `messages`, `evidence` (con archivo, página y cita), `timeline` (con `evidence_ids`), `legal_basis`, `strategy`, `deliverables` (nombres para `/entregables/{nombre}`). Útil, pero no obligatorio: `fase` (`entrevista | analisis | esperando_aprobacion | redaccion | entregado | fuera_de_alcance`) y `referral` (`motivo` y `recomendaciones`) para casos fuera de alcance. Sin `fase`, el frontend la deduce.
7. **Después de cada agente,** el frontend vuelve a pedir `GET /casos/{id}` cuando llega un evento `listo` o `error`.
8. **CORS** para `http://localhost:3000` (ya está en `.env.example`).
