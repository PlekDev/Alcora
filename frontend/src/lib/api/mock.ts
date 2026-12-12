/**
 * Backend SIMULADO para desarrollar y ensayar la demo sin la API real.
 *
 * - Implementa la misma interfaz `AlcoraApi` que `http.ts`.
 * - Emite eventos con el formato SSE de PLAN.md mediante temporizadores.
 * - Todo lo que devuelve es FICTICIO. La interfaz muestra "Modo demostración".
 * - No cita artículos de ley: la base legal real la carga Persona 2.
 */
import { buildPdf, type PdfBlock } from "./mock-pdf";
import { CHAT_SOURCE_LABEL, LEGAL_DISCLAIMER } from "@/lib/copy";
import {
  ApiError,
  type AgentEvent,
  type AgentId,
  type AlcoraApi,
  type CaseState,
  type CaseType,
  type ChatMessage,
  type Deliverable,
  type EvidenceItem,
  type LegalBasis,
  type Strategy,
  type TimelineEntry,
  type UploadedFile,
} from "./types";

// ---------------------------------------------------------------------------
// Almacenamiento en memoria (+ sessionStorage para sobrevivir a una recarga)
// ---------------------------------------------------------------------------

interface MockCase {
  state: CaseState;
  /** Paso de la entrevista simulada. */
  step: number;
  eventLog: AgentEvent[];
}

const STORAGE_KEY = "alcora.mock.cases";
const cases = new Map<string, MockCase>();
const listeners = new Map<string, Set<(e: AgentEvent) => void>>();
const running = new Set<string>();
let hydrated = false;

function hydrate() {
  if (hydrated || typeof window === "undefined") return;
  hydrated = true;
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return;
    for (const c of JSON.parse(raw) as MockCase[]) cases.set(c.state.id, c);
  } catch {
    /* almacenamiento no disponible: seguimos solo en memoria */
  }
}

function persist() {
  try {
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify([...cases.values()]));
  } catch {
    /* sin almacenamiento */
  }
}

function getMock(id: string): MockCase {
  hydrate();
  const found = cases.get(id);
  if (!found) throw new ApiError("No encontramos este caso. Puede que haya expirado.", 404);
  // Si la página se recargó a mitad de un proceso, lo retomamos.
  if (!running.has(id)) {
    if (found.state.phase === "analisis") void runAnalysis(found);
    if (found.state.phase === "redaccion") void runDrafting(found);
  }
  return found;
}

const snapshot = (c: MockCase): CaseState => structuredClone(c.state);
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const uid = () => crypto.randomUUID();
const nowIso = () => new Date().toISOString();

function addMessage(c: MockCase, role: ChatMessage["role"], content: string) {
  c.state.messages.push({ id: uid(), role, content, createdAt: nowIso() });
}

function emit(c: MockCase, event: AgentEvent) {
  c.eventLog.push(event);
  persist();
  listeners.get(c.state.id)?.forEach((fn) => fn(event));
}

/** Ejecuta un "agente": evento en_curso → trabajo → evento listo. */
async function runAgent(
  c: MockCase,
  agente: AgentId,
  startMessage: string,
  durationMs: number,
  work: () => string,
) {
  const started = performance.now();
  emit(c, { agente, estado: "en_curso", mensaje: startMessage });
  await sleep(durationMs);
  const mensaje = work();
  emit(c, { agente, estado: "listo", mensaje, ms: Math.round(performance.now() - started) });
  persist();
}

// ---------------------------------------------------------------------------
// Entrevista y clasificación simuladas (palabras clave)
// ---------------------------------------------------------------------------

const OUT_OF_SCOPE: { pattern: RegExp; area: string; recommendation: string }[] = [
  {
    pattern: /despid|finiquito|liquidaci[oó]n|patr[oó]n|laboral|salario|aguinaldo/i,
    area: "laboral",
    recommendation:
      "Para temas de trabajo, la Procuraduría Federal de la Defensa del Trabajo (PROFEDET) ofrece asesoría gratuita.",
  },
  {
    pattern: /divorci|pensi[oó]n alimenticia|custodia|familiar|herencia|testament/i,
    area: "familiar",
    recommendation: "Para temas familiares, acude a la defensoría pública de tu estado o a un despacho especializado.",
  },
  {
    pattern: /denuncia|polic[ií]a|fiscal[ií]a|delito|robo|amenaz|golpe|penal|detenid/i,
    area: "penal",
    recommendation:
      "Si estás en riesgo, llama al 911. Para una denuncia, acude a la Fiscalía; la defensoría pública puede orientarte sin costo.",
  },
];

