import { AlertCircle, CheckCircle2, FileText, Loader2, RotateCw, X } from "lucide-react";
import type { LocalUpload } from "@/hooks/useCase";
import { formatBytes, isImage } from "@/lib/files";
import { cn } from "@/lib/cn";

interface UploadListProps {
  uploads: LocalUpload[];
  onRetry: (localId: string) => void;
  onRemove: (localId: string) => void;
}

/** Archivos que la persona adjuntó, con su estado de carga. */
export function UploadList({ uploads, onRetry, onRemove }: UploadListProps) {
  if (uploads.length === 0) return null;
  const done = uploads.filter((u) => u.status === "listo").length;
  return (
    <div className="border-t border-line px-4 pt-3">
      <p className="mb-2 text-xs font-medium text-muted" aria-live="polite">
        Pruebas: {done} de {uploads.length} subidas
      </p>
      <ul className="flex gap-2 overflow-x-auto pb-3">
        {uploads.map((u) => (
          <li
            key={u.localId}
            className={cn(
              "flex w-56 shrink-0 items-center gap-2.5 rounded-xl border bg-surface p-2",
              u.status === "error" ? "border-danger/40" : "border-line",
            )}
          >
            <div className="grid size-10 shrink-0 place-items-center overflow-hidden rounded-lg bg-subtle">
              {isImage(u.file.type, u.file.name) && u.status !== "error" ? (
                // eslint-disable-next-line @next/next/no-img-element -- URL local (blob:), no pasa por next/image
                <img src={u.previewUrl} alt="" className="size-full object-cover" />
              ) : (
                <FileText className="size-5 text-muted" aria-hidden />
              )}
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium" title={u.file.name}>
                {u.file.name}
              </p>
              <p className={cn("truncate text-xs", u.status === "error" ? "text-danger" : "text-muted")}>
                {u.status === "subiendo" && "Subiendo…"}
                {u.status === "listo" && formatBytes(u.file.size)}
                {u.status === "error" && (u.error ?? "Error al subir")}
              </p>
            </div>
            <div className="flex shrink-0 items-center">
              {u.status === "subiendo" && <Loader2 className="size-4 animate-spin text-accent" aria-label="Subiendo" />}
              {u.status === "listo" && <CheckCircle2 className="size-4 text-success" aria-label="Subido" />}
              {u.status === "error" && (
                <>
                  <AlertCircle className="size-4 text-danger" aria-hidden />
                  {u.retryable && (
                    <button
                      type="button"
                      onClick={() => onRetry(u.localId)}
                      className="rounded p-1 text-muted hover:text-ink"
                      aria-label={`Reintentar ${u.file.name}`}
                    >
                      <RotateCw className="size-3.5" />
                    </button>
                  )}
                </>
              )}
              {u.status === "error" && (
                <button
                  type="button"
                  onClick={() => onRemove(u.localId)}
                  className="rounded p-1 text-muted hover:text-ink"
                  aria-label={`Quitar ${u.file.name}`}
                >
                  <X className="size-3.5" />
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
