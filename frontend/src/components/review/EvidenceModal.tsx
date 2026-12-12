"use client";

import { FileText, MessageSquareText, Quote } from "lucide-react";
import { Modal } from "@/components/ui/Modal";
import type { EvidenceItem, TimelineEntry } from "@/lib/api/types";
import { formatDate } from "@/lib/format";
import { isImage } from "@/lib/files";
import { CHAT_SOURCE_LABEL } from "@/lib/copy";

export type LocalFileUrls = Record<string, { url: string; mimeType: string }>;

interface EvidenceModalProps {
  entry: TimelineEntry | null;
  evidence: EvidenceItem[];
  localFileUrls: LocalFileUrls;
  onClose: () => void;
}

/** Muestra las pruebas que respaldan un hecho de la cronología. */
export function EvidenceModal({ entry, evidence, localFileUrls, onClose }: EvidenceModalProps) {
  const items = entry ? evidence.filter((e) => entry.evidenceIds.includes(e.id)) : [];
  return (
    <Modal
      open={entry !== null}
      onClose={onClose}
      title={entry?.description ?? "Prueba"}
      description={entry ? formatDate(entry.date) : undefined}
      size="lg"
    >
      {items.length === 0 ? (
        <p className="text-sm text-muted">Este hecho todavía no tiene pruebas asociadas.</p>
      ) : (
        <ul className="space-y-5">
          {items.map((item) => {
            const local = localFileUrls[item.file];
            return (
              <li key={item.id}>
                <div className="mb-2 flex items-center gap-2 text-sm">
                  {local ? (
                    <FileText className="size-4 text-muted" aria-hidden />
                  ) : (
                    <MessageSquareText className="size-4 text-muted" aria-hidden />
                  )}
                  <span className="font-medium">{item.file || "Sin archivo"}</span>
                  {item.page ? <span className="text-muted">· página {item.page}</span> : null}
                </div>
                {item.quote && (
                  <blockquote className="flex gap-2 rounded-xl border-l-4 border-accent bg-accent-soft/60 px-4 py-3 text-sm">
                    <Quote className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden />
                    <span>{item.quote}</span>
                  </blockquote>
                )}
                {local ? (
                  <div className="mt-3 overflow-hidden rounded-xl border border-line bg-subtle">
                    {isImage(local.mimeType, item.file) ? (
                      // eslint-disable-next-line @next/next/no-img-element -- archivo local (blob:)
                      <img src={local.url} alt={`Prueba: ${item.file}`} className="max-h-[50dvh] w-full object-contain" />
                    ) : (
                      <iframe
                        src={`${local.url}#page=${item.page ?? 1}`}
                        title={`Prueba: ${item.file}`}
                        className="h-[50dvh] w-full"
                      />
                    )}
                  </div>
                ) : (
                  <p className="mt-2 text-xs text-muted">
                    {item.file === CHAT_SOURCE_LABEL
                      ? "Este dato sale de lo que nos contaste en el chat."
                      : "La vista previa solo está disponible para archivos que subiste en esta sesión."}
                  </p>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </Modal>
  );
}
