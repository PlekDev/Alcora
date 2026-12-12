import { FlaskConical } from "lucide-react";
import { isMockMode } from "@/lib/config";

/**
 * Aviso visible de que los resultados son simulados.
 * Evita presentar datos ficticios como resultados reales.
 */
export function DemoBadge() {
  if (!isMockMode) return null;
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full border border-warning/25 bg-warning-soft px-2.5 py-1 text-xs font-medium text-warning"
      title="La interfaz usa datos ficticios. No hay conexión con el backend."
    >
      <FlaskConical className="size-3.5" aria-hidden />
      Modo demostración
    </span>
  );
}
