"""PDF de factura (tax invoice) para enviar al cliente.

Una página A4: emisor (nombre legal, ABN y contacto) + «TAX INVOICE», datos (nº/fecha/
vencimiento), «Bill to» (cliente + contacto de su ficha), tabla de líneas, totales
(subtotal · impuesto · total · cobrado · por cobrar) y, si queda algo por pagar, «How to
pay» con la referencia (v672).
Mismo lenguaje visual que `tool_pdf` (reportlab platypus).

⚠️ El texto va en INGLÉS y pasa por `i18n.d()`, que ignora el idioma de la interfaz
(v436): este documento sale de la empresa y su idioma no puede depender de cómo tenga
la pantalla quien pulsa el botón.
⚠️ v672 · sin el ESTADO interno («partial», «overdue»): es un documento para el cliente.
"""
import io as _io
import logging

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from core import invoices as I
from core.i18n import d
from core.num import num as _num

C_BRAND = colors.HexColor("#1a3a5c")
C_LIGHT = colors.HexColor("#e8f1fb")
C_MUTE  = colors.HexColor("#7a8699")

logger = logging.getLogger(__name__)


from core.pdf_texto import dinero as _money, esc_pdf, parrafos_pdf       # v653 · el texto de la hoja, escapado
from core.fallos import LecturaFallida


def _dmy(iso) -> str:
    """«2026-10-13» → «13/10/2026» (v569: el documento que recibe el cliente iba en ISO)."""
    s = str(iso or "").strip()[:10]
    try:
        y, m, dd = s.split("-")
        return f"{int(dd):02d}/{int(m):02d}/{y}"
    except Exception:
        return s or "—"


def emisor_parrafos(ident: dict, marca: str, mk, sm) -> list:
    """El bloque del EMISOR, el mismo en la factura, la certificación y la cotización: nombre legal, ABN y, desde
    v672, su dirección y su email · teléfono (H24 del ciclo 2: el cliente no tenía cómo contactar a quien cobra)."""
    from core import contable
    ident = ident or {}
    out = [Paragraph(esc_pdf(marca), mk)]
    if str(ident.get("abn") or "").strip():
        out.append(Paragraph(f"{d('ABN')} {esc_pdf(ident['abn'])}", sm))
    for _l in contable.contacto_emisor(ident):
        out.append(Paragraph(esc_pdf(_l), sm))
    return out


