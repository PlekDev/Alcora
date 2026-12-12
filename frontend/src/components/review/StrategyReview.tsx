"use client";

import { useState, type ReactNode } from "react";
import { AlertTriangle, BookOpen, CalendarClock, CheckCircle2, Clock, ExternalLink, Loader2, PencilLine } from "lucide-react";
import { Button } from "@/components/ui/Button";
import type { CaseState } from "@/lib/api/types";
import { formatMoney } from "@/lib/format";
import { cn } from "@/lib/cn";
import { Timeline } from "./Timeline";
import type { LocalFileUrls } from "./EvidenceModal";

interface StrategyReviewProps {
  caseState: CaseState;
  localFileUrls: LocalFileUrls;
  busy: boolean;
  error: string | null;
  onSubmit: (approved: boolean, comments?: string) => Promise<boolean>;
}

function Section({ icon, title, children }: { icon: ReactNode; title: string; children: ReactNode }) {
  return (
    <section className="border-t border-line py-5 first:border-t-0 first:pt-0">
      <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold">
        <span className="text-accent">{icon}</span>
        {title}
      </h3>
      {children}
    </section>
  );
}

/** Pantalla de revisión de la estrategia (interrupt del grafo). */
export function StrategyReview({ caseState, localFileUrls, busy, error, onSubmit }: StrategyReviewProps) {
  const [adjusting, setAdjusting] = useState(false);
  const [comments, setComments] = useState("");
  const { strategy, phase, timeline, evidence, legalBasis } = caseState;

  const waiting = phase === "esperando_aprobacion";
  const recalculating = phase === "analisis";
  const approved = phase === "redaccion" || phase === "entregado";

  if (!strategy) {
    return (
      <div className="grid place-items-center px-6 py-16 text-center">
        <Loader2 className="mb-3 size-6 animate-spin text-accent" aria-hidden />
        <p className="font-medium">Los agentes están preparando tu estrategia</p>
        <p className="mt-1 max-w-sm text-sm text-muted">
          Puedes seguir su avance en el panel. Te avisaremos cuando necesitemos tu aprobación.
        </p>
      </div>
    );
  }

  const sendAdjustments = async () => {
    if (!comments.trim()) return;
    if (await onSubmit(false, comments.trim())) {
      setComments("");
      setAdjusting(false);
    }
  };

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-6">
        {/* Estado de la revisión */}
        <div
          role="status"
          className={cn(
            "mb-6 flex items-start gap-3 rounded-xl px-4 py-3 text-sm",
            waiting && "bg-accent-soft text-accent-strong",
            recalculating && "bg-subtle text-muted",
            approved && "bg-success-soft text-success",
          )}
        >
          {waiting && <Clock className="mt-0.5 size-4 shrink-0" aria-hidden />}
          {recalculating && <Loader2 className="mt-0.5 size-4 shrink-0 animate-spin" aria-hidden />}
          {approved && <CheckCircle2 className="mt-0.5 size-4 shrink-0" aria-hidden />}
          <p>
            {waiting && "Revisa la propuesta. Nada se redacta hasta que tú la apruebes."}
            {recalculating && "El estratega está ajustando la propuesta con tus comentarios…"}
            {approved && "Aprobaste esta estrategia. Tus documentos se preparan con base en ella."}
          </p>
        </div>

        <div className={cn(recalculating && "pointer-events-none opacity-50 transition-opacity")}>
          <Section icon={<CheckCircle2 className="size-4" />} title="Nuestra propuesta">
            <p className="text-[15px] leading-relaxed">{strategy.summary}</p>
            {strategy.amount ? (
              <div className="mt-4 inline-flex flex-col rounded-xl border border-line bg-subtle px-4 py-3">
                <span className="text-xs text-muted">Monto a reclamar</span>
                <span className="text-2xl font-semibold tracking-tight">
                  {formatMoney(strategy.amount, strategy.currency || "MXN")}
                </span>
              </div>
            ) : null}
          </Section>

          <Section icon={<PencilLine className="size-4" />} title="Pasos a seguir">
            <ol className="space-y-3">
              {strategy.route.map((step, i) => (
                <li key={`${step.title}-${i}`} className="flex gap-3">
                  <span className="grid size-6 shrink-0 place-items-center rounded-full bg-accent text-xs font-semibold text-white">
                    {i + 1}
                  </span>
                  <div>
                    <p className="text-sm font-medium">{step.title}</p>
                    {step.detail && <p className="text-sm text-muted">{step.detail}</p>}
                  </div>
                </li>
              ))}
            </ol>
          </Section>

          {strategy.deadlines.length > 0 && (
            <Section icon={<CalendarClock className="size-4" />} title="Plazos">
              <ul className="list-disc space-y-1 pl-5 text-sm text-muted">
                {strategy.deadlines.map((d) => (
                  <li key={d}>{d}</li>
                ))}
              </ul>
            </Section>
          )}

          {strategy.risks.length > 0 && (
            <Section icon={<AlertTriangle className="size-4" />} title="Riesgos a considerar">
              <ul className="space-y-2">
                {strategy.risks.map((r) => (
                  <li key={r} className="rounded-lg bg-warning-soft px-3 py-2 text-sm text-ink">
                    {r}
                  </li>
                ))}
              </ul>
            </Section>
          )}

          <Section icon={<CalendarClock className="size-4" />} title="Cronología de los hechos">
            <p className="mb-3 text-xs text-muted">Toca un hecho para ver la prueba que lo respalda.</p>
            <Timeline timeline={timeline} evidence={evidence} localFileUrls={localFileUrls} />
          </Section>

          {legalBasis.length > 0 && (
            <Section icon={<BookOpen className="size-4" />} title="Base legal">
              <ul className="space-y-3">
                {legalBasis.map((l) => (
                  <li key={l.id} className="rounded-xl border border-line p-3">
                    <p className="text-sm font-medium">
                      {l.norm}
                      {l.article && <span className="text-muted"> · {l.article}</span>}
                    </p>
                    <p className="mt-1 text-sm text-muted">{l.text}</p>
                    {l.url && (
                      <a
                        href={l.url}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline"
                      >
                        Ver fuente oficial
                        <ExternalLink className="size-3" aria-hidden />
                      </a>
                    )}
                  </li>
                ))}
              </ul>
            </Section>
          )}
        </div>
      </div>

      {/* Acciones de aprobación */}
      {waiting && (
        <div className="border-t border-line bg-surface p-3 sm:p-4">
          {error && (
            <p role="alert" className="mb-3 rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
              {error}
            </p>
          )}
          {adjusting ? (
            <div className="space-y-3">
              <label htmlFor="ajustes" className="block text-sm font-medium">
                ¿Qué quieres cambiar?
              </label>
              <textarea
                id="ajustes"
                value={comments}
                onChange={(e) => setComments(e.target.value)}
                rows={3}
                autoFocus
                placeholder="Por ejemplo: el depósito fue de $10,000, no de $12,000."
                className="w-full resize-none rounded-xl border border-line-strong bg-surface px-3 py-2 text-sm outline-none focus:border-accent"
              />
              <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
                <Button variant="ghost" onClick={() => setAdjusting(false)} disabled={busy}>
                  Cancelar
                </Button>
                <Button onClick={sendAdjustments} loading={busy} disabled={!comments.trim()}>
                  Enviar ajustes
                </Button>
              </div>
            </div>
          ) : (
            <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-end">
              <Button variant="secondary" onClick={() => setAdjusting(true)} disabled={busy}>
                Pedir ajustes
              </Button>
              <Button onClick={() => void onSubmit(true)} loading={busy}>
                <CheckCircle2 className="size-4" aria-hidden />
                Aprobar estrategia
              </Button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
