import { AlertCircle, RotateCw } from "lucide-react";
import { Fragment, type ReactNode } from "react";
import type { PendingMessage } from "@/hooks/useCase";
import { cn } from "@/lib/cn";

/** Soporta solo **negritas** y saltos de línea: suficiente y seguro (sin HTML). */
function renderText(text: string): ReactNode {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") ? (
      <strong key={i} className="font-semibold">
        {part.slice(2, -2)}
      </strong>
    ) : (
      <Fragment key={i}>{part}</Fragment>
    ),
  );
}

export function MessageBubble({ message, onRetry }: { message: PendingMessage; onRetry?: () => void }) {
  const mine = message.role === "usuario";
  return (
    <li className={cn("flex animate-fade-up flex-col", mine ? "items-end" : "items-start")}>
      <span className="sr-only">{mine ? "Tú dijiste:" : "Alcora dijo:"}</span>
      <div
        className={cn(
          "max-w-[85%] rounded-2xl px-4 py-2.5 text-[15px] leading-relaxed whitespace-pre-line",
          mine ? "rounded-br-md bg-accent text-white" : "rounded-bl-md bg-subtle text-ink",
          message.pending && "opacity-60",
          message.failed && "bg-danger-soft text-ink ring-1 ring-danger/30",
        )}
      >
        {renderText(message.content)}
      </div>
      {message.failed && (
        <div className="mt-1 flex items-center gap-2 text-xs text-danger" role="alert">
          <AlertCircle className="size-3.5" aria-hidden />
          <span>{message.error ?? "No se envió."}</span>
          {onRetry && (
            <button type="button" onClick={onRetry} className="inline-flex items-center gap-1 font-medium underline">
              <RotateCw className="size-3" aria-hidden />
              Reintentar
            </button>
          )}
        </div>
      )}
      {message.pending && <span className="mt-1 text-xs text-faint">Enviando…</span>}
    </li>
  );
}

export function TypingIndicator() {
  return (
    <li className="flex items-start" aria-label="Alcora está escribiendo">
      <div className="flex gap-1 rounded-2xl rounded-bl-md bg-subtle px-4 py-3.5">
        {[0, 1, 2].map((i) => (
          <span
            key={i}
            className="size-1.5 animate-dot rounded-full bg-muted"
            style={{ animationDelay: `${i * 0.18}s` }}
          />
        ))}
      </div>
    </li>
  );
}
