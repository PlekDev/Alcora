/**
 * Configuración del frontend leída de variables de entorno públicas.
 * Next.js sustituye `process.env.NEXT_PUBLIC_*` al compilar.
 */

export type ApiMode = "mock" | "api";

const rawMode = process.env.NEXT_PUBLIC_API_MODE;

export const config = {
  /** "mock" por defecto: la demo funciona aunque el backend no esté listo. */
  apiMode: (rawMode === "api" ? "api" : "mock") as ApiMode,
  apiUrl: (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, ""),
  maxUploadMb: Number(process.env.NEXT_PUBLIC_MAX_UPLOAD_MB ?? 20) || 20,
} as const;

export const isMockMode = config.apiMode === "mock";
