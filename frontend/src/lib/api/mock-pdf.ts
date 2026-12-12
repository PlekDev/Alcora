/**
 * Generador mínimo de PDF (texto plano, Helvetica) SOLO para el modo mock.
 * Permite probar el visor y la descarga sin backend. Los PDFs reales los
 * genera Persona 3 con WeasyPrint (documents/pdf.py).
 *
 * Cada página lleva la marca "DOCUMENTO DE DEMOSTRACIÓN" y el aviso legal.
 */

export interface PdfBlock {
  text: string;
  size?: number;
  bold?: boolean;
  /** Espacio extra antes del bloque, en puntos. */
  spaceBefore?: number;
}

const PAGE_W = 595; // A4 en puntos
const PAGE_H = 842;
const MARGIN = 56;
const FOOTER_H = 60;

/** Caracteres de WinAnsiEncoding fuera de Latin-1. */
const WIN_ANSI_EXTRA: Record<string, number> = {
  "€": 128, "…": 133, "‘": 145, "’": 146, "“": 147, "”": 148, "•": 149, "–": 150, "—": 151,
};

function encodePdfText(text: string): string {
  let out = "";
  for (const ch of text) {
    const code = ch.codePointAt(0) ?? 63;
    if (ch === "(" || ch === ")" || ch === "\\") out += `\\${ch}`;
    else if (code >= 32 && code < 127) out += ch;
    else {
      const win = WIN_ANSI_EXTRA[ch] ?? (code >= 160 && code <= 255 ? code : 63); // 63 = "?"
      out += `\\${win.toString(8).padStart(3, "0")}`;
    }
  }
  return out;
}

/** Ajuste de línea aproximado (ancho medio de Helvetica ≈ 0.5 em). */
function wrap(text: string, size: number, width: number): string[] {
  const maxChars = Math.max(10, Math.floor(width / (size * 0.5)));
  const lines: string[] = [];
  for (const paragraph of text.split("\n")) {
    let line = "";
    for (const word of paragraph.split(/\s+/)) {
      if (!word) continue;
      const candidate = line ? `${line} ${word}` : word;
      if (candidate.length > maxChars && line) {
        lines.push(line);
        line = word;
      } else line = candidate;
    }
    lines.push(line);
  }
  return lines;
}

interface PlacedLine {
  text: string;
  size: number;
  bold: boolean;
  y: number;
}

export function buildPdf(title: string, blocks: PdfBlock[], footerNote: string): Blob {
  const usable = PAGE_W - MARGIN * 2;
  const pages: PlacedLine[][] = [[]];
  let y = PAGE_H - MARGIN;

  for (const block of blocks) {
    const size = block.size ?? 11;
    const leading = size * 1.45;
    y -= block.spaceBefore ?? 0;
    for (const text of wrap(block.text, size, usable)) {
      if (y - leading < MARGIN + FOOTER_H) {
        pages.push([]);
        y = PAGE_H - MARGIN;
      }
      y -= leading;
      pages[pages.length - 1].push({ text, size, bold: !!block.bold, y });
    }
  }

  const objects: string[] = [];
  const add = (body: string) => {
    objects.push(body);
    return objects.length; // número de objeto
  };

  add("<< /Type /Catalog /Pages 2 0 R >>");
  add("PAGES_PLACEHOLDER");
  add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>");
  add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>");

  const pageIds: number[] = [];
  pages.forEach((lines, index) => {
    const ops: string[] = ["BT"];
    for (const line of lines) {
      ops.push(`/${line.bold ? "F2" : "F1"} ${line.size} Tf`);
      ops.push(`1 0 0 1 ${MARGIN} ${line.y.toFixed(1)} Tm (${encodePdfText(line.text)}) Tj`);
    }
    // Pie de página: marca de demo + aviso legal + número de página
    ops.push("0.45 0.45 0.45 rg");
    const footerLines = wrap(footerNote, 8, usable);
    footerLines.forEach((text, i) => {
      ops.push(`/F1 8 Tf 1 0 0 1 ${MARGIN} ${(MARGIN + 30 - i * 11).toFixed(1)} Tm (${encodePdfText(text)}) Tj`);
    });
    ops.push(
      `/F2 8 Tf 1 0 0 1 ${MARGIN} ${MARGIN - 6} Tm (${encodePdfText(
        `DOCUMENTO DE DEMOSTRACIÓN · ${title} · Página ${index + 1} de ${pages.length}`,
      )}) Tj`,
    );
    ops.push("ET");
    const stream = ops.join("\n");
    const contentId = add(`<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`);
    pageIds.push(
      add(
        `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${PAGE_W} ${PAGE_H}] ` +
          `/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${contentId} 0 R >>`,
      ),
    );
  });

  objects[1] = `<< /Type /Pages /Kids [${pageIds.map((id) => `${id} 0 R`).join(" ")}] /Count ${pageIds.length} >>`;

  // Todo el contenido es ASCII (lo demás va con escapes octales),
  // así que la longitud del string = número de bytes para la tabla xref.
  let pdf = "%PDF-1.4\n";
  const offsets: number[] = [];
  objects.forEach((body, i) => {
    offsets.push(pdf.length);
    pdf += `${i + 1} 0 obj\n${body}\nendobj\n`;
  });
  const xrefStart = pdf.length;
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  for (const offset of offsets) pdf += `${String(offset).padStart(10, "0")} 00000 n \n`;
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefStart}\n%%EOF`;

  return new Blob([pdf], { type: "application/pdf" });
}
