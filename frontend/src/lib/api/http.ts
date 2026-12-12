/**
 * Cliente real contra la API FastAPI de Persona 1 (PLAN.md, tarea A5).
 *
 * Las rutas son las de PLAN.md. Los cuerpos de petición/respuesta aún no
 * están definidos en el repo, así que:
 *  - las peticiones usan la forma propuesta en `estado/persona4.md`;
 *  - las respuestas pasan por `normalizeCase`, que acepta llaves en inglés
 *    (snake_case de AlcoraState) o en español. Si el backend cambia,
 *    se ajusta aquí y nada más.
 */
import { config } from "@/lib/config";
import {
  AGENT_IDS,
  ApiError,
  type AgentEvent,
  type AlcoraApi,
  type ApprovalInput,
  type CasePhase,
  type CaseState,
  type CaseType,
  type ChatMessage,
  type Deliverable,
  type EvidenceItem,
  type LegalBasis,
  type Referral,
  type Strategy,
  type StrategyStep,
  type TimelineEntry,
  type UploadedFile,
} from "./types";

const base = config.apiUrl;

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${base}${path}`, init);
  } catch {
    throw new ApiError(
      "No pudimos conectar con el servidor de Alcora. Revisa que la API esté encendida.",
    );
  }
  if (!response.ok) {
    let detail = "";
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* respuesta sin JSON */
    }
    throw new ApiError(detail || messageForStatus(response.status), response.status);
  }
  return (await response.json()) as T;
}

function messageForStatus(status: number): string {
  if (status === 404) return "No encontramos este caso. Puede que haya expirado.";
  if (status === 413) return "El archivo es demasiado grande.";
  if (status === 415) return "Ese tipo de archivo no está permitido.";
  if (status >= 500) return "El servidor tuvo un problema. Intenta de nuevo en un momento.";
  return `La solicitud falló (código ${status}).`;
}

const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

// ---------------------------------------------------------------------------
// Normalización de respuestas
// ---------------------------------------------------------------------------

type Raw = Record<string, unknown>;

const isObj = (v: unknown): v is Raw => typeof v === "object" && v !== null && !Array.isArray(v);
const arr = (v: unknown): unknown[] => (Array.isArray(v) ? v : []);
const str = (v: unknown, fallback = ""): string =>
  typeof v === "string" ? v : typeof v === "number" ? String(v) : fallback;
const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
/** Devuelve el primer valor definido entre varias llaves posibles. */
const pick = (o: Raw, ...keys: string[]): unknown => {
  for (const k of keys) if (o[k] !== undefined && o[k] !== null) return o[k];
  return undefined;
};

const PHASES: CasePhase[] = [
  "entrevista",
  "analisis",
  "esperando_aprobacion",
  "redaccion",
  "entregado",
  "fuera_de_alcance",
];

function normalizeMessage(raw: unknown, i: number): ChatMessage | null {
  if (!isObj(raw)) return null;
  const roleRaw = str(pick(raw, "role", "rol", "type")).toLowerCase();
  const role = ["user", "human", "usuario"].includes(roleRaw) ? "usuario" : "asistente";
  const content = str(pick(raw, "content", "contenido", "texto", "text"));
  if (!content) return null;
  return {
    id: str(pick(raw, "id"), `m-${i}`),
    role,
    content,
    createdAt: str(pick(raw, "created_at", "createdAt", "fecha"), new Date(0).toISOString()),
  };
}

function normalizeFile(raw: unknown, i: number): UploadedFile | null {
  if (!isObj(raw)) return null;
  const name = str(pick(raw, "name", "nombre", "filename"));
  if (!name) return null;
  return {
    id: str(pick(raw, "id"), `f-${i}`),
    name,
    mimeType: str(pick(raw, "mime_type", "content_type", "tipo"), "application/octet-stream"),
    size: num(pick(raw, "size", "size_bytes", "tamano", "bytes")) ?? 0,
  };
}

function normalizeEvidence(raw: unknown, i: number): EvidenceItem | null {
  if (!isObj(raw)) return null;
  return {
    id: str(pick(raw, "id", "evidence_id"), `e-${i}`),
    file: str(pick(raw, "file", "filename", "archivo", "source", "fuente")),
    page: num(pick(raw, "page", "pagina")),
    quote: str(pick(raw, "quote", "cita", "text", "texto")),
    summary: str(pick(raw, "summary", "hecho", "fact", "descripcion")) || undefined,
  };
}

function normalizeTimeline(raw: unknown, i: number): TimelineEntry | null {
  if (!isObj(raw)) return null;
  return {
    id: str(pick(raw, "id"), `t-${i}`),
    date: str(pick(raw, "date", "fecha")),
    description: str(pick(raw, "description", "descripcion", "event", "hecho")),
    amount: num(pick(raw, "amount", "amount_mxn", "monto")),
    evidenceIds: arr(pick(raw, "evidence_ids", "evidenceIds", "evidencias")).map((v) => str(v)),
  };
}

function normalizeLegal(raw: unknown, i: number): LegalBasis | null {
  if (!isObj(raw)) return null;
  return {
    id: str(pick(raw, "id", "citation_id"), `l-${i}`),
    norm: str(pick(raw, "norm", "law", "norma", "ley")),
    article: str(pick(raw, "article", "articulo")) || null,
    text: str(pick(raw, "text", "texto", "fragmento")),
    url: str(pick(raw, "url", "source_url", "fuente_url")) || null,
  };
}

function normalizeStep(raw: unknown): StrategyStep {
  if (typeof raw === "string") return { title: raw, detail: "" };
  const o = isObj(raw) ? raw : {};
  return {
    title: str(pick(o, "title", "titulo", "paso", "step")),
    detail: str(pick(o, "detail", "detalle", "descripcion")),
  };
}

function normalizeStrategy(raw: unknown): Strategy | null {
  if (!isObj(raw)) return null;
  return {
    summary: str(pick(raw, "summary", "resumen")),
    route: arr(pick(raw, "route", "ruta", "steps", "pasos")).map(normalizeStep),
    amount: num(pick(raw, "amount", "amount_claimed_mxn", "monto")),
    currency: str(pick(raw, "currency", "moneda"), "MXN"),
    deadlines: arr(pick(raw, "deadlines", "plazos")).map((v) =>
      isObj(v) ? str(pick(v, "description", "descripcion", "texto")) : str(v),
    ),
    risks: arr(pick(raw, "risks", "riesgos")).map((v) =>
      isObj(v) ? str(pick(v, "description", "descripcion", "texto")) : str(v),
    ),
  };
}

function normalizeDeliverable(raw: unknown): Deliverable | null {
  if (typeof raw === "string") return { name: raw, title: prettifyName(raw) };
  if (!isObj(raw)) return null;
  const name = str(pick(raw, "name", "nombre", "filename"));
  if (!name) return null;
  return {
    name,
    title: str(pick(raw, "title", "titulo"), prettifyName(name)),
    description: str(pick(raw, "description", "descripcion")) || undefined,
  };
}

function prettifyName(name: string): string {
  const clean = name.replace(/\.pdf$/i, "").replace(/[_-]+/g, " ");
  return clean.charAt(0).toUpperCase() + clean.slice(1);
}

function normalizeReferral(raw: unknown): Referral | null {
  if (!isObj(raw)) return null;
  return {
    reason: str(pick(raw, "reason", "motivo")),
    recommendations: arr(pick(raw, "recommendations", "recomendaciones")).map((v) => str(v)),
  };
}

function compact<T>(items: (T | null)[]): T[] {
  return items.filter((x): x is T => x !== null);
}

export function normalizeCase(raw: unknown): CaseState {
  if (!isObj(raw)) throw new ApiError("La API devolvió un caso con formato inesperado.");
  // Algunos backends envuelven el estado: { id, state: {...} }
  const state = isObj(raw.state) ? { ...raw.state, ...raw } : raw;

  const caseTypeRaw = str(pick(state, "case_type", "caseType", "tipo"));
  const caseType: CaseType | null = (
    ["renta", "consumidor", "servicios", "fuera_de_alcance"] as const
  ).includes(caseTypeRaw as CaseType)
    ? (caseTypeRaw as CaseType)
    : null;

  const phaseRaw = str(pick(state, "phase", "fase", "status", "estado")) as CasePhase;
  const deliverables = compact(arr(pick(state, "deliverables", "entregables")).map(normalizeDeliverable));
  const strategy = normalizeStrategy(pick(state, "strategy", "estrategia"));
  const phase: CasePhase = PHASES.includes(phaseRaw)
    ? phaseRaw
    : inferPhase(caseType, strategy, deliverables, pick(state, "user_approval"));

  return {
    id: str(pick(state, "id", "case_id", "thread_id")),
    phase,
    caseType,
    messages: compact(arr(pick(state, "messages", "mensajes")).map(normalizeMessage)),
    files: compact(arr(pick(state, "files", "archivos")).map(normalizeFile)),
    evidence: compact(arr(pick(state, "evidence", "evidencia")).map(normalizeEvidence)),
    timeline: compact(arr(pick(state, "timeline", "cronologia")).map(normalizeTimeline)),
    legalBasis: compact(arr(pick(state, "legal_basis", "fundamento_legal")).map(normalizeLegal)),
    strategy,
    deliverables,
    referral: normalizeReferral(pick(state, "referral", "derivacion")),
    adjustmentsRequested: num(pick(state, "adjustments_requested", "ajustes")) ?? 0,
  };
}

/** Si el backend no manda la fase, se deduce del estado. */
function inferPhase(
  caseType: CaseType | null,
  strategy: Strategy | null,
  deliverables: Deliverable[],
  approval: unknown,
): CasePhase {
  if (caseType === "fuera_de_alcance") return "fuera_de_alcance";
  if (deliverables.length > 0) return "entregado";
  if (strategy && approval) return "redaccion";
  if (strategy) return "esperando_aprobacion";
  if (caseType) return "analisis";
  return "entrevista";
}

function normalizeEvent(raw: unknown): AgentEvent | null {
  if (!isObj(raw)) return null;
  const agente = str(raw.agente) as AgentEvent["agente"];
  const estado = str(raw.estado) as AgentEvent["estado"];
  if (!AGENT_IDS.includes(agente)) return null;
  if (!["en_curso", "listo", "error"].includes(estado)) return null;
  return { agente, estado, mensaje: str(raw.mensaje), ms: num(raw.ms) ?? undefined };
}

// ---------------------------------------------------------------------------
// Implementación
// ---------------------------------------------------------------------------

/**
 * Un único GET /casos/{id}. No reintenta ni se llama a sí misma:
 * si el formato es inesperado, `normalizeCase` lanza ApiError.
 */
async function fetchCase(id: string): Promise<CaseState> {
  return normalizeCase(await request<unknown>(`/casos/${encodeURIComponent(id)}`));
}

/** ¿La respuesta trae el caso completo o solo un acuse ({ok: true})? */
const looksLikeCase = (raw: unknown): boolean =>
  isObj(raw) &&
  ["messages", "mensajes", "phase", "fase", "strategy", "estrategia", "state"].some((k) => k in raw);

export const httpApi: AlcoraApi = {
  async createCase() {
    const raw = await request<unknown>("/casos", json({}));
    const created = normalizeCase(raw);
    if (!created.id) throw new ApiError("La API no devolvió el id del caso.");
    // Si POST /casos solo devuelve {id}, pedimos el caso completo una vez.
    return looksLikeCase(raw) ? created : fetchCase(created.id);
  },

  getCase: fetchCase,

  async sendMessage(id, content) {
    const raw = await request<unknown>(
      `/casos/${encodeURIComponent(id)}/mensajes`,
      json({ contenido: content }),
    );
    // Si la API solo responde {ok: true}, pedimos el caso completo (un GET).
    return looksLikeCase(raw) ? normalizeCase(raw) : fetchCase(id);
  },

  async uploadFile(id, file) {
    const form = new FormData();
    form.append("archivo", file, file.name);
    const raw = await request<unknown>(`/casos/${encodeURIComponent(id)}/archivos`, {
      method: "POST",
      body: form,
    });
    return (
      normalizeFile(raw, 0) ?? {
        id: crypto.randomUUID(),
        name: file.name,
        mimeType: file.type,
        size: file.size,
      }
    );
  },

  async submitApproval(id, input: ApprovalInput) {
    const raw = await request<unknown>(
      `/casos/${encodeURIComponent(id)}/aprobacion`,
      json({ aprobado: input.approved, comentarios: input.comments ?? "" }),
    );
    return looksLikeCase(raw) ? normalizeCase(raw) : fetchCase(id);
  },

  subscribeToEvents(id, { onEvent, onConnectionError }) {
    const source = new EventSource(`${base}/casos/${encodeURIComponent(id)}/eventos`);
    source.onmessage = (message) => {
      try {
        const event = normalizeEvent(JSON.parse(message.data));
        if (event) onEvent(event);
      } catch {
        /* línea que no es JSON (p. ej. ping): se ignora */
      }
    };
    source.onerror = () => {
      // EventSource reintenta solo; avisamos para mostrar un indicador.
      onConnectionError?.();
    };
    return () => source.close();
  },

  async downloadDeliverable(id, name) {
    let response: Response;
    try {
      response = await fetch(
        `${base}/casos/${encodeURIComponent(id)}/entregables/${encodeURIComponent(name)}`,
      );
    } catch {
      throw new ApiError("No pudimos descargar el documento. Revisa tu conexión.");
    }
    if (!response.ok) {
      if (response.status === 404) {
        throw new ApiError("No encontramos ese documento. Revisa que la entrega haya terminado.", 404);
      }
      throw new ApiError(messageForStatus(response.status), response.status);
    }
    return response.blob();
  },
};
