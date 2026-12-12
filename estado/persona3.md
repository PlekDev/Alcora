# Persona 3 · evidencia y documentos

## Listo
- C1. Archivos de demo ficticios en `data/demo/renta/` y `data/demo/consumidor/`. Se regeneran con `uv run python -m alcora.documents.demo_files`.
- C2. Analista de evidencia (`agents/evidence.py`): PDFs con PyMuPDF (páginas sin texto se mandan como imagen) e imágenes con visión. Cada hecho guarda archivo, página y cita. Las citas de PDF que no aparecen en el texto de la página se descartan; fecha y monto se sacan de la cita en Python (`documents/parse.py`).
- C3. Cronología (`documents/timeline.py`): ordena por fecha y une hechos de la misma fecha y monto que vienen de archivos distintos. Numeración de anexos por orden de aparición.
- C4. Redactor (`agents/drafter.py`) y plantillas (`data/templates/`): carta de requerimiento, mensaje corto y cronología (renta); reclamo al proveedor, borrador de queja Profeco y cronología (consumidor). PDFs con anexos numerados y aviso legal (`documents/pdf.py`).
- C5. El redactor recibe `review["comentarios"]` en la segunda vuelta y quita las citas de `review["citas_invalidas"]`. Si el LLM menciona una fecha o monto que no está en la cronología, o cita leyes en la sección de hechos, se le pide corregir; si vuelve a fallar se usa la redacción fija.

- C7. Candados contra alteraciones de la IA: (1) los hechos leídos de imágenes quedan `verified=False` y se marcan "POR CONFIRMAR" (en la cronología y en la carta) hasta que el OCR o un archivo verificado los confirme; (2) la descripción de un hecho no puede traer fechas ni montos que no estén en su cita; (3) el redactor debe incluir todas las fechas y montos de la cronología, no puede citar anexos inexistentes y debe conservar la marca "POR CONFIRMAR"; (4) cada anexo lleva su huella SHA-256 en la lista de anexos.
- C6. Imágenes de mala calidad (`documents/imaging.py`): se corrige la orientación, se amplían las pequeñas, se sube el contraste y se afilan las borrosas antes de mandarlas al modelo (el anexo del PDF sigue siendo el original). Si la imagen es pequeña o borrosa se le avisa al modelo que omita lo dudoso. Además, un OCR (Tesseract, opcional) hace una segunda lectura independiente: si coincide con la cita del modelo en palabras, fechas y montos, el hecho queda verificado.
- Prompts `evidence.md` y `drafter.md` reescritos: rol, seguridad ante instrucciones dentro de los documentos, método, reglas de lógica y consistencia, ejemplos y lista de revisión.

## En curso
- Fotos del departamento para la demo de renta (se toman a mano, sin datos personales).

## Bloqueado por
- A2: `AlcoraState` aún no existe. Mientras tanto mis nodos reciben `Mapping[str, Any]` y los modelos viven en `documents/models.py`.

## Cambio de interfaz (para Persona 1)
- Propongo que `schemas.py` importe o copie `Fact`, `Event`, `Draft` y `Deliverable` de `documents/models.py` para los campos `evidence: list[Fact]`, `timeline: list[Event]`, `drafts: list[Draft]` y `deliverables: list[Deliverable]`.
- Necesito en el estado: `files: list[str]` (rutas de los archivos subidos), `case_id: str` y opcionalmente `out_dir: str`.
- Los nodos que usan LLM se crean con fábrica, para poder pasar el modelo y probar con `FakeListChatModel`:
  - `evidence.make_node(llm)` → escribe `evidence` y `timeline`.
  - `drafter.make_node(llm)` → escribe `drafts`.
  - `documents.pdf.deliver` es un nodo normal → escribe `deliverables`.
- `pymupdf` tiene tipos incompletos: uso `# mypy: disable-error-code="no-untyped-call"` solo en mis archivos que lo importan.

- Dependencias para Persona 1 (`pyproject.toml`): `Pillow` (ya la trae WeasyPrint) y, opcionales, `pytesseract` más el programa Tesseract con el idioma `spa`. Sin ellos todo funciona, pero las imágenes quedan "POR CONFIRMAR".
- `Fact` y `Event` tienen el campo nuevo `verified: bool = True`. Persona 1: inclúyelo al copiar los modelos a `schemas.py`.
- Persona 4: en la pantalla de aprobación conviene listar los eventos con `verified=False` para que el usuario los confirme.

## Lo que el redactor lee de otras personas (para Persona 2)
- `case_facts`: `nombre`, `contraparte`, `domicilio`, `ciudad`, `correo`, `telefono`, `fecha_salida` (ISO), `proveedor`, `domicilio_proveedor`, `pedido`, `producto`, `genero` (F/M, opcional: escribe "arrendataria" o "arrendatario"). Lo que falte sale resaltado como `[CAMPO]` en el documento.
- `strategy`: `monto`, `plazo_dias`, `siguiente_paso` (texto opcional). `user_approval["ajustes"]` puede sobrescribir esos campos.
- `legal_basis`: lista de `{"id", "norma", "articulo", "texto", "url"}`. Si está vacía, el documento muestra "fundamento pendiente de verificar".
- `review`: `{"comentarios": [str], "citas_invalidas": [id]}`.
- `queja_profeco.html` actualizado con los campos del artículo 99 de la LFPC (domicilio del reclamante, descripción de bien/hechos, proveedor y lugar/forma de desahogo).
- `evidence.py` (`make_node(None)` / `read_offline`) extrae fechas y montos de PDFs sin LLM usando `parse.py`.
- Pendiente opcional para el pitch: sustituir en `demo_files.py` los nombres ficticios de anime y regenerar `data/demo/renta/` en Linux/Docker con WeasyPrint.
