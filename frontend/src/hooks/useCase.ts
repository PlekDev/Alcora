"use client";

/**
 * Hook central del caso: crea/recupera el caso, envía mensajes, sube
 * archivos, escucha eventos de agentes y envía la aprobación.
 * Solo habla con `api` (client.ts), así funciona igual con mock o con FastAPI.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError, type AgentEvent, type CaseState, type ChatMessage } from "@/lib/api/client";
import { boardFromPhase, mergeBoards, type AgentBoard, type AgentSnapshot } from "@/lib/agents";
import { validateFile } from "@/lib/files";

const CASE_KEY = "alcora.caseId";

export type UploadStatus = "subiendo" | "listo" | "error";

export interface LocalUpload {
  localId: string;
  file: File;
  status: UploadStatus;
  error?: string;
  /** false si el archivo no pasó la validación (tipo o tamaño): reintentar no sirve. */
  retryable: boolean;
  /** URL local para previsualizar (imagen o PDF) sin depender del backend. */
  previewUrl: string;
}

export interface PendingMessage extends ChatMessage {
  pending: boolean;
  failed?: boolean;
  error?: string;
}

const errorText = (e: unknown) =>
  e instanceof ApiError || e instanceof Error ? e.message : "Ocurrió un error inesperado.";

function readStoredId(): string | null {
  try {
    return window.localStorage.getItem(CASE_KEY);
  } catch {
    return null;
  }
}

/**
 * Comparte la creación en curso: en desarrollo, StrictMode ejecuta los
 * efectos dos veces y sin esto se crearían dos casos.
 */
let creating: Promise<CaseState> | null = null;
function createCaseOnce(): Promise<CaseState> {
  creating ??= api.createCase().finally(() => {
    creating = null;
  });
  return creating;
}

function storeId(id: string | null) {
  try {
    if (id) window.localStorage.setItem(CASE_KEY, id);
    else window.localStorage.removeItem(CASE_KEY);
  } catch {
    /* sin almacenamiento */
  }
}

