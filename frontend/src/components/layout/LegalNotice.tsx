import { Info } from "lucide-react";
import { LEGAL_DISCLAIMER } from "@/lib/copy";
import { cn } from "@/lib/cn";

/** Aviso legal: Alcora no sustituye a un abogado (PLAN.md §0). */
export function LegalNotice({ compact = false, className }: { compact?: boolean; className?: string }) {
  return (
    <p
      role="note"
      className={cn(
        "flex items-start gap-2 text-muted",
        compact ? "text-xs" : "rounded-xl border border-line bg-subtle px-4 py-3 text-sm",
        className,
      )}
    >
      <Info className={cn("mt-0.5 shrink-0", compact ? "size-3.5" : "size-4")} aria-hidden />
      <span>{LEGAL_DISCLAIMER}</span>
    </p>
  );
}
