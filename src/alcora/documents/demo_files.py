# mypy: disable-error-code="no-untyped-call"
from pathlib import Path

import pymupdf
from weasyprint import HTML

from alcora.documents.render import ROOT

OUT = ROOT / "data" / "demo"

DOC_CSS = """
<style>
@page { size: letter; margin: 2.2cm; }
body {
  font-family: "Liberation Serif", "DejaVu Serif", serif;
  font-size: 11.5pt;
  line-height: 1.45;
}
h1 { font-size: 14pt; text-align: center; }
p { text-align: justify; margin: 0 0 .7em; }
.firmas { display: flex; justify-content: space-between; margin-top: 4em; text-align: center; }
.firmas div { width: 42%; border-top: 1px solid #000; padding-top: .3em; }
table { width: 100%; border-collapse: collapse; }
td, th { border: 1px solid #888; padding: 5px; text-align: left; }
.demo { color: #a00; font-size: 9pt; text-align: center; }
</style>
"""

CHAT_CSS = """
<style>
@page { size: 390px 844px; margin: 0; }
body { margin: 0; font-family: "DejaVu Sans", sans-serif; font-size: 13px; background: #efe7de; }
.bar {
  background: #f6f6f6; display: flex; justify-content: space-between;
  padding: 8px 18px 4px; font-size: 12px; font-weight: bold;
}
.top { background: #f6f6f6; display: flex; align-items: center; padding: 6px 12px 10px;
  border-bottom: 1px solid #d9d9d9; }
.back { color: #128c7e; font-size: 20px; margin-right: 8px; }
.avatar { width: 34px; height: 34px; border-radius: 17px; background: #9fb3c8; color: #fff;
  text-align: center; line-height: 34px; font-weight: bold; margin-right: 10px; }
.top b { display: block; font-size: 14px; }
.top small { color: #777; font-size: 11px; }
.day { text-align: center; margin: 12px 0 6px; }
.day span { background: #fff; padding: 3px 10px; border-radius: 6px; font-size: 11px; color: #555; }
.m { max-width: 76%; margin: 4px 10px; padding: 6px 9px 4px; border-radius: 8px; clear: both; }
.in { background: #fff; float: left; }
.out { background: #d9fdd3; float: right; }
.m i { display: block; text-align: right; font-size: 10px; color: #777; font-style: normal; }
.m i span { color: #34b7f1; }
.end { clear: both; }
.input { position: absolute; bottom: 0; left: 0; right: 0; background: #f6f6f6;
  padding: 8px 10px 18px; border-top: 1px solid #d9d9d9; }
.input div { background: #fff; border-radius: 18px; padding: 8px 14px; color: #999; }
</style>
"""

DEMO = '<p class="demo">DOCUMENTO FICTICIO PARA DEMOSTRACIÓN</p>'

CONTRATO = f"""{DOC_CSS}{DEMO}
<h1>CONTRATO DE ARRENDAMIENTO DE CASA HABITACIÓN</h1>
<p>En Zapopan, Jalisco, a 25 de septiembre de 2025, celebran el presente contrato, por una parte,
el C. Jean Kirschtein, a quien en lo sucesivo se le denominará "EL ARRENDADOR", y por la otra,
la C. Mikasa Ackerman, a quien se le denominará "LA ARRENDATARIA", al tenor de las siguientes:</p>
<h1>CLÁUSULAS</h1>
<p><b>PRIMERA. Objeto.</b> EL ARRENDADOR da en arrendamiento a LA ARRENDATARIA el departamento
ubicado en Calle de los Encinos 123, interior 4, Colonia 67, Zapopan, Jalisco, para uso
exclusivo de casa habitación.</p>
<p><b>SEGUNDA. Vigencia.</b> El arrendamiento tendrá una vigencia de doce meses, del 1 de octubre
de 2025 al 30 de septiembre de 2026.</p>
<p><b>TERCERA. Renta.</b> LA ARRENDATARIA pagará una renta mensual de $8,500.00 (ocho mil
quinientos pesos 00/100 M.N.), dentro de los primeros cinco días de cada mes.</p>
<p style="page-break-before: always"><b>CUARTA. Depósito en garantía.</b> A la firma de este
contrato, LA ARRENDATARIA entrega a EL ARRENDADOR la cantidad de $15,000.00 (quince mil pesos
00/100 M.N.) como depósito en garantía. EL ARRENDADOR devolverá el depósito dentro de los 30 días
naturales siguientes a la entrega del inmueble, previa revisión de su estado. Solo podrá
descontar los daños que no deriven del uso normal y que se registren en el acta de
entrega-recepción, acompañados de fotografías y presupuesto de reparación.</p>
<p><b>QUINTA. Entrega del inmueble.</b> Al término del contrato, LA ARRENDATARIA entregará el
inmueble en el estado en que lo recibió, salvo el deterioro por el uso normal, y las partes
firmarán un acta de entrega-recepción.</p>
<p><b>SEXTA. Servicios.</b> Los consumos de luz, agua y gas serán por cuenta de LA ARRENDATARIA.</p>
<p><b>SÉPTIMA. Comunicaciones.</b> Las partes se comunicarán por escrito. LA ARRENDATARIA señala
el correo electrónico Jessica.pro@ejemplo.com para recibir avisos relacionados con este
contrato.</p>
<p>Leído el presente contrato, las partes lo firman de conformidad en la fecha señalada.</p>
<div class="firmas"><div>Jean Kirschtein<br>EL ARRENDADOR</div>
<div>Mikasa Ackerman<br>LA ARRENDATARIA</div></div>
"""