export function useCase() {
  const [caseState, setCaseState] = useState<CaseState | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [pendingMessages, setPendingMessages] = useState<PendingMessage[]>([]);
  const [uploads, setUploads] = useState<LocalUpload[]>([]);
  const [liveBoard, setLiveBoard] = useState<Partial<AgentBoard>>({});
  const [lastEvent, setLastEvent] = useState<AgentEvent | null>(null);
  const [connectionLost, setConnectionLost] = useState(false);
  const [approvalBusy, setApprovalBusy] = useState(false);
  const [approvalError, setApprovalError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  const caseId = caseState?.id ?? null;
  const uploadsRef = useRef(uploads);
  useEffect(() => {
    uploadsRef.current = uploads;
  }, [uploads]);

  // --- Crear o recuperar el caso -----------------------------------------
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const stored = readStoredId();
        let loaded: CaseState | null = null;
        if (stored) {
          try {
            loaded = await api.getCase(stored);
          } catch (e) {
            if (!(e instanceof ApiError && e.status === 404)) throw e;
          }
        }
        loaded ??= await createCaseOnce();
        if (cancelled) return;
        storeId(loaded.id);
        setCaseState(loaded);
        setLoadError(null);
      } catch (e) {
        if (!cancelled) setLoadError(errorText(e));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  // --- Refrescar el caso (con antirrebote) --------------------------------
  const refreshTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const refresh = useCallback((id: string) => {
    if (refreshTimer.current) clearTimeout(refreshTimer.current);
    refreshTimer.current = setTimeout(async () => {
      try {
        const fresh = await api.getCase(id);
        setCaseState(fresh);
      } catch {
        /* se reintentará con el siguiente evento */
      }
    }, 150);
  }, []);

  // --- Eventos de agentes (SSE o simulados) -------------------------------
  useEffect(() => {
    if (!caseId) return;
    const unsubscribe = api.subscribeToEvents(caseId, {
      onEvent: (event) => {
        setConnectionLost(false);
        setLastEvent(event);
        setLiveBoard((prev) => ({
          ...prev,
          [event.agente]: { status: event.estado, message: event.mensaje, ms: event.ms } satisfies AgentSnapshot,
        }));
        // Cuando un agente termina, el estado del caso cambió: lo pedimos.
        if (event.estado !== "en_curso") refresh(caseId);
      },
      onConnectionError: () => setConnectionLost(true),
    });
    return () => {
      unsubscribe();
      if (refreshTimer.current) clearTimeout(refreshTimer.current);
    };
  }, [caseId, refresh]);

  // Libera las URLs locales de previsualización al desmontar.
  useEffect(
    () => () => uploadsRef.current.forEach((u) => URL.revokeObjectURL(u.previewUrl)),
    [],
  );

  // --- Acciones ------------------------------------------------------------
  const sendMessage = useCallback(
    async (content: string, retryOf?: string) => {
      const text = content.trim();
      if (!caseId || !text) return;
      const localId = retryOf ?? `local-${crypto.randomUUID()}`;
      const optimistic: PendingMessage = {
        id: localId,
        role: "usuario",
        content: text,
        createdAt: new Date().toISOString(),
        pending: true,
      };
      setPendingMessages((prev) => [...prev.filter((m) => m.id !== localId), optimistic]);
      try {
        const updated = await api.sendMessage(caseId, text);
        setCaseState(updated);
        setPendingMessages((prev) => prev.filter((m) => m.id !== localId));
      } catch (e) {
        setPendingMessages((prev) =>
          prev.map((m) => (m.id === localId ? { ...m, pending: false, failed: true, error: errorText(e) } : m)),
        );
      }
    },
    [caseId],
  );

  const uploadOne = useCallback(
    async (localId: string, file: File) => {
      if (!caseId) return;
      setUploads((prev) => prev.map((u) => (u.localId === localId ? { ...u, status: "subiendo", error: undefined } : u)));
      try {
        await api.uploadFile(caseId, file);
        setUploads((prev) => prev.map((u) => (u.localId === localId ? { ...u, status: "listo" } : u)));
        refresh(caseId);
      } catch (e) {
        setUploads((prev) =>
          prev.map((u) => (u.localId === localId ? { ...u, status: "error", error: errorText(e) } : u)),
        );
      }
    },
    [caseId, refresh],
  );

  const addFiles = useCallback(
    (files: File[]) => {
      const entries: LocalUpload[] = files.map((file) => {
        const invalid = validateFile(file);
        return {
          localId: crypto.randomUUID(),
          file,
          status: invalid ? "error" : "subiendo",
          error: invalid ?? undefined,
          retryable: !invalid,
          previewUrl: URL.createObjectURL(file),
        };
      });
      setUploads((prev) => [...prev, ...entries]);
      entries.filter((e) => e.status === "subiendo").forEach((e) => void uploadOne(e.localId, e.file));
    },
    [uploadOne],
  );

  const retryUpload = useCallback(
    (localId: string) => {
      const u = uploadsRef.current.find((x) => x.localId === localId);
      if (u && !validateFile(u.file)) void uploadOne(localId, u.file);
    },
    [uploadOne],
  );

  const removeUpload = useCallback((localId: string) => {
    setUploads((prev) => {
      const target = prev.find((u) => u.localId === localId);
      if (target) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((u) => u.localId !== localId);
    });
  }, []);

  const submitApproval = useCallback(
    async (approved: boolean, comments?: string) => {
      if (!caseId) return false;
      setApprovalBusy(true);
      setApprovalError(null);
      try {
        setCaseState(await api.submitApproval(caseId, { approved, comments }));
        return true;
      } catch (e) {
        setApprovalError(errorText(e));
        return false;
      } finally {
        setApprovalBusy(false);
      }
    },
    [caseId],
  );

  const startNewCase = useCallback(() => {
    storeId(null);
    uploadsRef.current.forEach((u) => URL.revokeObjectURL(u.previewUrl));
    setCaseState(null);
    setUploads([]);
    setPendingMessages([]);
    setLiveBoard({});
    setLastEvent(null);
    setApprovalError(null);
    setReloadKey((k) => k + 1);
  }, []);

  const retryLoad = useCallback(() => {
    setLoadError(null);
    setReloadKey((k) => k + 1);
  }, []);

  // --- Datos derivados -----------------------------------------------------
  const messages = useMemo(() => {
    const confirmed = caseState?.messages ?? [];
    return [...confirmed.map((m) => ({ ...m, pending: false }) as PendingMessage), ...pendingMessages];
  }, [caseState, pendingMessages]);

  const board = useMemo(() => {
    if (!caseState) return mergeBoards(boardFromPhase("entrevista", false), liveBoard);
    const hasUser = caseState.messages.some((m) => m.role === "usuario");
    return mergeBoards(boardFromPhase(caseState.phase, hasUser), liveBoard);
  }, [caseState, liveBoard]);

  const assistantTyping = board.entrevistador.status === "en_curso" && caseState?.phase === "entrevista";

  /** Mapa nombre de archivo → URL local, para ver las pruebas desde la cronología. */
  const localFileUrls = useMemo(() => {
    const map: Record<string, { url: string; mimeType: string }> = {};
    uploads.forEach((u) => (map[u.file.name] = { url: u.previewUrl, mimeType: u.file.type }));
    return map;
  }, [uploads]);

  return {
    caseState,
    loadError,
    messages,
    uploads,
    board,
    lastEvent,
    connectionLost,
    assistantTyping,
    approvalBusy,
    approvalError,
    localFileUrls,
    sendMessage,
    addFiles,
    retryUpload,
    removeUpload,
    submitApproval,
    startNewCase,
    retryLoad,
  };
}

export type CaseController = ReturnType<typeof useCase>;
