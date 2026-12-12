"use client";

import { useEffect, useRef, useState, type DragEvent, type FormEvent, type KeyboardEvent } from "react";
import { ArrowUp, Lock, Paperclip, Upload } from "lucide-react";
import type { CaseController } from "@/hooks/useCase";
import { ACCEPT_ATTR } from "@/lib/files";
import { config } from "@/lib/config";
import { MessageBubble, TypingIndicator } from "./MessageBubble";
import { UploadList } from "./UploadList";

const EXAMPLES = [
  "Me salí de mi departamento en Guadalajara hace 2 meses y no me regresan mis $12,000 de depósito.",
  "Compré un celular en línea hace un mes, pagué $3,500 y nunca llegó.",
  "Di 4 sesiones de capacitación en Guadalajara y el contratador no me paga mis $6,000 de honorarios.",
];

const READY_REPLY = "Ya subí mis pruebas";

export function ChatPanel({ controller }: { controller: CaseController }) {
  const { caseState, messages, uploads, assistantTyping, sendMessage, addFiles, retryUpload, removeUpload } =
    controller;
  const [draft, setDraft] = useState("");
  const [dragging, setDragging] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const textarea = useRef<HTMLTextAreaElement>(null);
  const listEnd = useRef<HTMLDivElement>(null);

  const open = caseState?.phase === "entrevista";
  const hasUserMessages = messages.some((m) => m.role === "usuario");
  const uploading = uploads.some((u) => u.status === "subiendo");
  const readyUploads = uploads.filter((u) => u.status === "listo").length;

  // Desplaza al último mensaje cuando llega uno nuevo.
  useEffect(() => {
    listEnd.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, assistantTyping]);

  // Ajusta la altura del cuadro de texto a su contenido.
  useEffect(() => {
    const el = textarea.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [draft]);

  const submit = (text: string) => {
    if (!text.trim() || !open) return;
    void sendMessage(text);
    setDraft("");
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    submit(draft);
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submit(draft);
    }
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    if (!open) return;
    const files = Array.from(e.dataTransfer.files);
    if (files.length) addFiles(files);
  };

  return (
    <div
      className="relative flex h-full min-h-0 flex-col"
      onDragOver={(e) => {
        if (!open) return;
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node)) setDragging(false);
      }}
      onDrop={onDrop}
    >
      {/* Mensajes */}
      <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-6">
        <ol className="flex flex-col gap-3" aria-live="polite" aria-label="Conversación">
          {messages.map((m) => (
            <MessageBubble key={m.id} message={m} onRetry={m.failed ? () => void sendMessage(m.content, m.id) : undefined} />
          ))}
          {assistantTyping && <TypingIndicator />}
        </ol>

        {/* Ejemplos para arrancar */}
        {open && !hasUserMessages && (
          <div className="mt-6">
            <p className="mb-2 text-xs font-medium text-faint">Puedes empezar con un ejemplo:</p>
            <div className="flex flex-col gap-2">
              {EXAMPLES.map((ex) => (
                <button
                  key={ex}
                  type="button"
                  onClick={() => submit(ex)}
                  className="rounded-xl border border-line bg-surface px-3.5 py-2.5 text-left text-sm text-muted transition-colors hover:border-accent/40 hover:text-ink"
                >
                  {ex}
                </button>
              ))}
            </div>
          </div>
        )}
        <div ref={listEnd} />
      </div>

      <UploadList uploads={uploads} onRetry={retryUpload} onRemove={removeUpload} />

      {/* Entrada */}
      {open ? (
        <form onSubmit={onSubmit} className="border-t border-line p-3 sm:p-4">
          {readyUploads > 0 && !uploading && !assistantTyping && (
            <div className="mb-2 flex">
              <button
                type="button"
                onClick={() => submit(READY_REPLY)}
                className="rounded-full border border-accent/30 bg-accent-soft px-3 py-1.5 text-sm font-medium text-accent hover:bg-accent/10"
              >
                {READY_REPLY}
              </button>
            </div>
          )}
          <div className="flex items-end gap-2 rounded-2xl border border-line-strong bg-surface p-1.5 focus-within:border-accent">
            <button
              type="button"
              onClick={() => fileInput.current?.click()}
              className="grid size-10 shrink-0 place-items-center rounded-xl text-muted hover:bg-subtle hover:text-ink"
              aria-label="Adjuntar pruebas (PDF o imágenes)"
              title="Adjuntar pruebas"
            >
              <Paperclip className="size-5" aria-hidden />
            </button>
            <input
              ref={fileInput}
              type="file"
              multiple
              accept={ACCEPT_ATTR}
              className="sr-only"
              tabIndex={-1}
              aria-hidden
              onChange={(e) => {
                const files = Array.from(e.target.files ?? []);
                if (files.length) addFiles(files);
                e.target.value = "";
              }}
            />
            <label htmlFor="chat-input" className="sr-only">
              Escribe tu mensaje
            </label>
            <textarea
              id="chat-input"
              ref={textarea}
              rows={1}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={onKeyDown}
              placeholder="Escribe aquí lo que pasó…"
              className="max-h-40 min-h-10 flex-1 resize-none bg-transparent py-2.5 text-[15px] outline-none placeholder:text-faint"
            />
            <button
              type="submit"
              disabled={!draft.trim()}
              className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent text-white transition-colors hover:bg-accent-strong disabled:bg-line disabled:text-faint"
              aria-label="Enviar mensaje"
            >
              <ArrowUp className="size-5" aria-hidden />
            </button>
          </div>
          <p className="mt-2 px-1 text-xs text-faint">
            Enter para enviar · Shift + Enter para salto de línea · PDF o imágenes de hasta {config.maxUploadMb} MB
          </p>
        </form>
      ) : (
        caseState && (
          <p className="flex items-center gap-2 border-t border-line px-4 py-3 text-sm text-muted sm:px-6">
            <Lock className="size-4" aria-hidden />
            La conversación terminó. Ya tenemos lo necesario para tu caso.
          </p>
        )
      )}

      {/* Capa al arrastrar archivos */}
      {dragging && (
        <div className="pointer-events-none absolute inset-2 grid place-items-center rounded-2xl border-2 border-dashed border-accent bg-accent-soft/90">
          <div className="text-center text-accent">
            <Upload className="mx-auto mb-2 size-7" aria-hidden />
            <p className="font-medium">Suelta aquí tus pruebas</p>
            <p className="text-sm">PDF o imágenes</p>
          </div>
        </div>
      )}
    </div>
  );
}
