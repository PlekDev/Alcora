"use client";

import { useState } from "react";
import { AlertCircle, FileText, MessageSquareText, Plus, Scale, Compass } from "lucide-react";
import { useCase } from "@/hooks/useCase";
import { AGENTS } from "@/lib/agents";
import type { CasePhase } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { AgentPanel } from "@/components/agents/AgentPanel";
import { ChatPanel } from "@/components/chat/ChatPanel";
import { Deliverables } from "@/components/deliverables/Deliverables";
import { StrategyReview } from "@/components/review/StrategyReview";
import { Brand } from "@/components/layout/Brand";
import { DemoBadge } from "@/components/layout/DemoBadge";
import { LegalNotice } from "@/components/layout/LegalNotice";
import { Button } from "@/components/ui/Button";
import { CaseProgress } from "./CaseProgress";
import { OutOfScope } from "./OutOfScope";

type Tab = "chat" | "estrategia" | "documentos" | "resultado";

/** Pestaña que se abre sola al cambiar de fase. */
function defaultTab(phase: CasePhase, hasStrategy: boolean): Tab {
  switch (phase) {
    case "esperando_aprobacion":
      return "estrategia";
    case "analisis":
      return hasStrategy ? "estrategia" : "chat";
    case "redaccion":
    case "entregado":
      return "documentos";
    case "fuera_de_alcance":
      return "resultado";
    default:
      return "chat";
  }
}

function NewCaseButton({ onConfirm }: { onConfirm: () => void }) {
  const [confirming, setConfirming] = useState(false);
  if (!confirming) {
    return (
      <Button variant="ghost" size="sm" onClick={() => setConfirming(true)}>
        <Plus className="size-4" aria-hidden />
        <span className="hidden sm:inline">Nuevo caso</span>
      </Button>
    );
  }
  return (
    <div className="flex items-center gap-1 text-sm" role="group" aria-label="Confirmar nuevo caso">
      <span className="hidden text-muted md:inline">¿Empezar de cero?</span>
      <Button
        variant="danger"
        size="sm"
        onClick={() => {
          setConfirming(false);
          onConfirm();
        }}
      >
        Sí
      </Button>
      <Button variant="ghost" size="sm" onClick={() => setConfirming(false)} autoFocus>
        No
      </Button>
    </div>
  );
}

