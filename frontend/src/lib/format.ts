/** Formatos en español de México. */

export function formatDate(iso: string): string {
  if (!iso) return "Fecha sin confirmar";
  // Fechas "YYYY-MM-DD" se interpretan a mediodía para evitar saltos de zona horaria.
  const date = new Date(/^\d{4}-\d{2}-\d{2}$/.test(iso) ? `${iso}T12:00:00` : iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleDateString("es-MX", { day: "numeric", month: "long", year: "numeric" });
}

export function formatMoney(amount: number, currency = "MXN"): string {
  return new Intl.NumberFormat("es-MX", { style: "currency", currency, maximumFractionDigits: 2 }).format(amount);
}
