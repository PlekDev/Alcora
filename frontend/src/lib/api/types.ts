/**
 * Tipos que usa la interfaz.
 *
 * - `AgentEvent` sigue EXACTAMENTE el contrato SSE de PLAN.md (sección 4).
 * - El resto es una PROPUESTA de Persona 4 mientras Persona 1 publica
 *   `models/schemas.py`. Los nombres siguen las llaves de `AlcoraState`
 *   que menciona PLAN.md (case_type, evidence, timeline, strategy…).
 *   Si el backend usa otra forma, solo hay que ajustar `normalizeCase`
 *   en `http.ts`; los componentes no cambian.
 */

// ---------------------------------------------------------------------------
// Agentes y eventos SSE
// ---------------------------------------------------------------------------

export const AGENT_IDS = [
  "entrevistador",
  "clasificador",
  "analista_evidencia",
  "investigador_legal",
  "estratega",
  "redactor",
  "revisor",
  "entrega",
] as const;

export type AgentId = (typeof AGENT_IDS)[number];

/** Estados que llegan por SSE (contrato PLAN.md). */
export type AgentEventState = "en_curso" | "listo" | "error";

/** Estado que muestra la interfaz. "en_espera" es el estado inicial local. */
export type AgentStatus = "en_espera" | AgentEventState;

/** Evento SSE: {"agente":"analista_evidencia","estado":"en_curso","mensaje":"Leí 3 archivos","ms":1840} */
export interface AgentEvent {
  agente: AgentId;
  estado: AgentEventState;
  mensaje: string;
  ms?: number;
}

// ---------------------------------------------------------------------------
// Caso
// ---------------------------------------------------------------------------

export type CaseType = "renta" | "consumidor" | "servicios" | "fuera_de_alcance";

/**
 * Fase del caso desde el punto de vista de la persona usuaria.
 * - entrevista: Alcora está reuniendo datos (chat abierto).
 * - analisis: los agentes trabajan (clasificador → evidencia ∥ ley → estrategia).
 * - esperando_aprobacion: interrupt() del grafo; la persona revisa la estrategia.
 * - redaccion: redactor → revisor → entrega.
 * - entregado: hay documentos para descargar.
 * - fuera_de_alcance: el clasificador derivó el caso.
 */
export type CasePhase =
  | "entrevista"
  | "analisis"
  | "esperando_aprobacion"
  | "redaccion"
  | "entregado"
  | "fuera_de_alcance";

export type MessageRole = "usuario" | "asistente";

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  createdAt: string; // ISO
}

export interface UploadedFile {
  id: string;
  name: string;
  mimeType: string;
  size: number;
}

/** Hecho extraído de una prueba: archivo, página y cita (regla de PLAN.md). */
export interface EvidenceItem {
  id: string;
  file: string;
  page?: number | null;
  quote: string;
  summary?: string;
}

export interface TimelineEntry {
  id: string;
  date: string; // ISO (YYYY-MM-DD)
  description: string;
  amount?: number | null;
  evidenceIds: string[];
}

export interface LegalBasis {
  id: string;
  norm: string;
  article?: string | null;
  text: string;
  url?: string | null;
}

export interface StrategyStep {
  title: string;
  detail: string;
}

export interface Strategy {
  summary: string;
  route: StrategyStep[];
  amount?: number | null;
  currency?: string;
  deadlines: string[];
  risks: string[];
}

export interface Deliverable {
  /** Nombre que se usa en GET /casos/{id}/entregables/{nombre} */
  name: string;
  title: string;
  description?: string;
}

export interface Referral {
  reason: string;
  recommendations: string[];
}

export interface CaseState {
  id: string;
  phase: CasePhase;
  caseType: CaseType | null;
  messages: ChatMessage[];
  files: UploadedFile[];
  evidence: EvidenceItem[];
  timeline: TimelineEntry[];
  legalBasis: LegalBasis[];
  strategy: Strategy | null;
  deliverables: Deliverable[];
  referral: Referral | null;
  /** Número de ajustes pedidos por la persona a la estrategia. */
  adjustmentsRequested: number;
}

export interface ApprovalInput {
  approved: boolean;
  comments?: string;
}

/** Contrato de la capa de servicios. Real (`http.ts`) y simulado (`mock.ts`) lo implementan. */
export interface AlcoraApi {
  createCase(): Promise<CaseState>;
  getCase(id: string): Promise<CaseState>;
  sendMessage(id: string, content: string): Promise<CaseState>;
  uploadFile(id: string, file: File): Promise<UploadedFile>;
  submitApproval(id: string, input: ApprovalInput): Promise<CaseState>;
  /** Abre el flujo de eventos. Devuelve una función para cerrarlo. */
  subscribeToEvents(
    id: string,
    handlers: { onEvent: (event: AgentEvent) => void; onConnectionError?: () => void },
  ): () => void;
  downloadDeliverable(id: string, name: string): Promise<Blob>;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}