const RENTA = /dep[oó]sito|renta|arrend|casero|departamento|inquilin|due[nñ]o de la casa/i;
const CONSUMIDOR = /compr|pedido|tienda|proveedor|garant[ií]a|producto|cobr|reembolso|profeco|lleg[oó]/i;
const JALISCO = /jalisco|guadalajara|zapopan|tlaquepaque|tonal[aá]|tlajomulco|el salto/i;
const HIGH_AMOUNT = 500_000;

function userText(c: MockCase): string {
  return c.state.messages.filter((m) => m.role === "usuario").map((m) => m.content).join(" ");
}

function detectAmount(text: string): number | null {
  const amounts = [...text.matchAll(/\$?\s?(\d{1,3}(?:[,.]\d{3})+|\d{3,})(?:\.\d{1,2})?/g)]
    .map((m) => Number(m[1].replace(/[,.]/g, "")))
    .filter((n) => n >= 100);
  return amounts.length ? Math.max(...amounts) : null;
}

function detectType(text: string): CaseType | null {
  if (RENTA.test(text)) return "renta";
  if (CONSUMIDOR.test(text)) return "consumidor";
  return null;
}

async function handleUserMessage(c: MockCase) {
  const text = userText(c);
  const outOfScope = OUT_OF_SCOPE.find((o) => o.pattern.test(text));
  const amount = detectAmount(text);

  await runAgent(c, "entrevistador", "Leyendo tu mensaje", 900, () => "Mensaje recibido");

  if (outOfScope || (amount !== null && amount > HIGH_AMOUNT)) {
    await runAgent(c, "clasificador", "Identificando el tipo de caso", 900, () => {
      c.state.caseType = "fuera_de_alcance";
      c.state.phase = "fuera_de_alcance";
      c.state.referral = outOfScope
        ? {
            reason: `Tu situación parece ser un asunto ${outOfScope.area}. Alcora solo ayuda con depósitos de renta en Jalisco y con problemas de compras (Profeco).`,
            recommendations: [
              outOfScope.recommendation,
              "Las clínicas jurídicas gratuitas de las universidades de tu ciudad pueden revisar tu caso.",
            ],
          }
        : {
            reason:
              "El monto que mencionas es muy alto. En estos casos es mejor que una persona abogada revise tus documentos.",
            recommendations: [
              "Busca asesoría con una persona abogada antes de enviar cualquier documento.",
              "Las clínicas jurídicas gratuitas de las universidades de tu ciudad pueden orientarte.",
            ],
          };
      addMessage(
        c,
        "asistente",
        "Gracias por contarme. Este caso queda fuera de lo que Alcora puede resolver, pero te dejo opciones para recibir ayuda.",
      );
      return "Fuera de alcance";
    });
    return;
  }

  const type = detectType(text);

  if (c.step === 0) {
    if (!type) {
      addMessage(
        c,
        "asistente",
        "Quiero asegurarme de entenderte. ¿Tu problema es con la **renta de una vivienda** (por ejemplo, no te devuelven el depósito) o con una **compra** a una tienda o empresa?",
      );
    } else {
      c.step = 1;
      addMessage(
        c,
        "asistente",
        type === "renta"
          ? "Entiendo, lamento la situación. Para preparar tu reclamo necesito algunos datos:\n\n1. ¿En qué ciudad está la vivienda?\n2. ¿Cuánto pagaste de depósito?\n3. ¿En qué fecha entregaste la vivienda y las llaves?"
          : "Entiendo, vamos a resolverlo. Necesito algunos datos:\n\n1. ¿Qué compraste y a qué empresa?\n2. ¿Cuánto pagaste y en qué fecha?\n3. ¿Qué pasó después (no llegó, llegó dañado, no respetan la garantía…)?",
      );
    }
  } else if (c.step === 1) {
    const isRenta = detectType(text) === "renta";
    if (isRenta && !JALISCO.test(text)) {
      addMessage(
        c,
        "asistente",
        "Por ahora Alcora solo cubre rentas en **Jalisco** (Guadalajara y zona metropolitana), porque usamos el Código Civil del Estado de Jalisco. ¿La vivienda está en Jalisco?",
      );
      return;
    }
    c.step = 2;
    addMessage(
      c,
      "asistente",
      "Perfecto, ya tengo lo necesario. Ahora **sube tus pruebas** con el botón del clip: contrato, capturas de chats, fotos o tickets. Cuando termines, pulsa «Ya subí mis pruebas».",
    );
  } else {
    c.state.phase = "analisis";
    addMessage(
      c,
      "asistente",
      "Gracias. Mi equipo de agentes está revisando tu caso; puedes ver su avance en el panel.",
    );
    void runAnalysis(c);
  }
  persist();
}

