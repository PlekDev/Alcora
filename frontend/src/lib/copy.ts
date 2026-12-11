/**
 * Textos compartidos de la interfaz. Lenguaje sencillo, sin tecnicismos.
 * Centralizarlos facilita que el equipo los revise (tarea D4).
 */

export const LEGAL_DISCLAIMER =
  "Alcora es una herramienta de autogestión y no sustituye la asesoría de una persona abogada. No enviamos nada por ti: tú decides qué hacer con los documentos.";

export const SCOPE_SUMMARY = [
  {
    title: "Depósito de renta",
    detail: "Tu arrendador no te devuelve el depósito. Solo Jalisco (Guadalajara y zona metropolitana).",
  },
  {
    title: "Problemas con una compra",
    detail: "Un pedido que no llegó, un producto defectuoso, una garantía no respetada o un cobro indebido.",
  },
] as const;

export const OUT_OF_SCOPE_AREAS = "Asuntos penales, familiares, laborales o con montos muy altos.";

export const RENTA_LAW_NOTE =
  "En Jalisco no hay una ley de arrendamiento aparte: la renta se rige por el Código Civil del Estado de Jalisco.";

/** Fuente de un hecho que salió del chat y no de un archivo. */
export const CHAT_SOURCE_LABEL = "Tu relato en la conversación";

export const FREE_LEGAL_HELP =
  "Si necesitas a una persona abogada y no puedes pagarla, las clínicas jurídicas gratuitas de las universidades y la defensoría pública pueden ayudarte.";
