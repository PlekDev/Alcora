"use client";

import { AlertCircle, CheckCircle2, ChevronDown, Circle, Loader2, WifiOff } from "lucide-react";
import { AGENTS, STATUS_LABEL, type AgentBoard } from "@/lib/agents";
import type { AgentStatus } from "@/lib/api/types";
import { cn } from "@/lib/cn";

function StatusIcon({ status }: { status: AgentStatus }) {
  switch (status) {
    case "en_curso":
      return (
        <span className="grid size-6 animate-soft-pulse place-items-center rounded-full bg-accent-soft">
          <Loader2 className="size-3.5 animate-spin text-accent" aria-hidden />
        </span>
      );
    case "listo":
      return <CheckCircle2 className="size-6 text-success" aria-hidden />;
    case "error":
      return <AlertCircle className="size-6 text-danger" aria-hidden />;
    default:
      return <Circle className="size-6 text-line-strong" strokeDasharray="3 3" aria-hidden />;
  }
}

const statusStyle: Record<AgentStatus, string> = {
  en_espera: "text-faint",
  en_curso: "text-accent",
  listo: "text-success",
  error: "text-danger",
};

function formatMs(ms?: number) {
  if (ms === undefined) return null;
  return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`;
}

function AgentList({ board }: { board: AgentBoard }) {
  return (
    <ol className="relative">
      {AGENTS.map((agent, i) => {
        const snap = board[agent.id];
        const active = snap.status === "en_curso";
        return (
          <li key={agent.id} className="relative flex gap-3 pb-4 last:pb-0">
            {/* Línea que une los pasos */}
            {i < AGENTS.length - 1 && (
              <span
                aria-hidden
                className={cn(
                  "absolute top-7 left-3 h-[calc(100%-1.5rem)] w-px",
                  snap.status === "listo" ? "bg-success/40" : "bg-line",
                )}
              />
            )}
            <div className="relative z-10 shrink-0 bg-surface">
              <StatusIcon status={snap.status} />
            </div>
            <div className="min-w-0 flex-1 pt-0.5">
              <div className="flex items-baseline justify-between gap-2">
                <p className={cn("text-sm font-medium", snap.status === "en_espera" && "text-muted")}>{agent.name}</p>
                <span className={cn("shrink-0 text-xs font-medium", statusStyle[snap.status])}>
                  {STATUS_LABEL[snap.status]}
                </span>
              </div>
              <p className={cn("mt-0.5 text-xs", active ? "text-ink" : "text-muted")}>
                {snap.message ?? agent.description}
                {snap.status === "listo" && formatMs(snap.ms) && (
                  <span className="text-faint"> · {formatMs(snap.ms)}</span>
                )}
              </p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}

interface AgentPanelProps {
  board: AgentBoard;
  connectionLost?: boolean;
  /** En móvil se muestra plegado con un resumen. */
  collapsible?: boolean;
}

export function AgentPanel({ board, connectionLost, collapsible = false }: AgentPanelProps) {
  const statuses = Object.values(board).map((s) => s.status);
  const done = statuses.filter((s) => s === "listo").length;
  const working = AGENTS.find((a) => board[a.id].status === "en_curso");
  const failed = statuses.includes("error");

  const header = (
    <div className="flex items-center justify-between gap-3">
      <div className="min-w-0">
        <h2 className="text-sm font-semibold">Equipo de agentes</h2>
        <p className="truncate text-xs text-muted">
          {failed
            ? "Un agente tuvo un problema"
            : working
              ? `${working.name}: ${board[working.id].message ?? "trabajando"}`
              : `${done} de ${AGENTS.length} completados`}
        </p>
      </div>
      <div
        className="h-1.5 w-16 shrink-0 overflow-hidden rounded-full bg-subtle"
        role="progressbar"
        aria-label="Progreso de los agentes"
        aria-valuemin={0}
        aria-valuemax={AGENTS.length}
        aria-valuenow={done}
      >
        <div className="h-full rounded-full bg-accent transition-all duration-500" style={{ width: `${(done / AGENTS.length) * 100}%` }} />
      </div>
    </div>
  );

  const warning = connectionLost && (
    <p className="mt-3 flex items-center gap-2 rounded-lg bg-warning-soft px-3 py-2 text-xs text-warning" role="status">
      <WifiOff className="size-3.5" aria-hidden />
      Se perdió la conexión en vivo. Reintentando…
    </p>
  );

  if (collapsible) {
    return (
      <details className="group rounded-2xl border border-line bg-surface p-4 shadow-[var(--shadow-card)]">
        <summary className="flex cursor-pointer list-none items-center gap-3 [&::-webkit-details-marker]:hidden">
          <div className="min-w-0 flex-1">{header}</div>
          <ChevronDown className="size-4 shrink-0 text-muted transition-transform group-open:rotate-180" aria-hidden />
        </summary>
        {warning}
        <div className="mt-4">
          <AgentList board={board} />
        </div>
      </details>
    );
  }

  return (
    <section aria-label="Equipo de agentes" className="rounded-2xl border border-line bg-surface p-5 shadow-[var(--shadow-card)]">
      {header}
      {warning}
      <div className="mt-5">
        <AgentList board={board} />
      </div>
    </section>
  );
}
