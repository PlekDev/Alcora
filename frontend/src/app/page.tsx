import Link from "next/link";
import { ArrowRight, Check, FileCheck2, MessageSquareText, Paperclip, X } from "lucide-react";
import { Brand } from "@/components/layout/Brand";
import { DemoBadge } from "@/components/layout/DemoBadge";
import { LegalNotice } from "@/components/layout/LegalNotice";
import { buttonClasses } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { OUT_OF_SCOPE_AREAS, RENTA_LAW_NOTE, SCOPE_SUMMARY } from "@/lib/copy";

const STEPS = [
  {
    icon: MessageSquareText,
    title: "Cuéntanos qué pasó",
    detail: "Con tus palabras, como se lo contarías a una amistad. Te preguntamos lo que falte.",
  },
  {
    icon: Paperclip,
    title: "Sube tus pruebas",
    detail: "Contrato, capturas de chats, fotos o tickets. Alcora los lee y ordena los hechos.",
  },
  {
    icon: FileCheck2,
    title: "Aprueba y descarga",
    detail: "Revisas la estrategia y obtienes tus documentos en PDF, listos para presentar.",
  },
];

export default function Home() {
  return (
    <div className="flex min-h-full flex-1 flex-col">
      <header className="mx-auto flex w-full max-w-5xl items-center justify-between px-4 py-4 sm:px-6">
        <Brand />
        <DemoBadge />
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 px-4 sm:px-6">
        {/* Hero */}
        <section className="animate-fade-up py-12 sm:py-20">
          <p className="mb-4 inline-flex rounded-full bg-accent-soft px-3 py-1 text-sm font-medium text-accent">
            Autogestión legal, sin tecnicismos
          </p>
          <h1 className="max-w-3xl text-4xl font-semibold tracking-tight text-balance sm:text-5xl">
            Tu reclamo, listo para presentar.
          </h1>
          <p className="mt-5 max-w-2xl text-lg text-pretty text-muted">
            Cuéntale a Alcora tu problema y sube tus pruebas. Un equipo de agentes prepara tu carta, una cronología con
            anexos y, si aplica, el borrador de tu queja. Tú solo apruebas.
          </p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
            <Link href="/caso" className={buttonClasses("primary", "lg")}>
              Empezar mi caso
            </Link>
            <span className="text-sm text-muted">Gratis · Toma unos 5 minutos · No enviamos nada por ti</span>
          </div>
        </section>

        {/* Cómo funciona */}
        <section aria-labelledby="como-funciona" className="pb-14">
          <h2 id="como-funciona" className="mb-5 text-sm font-semibold tracking-wide text-faint uppercase">
            Cómo funciona
          </h2>
          <ol className="grid gap-4 sm:grid-cols-3">
            {STEPS.map((step, i) => (
              <li key={step.title}>
                <Card className="h-full p-5">
                  <div className="mb-4 flex items-center gap-3">
                    <span className="grid size-9 place-items-center rounded-xl bg-accent-soft text-accent">
                      <step.icon className="size-[18px]" aria-hidden />
                    </span>
                    <span className="text-sm font-medium text-faint">Paso {i + 1}</span>
                  </div>
                  <h3 className="font-semibold">{step.title}</h3>
                  <p className="mt-1.5 text-sm text-muted">{step.detail}</p>
                </Card>
              </li>
            ))}
          </ol>
        </section>

        {/* Alcance */}
        <section aria-labelledby="alcance" className="grid gap-4 pb-14 md:grid-cols-2">
          <Card className="p-6">
            <h2 id="alcance" className="font-semibold">
              Con qué te ayudamos
            </h2>
            <ul className="mt-4 space-y-4">
              {SCOPE_SUMMARY.map((item) => (
                <li key={item.title} className="flex gap-3">
                  <Check className="mt-0.5 size-5 shrink-0 text-success" aria-hidden />
                  <div>
                    <p className="font-medium">{item.title}</p>
                    <p className="text-sm text-muted">{item.detail}</p>
                  </div>
                </li>
              ))}
            </ul>
            <p className="mt-5 border-t border-line pt-4 text-xs text-muted">{RENTA_LAW_NOTE}</p>
          </Card>
          <Card className="p-6">
            <h2 className="font-semibold">Lo que no cubrimos</h2>
            <div className="mt-4 flex gap-3">
              <X className="mt-0.5 size-5 shrink-0 text-danger" aria-hidden />
              <div>
                <p className="font-medium">{OUT_OF_SCOPE_AREAS}</p>
                <p className="mt-1 text-sm text-muted">
                  Si tu caso es de este tipo, Alcora te lo dice y te recomienda dónde pedir ayuda profesional o gratuita.
                </p>
              </div>
            </div>
          </Card>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto w-full max-w-5xl px-4 py-6 sm:px-6">
          <LegalNotice compact />
        </div>
      </footer>
    </div>
  );
}
