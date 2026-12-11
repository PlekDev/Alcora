import { config } from "@/lib/config";

/** Tipos aceptados como prueba: documentos e imágenes (capturas, fotos). */
export const ACCEPTED_TYPES: Record<string, string> = {
  "application/pdf": "PDF",
  "image/jpeg": "JPG",
  "image/png": "PNG",
  "image/webp": "WEBP",
  "image/heic": "HEIC",
};

export const ACCEPT_ATTR = [...Object.keys(ACCEPTED_TYPES), ".heic"].join(",");

export function validateFile(file: File): string | null {
  const isHeic = /\.heic$/i.test(file.name);
  if (!ACCEPTED_TYPES[file.type] && !isHeic) {
    return "Solo aceptamos PDF o imágenes (JPG, PNG, WEBP, HEIC).";
  }
  if (file.size > config.maxUploadMb * 1024 * 1024) {
    return `El archivo pesa más de ${config.maxUploadMb} MB.`;
  }
  if (file.size === 0) return "El archivo está vacío.";
  return null;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function isImage(mimeType: string, name = ""): boolean {
  return mimeType.startsWith("image/") || /\.(jpe?g|png|webp|heic)$/i.test(name);
}
