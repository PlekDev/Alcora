"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, Download, Eye, ExternalLink, FileText, Loader2 } from "lucide-react";
import { Button, buttonClasses } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Modal } from "@/components/ui/Modal";
import { LegalNotice } from "@/components/layout/LegalNotice";
import { api, ApiError, type CaseState, type Deliverable } from "@/lib/api/client";

/** Descarga un PDF de la API (o del mock) y guarda su URL local en caché. */
function useDeliverableUrls(caseId: string) {
  // Ref (no estado): la caché no necesita volver a pintar la pantalla.
  const urls = useRef<Record<string, string>>({});

  // Al desmontar, libera la memoria de los PDF descargados.
  useEffect(() => {
    const cache = urls.current;
    return () => Object.values(cache).forEach((u) => URL.revokeObjectURL(u));
  }, []);

  return useCallback(
    async (name: string): Promise<string> => {
      const cached = urls.current[name];
      if (cached) return cached;
      const blob = await api.downloadDeliverable(caseId, name);
      const url = URL.createObjectURL(blob);
      urls.current[name] = url;
      return url;
    },
    [caseId],
  );
}

function triggerDownload(url: string, filename: string) {
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
}

const errorText = (e: unknown) => (e instanceof ApiError ? e.message : "No pudimos obtener el documento.");

export function Deliverables({ caseState }: { caseState: CaseState }) {
  const getUrl = useDeliverableUrls(caseState.id);
  const [viewing, setViewing] = useState<{ doc: Deliverable; url: string | null; error?: string } | null>(null);
  const [downloading, setDownloading] = useState<string | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});

  if (caseState.phase === "redaccion" || caseState.deliverables.length === 0) {
    return (
      <div className="grid place-items-center px-6 py-16 text-center">
        <Loader2 className="mb-3 size-6 animate-spin text-accent" aria-hidden />
        <p className="font-medium">Preparando tus documentos</p>
        <p className="mt-1 max-w-sm text-sm text-muted">
          El redactor los escribe, el revisor comprueba fechas, montos y pruebas, y al final se arman los PDF.
        </p>
      </div>
    );
  }

  const view = async (doc: Deliverable) => {
    setViewing({ doc, url: null });
    try {
      const url = await getUrl(doc.name);
      setViewing((v) => (v?.doc.name === doc.name ? { doc, url } : v));
    } catch (e) {
      setViewing((v) => (v?.doc.name === doc.name ? { doc, url: null, error: errorText(e) } : v));
    }
  };

  const download = async (doc: Deliverable) => {
    setDownloading(doc.name);
    setErrors((prev) => {
      const next = { ...prev };
      delete next[doc.name];
      return next;
    });
    try {
      triggerDownload(await getUrl(doc.name), doc.name);
    } catch (e) {
      setErrors((prev) => ({ ...prev, [doc.name]: errorText(e) }));
    } finally {
      setDownloading(null);
    }
  };

  const nextSteps = caseState.strategy?.route ?? [];

  return (
    <div className="h-full overflow-y-auto px-4 py-5 sm:px-6">
      <h2 className="text-lg font-semibold">Tus documentos están listos</h2>
      <p className="mt-1 text-sm text-muted">
        Revísalos antes de usarlos. Alcora no envía nada: tú decides cuándo y cómo presentarlos.
      </p>

      <ul className="mt-5 grid gap-3">
        {caseState.deliverables.map((doc) => (
          <li key={doc.name}>
            <Card className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
              <div className="flex min-w-0 flex-1 items-center gap-3">
                <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-danger-soft text-danger">
                  <FileText className="size-5" aria-hidden />
                </span>
                <div className="min-w-0">
                  <p className="truncate font-medium">{doc.title}</p>
                  <p className="truncate text-sm text-muted">{doc.description ?? doc.name}</p>
                  {errors[doc.name] && (
                    <p role="alert" className="mt-1 flex items-center gap-1 text-xs text-danger">
                      <AlertCircle className="size-3.5" aria-hidden />
                      {errors[doc.name]}
                    </p>
                  )}
                </div>
              </div>
              <div className="flex shrink-0 gap-2">
                <Button variant="secondary" size="sm" onClick={() => void view(doc)} className="flex-1 sm:flex-none">
                  <Eye className="size-4" aria-hidden />
                  Ver
                </Button>
                <Button
                  size="sm"
                  onClick={() => void download(doc)}
                  loading={downloading === doc.name}
                  className="flex-1 sm:flex-none"
                  aria-label={`Descargar ${doc.title}`}
                >
                  {downloading !== doc.name && <Download className="size-4" aria-hidden />}
                  Descargar
                </Button>
              </div>
            </Card>
          </li>
        ))}
      </ul>

      {nextSteps.length > 0 && (
        <section className="mt-8">
          <h3 className="text-sm font-semibold">¿Y ahora qué hago?</h3>
          <ol className="mt-3 space-y-2">
            {nextSteps.map((step, i) => (
              <li key={`${step.title}-${i}`} className="flex gap-3 text-sm">
                <span className="font-semibold text-accent">{i + 1}.</span>
                <span>
                  <span className="font-medium">{step.title}.</span> <span className="text-muted">{step.detail}</span>
                </span>
              </li>
            ))}
          </ol>
        </section>
      )}

      <LegalNotice className="mt-8" />

      <Modal
        open={viewing !== null}
        onClose={() => setViewing(null)}
        title={viewing?.doc.title ?? "Documento"}
        description={viewing?.doc.name}
        size="xl"
        footer={
          viewing?.url && (
            <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
              <a href={viewing.url} target="_blank" rel="noreferrer" className={buttonClasses("secondary", "md")}>
                <ExternalLink className="size-4" aria-hidden />
                Abrir en otra pestaña
              </a>
              <a href={viewing.url} download={viewing.doc.name} className={buttonClasses("primary", "md")}>
                <Download className="size-4" aria-hidden />
                Descargar PDF
              </a>
            </div>
          )
        }
      >
        {viewing?.error ? (
          <p role="alert" className="flex items-center gap-2 text-sm text-danger">
            <AlertCircle className="size-4" aria-hidden />
            {viewing.error}
          </p>
        ) : viewing?.url ? (
          <iframe src={viewing.url} title={viewing.doc.title} className="h-[65dvh] w-full rounded-lg border border-line" />
        ) : (
          <div className="grid h-[40dvh] place-items-center">
            <Loader2 className="size-6 animate-spin text-accent" aria-label="Cargando documento" />
          </div>
        )}
      </Modal>
    </div>
  );
}
