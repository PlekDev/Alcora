import type { AgentId, AgentStatus, CasePhase } from "@/lib/api/types";

export interface AgentInfo {
  id: AgentId;
  name: string;
  /** Qué hace, en lenguaje sencillo. */
  description: string;
}

/** Orden del grafo de PLAN.md. */
export const AGENTS: AgentInfo[] = [
  { id: "entrevistador", name: "Entrevistador", description: "Te hace preguntas hasta entender tu caso." },
  { id: "clasificador", name: "Clasificador", description: "Decide si es un caso de renta, de consumo o fuera de alcance." },
  { id: "analista_evidencia", name: "Analista de evidencia", description: "Lee tus archivos y saca fechas, montos y hechos." },
  { id: "investigador_legal", name: "Investigador legal", description: "Busca las normas aplicables en una base legal verificada." },
  { id: "estratega", name: "Estratega", description: "Propone los pasos a seguir, el monto y los riesgos." },
  { id: "redactor", name: "Redactor", description: "Escribe tus documentos a partir de plantillas." },
  { id: "revisor", name: "Revisor", description: "Comprueba fechas, montos y que todo tenga prueba." },
  { id: "entrega", name: "Entrega", description: "Arma los PDF con los anexos numerados." },
];

export const STATUS_LABEL: Record<AgentStatus, string> = {
  en_espera: "En espera",
  en_curso: "En curso",
  listo: "Completado",
  error: "Error",
};

export interface AgentSnapshot {
  status: AgentStatus;
  message?: string;
  ms?: number;
}

export type AgentBoard = Record<AgentId, AgentSnapshot>;

export function emptyBoard(): AgentBoard {
  return Object.fromEntries(AGENTS.map((a) => [a.id, { status: "en_espera" }])) as AgentBoard;
}

/**
 * Estado mínimo de cada agente deducido de la fase del caso.
 * Sirve si la página se recarga y el SSE no reenvía eventos pasados.
 */
export function boardFromPhase(phase: CasePhase, hasUserMessages: boolean): AgentBoard {
  const board = emptyBoard();
  const done = (ids: AgentId[]) => ids.forEach((id) => (board[id] = { status: "listo" }));
  const analysis: AgentId[] = ["clasificador", "analista_evidencia", "investigador_legal", "estratega"];
  if (hasUserMessages) done(["entrevistador"]);
  switch (phase) {
    case "fuera_de_alcance":
      done(["entrevistador", "clasificador"]);
      break;
    case "esperando_aprobacion":
    case "redaccion":
      done(["entrevistador", ...analysis]);
      break;
    case "entregado":
      done(AGENTS.map((a) => a.id));
      break;
  }
  return board;
}

/** Combina el estado deducido con lo que llegó por eventos (los eventos mandan). */
export function mergeBoards(base: AgentBoard, live: Partial<AgentBoard>): AgentBoard {
  const merged = { ...base };
  for (const [id, snap] of Object.entries(live) as [AgentId, AgentSnapshot][]) {
    // No retrocedemos un "listo" deducido a "en_espera".
    if (snap.status !== "en_espera") merged[id] = snap;
  }
  return merged;
}
