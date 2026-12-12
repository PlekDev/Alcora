import { Check } from "lucide-react";
import type { CasePhase } from "@/lib/api/types";
import { cn } from "@/lib/cn";

const STEPS = ["Tu caso", "Análisis", "Revisión", "Documentos"] as const;

const PHASE_INDEX: Record<CasePhase, number> = {
  entrevista: 0,
  analisis: 1,
  esperando_aprobacion: 2,
  redaccion: 3,
  entregado: 4, // todos completos
  fuera_de_alcance: 0,
};

/** Indicador de progreso en 4 pasos, comprensible sin saber de derecho. */
export function CaseProgress({ phase, className }: { phase: CasePhase; className?: string }) {
  const current = PHASE_INDEX[phase];
  return (
    <ol className={cn("flex items-center gap-1.5 sm:gap-2", className)} aria-label="Progreso del caso">
      {STEPS.map((label, i) => {
        const done = i < current;
        const active = i === current;
        return (
          <li key={label} className="flex items-center gap-1.5 sm:gap-2" aria-current={active ? "step" : undefined}>
            <span
              className={cn(
                "flex items-center gap-1.5 rounded-full px-2 py-1 text-xs font-medium whitespace-nowrap sm:px-2.5",
                done && "text-success",
                active && "bg-accent-soft text-accent",
                !done && !active && "text-faint",
              )}
            >
              <span
                className={cn(
                  "grid size-4 place-items-center rounded-full text-[10px]",
                  done && "bg-success text-white",
                  active && "bg-accent text-white",
                  !done && !active && "border border-line-strong",
                )}
                aria-hidden
              >
                {done ? <Check className="size-2.5" strokeWidth={3} /> : i + 1}
              </span>
              <span className={cn(!active && "hidden sm:inline")}>{label}</span>
              <span className="sr-only">{done ? "(completado)" : active ? "(actual)" : "(pendiente)"}</span>
            </span>
            {i < STEPS.length - 1 && <span aria-hidden className="h-px w-3 bg-line-strong sm:w-5" />}
          </li>
        );
      })}
    </ol>
  );
}
