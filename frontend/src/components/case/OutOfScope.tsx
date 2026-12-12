import { ArrowRight, Compass, HeartHandshake } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { LegalNotice } from "@/components/layout/LegalNotice";
import type { Referral } from "@/lib/api/types";
import { FREE_LEGAL_HELP, SCOPE_SUMMARY } from "@/lib/copy";

/** Pantalla de caso fuera de alcance (derivación). */
export function OutOfScope({ referral, onNewCase }: { referral: Referral | null; onNewCase: () => void }) {
  return (
    <div className="h-full overflow-y-auto px-4 py-6 sm:px-6">
      <div className="mx-auto max-w-xl">
        <span className="grid size-12 place-items-center rounded-2xl bg-warning-soft text-warning">
          <Compass className="size-6" aria-hidden />
        </span>
        <h2 className="mt-4 text-xl font-semibold tracking-tight">Este caso necesita otro tipo de ayuda</h2>
        <p className="mt-2 text-[15px] leading-relaxed text-muted">
          {referral?.reason ||
            "Por lo que nos contaste, tu situación está fuera de lo que Alcora puede resolver de forma segura."}
        </p>

        <section className="mt-6 rounded-2xl border border-line bg-surface p-5">
          <h3 className="flex items-center gap-2 text-sm font-semibold">
            <HeartHandshake className="size-4 text-accent" aria-hidden />
            Dónde puedes pedir ayuda
          </h3>
          <ul className="mt-3 space-y-2.5 text-sm">
            {(referral?.recommendations.length ? referral.recommendations : [FREE_LEGAL_HELP]).map((r) => (
              <li key={r} className="flex gap-2">
                <ArrowRight className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden />
                <span>{r}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="mt-4 rounded-2xl bg-subtle p-5">
          <h3 className="text-sm font-semibold">Alcora sí puede ayudarte con</h3>
          <ul className="mt-2 space-y-1 text-sm text-muted">
            {SCOPE_SUMMARY.map((s) => (
              <li key={s.title}>
                <span className="font-medium text-ink">{s.title}:</span> {s.detail}
              </li>
            ))}
          </ul>
        </section>

        <div className="mt-6">
          <Button variant="secondary" onClick={onNewCase}>
            Empezar otro caso
          </Button>
        </div>

        <LegalNotice className="mt-8" />
      </div>
    </div>
  );
}