// ---------------------------------------------------------------------------
// Análisis: clasificador → (evidencia ∥ ley) → estratega → interrupt
// ---------------------------------------------------------------------------

function addDays(base: Date, days: number): string {
  const d = new Date(base);
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

function pickFile(files: UploadedFile[], kind: "contrato" | "chat" | "foto" | "ticket"): string | null {
  const patterns: Record<typeof kind, RegExp> = {
    contrato: /contrat|pedido|orden|factura/i,
    chat: /chat|whats|captura|screenshot|mensaje|correo/i,
    foto: /foto|img|image|photo|jpg|jpeg|png|heic|webp/i,
    ticket: /ticket|recibo|comprobante|pago|factura/i,
  };
  const byName = files.find((f) => patterns[kind].test(f.name));
  if (byName) return byName.name;
  if (kind === "foto") return files.find((f) => f.mimeType.startsWith("image/"))?.name ?? null;
  if (kind === "contrato") return files.find((f) => f.mimeType === "application/pdf")?.name ?? null;
  return null;
}

function buildEvidence(c: MockCase): { evidence: EvidenceItem[]; timeline: TimelineEntry[] } {
  const files = c.state.files;
  const isRenta = c.state.caseType === "renta";
  const amount = detectAmount(userText(c)) ?? (isRenta ? 12000 : 3500);
  const fromChat = CHAT_SOURCE_LABEL;
  const today = new Date();
  const money = `$${amount.toLocaleString("es-MX")}`;

  const facts = isRenta
    ? [
        { kind: "contrato", days: -420, desc: `Firma del contrato y pago del depósito de ${money}`, quote: `Depósito en garantía: ${money} MXN.`, amount, page: 1 },
        { kind: "foto", days: -62, desc: "Entrega de la vivienda en buen estado", quote: "Fotos de las habitaciones el día de la entrega.", amount: null, page: null },
        { kind: "chat", days: -58, desc: "Pides por mensaje la devolución del depósito", quote: "«Hola, ya entregué las llaves. ¿Cuándo me regresas el depósito?»", amount: null, page: null },
        { kind: "chat", days: -30, desc: "El arrendador no responde ni devuelve el dinero", quote: "Mensajes sin respuesta durante 4 semanas.", amount: null, page: null },
      ]
    : [
        { kind: "contrato", days: -45, desc: `Compra y pago de ${money}`, quote: `Total pagado: ${money} MXN.`, amount, page: 1 },
        { kind: "ticket", days: -45, desc: "Comprobante del cargo a tu tarjeta", quote: `Cargo aplicado por ${money}.`, amount, page: 1 },
        { kind: "chat", days: -20, desc: "Reportas el problema a atención a clientes", quote: "«Mi pedido no ha llegado, ¿me pueden ayudar?»", amount: null, page: null },
        { kind: "chat", days: -10, desc: "El proveedor no da solución", quote: "Respuesta automática sin fecha de entrega ni reembolso.", amount: null, page: null },
      ];

  const evidence: EvidenceItem[] = [];
  const timeline: TimelineEntry[] = [];
  facts.forEach((f, i) => {
    const file = pickFile(files, f.kind as "contrato") ?? fromChat;
    const evId = `ev-${i + 1}`;
    evidence.push({
      id: evId,
      file,
      page: file === fromChat ? null : f.page,
      quote: f.quote,
      summary: f.desc,
    });
    timeline.push({
      id: `t-${i + 1}`,
      date: addDays(today, f.days),
      description: f.desc,
      amount: f.amount,
      evidenceIds: [evId],
    });
  });
  return { evidence, timeline };
}

function buildLegalBasis(type: CaseType | null): LegalBasis[] {
  const pending =
    "Fragmento pendiente: se mostrará el texto literal verificado de data/legal/ con su fuente oficial.";
  return type === "renta"
    ? [{ id: "l-1", norm: "Código Civil del Estado de Jalisco (arrendamiento)", article: null, text: pending, url: null }]
    : [{ id: "l-1", norm: "Ley Federal de Protección al Consumidor", article: null, text: pending, url: null }];
}

function buildStrategy(c: MockCase): Strategy {
  const isRenta = c.state.caseType === "renta";
  const amount = detectAmount(userText(c)) ?? (isRenta ? 12000 : 3500);
  return isRenta
    ? {
        summary:
          "Te proponemos pedir primero la devolución por escrito. Si el arrendador no responde, el siguiente paso es una conciliación gratuita.",
        route: [
          { title: "Carta de requerimiento", detail: "Le pides formalmente al arrendador que devuelva tu depósito, con tus pruebas como anexos." },
          { title: "Conciliación", detail: "Si no responde, puedes solicitar una conciliación ante el Instituto de Justicia Alternativa del Estado de Jalisco." },
          { title: "Vía civil", detail: "Si no hay acuerdo, el último paso sería un juicio civil. Ahí te conviene asesoría profesional." },
        ],
        amount,
        currency: "MXN",
        deadlines: ["Plazo sugerido para responder la carta: 10 días naturales (propuesta de Alcora, no es un plazo legal)."],
        risks: [
          "Si el contrato permite descontar daños o adeudos, el arrendador podría retener una parte.",
          "Sin fotos del estado de la vivienda al entregarla, es más difícil reclamar el total.",
        ],
      }
    : {
        summary:
          "Te proponemos reclamar primero directamente al proveedor. Si no hay solución, presentas una queja ante Profeco con el borrador que prepararemos.",
        route: [
          { title: "Reclamo al proveedor", detail: "Un escrito claro que pide la entrega, el cambio o el reembolso, con tus pruebas." },
          { title: "Queja ante Profeco", detail: "Si no responden, presentas la queja con el borrador y los datos que pide Profeco." },
        ],
        amount,
        currency: "MXN",
        deadlines: ["Plazo sugerido para que el proveedor responda: 5 días hábiles (propuesta de Alcora, no es un plazo legal)."],
        risks: [
          "Si el proveedor no tiene domicilio en México, la queja puede tardar más.",
          "Guarda el comprobante de pago: es la prueba más importante.",
        ],
      };
}

async function runAnalysis(c: MockCase) {
  const id = c.state.id;
  if (running.has(id)) return;
  running.add(id);
  try {
    await runAgent(c, "clasificador", "Identificando el tipo de caso", 1100, () => {
      c.state.caseType = detectType(userText(c)) ?? "consumidor";
      return c.state.caseType === "renta" ? "Caso de renta (Jalisco)" : "Caso de consumidor (Profeco)";
    });

    const n = c.state.files.length;
    await Promise.all([
      runAgent(c, "analista_evidencia", n ? `Leyendo ${n} archivo${n === 1 ? "" : "s"}` : "Revisando tu relato", 2600, () => {
        const { evidence, timeline } = buildEvidence(c);
        c.state.evidence = evidence;
        c.state.timeline = timeline;
        return `Encontré ${timeline.length} hechos con fecha`;
      }),
      runAgent(c, "investigador_legal", "Buscando en la base legal verificada", 2000, () => {
        c.state.legalBasis = buildLegalBasis(c.state.caseType);
        return "Base legal identificada";
      }),
    ]);

    await runAgent(c, "estratega", "Preparando una ruta de acción", 1700, () => {
      c.state.strategy = buildStrategy(c);
      c.state.phase = "esperando_aprobacion";
      addMessage(c, "asistente", "Tu estrategia está lista. Revísala y dime si la apruebas o si quieres ajustar algo.");
      return "Propuesta lista para tu revisión";
    });
  } finally {
    running.delete(id);
    persist();
  }
}

// ---------------------------------------------------------------------------
// Redacción: redactor → revisor → entrega
// ---------------------------------------------------------------------------

function deliverablesFor(type: CaseType | null): Deliverable[] {
  return type === "renta"
    ? [
        { name: "carta_requerimiento.pdf", title: "Carta de requerimiento", description: "Para entregar al arrendador." },
        { name: "cronologia_anexos.pdf", title: "Cronología con anexos", description: "Los hechos en orden, ligados a tus pruebas." },
        { name: "mensaje_corto.pdf", title: "Mensaje corto", description: "Texto breve para WhatsApp o correo." },
      ]
    : [
        { name: "reclamo_proveedor.pdf", title: "Reclamo al proveedor", description: "Para enviar a la empresa." },
        { name: "queja_profeco_borrador.pdf", title: "Borrador de queja para Profeco", description: "Con los datos que pide Profeco." },
        { name: "cronologia_anexos.pdf", title: "Cronología con anexos", description: "Los hechos en orden, ligados a tus pruebas." },
      ];
}

async function runDrafting(c: MockCase) {
  const id = c.state.id;
  if (running.has(id)) return;
  running.add(id);
  try {
    await runAgent(c, "redactor", "Redactando tus documentos", 2200, () => "Borradores listos");
    await runAgent(c, "revisor", "Verificando fechas, montos y pruebas", 1600, () => "Todo coincide con tus pruebas");
    await runAgent(c, "entrega", "Armando los PDF con anexos", 1300, () => {
      c.state.deliverables = deliverablesFor(c.state.caseType);
      c.state.phase = "entregado";
      addMessage(c, "asistente", "¡Listo! Tus documentos están preparados. Revísalos antes de usarlos: tú decides si los envías.");
      return `${c.state.deliverables.length} documentos listos`;
    });
  } finally {
    running.delete(id);
    persist();
  }
}

// ---------------------------------------------------------------------------
// PDFs de demostración
// ---------------------------------------------------------------------------

function buildDeliverablePdf(c: MockCase, d: Deliverable): Blob {
  const fmtDate = (iso: string) =>
    new Date(`${iso}T12:00:00`).toLocaleDateString("es-MX", { day: "numeric", month: "long", year: "numeric" });
  const money = (n?: number | null) => (n ? `$${n.toLocaleString("es-MX")} MXN` : "");
  const s = c.state;
  const blocks: PdfBlock[] = [
    { text: d.title, size: 18, bold: true },
    { text: `Fecha: ${new Date().toLocaleDateString("es-MX", { dateStyle: "long" })}`, size: 10, spaceBefore: 4 },
  ];

  if (d.name.startsWith("cronologia")) {
    blocks.push({ text: "Cronología de los hechos", size: 13, bold: true, spaceBefore: 16 });
    s.timeline.forEach((t) => {
      const ev = s.evidence.filter((e) => t.evidenceIds.includes(e.id));
      blocks.push({ text: `${fmtDate(t.date)} — ${t.description} ${money(t.amount)}`, bold: true, spaceBefore: 8 });
      ev.forEach((e) =>
        blocks.push({ text: `Prueba: ${e.file}${e.page ? `, página ${e.page}` : ""}. ${e.quote}`, size: 10 }),
      );
    });
    blocks.push({ text: "Anexos", size: 13, bold: true, spaceBefore: 16 });
    (s.files.length ? s.files.map((f) => f.name) : ["Sin archivos adjuntos"]).forEach((name, i) =>
      blocks.push({ text: `Anexo ${i + 1}. ${name}`, size: 10 }),
    );
  } else if (d.name.startsWith("mensaje")) {
    blocks.push({
      text: `Hola. Te escribo para pedirte la devolución de mi depósito de ${money(s.strategy?.amount)}. Entregué la vivienda en buen estado y tengo fotos y el contrato. Te pido que me lo devuelvas en los próximos 10 días. Gracias.`,
      spaceBefore: 16,
    });
  } else {
    const isRenta = s.caseType === "renta";
    blocks.push(
      { text: isRenta ? "A quien corresponda (arrendador):" : "A quien corresponda (proveedor):", spaceBefore: 16 },
      {
        text: isRenta
          ? `Por medio de la presente le solicito la devolución del depósito en garantía por ${money(s.strategy?.amount)}, entregado al firmar el contrato de arrendamiento. La vivienda fue entregada en buen estado, como consta en las pruebas anexas.`
          : `Por medio de la presente le solicito la solución a mi compra por ${money(s.strategy?.amount)}, de acuerdo con los hechos y pruebas anexas.`,
        spaceBefore: 8,
      },
      { text: "Hechos", size: 13, bold: true, spaceBefore: 14 },
      ...s.timeline.map((t, i) => ({ text: `${i + 1}. ${fmtDate(t.date)}: ${t.description}.`, spaceBefore: 2 })),
      { text: "Petición", size: 13, bold: true, spaceBefore: 14 },
      { text: s.strategy?.deadlines[0] ?? "", spaceBefore: 2 },
      { text: "Fundamento legal: pendiente de verificación en fuente oficial (data/legal/).", size: 10, spaceBefore: 10 },
      { text: "Atentamente,", spaceBefore: 24 },
      { text: "[Nombre de la persona usuaria]", spaceBefore: 30 },
    );
  }

  return buildPdf(d.title, blocks, `${LEGAL_DISCLAIMER} Datos ficticios generados en modo demostración.`);
}

// ---------------------------------------------------------------------------
// Implementación de AlcoraApi
// ---------------------------------------------------------------------------

const latency = () => sleep(250 + Math.random() * 350);

export const mockApi: AlcoraApi = {
  async createCase() {
    hydrate();
    await latency();
    const id = `demo-${uid().slice(0, 8)}`;
    const c: MockCase = {
      step: 0,
      eventLog: [],
      state: {
        id,
        phase: "entrevista",
        caseType: null,
        messages: [],
        files: [],
        evidence: [],
        timeline: [],
        legalBasis: [],
        strategy: null,
        deliverables: [],
        referral: null,
        adjustmentsRequested: 0,
      },
    };
    addMessage(
      c,
      "asistente",
      "Hola, soy Alcora. Cuéntame con tus palabras qué pasó. Por ejemplo: «Me salí de mi departamento hace dos meses y no me regresan mi depósito».",
    );
    cases.set(id, c);
    persist();
    return snapshot(c);
  },

  async getCase(id) {
    await latency();
    return snapshot(getMock(id));
  },

  async sendMessage(id, content) {
    const c = getMock(id);
    if (c.state.phase !== "entrevista") throw new ApiError("La conversación ya está cerrada para este caso.", 409);
    await latency();
    addMessage(c, "usuario", content);
    persist();
    // El entrevistador responde en segundo plano; la UI se entera por eventos.
    void handleUserMessage(c);
    return snapshot(c);
  },

  async uploadFile(id, file) {
    const c = getMock(id);
    await sleep(500 + Math.random() * 700);
    const uploaded: UploadedFile = { id: uid(), name: file.name, mimeType: file.type, size: file.size };
    c.state.files.push(uploaded);
    persist();
    return uploaded;
  },

  async submitApproval(id, { approved, comments }) {
    const c = getMock(id);
    if (c.state.phase !== "esperando_aprobacion") throw new ApiError("Esta estrategia ya no espera aprobación.", 409);
    await latency();
    if (approved) {
      c.state.phase = "redaccion";
      addMessage(c, "usuario", "Apruebo la estrategia.");
      void runDrafting(c);
    } else {
      c.state.phase = "analisis";
      c.state.adjustmentsRequested += 1;
      addMessage(c, "usuario", `Quiero ajustar la estrategia: ${comments?.trim() || "sin comentarios"}`);
      running.add(id);
      void runAgent(c, "estratega", "Ajustando la propuesta con tus comentarios", 1800, () => {
        const strategy = buildStrategy(c);
        if (comments?.trim()) strategy.summary += ` Ajuste solicitado: «${comments.trim()}».`;
        c.state.strategy = strategy;
        c.state.phase = "esperando_aprobacion";
        addMessage(c, "asistente", "Ajusté la propuesta con tus comentarios. Revísala de nuevo.");
        return "Propuesta ajustada";
      }).finally(() => running.delete(id));
    }
    persist();
    return snapshot(c);
  },

  subscribeToEvents(id, { onEvent }) {
    let set = listeners.get(id);
    if (!set) listeners.set(id, (set = new Set()));
    set.add(onEvent);
    // Reenvía lo ya ocurrido (útil tras recargar la página).
    try {
      getMock(id).eventLog.forEach((e) => onEvent(e));
    } catch {
      /* caso inexistente: la UI lo detecta con getCase */
    }
    return () => {
      set?.delete(onEvent);
    };
  },

  async downloadDeliverable(id, name) {
    const c = getMock(id);
    const d = c.state.deliverables.find((x) => x.name === name);
    if (!d) throw new ApiError("Ese documento no existe.", 404);
    await latency();
    return buildDeliverablePdf(c, d);
  },
};