def bloque_pago(ident: dict, referencia: str, marca: str, Hb, H) -> list:
    """«How to pay» (v672, H24): titular, BSB, cuenta y la REFERENCIA que hay que poner (el nº del documento), para que
    el cobro se pueda casar. Sin BSB y cuenta, `[]`: mejor nada que medio dato (y la pantalla ya avisa)."""
    from core import contable
    ident = ident or {}
    if not contable.tiene_datos_pago(ident):
        return []
    _tit = str(ident.get("titular") or "").strip() or marca
    filas = [[Paragraph(f"<b>{d('How to pay')}</b>", Hb), ""],
             [Paragraph(d("Bank transfer to"), H), Paragraph(esc_pdf(_tit), Hb)],
             [Paragraph(d("BSB"), H), Paragraph(esc_pdf(ident.get("bsb")), Hb)],
             [Paragraph(d("Account"), H), Paragraph(esc_pdf(ident.get("cuenta")), Hb)],
             [Paragraph(d("Reference"), H), Paragraph(esc_pdf(referencia), Hb)]]
    tb = Table(filas, colWidths=[40 * mm, 80 * mm], hAlign="LEFT")
    tb.setStyle(TableStyle([("SPAN", (0, 0), (-1, 0)), ("BOX", (0, 0), (-1, -1), 0.6, C_BRAND),
                            ("BACKGROUND", (0, 0), (-1, 0), C_LIGHT),
                            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return [tb, Spacer(1, 10)]


def generate_invoice_pdf(factura: dict, cliente: dict = None, grupo_nombre: str = "") -> bytes:
    ss = getSampleStyleSheet()
    H  = ParagraphStyle("H",  parent=ss["Normal"], fontSize=9, leading=12)
    Hb = ParagraphStyle("Hb", parent=ss["Normal"], fontSize=9, leading=12, fontName="Helvetica-Bold")
    sm = ParagraphStyle("sm", parent=ss["Normal"], fontSize=8, textColor=C_MUTE, leading=11)
    mk = ParagraphStyle("mk", parent=ss["Normal"], fontSize=14, fontName="Helvetica-Bold", textColor=C_BRAND)
    ti = ParagraphStyle("ti", parent=ss["Normal"], fontSize=18, fontName="Helvetica-Bold", textColor=C_BRAND)

    buf = _io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title=d("Invoice {n}", n=factura.get("Number", "")))
    story = []

    # ⚠️ v483 — un documento titulado «TAX INVOICE» por 82,50 $ o más tiene que llevar
    # el ABN y el nombre LEGAL del emisor. Hasta aquí la marca era el nombre INTERNO del
    # grupo (`cliente1`) y el ABN no existía en ninguna parte del repositorio, así que
    # todas las facturas emitidas iban incompletas. Se lee del grupo de la propia factura
    # —no de la sesión— porque el PDF se puede regenerar desde el panel del propietario,
    # que no tiene grupo. Import perezoso: un fallo leyendo la identidad no puede impedir
    # emitir la factura, así que degrada al comportamiento anterior.
    _grp = str(factura.get("Group", "")) or grupo_nombre
    _ident = {}
    try:
        from core import contable
        _ident = contable.identidad(_grp)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("invoice_pdf: no se pudo leer la identidad fiscal de %s: %s", _grp, e)
    marca = str(_ident.get("legal") or "").strip() or grupo_nombre or _grp
    _emisor = emisor_parrafos(_ident, marca, mk, sm)
    head = Table([[_emisor, Paragraph(d("TAX INVOICE"), ti)]],
                 colWidths=[90 * mm, 88 * mm])
    head.setStyle(TableStyle([("ALIGN", (1, 0), (1, 0), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [head, Spacer(1, 10)]

    est = I.estado_cobro(factura)
    # ⚠️ v672 · sin «Status» (H11 del ciclo 2: «Status | partial», un estado INTERNO, en minúscula, en un documento
    # para el cliente). Lo que le importa ya lo dicen «Paid» y «Balance due», y una anulada lleva su sello «VOID».
    meta = Table([
        [Paragraph(d("Invoice no."), sm), Paragraph(esc_pdf(factura.get("Number", "")), Hb)],
        [Paragraph(d("Date"), sm), Paragraph(_dmy(factura.get("Date", "")), H)],
        [Paragraph(d("Due"), sm), Paragraph(_dmy(factura.get("ExpiryDate", "")), H)],
    ], colWidths=[24 * mm, 34 * mm])
    meta.setStyle(TableStyle([("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))

    cli = cliente or {}
    bill = [Paragraph(f"<b>{d('Bill to')}</b>", Hb),
            Paragraph(esc_pdf(factura.get("ClientName", "") or cli.get("Name", "") or "—"), H)]
    for k in ("ContactName", "Address", "Email", "Phone"):
        v = str(cli.get(k, "")).strip()
        if v:
            bill.append(Paragraph(esc_pdf(v), sm))
    info = Table([[bill, meta]], colWidths=[104 * mm, 74 * mm])
    info.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [info, Spacer(1, 12)]

    data = [[Paragraph(f"<b>{d('Description')}</b>", ParagraphStyle("hh", parent=Hb, textColor=colors.white)),
             Paragraph(f"<b>{d('Amount')}</b>", ParagraphStyle("hr", parent=Hb, textColor=colors.white))]]
    for ln in I.lineas_de(factura):
        data.append([Paragraph(esc_pdf(ln.get("concepto", "")), H), Paragraph(_money(ln.get("importe")), H)])
    t = Table(data, colWidths=[133 * mm, 45 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), C_BRAND),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, C_LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c3ccd8")),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    story += [t, Spacer(1, 8)]

    imp_pct = _num(factura.get("TaxPct"))
    por_cobrar = _num(factura.get("Total")) - _num(factura.get("Collected"))
    # ⚠️ v569 · una ANULADA no debe nada: el PDF decía «Status voided» y a la vez
    # «Balance due $44.00». Saldo 0 y un sello «VOID» que no se pueda pasar por alto.
    if est == "anulada":
        por_cobrar = 0.0
        story += [Paragraph(d("VOID — this invoice has been cancelled and is not payable."),
                            ParagraphStyle("vd", parent=ss["Normal"], fontSize=16, leading=20,
                                           fontName="Helvetica-Bold",
                                           textColor=colors.HexColor("#c0392b"))),
                  Spacer(1, 8)]
    tot = Table([
        [d("Subtotal"), _money(factura.get("Subtotal"))],
        [d("Tax ({pct}%)", pct=f"{imp_pct:g}"), _money(factura.get("Tax"))],        # v773 · COB-14: 7,5 % salía «8%»
        [d("TOTAL"), _money(factura.get("Total"))],
        [d("Paid"), _money(factura.get("Collected"))],
        [d("Balance due"), _money(por_cobrar)],
    ], colWidths=[48 * mm, 40 * mm], hAlign="RIGHT")
    tot.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"), ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("LINEABOVE", (0, 2), (-1, 2), 0.6, C_BRAND),
        ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"), ("TEXTCOLOR", (0, 2), (-1, 2), C_BRAND),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    story += [tot, Spacer(1, 10)]
    # v672 · cómo pagar, con el nº de factura como referencia (H24). Solo si queda algo que pagar.
    if por_cobrar > 0.005:
        story += bloque_pago(_ident, str(factura.get("Number", "") or factura.get("ID", "")), marca, Hb, H)

    if str(factura.get("Note", "")).strip():
        story += [Paragraph(f"<b>{d('Note:')}</b> {parrafos_pdf(factura.get('Note'))}", sm)]

    doc.build(story)
    return buf.getvalue()