export function CaseWorkspace() {
  const controller = useCase();
  const { caseState, loadError, board, lastEvent, connectionLost } = controller;

  // La pestaña elegida por la persona vale solo dentro de la fase en que la eligió;
  // al cambiar de fase se abre la pestaña por defecto (sin efectos ni estados duplicados).
  const [selection, setSelection] = useState<{ tab: Tab; phase: CasePhase } | null>(null);

  const phase = caseState?.phase ?? "entrevista";
  const hasStrategy = !!caseState?.strategy;
  const outOfScope = phase === "fuera_de_alcance";
  const showStrategy = !outOfScope && phase !== "entrevista";
  const showDocs = phase === "redaccion" || phase === "entregado";

  const tabs: { id: Tab; label: string; icon: typeof Scale; visible: boolean; attention?: boolean }[] = [
    { id: "chat", label: "Conversación", icon: MessageSquareText, visible: true },
    { id: "resultado", label: "Resultado", icon: Compass, visible: outOfScope },
    {
      id: "estrategia",
      label: "Estrategia",
      icon: Scale,
      visible: showStrategy,
      attention: phase === "esperando_aprobacion",
    },
    { id: "documentos", label: "Documentos", icon: FileText, visible: showDocs, attention: phase === "entregado" },
  ];
  const visibleTabs = tabs.filter((t) => t.visible);
  const selected = selection?.phase === phase ? selection.tab : defaultTab(phase, hasStrategy);
  const active = visibleTabs.some((t) => t.id === selected) ? selected : "chat";

  const lastAgentName = lastEvent ? AGENTS.find((a) => a.id === lastEvent.agente)?.name : null;

  return (
    <div className="flex h-dvh flex-col">
      {/* Encabezado */}
      <header className="shrink-0 border-b border-line bg-surface/80 backdrop-blur">
        <div className="mx-auto flex h-14 w-full max-w-7xl items-center justify-between gap-3 px-4 sm:px-6">
          <Brand />
          {caseState && !outOfScope && <CaseProgress phase={phase} className="hidden md:flex" />}
          <div className="flex items-center gap-2">
            <DemoBadge />
            {caseState && <NewCaseButton onConfirm={controller.startNewCase} />}
          </div>
        </div>
        {caseState && !outOfScope && (
          <div className="border-t border-line px-4 py-2 md:hidden">
            <CaseProgress phase={phase} />
          </div>
        )}
      </header>

      {/* Anuncio para lectores de pantalla */}
      <p className="sr-only" aria-live="polite">
        {lastEvent && lastAgentName ? `${lastAgentName}: ${lastEvent.mensaje}` : ""}
      </p>

      {loadError ? (
        <main className="grid flex-1 place-items-center p-6">
          <div className="max-w-sm text-center" role="alert">
            <AlertCircle className="mx-auto mb-3 size-8 text-danger" aria-hidden />
            <p className="font-medium">No pudimos abrir tu caso</p>
            <p className="mt-1 text-sm text-muted">{loadError}</p>
            <Button className="mt-4" onClick={controller.retryLoad}>
              Reintentar
            </Button>
          </div>
        </main>
      ) : (
        <main className="mx-auto grid min-h-0 w-full max-w-7xl flex-1 gap-4 p-3 sm:p-4 lg:grid-cols-[minmax(0,1fr)_340px] lg:gap-5 lg:p-6">
          {/* Panel de agentes plegable en móvil */}
          <div className="lg:hidden">
            <AgentPanel board={board} connectionLost={connectionLost} collapsible />
          </div>

          {/* Área principal */}
          <section className="flex min-h-[60dvh] flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-[var(--shadow-card)] lg:min-h-0">
            {visibleTabs.length > 1 && (
              <div role="tablist" aria-label="Secciones del caso" className="flex shrink-0 gap-1 border-b border-line px-2 pt-2">
                {visibleTabs.map((t) => (
                  <button
                    key={t.id}
                    role="tab"
                    id={`tab-${t.id}`}
                    aria-selected={active === t.id}
                    aria-controls="panel-principal"
                    onClick={() => setSelection({ tab: t.id, phase })}
                    className={cn(
                      "relative flex items-center gap-2 rounded-t-lg px-3 py-2.5 text-sm font-medium transition-colors",
                      active === t.id ? "text-ink" : "text-muted hover:text-ink",
                    )}
                  >
                    <t.icon className="size-4" aria-hidden />
                    {t.label}
                    {t.attention && active !== t.id && (
                      <span className="size-2 rounded-full bg-accent" aria-label="(requiere tu atención)" />
                    )}
                    {active === t.id && <span aria-hidden className="absolute inset-x-2 -bottom-px h-0.5 rounded-full bg-accent" />}
                  </button>
                ))}
              </div>
            )}

            <div id="panel-principal" role="tabpanel" aria-labelledby={`tab-${active}`} className="min-h-0 flex-1">
              {!caseState ? (
                <div className="space-y-3 p-6" aria-busy="true" aria-label="Cargando tu caso">
                  <div className="h-12 w-3/4 animate-pulse rounded-2xl bg-subtle" />
                  <div className="ml-auto h-10 w-1/2 animate-pulse rounded-2xl bg-subtle" />
                  <div className="h-16 w-2/3 animate-pulse rounded-2xl bg-subtle" />
                </div>
              ) : active === "chat" ? (
                <ChatPanel controller={controller} />
              ) : active === "estrategia" ? (
                <StrategyReview
                  caseState={caseState}
                  localFileUrls={controller.localFileUrls}
                  busy={controller.approvalBusy}
                  error={controller.approvalError}
                  onSubmit={controller.submitApproval}
                />
              ) : active === "documentos" ? (
                <Deliverables caseState={caseState} />
              ) : (
                <OutOfScope referral={caseState.referral} onNewCase={controller.startNewCase} />
              )}
            </div>
          </section>

          {/* Panel lateral en escritorio */}
          <aside className="hidden min-h-0 flex-col gap-4 overflow-y-auto lg:flex">
            <AgentPanel board={board} connectionLost={connectionLost} />
            <LegalNotice compact className="px-1" />
          </aside>
        </main>
      )}
    </div>
  );
}
