/**
 * Punto único de acceso a la API. Los componentes importan `api` desde aquí
 * y nunca saben si hablan con FastAPI o con el simulador.
 *
 * Cambiar a la API real: NEXT_PUBLIC_API_MODE=api en frontend/.env.local
 */
import { isMockMode } from "@/lib/config";
import { httpApi } from "./http";
import { mockApi } from "./mock";
import type { AlcoraApi } from "./types";

export const api: AlcoraApi = isMockMode ? mockApi : httpApi;

export * from "./types";