ACTA = f"""{DOC_CSS}{DEMO}
<h1>ACTA DE ENTREGA-RECEPCIÓN DEL INMUEBLE</h1>
<p>En Zapopan, Jalisco, a 30 de septiembre de 2026, la C. Mikasa Ackerman entrega al C. Jean
Kirschtein el departamento ubicado en Calle de los Encinos 123, interior 4, Colonia 67,
con motivo de la terminación del contrato de arrendamiento.</p>
<table>
<tr><th>Concepto</th><th>Estado</th></tr>
<tr><td>Paredes y pintura</td><td>Buen estado, sin manchas</td></tr>
<tr><td>Pisos</td><td>Buen estado</td></tr>
<tr><td>Baño y cocina</td><td>Buen estado, limpios</td></tr>
<tr><td>Puertas y chapas</td><td>Funcionan correctamente</td></tr>
<tr><td>Llaves</td><td>Se entregan 3 llaves</td></tr>
<tr><td>Servicios</td><td>Pagados al corriente</td></tr>
</table>
<p style="margin-top:1em">EL ARRENDADOR recibe el inmueble a su entera satisfacción y sin
observaciones sobre daños.</p>
<div class="firmas"><div>Jean Kirschtein<br>Recibe</div>
<div>Mikasa Ackerman<br>Entrega</div></div>
"""

TRANSFER = f"""{DOC_CSS}
<style>
@page {{ size: 380px 520px; margin: 18px; }}
body {{ font-family: "DejaVu Sans"; font-size: 12px; }}
</style>
<p style="text-align:center"><b style="font-size:15px">Banco Demo</b><br>
Comprobante de transferencia</p>
<p style="text-align:center;font-size:22px"><b>$15,000.00</b></p>
<table>
<tr><td>Fecha</td><td>25/09/2025</td></tr>
<tr><td>Ordenante</td><td>Mikasa Ackerman</td></tr>
<tr><td>Beneficiario</td><td>Jean Kirschtein</td></tr>
<tr><td>Concepto</td><td>Depósito en garantía depto int 4</td></tr>
<tr><td>Folio</td><td>DEMO-0098341</td></tr>
<tr><td>Estado</td><td>Liquidada</td></tr>
</table>
<p class="demo">COMPROBANTE FICTICIO</p>
"""


def chat(name: str, sub: str, rows: list[tuple[str, str, str]]) -> str:
    body = [
        CHAT_CSS,
        '<div class="bar"><span>9:41</span><span>5G 87%</span></div>',
        f'<div class="top"><span class="back">&lsaquo;</span><div class="avatar">{name[0]}</div>'
        f"<div><b>{name}</b><small>{sub}</small></div></div>",
    ]
    for kind, text, hour in rows:
        if kind == "day":
            body.append(f'<div class="day"><span>{text}</span></div>')
        else:
            tick = " <span>&#10003;&#10003;</span>" if kind == "out" else ""
            body.append(
                f'<div class="m {kind}">{text}<i>{hour}{tick}</i></div><div class="end"></div>'
            )
    body.append('<div class="input"><div>Mensaje</div></div>')
    return "".join(body)


