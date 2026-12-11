"use client";

import { useState } from "react";
import { ChevronRight, Paperclip } from "lucide-react";
import type { EvidenceItem, TimelineEntry } from "@/lib/api/types";
import { formatDate, formatMoney } from "@/lib/format";
import { EvidenceModal, type LocalFileUrls } from "./EvidenceModal";

interface TimelineProps {
  timeline: TimelineEntry[];
  evidence: EvidenceItem[];
  localFileUrls: LocalFileUrls;
}

/** Cronología: cada hecho abre las pruebas que lo respaldan. */
export function Timeline({ timeline, evidence, localFileUrls }: TimelineProps) {
  const [selected, setSelected] = useState<TimelineEntry | null>(null);
  const sorted = [...timeline].sort((a, b) => a.date.localeCompare(b.date));

  if (sorted.length === 0) {
    return <p className="text-sm text-muted">Todavía no hay hechos en la cronología.</p>;
  }

  return (
    <>
      <ol className="relative space-y-1 border-l border-line pl-5">
        {sorted.map((entry) => {
          const count = entry.evidenceIds.length;
          return (
            <li key={entry.id} className="relative">
              <span aria-hidden className="absolute top-4 -left-[25px] size-2.5 rounded-full border-2 border-surface bg-accent" />
              <button
                type="button"
                onClick={() => setSelected(entry)}
                className="group flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors hover:bg-subtle"
              >
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-medium text-muted">{formatDate(entry.date)}</p>
                  <p className="text-sm font-medium">
                    {entry.description}
                    {entry.amount ? <span className="text-muted"> · {formatMoney(entry.amount)}</span> : null}
                  </p>
                  <p className="mt-0.5 flex items-center gap-1 text-xs text-accent">
                    <Paperclip className="size-3" aria-hidden />
                    {count === 0 ? "Sin prueba" : `Ver ${count === 1 ? "prueba" : `${count} pruebas`}`}
                  </p>
                </div>
                <ChevronRight className="size-4 shrink-0 text-faint group-hover:text-ink" aria-hidden />
              </button>
            </li>
          );
        })}
      </ol>
      <EvidenceModal
        entry={selected}
        evidence={evidence}
        localFileUrls={localFileUrls}
        onClose={() => setSelected(null)}
      />
    </>
  );
}