CHAT_RENTA = chat(
    "Jean Kirschtein",
    "últ. vez hoy a las 8:15",
    [
        ("day", "30/09/2026", ""),
        (
            "out",
            "Buenas tardes, Jean. Ya le dejé las 3 llaves y firmamos el acta de entrega. "
            "¿Cuándo me deposita los $15,000 del depósito?",
            "18:42",
        ),
        (
            "in",
            "Revisé el depa. Las paredes de la recámara están manchadas y la puerta del baño "
            "no cierra bien. Voy a usar el depósito para las reparaciones.",
            "20:10",
        ),
        (
            "out",
            "En el acta que firmamos hoy dice que todo está en buen estado y usted no anotó "
            "ninguna observación.",
            "20:16",
        ),
        ("in", "Lo vi después. No le voy a regresar nada.", "20:31"),
        ("day", "10/10/2026", ""),
        (
            "out",
            "Le pido de nuevo la devolución. Si hubo algún daño, el contrato dice que debe "
            "constar en el acta con fotos y presupuesto.",
            "11:05",
        ),
        ("day", "05/11/2026", ""),
        (
            "out",
            "Ya pasaron más de 30 días desde la entrega. Le solicito la devolución de los "
            "$15,000 del depósito en garantía.",
            "09:47",
        ),
    ],
)

PEDIDO = f"""{DOC_CSS}{DEMO}
<h1>Casa Electro Demo S.A. de C.V.<br>Confirmación de pedido</h1>
<p>Hola, Daniel Ortega Lima. Recibimos tu pedido CE-20481 el 2 de noviembre de 2026.</p>
<table>
<tr><th>Producto</th><th>Cantidad</th><th>Precio</th></tr>
<tr><td>Horno de microondas 1.1 pies cúbicos</td><td>1</td><td>$3,499.00</td></tr>
<tr><td>Envío</td><td></td><td>$0.00</td></tr>
<tr><td><b>Total pagado</b></td><td></td><td><b>$3,499.00</b></td></tr>
</table>
<p style="margin-top:1em">Fecha estimada de entrega: 9 de noviembre de 2026.</p>
<p>Dirección de entrega: Avenida Ficticia 456, Colonia Ejemplo, Guadalajara, Jalisco.</p>
<p>Si tu pedido no llega en la fecha estimada, puedes solicitar la cancelación y el reembolso
desde la sección Mis pedidos o con atención a clientes.</p>
"""

CHAT_CONSUMIDOR = chat(
    "Casa Electro Demo",
    "cuenta de empresa",
    [
        ("day", "12/11/2026", ""),
        (
            "out",
            "Hola, mi pedido CE-20481 debía llegar el 9 de noviembre y no ha llegado.",
            "11:03",
        ),
        (
            "in",
            "Lamentamos la demora. Su pedido se encuentra en tránsito, llegará en 48 horas.",
            "11:15",
        ),
        ("day", "20/11/2026", ""),
        (
            "out",
            "Sigue sin llegar. Quiero cancelar el pedido y que me reembolsen los $3,499.00.",
            "16:40",
        ),
        (
            "in",
            "No es posible procesar el reembolso hasta que la paquetería "
            "confirme la devolución del paquete.",
            "17:02",
        ),
    ],
)


def pdf(html: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html).write_pdf(dest)


def png(html: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open(stream=HTML(string=html).write_pdf(), filetype="pdf") as doc:
        doc[0].get_pixmap(dpi=150).save(dest)


def main() -> None:
    pdf(CONTRATO, OUT / "renta" / "contrato_arrendamiento.pdf")
    pdf(ACTA, OUT / "renta" / "acta_entrega.pdf")
    png(TRANSFER, OUT / "renta" / "comprobante_deposito.png")
    png(CHAT_RENTA, OUT / "renta" / "chat_arrendador.png")
    pdf(PEDIDO, OUT / "consumidor" / "confirmacion_pedido.pdf")
    png(CHAT_CONSUMIDOR, OUT / "consumidor" / "chat_atencion.png")


if __name__ == "__main__":
    main()
